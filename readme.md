# Transfer and Convert Audio Metadata from Bleep Wav files
This script transfers metadata from Bleep Wav files to their corresponding FLAC files. It also converts the metadata to a more readable format.

## Usage
To use the script, you need to provide two arguments: the path to the Bleep Wav folder and the path to the FLAC folder. For example:

```
./transfer_metadata.sh /path/to/bleep_wav /path/to/flac
```

The script will iterate through all .wav files in the Bleep Wav folder and check if there is a corresponding .flac file. If there is, it will extract the metadata from the .flac file and apply it to the .wav file. The script will also convert the metadata to a more readable format.

## Prerequisites
- Bash
- ffmpeg
- jq
- Python (for flac_metadata.py)
- mutagen

## Installation
1. Clone the repository to your local machine.
2. Open a terminal and navigate to the cloned repository directory.
3. Run the following command to install the required Python packages:

```
pip install -r requirements.txt
```

4. Make the script executable:

```
chmod +x transfer_metadata.sh
```

5. Run the script:

```
./convert_to_alac.sh /path/to/bleep_flac /path/to/bleep_wav
```

##
