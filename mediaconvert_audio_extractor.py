#!/usr/bin/env python3
"""
AWS MediaConvert Audio Extractor

This module provides professional-grade audio extraction from MP4 files using AWS Elemental MediaConvert.
It handles any MP4 format reliably and outputs WAV files optimized for Whisper transcription.
"""

import boto3
import json
import time
import os
import tempfile
import uuid
from botocore.exceptions import ClientError, WaiterError
import wave
import numpy as np

class MediaConvertAudioExtractor:
    def __init__(self, aws_region='us-west-2'):
        """
        Initialize MediaConvert Audio Extractor
        
        Args:
            aws_region (str): AWS region for MediaConvert and S3
        """
        self.aws_region = aws_region
        self.s3_client = None
        self.mediaconvert_client = None
        self.bucket_name = None
        
        # Initialize AWS clients
        self._initialize_clients()
        
    def _initialize_clients(self):
        """Initialize AWS S3 and MediaConvert clients"""
        try:
            self.s3_client = boto3.client('s3', region_name=self.aws_region)
            self.mediaconvert_client = boto3.client('mediaconvert', region_name=self.aws_region)
            
            # Get MediaConvert endpoints
            endpoints = self.mediaconvert_client.describe_endpoints()
            self.mediaconvert_client = boto3.client(
                'mediaconvert',
                region_name=self.aws_region,
                endpoint_url=endpoints['Endpoints'][0]['Url']
            )
            
            print(f"✅ AWS clients initialized for region: {self.aws_region}")
            
        except Exception as e:
            print(f"❌ Error initializing AWS clients: {str(e)}")
            raise
    
    def _get_or_create_s3_bucket(self):
        """Get existing S3 bucket or create one for audio processing"""
        try:
            # Try to use existing bucket or create one
            bucket_name = f"audio-processing-{self.aws_region}-{uuid.uuid4().hex[:8]}"
            
            # Check if bucket exists
            try:
                self.s3_client.head_bucket(Bucket=bucket_name)
                print(f"✅ Using existing S3 bucket: {bucket_name}")
            except ClientError:
                # Create new bucket
                self.s3_client.create_bucket(
                    Bucket=bucket_name,
                    CreateBucketConfiguration={'LocationConstraint': self.aws_region}
                )
                print(f"✅ Created new S3 bucket: {bucket_name}")
            
            self.bucket_name = bucket_name
            return bucket_name
            
        except Exception as e:
            print(f"❌ Error with S3 bucket: {str(e)}")
            raise
    
    def _upload_mp4_to_s3(self, mp4_path):
        """Upload MP4 file to S3"""
        try:
            if not self.bucket_name:
                self._get_or_create_s3_bucket()
            
            # Generate unique key for the file
            file_key = f"input/{uuid.uuid4().hex}/{os.path.basename(mp4_path)}"
            
            print(f"📤 Uploading {mp4_path} to S3...")
            self.s3_client.upload_file(mp4_path, self.bucket_name, file_key)
            
            s3_url = f"s3://{self.bucket_name}/{file_key}"
            print(f"✅ Uploaded to: {s3_url}")
            
            return s3_url, file_key
            
        except Exception as e:
            print(f"❌ Error uploading to S3: {str(e)}")
            raise
    
    def _create_mediaconvert_job(self, input_s3_url, output_s3_url):
        """Create MediaConvert job to extract audio"""
        try:
            # Job settings for audio extraction
            job_settings = {
                "TimecodeConfig": {
                    "Source": "ZEROBASED"
                },
                "OutputGroups": [
                    {
                        "Name": "Audio",
                        "OutputGroupSettings": {
                            "Type": "FILE_GROUP_SETTINGS",
                            "FileGroupSettings": {
                                "Destination": output_s3_url
                            }
                        },
                        "Outputs": [
                            {
                                "NameModifier": "_audio",
                                "AudioDescriptions": [
                                    {
                                        "AudioSourceName": "Audio Selector 1",
                                        "CodecSettings": {
                                            "Codec": "WAV",
                                            "WavSettings": {
                                                "BitDepth": 16,
                                                "Channels": 1,
                                                "SampleRate": 16000
                                            }
                                        }
                                    }
                                ],
                                "ContainerSettings": {
                                    "Container": "RAW"
                                }
                            }
                        ]
                    }
                ],
                "Inputs": [
                    {
                        "AudioSelectors": {
                            "Audio Selector 1": {
                                "DefaultSelection": "DEFAULT"
                            }
                        },
                        "FileInput": input_s3_url
                    }
                ]
            }
            
            # Create the job
            response = self.mediaconvert_client.create_job(
                Role=f"arn:aws:iam::{boto3.client('sts').get_caller_identity()['Account']}:role/MediaConvert_Default_Role",
                Settings=job_settings,
                StatusUpdateInterval="SECONDS_10",
                UserMetadata={
                    "Purpose": "Audio Extraction for Transcription"
                }
            )
            
            job_id = response['Job']['Id']
            print(f"✅ MediaConvert job created: {job_id}")
            
            return job_id
            
        except Exception as e:
            print(f"❌ Error creating MediaConvert job: {str(e)}")
            raise
    
    def _wait_for_job_completion(self, job_id, timeout_minutes=30):
        """Wait for MediaConvert job to complete"""
        try:
            print(f"⏳ Waiting for MediaConvert job {job_id} to complete...")
            start_time = time.time()
            
            while True:
                response = self.mediaconvert_client.get_job(Id=job_id)
                status = response['Job']['Status']
                
                if status == 'COMPLETE':
                    print(f"✅ MediaConvert job completed successfully")
                    return True
                elif status == 'ERROR':
                    error_message = response['Job'].get('ErrorMessage', 'Unknown error')
                    print(f"❌ MediaConvert job failed: {error_message}")
                    return False
                elif status == 'CANCELED':
                    print(f"❌ MediaConvert job was canceled")
                    return False
                
                # Check timeout
                if time.time() - start_time > timeout_minutes * 60:
                    print(f"❌ MediaConvert job timed out after {timeout_minutes} minutes")
                    return False
                
                # Wait before checking again
                time.sleep(10)
                
        except Exception as e:
            print(f"❌ Error monitoring MediaConvert job: {str(e)}")
            return False
    
    def _download_audio_from_s3(self, output_s3_url_prefix):
        """Search S3 output path and download the actual .wav file"""
        try:
            # Parse the prefix (e.g. s3://bucket/output/uuid/)
            s3_parts = output_s3_url_prefix.replace("s3://", "").split("/", 1)
            bucket = s3_parts[0]
            prefix = s3_parts[1]

            print(f"📁 Listing objects under: s3://{bucket}/{prefix}")
            response = self.s3_client.list_objects_v2(Bucket=bucket, Prefix=prefix)

            if 'Contents' not in response or not response['Contents']:
                raise Exception("No output files found in S3.")

            # Find a .wav file in the output
            wav_files = [obj['Key'] for obj in response['Contents'] if obj['Key'].endswith(".wav")]
            if not wav_files:
                raise Exception("No .wav files found in MediaConvert output.")

            wav_key = wav_files[0]  # Take the first match
            print(f"📄 Found WAV file: {wav_key}")

            # Download it to a temp path
            temp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            temp_path = temp_file.name
            temp_file.close()

            print(f"📥 Downloading {wav_key} to local file: {temp_path}")
            self.s3_client.download_file(bucket, wav_key, temp_path)
            print(f"✅ Audio downloaded to: {temp_path}")

            return temp_path

        except Exception as e:
            print(f"❌ Error downloading from S3: {str(e)}")
            raise

    
    def _load_wav_to_numpy(self, wav_path):
        """Load WAV file to numpy array"""
        try:
            with wave.open(wav_path, 'rb') as wav_file:
                # Get audio properties
                channels = wav_file.getnchannels()
                sample_width = wav_file.getsampwidth()
                sample_rate = wav_file.getframerate()
                n_frames = wav_file.getnframes()
                
                # Read audio data
                audio_data = wav_file.readframes(n_frames)
                
                # Convert to numpy array
                if sample_width == 2:  # 16-bit
                    audio_array = np.frombuffer(audio_data, dtype=np.int16)
                elif sample_width == 4:  # 32-bit
                    audio_array = np.frombuffer(audio_data, dtype=np.int32)
                else:
                    raise ValueError(f"Unsupported sample width: {sample_width}")
                
                # Convert to float and normalize
                audio_array = audio_array.astype(np.float32) / 32768.0
                
                # Convert to mono if stereo
                if channels == 2:
                    audio_array = audio_array.reshape(-1, 2).mean(axis=1)
                
                print(f"✅ Loaded audio: {len(audio_array)} samples, {len(audio_array)/sample_rate:.2f}s duration")
                return audio_array, sample_rate
                
        except Exception as e:
            print(f"❌ Error loading WAV file: {str(e)}")
            raise
    
    def extract_audio(self, mp4_path, cleanup_s3=True):
        """
        Extract audio from MP4 using AWS MediaConvert
        
        Args:
            mp4_path (str): Path to MP4 file
            cleanup_s3 (bool): Whether to cleanup S3 files after processing
        
        Returns:
            tuple: (audio_array, sample_rate, duration)
        """
        try:
            print(f"🎵 Starting MediaConvert audio extraction for: {mp4_path}")
            
            # Step 1: Upload MP4 to S3
            input_s3_url, input_key = self._upload_mp4_to_s3(mp4_path)
            
            # Step 2: Create output S3 URL
            output_key = f"output/{uuid.uuid4().hex}/extracted_audio.wav"
            output_s3_url = f"s3://{self.bucket_name}/{output_key}"
            
            # Step 3: Create MediaConvert job
            job_id = self._create_mediaconvert_job(input_s3_url, output_s3_url)
            
            # Step 4: Wait for job completion
            success = self._wait_for_job_completion(job_id)
            
            if not success:
                raise Exception("MediaConvert job failed")
            
            # Step 5: Download extracted audio
            wav_path = self._download_audio_from_s3(os.path.dirname(output_s3_url))
            
            # Step 6: Load audio to numpy array
            audio_array, sample_rate = self._load_wav_to_numpy(wav_path)
            duration = len(audio_array) / sample_rate
            
            # Step 7: Cleanup
            if cleanup_s3:
                try:
                    self.s3_client.delete_object(Bucket=self.bucket_name, Key=input_key)
                    self.s3_client.delete_object(Bucket=self.bucket_name, Key=output_key)
                    print("✅ S3 cleanup completed")
                except Exception as e:
                    print(f"⚠️  S3 cleanup failed: {str(e)}")
            
            # Cleanup temporary file
            try:
                os.unlink(wav_path)
            except:
                pass
            
            print(f"✅ MediaConvert audio extraction completed successfully")
            print(f"📊 Audio: {duration:.2f}s duration, {sample_rate}Hz sample rate")
            
            return audio_array, sample_rate, duration
            
        except Exception as e:
            print(f"❌ MediaConvert audio extraction failed: {str(e)}")
            raise

def main():
    """Test function"""
    try:
        extractor = MediaConvertAudioExtractor(aws_region='us-west-2')
        
        # Test with a sample MP4 file
        test_file = "test_video.mp4"
        if os.path.exists(test_file):
            audio_array, sample_rate, duration = extractor.extract_audio(test_file)
            print(f"✅ Test successful: {duration:.2f}s audio extracted")
        else:
            print("⚠️  Test file not found, skipping test")
            
    except Exception as e:
        print(f"❌ Test failed: {str(e)}")

if __name__ == "__main__":
    main() 