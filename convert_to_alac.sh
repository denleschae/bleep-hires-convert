#!/usr/bin/env bash

# Check if both arguments are provided
if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <path_to_flac_folder> <path_to_wav_folder>"
    exit 1
fi

FLAC_DIR="$1"
WAV_DIR="$2"

# Check if the directories exist
if [ ! -d "$FLAC_DIR" ] || [ ! -d "$WAV_DIR" ]; then
    echo "Error: One or both directories do not exist"
    exit 1
fi

# Check if metaflac is installed
if ! command -v metaflac &> /dev/null; then
    echo "Error: metaflac is not installed. Please install flac package."
    exit 1
fi

# List of metadata tags to transfer
TAGS=(
    "TITLE" "ARTIST" "ALBUM" "ALBUMARTIST" "GROUPING" "COMPOSER" "DATE" "BPM"
    "TRACKNUMBER" "DISCNUMBER" "GENRE" "COMMENT" "LYRICS"
)

# Function to escape special characters in metadata values
escape_value() {
    echo "$1" | sed "s/'/'\\\\\\''/g;s/\"/\\\\\"/g"
}

# Iterate through all .flac files in the source directory
find "$FLAC_DIR" -type f -name "*.flac" | while read -r flac_file; do
    base_name=$(basename "$flac_file" .flac)
    wav_file="$WAV_DIR/${base_name}.wav"
    m4a_file="$WAV_DIR/${base_name}.m4a"

    if [ -f "$wav_file" ]; then
        echo "Processing: $base_name"

        # Build metadata options
        metadata_opts=""
        for tag in "${TAGS[@]}"; do
            value=$(metaflac --show-tag="$tag" "$flac_file" | sed -n 's/^'"$tag"'=//p')
            if [ ! -z "$value" ]; then
                escaped_value=$(escape_value "$value")
                metadata_opts="$metadata_opts -metadata $tag=\"$escaped_value\""
            fi
        done

        # Extract and convert artwork from FLAC to PNG
        temp_art=$(mktemp).png
        metaflac --export-picture-to="$temp_art" "$flac_file" 2>/dev/null

        # Get audio specs from WAV file
        audio_specs=$(ffprobe -v quiet -print_format json -show_streams "$wav_file" | jq -r '.streams[0] | "\(.sample_rate):\(.bits_per_raw_sample)"')
        sample_rate=$(echo $audio_specs | cut -d':' -f1)
        bit_depth=$(echo $audio_specs | cut -d':' -f2)

        # Set the appropriate sample format for ALAC
        if [ "$bit_depth" -eq 24 ] || [ "$bit_depth" -eq 32 ]; then
            sample_fmt="s32p"
        elif [ "$bit_depth" -eq 16 ]; then
            sample_fmt="s16p"
        else
            echo "Unsupported bit depth: $bit_depth"
            continue
        fi

        # Convert WAV to ALAC (Apple Lossless) with metadata and artwork, preserving original specs
        if [ -s "$temp_art" ]; then
            ffmpeg -i "$wav_file" -i "$temp_art" \
                -map 0:a -map 1 \
                -c:a alac -ar $sample_rate -sample_fmt $sample_fmt \
                -c:v png -disposition:v attached_pic \
                $metadata_opts \
                -f ipod \
                "${m4a_file}"
        else
            ffmpeg -i "$wav_file" \
                -c:a alac -ar $sample_rate -sample_fmt $sample_fmt \
                $metadata_opts \
                -f ipod \
                "${m4a_file}"
        fi

        # Check if conversion was successful
        if [ $? -eq 0 ]; then
            echo "Converted and applied metadata to: $m4a_file"
            echo "Preserved audio specs: ${sample_rate}Hz, ${bit_depth}-bit"
            rm "$wav_file"  # Remove the original WAV file
        else
            echo "Error converting: $wav_file"
        fi

        # Clean up temporary files
        [ -f "$temp_art" ] && rm "$temp_art"
    else
        echo "Warning: No matching .wav file found for $flac_file"
    fi
done

echo "Processing complete!"
