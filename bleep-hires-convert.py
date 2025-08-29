import os
import sys
import argparse
import subprocess
import tempfile
import shutil
from mutagen.flac import FLAC
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4Cover
from mutagen.id3 import ID3, APIC
from mutagen import File as MutagenFile

def get_wav_properties(wav_file):
    """Get bit depth and sample rate of WAV file using ffprobe."""
    import json
    cmd = ['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_streams', wav_file]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        info = json.loads(result.stdout)
        audio_stream = next(s for s in info['streams'] if s['codec_type'] == 'audio')
        bit_depth = audio_stream.get('bits_per_raw_sample') or audio_stream.get('bits_per_sample', '16')
        sample_rate = audio_stream.get('sample_rate', '44100')
        return str(bit_depth), str(sample_rate)
    except Exception as e:
        print(f"Error parsing audio properties for {wav_file}: {e}")
        return '16', '44100'

def extract_metadata(meta_file):
    """Extract all tags and cover art from FLAC, MP3, or ALAC (M4A) file."""
    ext = os.path.splitext(meta_file)[1].lower()
    tags = {}
    cover = None
    if ext == '.flac':
        audio = FLAC(meta_file)
        for k, v in audio.tags.items():
            tags[k.lower()] = v[0] if isinstance(v, list) else v
        if audio.pictures:
            cover = (audio.pictures[0].data, audio.pictures[0].mime)
    elif ext == '.mp3':
        # Use ID3 frames for robust tag extraction
        id3 = ID3(meta_file)
        frame_map = {
            'TIT2': 'title',
            'TPE1': 'artist',
            'TALB': 'album',
            'TPE2': 'albumartist',
            'TCON': 'genre',
            'TRCK': 'tracknumber',
            'TPOS': 'discnumber',
            'TDRC': 'date',
            'TYER': 'date',
            'COMM': 'comment',
            'TCOM': 'composer',
            'TIT1': 'grouping',
            'USLT': 'lyrics',
            'TBPM': 'bpm',
        }
        for frame_id, tag_name in frame_map.items():
            if frame_id in id3:
                frame = id3.getall(frame_id)[0]
                if hasattr(frame, 'text') and frame.text:
                    tags[tag_name] = str(frame.text[0])
                elif frame_id == 'COMM' and hasattr(frame, 'text'):
                    tags[tag_name] = str(frame.text[0])
                elif frame_id == 'USLT' and hasattr(frame, 'text'):
                    tags[tag_name] = str(frame.text[0])
        # Cover art
        for tag in id3.values():
            if isinstance(tag, APIC):
                cover = (tag.data, tag.mime)
                break
    elif ext in ['.m4a', '.mp4', '.alac']:
        audio = MP4(meta_file)
        for k, v in audio.tags.items():
            if isinstance(v, list):
                tags[k] = v[0]
            else:
                tags[k] = v
        # Cover art
        cov = audio.tags.get('covr')
        if cov:
            cover = (cov[0], 'image/jpeg')  # Could be png, but mutagen doesn't always tell
    else:
        audio = MutagenFile(meta_file)
        if audio and audio.tags:
            for k, v in audio.tags.items():
                tags[k] = v[0] if isinstance(v, list) else v
    return tags, cover

def convert_wav(wav_file, out_file, out_format, bit_depth, sample_rate):
    """Convert wav to flac or alac using ffmpeg."""
    # Add '-map_chapters', '-1' to prevent copying chapters (and their titles) from the WAV file
    if out_format == 'flac':
        # Use correct sample_fmt for FLAC: s16, s24, or s32 (not planar)
        if int(bit_depth) == 24:
            sample_fmt = 's24'
        elif int(bit_depth) == 16:
            sample_fmt = 's16'
        elif int(bit_depth) == 32:
            sample_fmt = 's32'
        else:
            sample_fmt = 's16'  # fallback
        cmd = [
            'ffmpeg', '-y', '-i', wav_file,
            '-map_chapters', '-1',
            '-c:a', 'flac',
            '-ar', sample_rate,
            out_file
        ]
    elif out_format == 'alac':
        sample_fmt = 's32p' if int(bit_depth) >= 24 else 's16p'
        cmd = [
            'ffmpeg', '-y', '-i', wav_file,
            '-map_chapters', '-1',
            '-c:a', 'alac',
            '-sample_fmt', sample_fmt,
            '-ar', sample_rate,
            out_file
        ]
    else:
        raise ValueError('Output format must be flac or alac')
    subprocess.run(cmd, check=True)

