import os
import subprocess
import argparse
import json
import base64
import tempfile
from mutagen.flac import FLAC, Picture

def extract_flac_metadata(flac_file):
    """Extract specific metadata and cover art from a FLAC file."""
    audio = FLAC(flac_file)
    metadata = {}
    fields = ['tracknumber', 'date', 'album', 'label', 'discnumber', 'artist', 'title', 'albumartist']

    for field in fields:
        if field in audio:
            metadata[field] = audio[field][0]  # Take the first value if multiple exist

    # Extract cover art
    if audio.pictures:
        picture = audio.pictures[0]  # Get the first picture
        metadata['cover_art'] = {
            'data': base64.b64encode(picture.data).decode('ascii'),
            'mime': picture.mime
        }

    return metadata


def get_wav_properties(wav_file):
    """Get bit depth and sample rate of WAV file."""
    cmd = ['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_streams', wav_file]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        info = json.loads(result.stdout)
        audio_stream = next(s for s in info['streams'] if s['codec_type'] == 'audio')
        bit_depth = audio_stream.get('bits_per_raw_sample') or audio_stream.get('bits_per_sample', '16')
        sample_rate = audio_stream.get('sample_rate', '44100')

        return str(bit_depth), str(sample_rate)
    except (json.JSONDecodeError, KeyError, StopIteration) as e:
        print(f"Error parsing audio properties for {wav_file}: {e}")
        return '16', '44100'  # Return default values if parsing fails

def convert_wav_to_m4a(wav_file, m4a_file):
    """Convert WAV to M4A using ffmpeg, preserving original properties."""
    bit_depth, sample_rate = get_wav_properties(wav_file)

    # For 24-bit audio, we'll use 32-bit planar format
    if int(bit_depth) == 24:
        sample_fmt = 's32p'
    else:
        sample_fmt = 's16p'  # Use 16-bit planar for other bit depths

    cmd = [
        'ffmpeg', '-i', wav_file,
        '-c:a', 'alac',
        '-sample_fmt', sample_fmt,
        '-ar', sample_rate,
        m4a_file
    ]
    subprocess.run(cmd, check=True)

def insert_metadata_to_m4a(m4a_file, metadata):
    """Insert metadata and cover art into M4A file using AtomicParsley."""
    cmd = ['AtomicParsley', m4a_file, '--overWrite']

    # Mapping FLAC metadata fields to AtomicParsley arguments
    field_mapping = {
        'tracknumber': '--tracknum',
        'date': '--year',
        'album': '--album',
        'label': '--comment',
        'discnumber': '--disk',
        'artist': '--artist',
        'title': '--title',
        'albumartist': '--albumArtist'
    }

    for flac_field, ap_field in field_mapping.items():
        if flac_field in metadata:
            cmd.extend([ap_field, metadata[flac_field]])

    # Handle cover art
    if 'cover_art' in metadata:
        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as temp_file:
            temp_file.write(base64.b64decode(metadata['cover_art']['data']))
            temp_file_path = temp_file.name

        cmd.extend(['--artwork', temp_file_path])

    subprocess.run(cmd, check=True)

    # Clean up temporary file
    if 'cover_art' in metadata:
        os.remove(temp_file_path)


def process_files(flac_dir, wav_dir):
    """Process all files: extract metadata, convert WAV to M4A, and insert metadata."""
    output_dir = os.path.join(wav_dir, 'converted')
    os.makedirs(output_dir, exist_ok=True)

    for filename in os.listdir(wav_dir):
        if filename.endswith('.wav'):
            wav_file = os.path.join(wav_dir, filename)
            m4a_file = os.path.join(output_dir, os.path.splitext(filename)[0] + '.m4a')
            flac_file = os.path.join(flac_dir, os.path.splitext(filename)[0] + '.flac')

            if os.path.exists(flac_file):
                print(f"Processing {filename}")
                try:
                    metadata = extract_flac_metadata(flac_file)
                    convert_wav_to_m4a(wav_file, m4a_file)
                    insert_metadata_to_m4a(m4a_file, metadata)
                    print(f"Successfully processed {filename}")
                except subprocess.CalledProcessError as e:
                    print(f"Error processing {filename}: {e}")
            else:
                print(f"No corresponding FLAC file found for {filename}")

def main():
    parser = argparse.ArgumentParser(description="Convert WAV to M4A and transfer metadata from FLAC.")
    parser.add_argument("flac_dir", help="Directory containing FLAC files")
    parser.add_argument("wav_dir", help="Directory containing WAV files")
    args = parser.parse_args()

    process_files(args.flac_dir, args.wav_dir)

if __name__ == "__main__":
    main()
