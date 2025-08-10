#!/usr/bin/env python3
"""
Flask Server for Audio Player Website with Caption Generation

This script starts a Flask server to serve the audio player website and handle caption generation.
Run this script and open your browser to http://localhost:8000
"""

from flask import Flask, request, jsonify, send_from_directory
import os
import sys
import subprocess
import tempfile
import shutil
from pathlib import Path
import threading
import time
import uuid

app = Flask(__name__)

# Global variable to store caption generation status
caption_status = {}

@app.route('/')
def index():
    """Serve the main HTML page"""
    return send_from_directory('.', 'index.html')

@app.route('/<path:filename>')
def serve_file(filename):
    """Serve static files"""
    return send_from_directory('.', filename)

@app.route('/generate-captions', methods=['POST'])
def generate_captions():
    """Generate captions for uploaded video file"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Create a unique ID for this caption generation job
        job_id = str(uuid.uuid4())
        caption_status[job_id] = {
            'status': 'processing',
            'message': 'Generating captions...',
            'progress': 0
        }
        
        # Save the uploaded file temporarily
        temp_dir = tempfile.mkdtemp()
        temp_file_path = os.path.join(temp_dir, file.filename)
        file.save(temp_file_path)
        
        # Start caption generation in a separate thread
        thread = threading.Thread(
            target=generate_captions_worker,
            args=(temp_file_path, job_id, temp_dir)
        )
        thread.daemon = True
        thread.start()
        
        return jsonify({
            'job_id': job_id,
            'message': 'Caption generation started',
            'status': 'processing'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def generate_captions_worker(video_path, job_id, temp_dir):
    """Worker function to generate captions"""
    try:
        caption_status[job_id]['status'] = 'processing'
        caption_status[job_id]['message'] = 'Extracting audio...'
        caption_status[job_id]['progress'] = 20
        
        # Call the live_caption_player.py script
        cmd = ['python3', 'live_caption_player.py', video_path]
        
        # Update status
        caption_status[job_id]['message'] = 'Transcribing audio with Whisper...'
        caption_status[job_id]['progress'] = 50
        
        # Run the caption generation
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=os.getcwd()
        )
        
        if result.returncode == 0:
            # Look for generated VTT file
            vtt_file = None
            for filename in os.listdir('.'):
                if filename.endswith('.vtt') and 'captions' in filename:
                    vtt_file = filename
                    break
            
            if vtt_file:
                caption_status[job_id]['status'] = 'completed'
                caption_status[job_id]['message'] = 'Captions generated successfully!'
                caption_status[job_id]['progress'] = 100
                caption_status[job_id]['vtt_file'] = vtt_file
            else:
                caption_status[job_id]['status'] = 'error'
                caption_status[job_id]['message'] = 'VTT file not found after generation'
                caption_status[job_id]['progress'] = 0
        else:
            caption_status[job_id]['status'] = 'error'
            caption_status[job_id]['message'] = f'Caption generation failed: {result.stderr}'
            caption_status[job_id]['progress'] = 0
            
    except Exception as e:
        caption_status[job_id]['status'] = 'error'
        caption_status[job_id]['message'] = f'Error: {str(e)}'
        caption_status[job_id]['progress'] = 0
    finally:
        # Clean up temporary files
        try:
            shutil.rmtree(temp_dir)
        except:
            pass

@app.route('/caption-status/<job_id>')
def get_caption_status(job_id):
    """Get the status of a caption generation job"""
    if job_id in caption_status:
        return jsonify(caption_status[job_id])
    else:
        return jsonify({'error': 'Job not found'}), 404

@app.route('/captions/<filename>')
def serve_captions(filename):
    """Serve caption files"""
    return send_from_directory('.', filename)

@app.route('/list-captions')
def list_captions():
    """List available caption files"""
    try:
        caption_files = []
        for filename in os.listdir('.'):
            if filename.endswith(('.vtt', '.srt')) and 'captions' in filename:
                caption_files.append(filename)
        
        # Sort by modification time (newest first)
        caption_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
        
        return jsonify({'captions': caption_files})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Get the directory where this script is located
    script_dir = Path(__file__).parent.absolute()
    
    # Change to the script directory
    os.chdir(script_dir)
    
    # Check if index.html exists
    if not Path('index.html').exists():
        print("❌ Error: index.html not found in the current directory")
        print(f"Current directory: {os.getcwd()}")
        sys.exit(1)
    
    # Server configuration
    PORT = 8000
    
    print("=" * 60)
    print("🎵 Audio Player Website with Caption Generation")
    print("=" * 60)
    print(f"📍 Server running at: http://localhost:{PORT}")
    print(f"📁 Serving files from: {os.getcwd()}")
    print("🌐 Open your browser and navigate to the URL above")
    print("⏹️  Press Ctrl+C to stop the server")
    print("=" * 60)
    
    try:
        app.run(host='0.0.0.0', port=PORT, debug=False)
    except KeyboardInterrupt:
        print("\n⏹️  Server stopped by user")
    except Exception as e:
        print(f"❌ Server error: {e}") 