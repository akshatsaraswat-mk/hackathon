#!/usr/bin/env python3
"""
AWS Bedrock Whisper Client

This script connects to your existing Whisper Large V3 Turbo deployment in AWS Bedrock.
Usage: python bedrock_whisper_client.py
"""

import boto3
import json
import numpy as np
import tempfile
import wave
import os
import base64
from botocore.exceptions import ClientError

class BedrockWhisperClient:
    def __init__(self, aws_region='us-west-2'):
        """
        Initialize Bedrock client for Whisper
        
        Args:
            aws_region (str): AWS region where your model is deployed
        """
        self.aws_region = aws_region
        self.bedrock_client = None
        self.endpoint_name = "testing"  # Your deployed endpoint name
        
        # Initialize Bedrock client
        self._initialize_bedrock_client()
        
    def _initialize_bedrock_client(self):
        """Initialize AWS Bedrock client"""
        try:
            self.bedrock_client = boto3.client(
                service_name='sagemaker-runtime',
                region_name=self.aws_region
            )
            print(f"✅ Bedrock client initialized for region: {self.aws_region}")
            
        except Exception as e:
            print(f"❌ Error initializing Bedrock client: {str(e)}")
            print("Please ensure you have AWS credentials configured")
            raise
    
    def transcribe_audio_chunk(self, audio_chunk, language=None, initial_prompt=""):
        """
        Transcribe audio chunk using Bedrock Whisper endpoint
        
        Args:
            audio_chunk (numpy.ndarray): Audio chunk to transcribe
            language (str): Language code (optional)
            initial_prompt (str): Custom prompt for better accuracy
        
        Returns:
            dict: Transcription result
        """
        try:
            # Convert audio chunk to WAV format and then to hex
            audio_hex = self._audio_to_hex(audio_chunk)
            
            # Prepare request payload for SageMaker endpoint
            request_body = {
                "audio_input": audio_hex,
                "language": language or "english",
                "task": "transcribe"
            }
            
            # Call Bedrock endpoint
            response = self.bedrock_client.invoke_endpoint(
                EndpointName=self.endpoint_name,
                ContentType="application/json",
                Body=json.dumps(request_body)
            )
            
            # Parse response
            response_body = json.loads(response['Body'].read())
            
            # Handle different response formats
            text = response_body.get("text", "")
            if isinstance(text, list):
                text = " ".join(text) if text else ""
            
            return {
                "text": text.strip(),
                "language": response_body.get("language", language),
                "segments": response_body.get("segments", [])
            }
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            print(f"❌ Bedrock API Error ({error_code}): {e.response['Error']['Message']}")
            return {"error": str(e), "text": ""}
        except Exception as e:
            print(f"❌ Transcription error: {str(e)}")
            return {"error": str(e), "text": ""}
    
    def _audio_to_hex(self, audio_chunk):
        """
        Convert audio chunk to hex encoded WAV
        
        Args:
            audio_chunk (numpy.ndarray): Audio data
        
        Returns:
            str: Hex encoded WAV audio
        """
        try:
            # Create temporary WAV file
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as temp_file:
                with wave.open(temp_file.name, 'wb') as wav_file:
                    wav_file.setnchannels(1)  # Mono
                    wav_file.setsampwidth(2)  # 16-bit
                    wav_file.setframerate(16000)  # 16kHz
                    wav_file.writeframes((audio_chunk * 32767).astype(np.int16).tobytes())
                
                # Read file and convert to hex
                with open(temp_file.name, 'rb') as f:
                    audio_bytes = f.read()
                
                # Clean up
                os.unlink(temp_file.name)
                
                # Convert to hex string for SageMaker
                return audio_bytes.hex()
                
        except Exception as e:
            print(f"❌ Error converting audio to hex: {str(e)}")
            raise
    
    def test_connection(self):
        """Test connection to Bedrock Whisper endpoint"""
        try:
            print("🧪 Testing Bedrock Whisper connection...")
            
            # Create test audio (1 second of silence)
            test_audio = np.zeros(16000)
            
            # Test transcription
            result = self.transcribe_audio_chunk(test_audio, language="english")
            
            if "error" not in result:
                print("✅ Bedrock Whisper connection successful!")
                print(f"Test result: {result}")
                return True
            else:
                print(f"❌ Connection test failed: {result['error']}")
                return False
                
        except Exception as e:
            print(f"❌ Connection test failed: {str(e)}")
            return False
    
    def get_model_info(self):
        """Get information about the deployed SageMaker endpoint"""
        try:
            # Get SageMaker endpoint information
            sagemaker_client = boto3.client('sagemaker', region_name=self.aws_region)
            
            response = sagemaker_client.describe_endpoint(EndpointName=self.endpoint_name)
            
            print(f"✅ Found SageMaker endpoint: {self.endpoint_name}")
            print(f"   Status: {response['EndpointStatus']}")
            print(f"   Endpoint ARN: {response['EndpointArn']}")
            print(f"   Creation Time: {response['CreationTime']}")
            
            return response
                
        except Exception as e:
            print(f"❌ Error getting endpoint info: {str(e)}")
            return None

def main():
    """Main function to test the Bedrock Whisper client"""
    try:
        # Create client instance
        client = BedrockWhisperClient(aws_region='us-west-2')  # Based on your image
        
        # Get model information
        print("\n📋 Model Information:")
        client.get_model_info()
        
        # Test connection
        print("\n🔗 Testing Connection:")
        success = client.test_connection()
        
        if success:
            print("\n🎉 Bedrock Whisper client is ready for integration!")
            print("You can now use this client in your MP4 player script.")
        else:
            print("\n❌ Please check your AWS credentials and model deployment.")
            
    except Exception as e:
        print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    main() 