def write_metadata(out_file, out_format, tags, cover):
    """Write tags and cover art to output file."""
    if out_format == 'flac':
        audio = FLAC(out_file)
        for k, v in tags.items():
            try:
                audio[k] = str(v)
            except Exception:
                pass
        if cover:
            from mutagen.flac import Picture
            pic = Picture()
            pic.data = cover[0]
            pic.mime = cover[1]
            pic.type = 3
            audio.clear_pictures()
            audio.add_picture(pic)
        audio.save()
    elif out_format == 'alac':
        audio = MP4(out_file)
        # Map common tags to iTunes keys
        tag_map = {
            'title': '\u00a9nam',
            'artist': '\u00a9ART',
            'album': '\u00a9alb',
            'albumartist': 'aART',
            'tracknumber': 'trkn',
            'discnumber': 'disk',
            'genre': '\u00a9gen',
            'date': '\u00a9day',
            'comment': '\u00a9cmt',
            'composer': '\u00a9wrt',
            'grouping': '\u00a9grp',
            'lyrics': '\u00a9lyr',
            'bpm': 'tmpo',
            'label': '\u00a9cmt',
        }
        for k, v in tags.items():
            key = tag_map.get(k.lower())
            if key:
                if key in ['trkn', 'disk']:
                    # Should be tuple (num, total)
                    try:
                        parts = [int(x) for x in str(v).split('/')]
                        if len(parts) == 2:
                            audio[key] = [(parts[0], parts[1])]
                        else:
                            audio[key] = [(parts[0], 0)]
                    except Exception:
                        pass
                elif key == 'tmpo':
                    try:
                        audio[key] = [int(v)]
                    except Exception:
                        pass
                else:
                    audio[key] = [str(v)]
        if cover:
            img_data = cover[0]
            # Try to detect png/jpg
            if cover[1] == 'image/png' or (img_data[:8] == b'\x89PNG\r\n\x1a\n'):
                covr = [MP4Cover(img_data, imageformat=MP4Cover.FORMAT_PNG)]
            else:
                covr = [MP4Cover(img_data, imageformat=MP4Cover.FORMAT_JPEG)]
            audio['covr'] = covr
        audio.save()

def process_files(wave_dir, meta_dir, out_format, output_dir):
    """Process all .wav files: match, convert, and transfer metadata."""
    os.makedirs(output_dir, exist_ok=True)
    meta_files = {os.path.splitext(f)[0]: os.path.join(meta_dir, f)
                 for f in os.listdir(meta_dir)
                 if os.path.splitext(f)[1].lower() in ['.flac', '.mp3', '.m4a', '.alac', '.mp4']}
    for fname in os.listdir(wave_dir):
        if not fname.lower().endswith('.wav'):
            continue
        base = os.path.splitext(fname)[0]
        wav_file = os.path.join(wave_dir, fname)
        out_file = os.path.join(output_dir, base + ('.flac' if out_format == 'flac' else '.m4a'))
        meta_file = meta_files.get(base)
        if not meta_file:
            print(f"No matching metadata file for {fname}")
            continue
        print(f"Processing {fname} -> {os.path.basename(out_file)}")
        try:
            tags, cover = extract_metadata(meta_file)
            bit_depth, sample_rate = get_wav_properties(wav_file)
            convert_wav(wav_file, out_file, out_format, bit_depth, sample_rate)
            write_metadata(out_file, out_format, tags, cover)
            print(f"  Success: {os.path.basename(out_file)}")
        except Exception as e:
            print(f"  Error processing {fname}: {e}")

def main():
    parser = argparse.ArgumentParser(description="Convert WAV to FLAC or ALAC and transfer all metadata from FLAC/MP3/ALAC.")
    parser.add_argument("wave_dir", help="Directory containing WAVE files (source audio)")
    parser.add_argument("meta_dir", help="Directory containing FLAC, MP3, or ALAC files (source metadata)")
    parser.add_argument("output_format", choices=["flac", "alac"], help="Desired output format: flac or alac")
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(script_dir, 'converted')
    process_files(args.wave_dir, args.meta_dir, args.output_format, output_dir)

if __name__ == "__main__":
    main()
