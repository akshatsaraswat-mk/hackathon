#!/usr/bin/env python3
"""
Live MP4 Caption Player with AWS Bedrock

This script plays an MP4 file and generates live captions using your deployed Whisper model.
Usage: python live_caption_player.py <path_to_mp4_file>
"""

import sys
import os
import time
import threading
import tempfile
import numpy as np
import queue
from bedrock_whisper_client import BedrockWhisperClient
from scipy.signal import butter, filtfilt
from mediaconvert_audio_extractor import MediaConvertAudioExtractor

class LiveCaptionPlayer:
    def __init__(self, aws_region='us-west-2'):
        """
        Initialize the live caption player with AWS Bedrock
        
        Args:
            aws_region (str): AWS region where your model is deployed
        """
        self.aws_region = aws_region
        self.bedrock_client = None
        self.audio_extractor = None
        self.caption_queue = queue.Queue()
        self.is_playing = False
        self.audio_chunk_duration = 4.0
        self.sample_rate = 16000
        self.channels = 1
        self.transcriptions = []
        self.enable_audio_cleaning = True
        
        # Initialize clients
        self._initialize_clients()
        
    def _initialize_clients(self):
        """Initialize AWS Bedrock Whisper client and MediaConvert extractor"""
        try:
            # Initialize Bedrock client
            self.bedrock_client = BedrockWhisperClient(aws_region=self.aws_region)
            print("✅ Bedrock Whisper client initialized successfully")
            
            # Initialize MediaConvert extractor
            self.audio_extractor = MediaConvertAudioExtractor(aws_region=self.aws_region)
            print("✅ MediaConvert audio extractor initialized successfully")
            
        except Exception as e:
            print(f"❌ Error initializing clients: {str(e)}")
            print("Please ensure you have AWS credentials configured")
            sys.exit(1)
    
    def _extract_audio_chunks(self, mp4_path):
        """
        Extract audio from MP4 using AWS MediaConvert and yield chunks for processing
        
        Args:
            mp4_path (str): Path to the MP4 file
        """
        try:
            print(f"🎵 Extracting audio using AWS MediaConvert...")
            
            # Use MediaConvert to extract audio
            audio_array, sample_rate, duration = self.audio_extractor.extract_audio(mp4_path)
            
            print(f"🎵 Audio duration: {duration:.2f} seconds")
            print(f"🎵 Sample rate: {sample_rate} Hz")
            
            # Verify sample rate matches expected
            if sample_rate != self.sample_rate:
                print(f"⚠️  Sample rate mismatch: got {sample_rate}Hz, expected {self.sample_rate}Hz")
                print("🔄 Resampling audio...")
                # Simple resampling (for production, use librosa.resample)
                if sample_rate > self.sample_rate:
                    # Downsample
                    ratio = sample_rate / self.sample_rate
                    audio_array = audio_array[::int(ratio)]
                else:
                    # Upsample (simple repeat)
                    ratio = self.sample_rate / sample_rate
                    audio_array = np.repeat(audio_array, int(ratio))
            
            # Normalize audio
            max_val = np.max(np.abs(audio_array))
            if max_val > 0:
                audio_array = audio_array / max_val
            
            # Clean audio if enabled
            if self.enable_audio_cleaning:
                try:
                    audio_array = self._clean_audio(audio_array)
                except Exception as e:
                    print(f"⚠️  Audio cleaning failed, using original audio: {str(e)}")
                    # Continue with original audio if cleaning fails
            
            # Calculate chunk size
            chunk_size = int(self.audio_chunk_duration * self.sample_rate)
            
            print(f"📊 Processing {len(audio_array)} samples in {chunk_size}-sample chunks")
            
            # Yield audio chunks
            for i in range(0, len(audio_array), chunk_size):
                chunk = audio_array[i:i + chunk_size]
                
                # Pad last chunk if necessary
                if len(chunk) < chunk_size:
                    chunk = np.pad(chunk, (0, chunk_size - len(chunk)), 'constant')
                
                yield chunk, i / self.sample_rate  # chunk and timestamp
                
        except Exception as e:
            print(f"❌ Error extracting audio: {str(e)}")
            raise
    
    def _clean_audio(self, audio_array):
        """
        Clean audio by applying noise reduction and filtering
        
        Args:
            audio_array (numpy.ndarray): Raw audio data
        
        Returns:
            numpy.ndarray: Cleaned audio data
        """
        try:
            print("🧹 Cleaning audio...")
            
            # Ensure audio_array is valid
            if audio_array is None or len(audio_array) == 0:
                print("⚠️  Invalid audio array, skipping cleaning")
                return audio_array
            
            # Check for NaN or infinite values
            if np.any(np.isnan(audio_array)) or np.any(np.isinf(audio_array)):
                print("⚠️  Audio contains NaN or infinite values, cleaning them")
                audio_array = np.nan_to_num(audio_array, nan=0.0, posinf=1.0, neginf=-1.0)
            
            # 1. Simple normalization first
            max_val = np.max(np.abs(audio_array))
            if max_val > 0:
                audio_array = audio_array / max_val
            
            # 2. Basic noise gate (simpler and safer)
            noise_threshold = 0.02  # Slightly higher threshold
            noise_gate = np.abs(audio_array) > noise_threshold
            filtered_audio = audio_array * noise_gate
            
            # 3. Optional: Simple high-pass filter (only if sample rate is high enough)
            try:
                nyquist = self.sample_rate / 2
                if nyquist > 1000:  # Only apply filter if nyquist > 1kHz
                    low_cutoff = 100  # Hz (slightly higher for safety)
                    high_cutoff = min(7000, nyquist * 0.8)  # Hz (safety margin)
                    
                    # Ensure cutoff frequencies are valid
                    if low_cutoff < nyquist and high_cutoff < nyquist and low_cutoff < high_cutoff:
                        # Design bandpass filter
                        low = low_cutoff / nyquist
                        high = high_cutoff / nyquist
                        
                        # Ensure filter parameters are valid
                        if 0 < low < 1 and 0 < high < 1 and low < high:
                            b, a = butter(2, [low, high], btype='band')  # Lower order for stability
                            
                            # Apply filter with error handling
                            try:
                                filtered_audio = filtfilt(b, a, filtered_audio)
                                print("✅ Bandpass filter applied")
                            except Exception as filter_error:
                                print(f"⚠️  Filter application failed: {str(filter_error)}, using noise-gated audio")
                        else:
                            print("⚠️  Invalid filter parameters, using noise-gated audio")
                    else:
                        print("⚠️  Cutoff frequencies out of range, using noise-gated audio")
                else:
                    print("⚠️  Sample rate too low for filtering, using noise-gated audio")
            except Exception as filter_design_error:
                print(f"⚠️  Filter design failed: {str(filter_design_error)}, using noise-gated audio")
            
            # 4. Final normalization
            max_val = np.max(np.abs(filtered_audio))
            if max_val > 0:
                filtered_audio = filtered_audio / max_val
            
            print("✅ Audio cleaning completed")
            return filtered_audio
            
        except Exception as e:
            print(f"⚠️  Audio cleaning failed: {str(e)}, using original audio")
            return audio_array
    
    def _transcribe_audio_chunk(self, audio_chunk, timestamp):
        """
        Transcribe audio chunk using Bedrock Whisper
        
        Args:
            audio_chunk (numpy.ndarray): Audio chunk to transcribe
            timestamp (float): Timestamp of the chunk
        """
        try:
            # Transcribe with Bedrock
            result = self.bedrock_client.transcribe_audio_chunk(
                audio_chunk=audio_chunk,
                language="english",  # You can make this dynamic
                initial_prompt="This is a video with clear speech."
            )
            
            # Extract transcription text
            transcription = result.get("text", "").strip()
            
            # Add language info if detected
            language = result.get("language", "english")
            if language and language != "english":
                transcription = f"[{language.upper()}] {transcription}"
            
            # Store transcription with timestamp
            self.transcriptions.append({
                'timestamp': timestamp,
                'text': transcription,
                'language': language
            })
            
            # Add to caption queue
            self.caption_queue.put((timestamp, transcription))
            
        except Exception as e:
            print(f"❌ Transcription error: {str(e)}")
            self.caption_queue.put((timestamp, f"[{timestamp:.1f}s] Transcription error"))
    
    def _display_captions(self):
        """Display captions in the terminal as they're generated"""
        print("\n" + "="*80)
        print("🎬 LIVE CAPTIONS - AWS Bedrock Whisper Powered")
        print("="*80)
        
        # Store captions temporarily to maintain order
        pending_captions = {}
        next_timestamp = 0.0
        
        while self.is_playing or not self.caption_queue.empty():
            try:
                # Get caption with timeout
                timestamp, caption = self.caption_queue.get(timeout=0.1)
                pending_captions[timestamp] = caption
                
                # Display captions in order
                while next_timestamp in pending_captions:
                    print(f"[{next_timestamp:6.1f}s] {pending_captions[next_timestamp]}")
                    del pending_captions[next_timestamp]
                    next_timestamp += self.audio_chunk_duration
                
            except queue.Empty:
                continue
            except Exception as e:
                print(f"❌ Caption display error: {str(e)}")
                break
        
        # Display any remaining captions
        for timestamp in sorted(pending_captions.keys()):
            print(f"[{timestamp:6.1f}s] {pending_captions[timestamp]}")
    
    def _play_audio_with_captions(self, mp4_path):
        """
        Play audio and generate live captions
        
        Args:
            mp4_path (str): Path to the MP4 file
        """
        try:
            # Start caption display thread
            caption_thread = threading.Thread(target=self._display_captions)
            caption_thread.daemon = True
            caption_thread.start()
            
            # Process audio chunks and transcribe
            transcription_threads = []
            total_chunks = 0
            
            for chunk, timestamp in self._extract_audio_chunks(mp4_path):
                if not self.is_playing:
                    break
                
                # Create transcription thread for this chunk
                transcribe_thread = threading.Thread(
                    target=self._transcribe_audio_chunk,
                    args=(chunk, timestamp)
                )
                transcribe_thread.daemon = True
                transcribe_thread.start()
                transcription_threads.append(transcribe_thread)
                total_chunks += 1
                
                # Small delay to simulate real-time processing
                time.sleep(0.2)

            
            # Wait for all transcription threads to complete with timeout
            for i, thread in enumerate(transcription_threads):
                thread.join(timeout=30)  # 30 second timeout per thread
                if thread.is_alive():
                    print(f"⚠️  Thread {i} timed out, continuing...")
            
            print("✅ All transcription threads completed")
            
            # Signal that processing is done
            self.is_playing = False
            
            # Wait for caption display to finish with timeout
            caption_thread.join(timeout=10)
            if caption_thread.is_alive():
                print("⚠️  Caption display thread timed out")
            
        except Exception as e:
            print(f"❌ Error in audio playback: {str(e)}")
    
    def export_subtitles(self, output_format="srt", filename=None):
        """
        Export captions to subtitle format
        
        Args:
            output_format (str): 'srt' or 'vtt'
            filename (str): Output filename (optional)
        """
        if not self.transcriptions:
            print("❌ No transcriptions to export")
            return
        
        if filename is None:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"captions_{timestamp}.{output_format}"
        
        try:
            if output_format == "srt":
                content = self._generate_srt()
            elif output_format == "vtt":
                content = self._generate_vtt()
            else:
                print(f"❌ Unsupported format: {output_format}")
                return
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(content)
            
            print(f"✅ Subtitles exported to: {filename}")
            
        except Exception as e:
            print(f"❌ Error exporting subtitles: {str(e)}")
    
    def _generate_srt(self):
        """Generate SRT format subtitles"""
        srt_content = ""
        
        # Sort transcriptions by timestamp to ensure chronological order
        sorted_transcriptions = sorted(self.transcriptions, key=lambda x: x['timestamp'])
        
        for i, trans in enumerate(sorted_transcriptions, 1):
            start_time = self._format_timestamp(trans['timestamp'])
            end_time = self._format_timestamp(trans['timestamp'] + self.audio_chunk_duration)
            
            srt_content += f"{i}\n{start_time} --> {end_time}\n{trans['text']}\n\n"
        
        return srt_content
    
    def _generate_vtt(self):
        """Generate VTT format subtitles"""
        vtt_content = "WEBVTT\n\n"
        
        # Sort transcriptions by timestamp to ensure chronological order
        sorted_transcriptions = sorted(self.transcriptions, key=lambda x: x['timestamp'])
        
        for i, trans in enumerate(sorted_transcriptions, 1):
            start_time = self._format_timestamp(trans['timestamp'])
            end_time = self._format_timestamp(trans['timestamp'] + self.audio_chunk_duration)
            
            vtt_content += f"{start_time} --> {end_time}\n{trans['text']}\n\n"
        
        return vtt_content
    
    def _format_timestamp(self, seconds):
        """Format seconds to SRT/VTT timestamp format"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millisecs = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millisecs:03d}"
    
    def play_with_live_captions(self, mp4_path):
        """
        Main method to play MP4 with live captions
        
        Args:
            mp4_path (str): Path to the MP4 file
        """
        try:
            # Validate file
            if not os.path.exists(mp4_path):
                print(f"❌ File not found: {mp4_path}")
                return False
            
            if not mp4_path.lower().endswith('.mp4'):
                print("❌ Please provide an MP4 file")
                return False
            
            print(f"🎬 Loading video: {mp4_path}")
            print("🎤 Starting live transcription with AWS Bedrock Whisper...")
            print("💡 Press Ctrl+C to stop")
            
            self.is_playing = True
            
            # Start audio playback and transcription
            self._play_audio_with_captions(mp4_path)
            
            print("\n✅ Playback completed")
            
            # Export subtitles
            self.export_subtitles("srt")
            self.export_subtitles("vtt")
            
            return True
            
        except KeyboardInterrupt:
            print("\n⏹️  Playback stopped by user")
            self.is_playing = False
            
            # Export subtitles even if interrupted
            self.export_subtitles("srt")
            return True
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            return False

def main():
    """Main function"""
    if len(sys.argv) != 2:
        print("Usage: python live_caption_player.py <path_to_mp4_file>")
        print("Example: python live_caption_player.py video.mp4")
        return
    
    mp4_file_path = sys.argv[1]
    
    # Create player instance
    player = LiveCaptionPlayer(aws_region='us-west-2')  # Based on your deployment
    
    # Play with live captions
    success = player.play_with_live_captions(mp4_file_path)
    
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main() 