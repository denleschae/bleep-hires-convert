import sys
from mutagen.flac import FLAC

def print_flac_metadata(file_path):
    try:
        audio = FLAC(file_path)
        print(f"Metadata for {file_path}:")
        print("=" * 50)

        # Print all tags
        for key, value in audio.tags.items():
            print(f"{key}: {value}")

        # Print audio properties
        print("\nAudio Properties:")
        print(f"Sample Rate: {audio.info.sample_rate} Hz")
        print(f"Channels: {audio.info.channels}")
        print(f"Bits per sample: {audio.info.bits_per_sample}")
        print(f"Length: {audio.info.length:.2f} seconds")

        # Print all available pictures (cover art)
        if audio.pictures:
            print("\nCover Art:")
            for i, picture in enumerate(audio.pictures):
                print(f"Picture {i+1}: {picture.mime} ({len(picture.data)} bytes)")

    except Exception as e:
        print(f"Error reading metadata: {e}")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python flac_metadata.py <path_to_flac_file>")
    else:
        print_flac_metadata(sys.argv[1])
