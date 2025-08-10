# Audio/Video Player with Live Caption Generation

A web-based audio/video player that automatically generates captions for video files using AWS Bedrock Whisper.

## Features

- **Audio/Video Playback**: Supports MP4, MP3, and other common audio/video formats
- **Automatic Caption Generation**: Uses AWS Bedrock Whisper to generate captions for video files
- **Real-time Progress**: Shows caption generation progress with a visual progress bar
- **Custom Controls**: Play, pause, stop, and caption toggle buttons
- **Responsive Design**: Works on desktop and mobile devices
- **Fixed Video Container**: Video stays within the visible webpage without scrolling

## How It Works

1. **Select a Video File**: Choose an MP4 file from your device
2. **Automatic Caption Generation**: The system automatically starts generating captions using AWS Bedrock Whisper
3. **Progress Tracking**: See real-time progress of caption generation
4. **Auto-playback**: Once captions are generated, the video automatically starts playing
5. **Caption Control**: Use the Captions button to toggle captions on/off

## Setup Requirements

### Prerequisites
- Python 3.8+
- AWS credentials configured with access to Bedrock
- Required Python packages (see requirements.txt)

### Installation

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure AWS Credentials**:
   ```bash
   aws configure
   # Enter your AWS Access Key ID, Secret Access Key, and region
   ```

3. **Start the Server**:
   ```bash
   python server.py
   ```

4. **Open Your Browser**:
   Navigate to `http://localhost:8000`

## File Structure

- `server.py` - Flask server with caption generation endpoints
- `index.html` - Main web interface
- `live_caption_player.py` - Core caption generation logic using AWS Bedrock
- `bedrock_whisper_client.py` - AWS Bedrock Whisper client
- `mediaconvert_audio_extractor.py` - Audio extraction from video files
- `requirements.txt` - Python dependencies

## API Endpoints

- `POST /generate-captions` - Start caption generation for uploaded video
- `GET /caption-status/<job_id>` - Get status of caption generation job
- `GET /captions/<filename>` - Serve generated caption files

## Caption Generation Process

1. **File Upload**: Video file is uploaded to the server
2. **Audio Extraction**: Audio is extracted from the video using AWS MediaConvert
3. **Whisper Processing**: Audio is processed in chunks using AWS Bedrock Whisper
4. **VTT Generation**: Captions are generated in WebVTT format with timestamps
5. **Auto-playback**: Video starts playing with captions automatically loaded

## Supported Formats

- **Video**: MP4 (recommended), AVI, MOV
- **Audio**: MP3, WAV, AAC
- **Captions**: WebVTT (automatically generated)

## Troubleshooting

### Common Issues

1. **AWS Credentials**: Ensure your AWS credentials are properly configured
2. **Port Conflicts**: If port 8000 is busy, modify the PORT variable in server.py
3. **File Size**: Large video files may take longer to process
4. **Browser Support**: Modern browsers with HTML5 video support required

### Error Messages

- **"Caption generation failed"**: Check AWS credentials and Bedrock access
- **"File not found"**: Ensure the video file exists and is accessible
- **"Port already in use"**: Change the port number or stop conflicting processes

## Development

### Adding New Features

- **New Video Formats**: Modify the file input accept attribute
- **Custom Caption Styles**: Update the CSS for caption display
- **Additional Controls**: Add new buttons and corresponding JavaScript functions

### Testing

- Test with various video formats and sizes
- Verify caption accuracy with different audio qualities
- Test responsive design on different screen sizes

## License

This project is open source and available under the MIT License.

## Contributing

Contributions are welcome! Please feel free to submit issues and pull requests. 