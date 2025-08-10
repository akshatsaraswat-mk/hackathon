# MP4 Audio Player

A simple Python script that extracts and plays audio from MP4 files.

## Features

- Extract audio from MP4 files
- Play audio using pygame
- Support for stopping playback with Ctrl+C
- Error handling for missing files or invalid formats
- Temporary file cleanup

## Installation

1. Make sure you have Python 3.6+ installed
2. Install the required dependencies:

```bash
pip install -r requirements.txt
```

## Usage

Run the script with an MP4 file as an argument:

```bash
python mp4_audio_player.py <path_to_mp4_file>
```

### Examples

```bash
# Play audio from a video file
python mp4_audio_player.py video.mp4

# Play audio from a file in a different directory
python mp4_audio_player.py /path/to/your/video.mp4
```

## Controls

- **Ctrl+C**: Stop playback and exit the script

## Requirements

- Python 3.6+
- moviepy (for video/audio processing)
- pygame (for audio playback)

## How it works

1. The script loads the MP4 file using moviepy
2. Extracts the audio track from the video
3. Saves the audio to a temporary WAV file
4. Uses pygame to play the audio
5. Cleans up temporary files when done

## Error Handling

The script handles various error cases:
- File not found
- Invalid file format (non-MP4 files)
- MP4 files without audio tracks
- General exceptions during processing

## Notes

- The script creates a temporary WAV file during playback
- Audio playback uses pygame's mixer system
- The script will wait for the entire audio to finish unless interrupted 