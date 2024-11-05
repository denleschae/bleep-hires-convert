#!/usr/bin/env bash

# Check if both arguments are provided
if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <path_to_flac_folder> <path_to_wav_folder>"
    exit 1
fi

# Set the source and destination directories from command-line arguments
FLAC_DIR="$1"
WAV_DIR="$2"

# Check if the directories exist
if [ ! -d "$FLAC_DIR" ]; then
    echo "Error: FLAC directory does not exist"
    exit 1
fi

if [ ! -d "$WAV_DIR" ]; then
    echo "Error: WAV directory does not exist"
    exit 1
fi

# List of metadata tags to transfer
TAGS=(
    "title" "artist" "album" "album_artist" "grouping" "composer" "date" "BPM"
    "track" "disc" "genre" "comment" "lyrics"
)

# Function to escape special characters in metadata values
escape_value() {
    echo "$1" | sed "s/'/'\\\\''/g;s/\"/\\\\\"/g"
}

# Iterate through all .flac files in the source directory
find "$FLAC_DIR" -type f -name "*.flac" | while read -r flac_file; do
    # Get the base filename without extension
    base_name=$(basename "$flac_file" .flac)
    wav_file="$WAV_DIR/${base_name}.wav"

    # Check if the corresponding .wav file exists
    if [ -f "$wav_file" ]; then
        echo "Processing: $base_name"

        # Initialize metadata string
        metadata=""

        # Extract metadata from .flac and build the metadata string
        for tag in "${TAGS[@]}"; do
            value=$(ffprobe -v quiet -print_format json -show_format "$flac_file" | jq -r ".format.tags.$tag // empty")
            if [ ! -z "$value" ]; then
                escaped_value=$(escape_value "$value")
                metadata="$metadata-metadata:s:a:0 $tag='$escaped_value' "
            fi
        done

        # Extract and encode artwork if present
        temp_art=$(mktemp).jpg
        ffmpeg -i "$flac_file" -an -vcodec copy "$temp_art" -y 2>/dev/null
        if [ -s "$temp_art" ]; then
            artwork_param="-i '$temp_art' -map 1"
        else
            artwork_param=""
            rm "$temp_art"
        fi

        # Apply metadata to .wav file
        temp_wav=$(mktemp).wav
        eval ffmpeg -i "'$wav_file'" $artwork_param -map 0 -c copy $metadata "'$temp_wav'"

        # Replace original .wav with the new one
        mv "$temp_wav" "$wav_file"

        # Clean up temporary artwork file if it was created
        [ -f "$temp_art" ] && rm "$temp_art"

        echo "Metadata applied to: $wav_file"
    else
        echo "Warning: No matching .wav file found for $flac_file"
    fi
done

echo "Processing complete!"
