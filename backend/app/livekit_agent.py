from dotenv import load_dotenv
load_dotenv()

import asyncio
import logging
import numpy as np
from .config import get_settings
from .agent import VoiceAIAgent

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VoiceActivityDetector:
    """Simple Voice Activity Detection using audio level thresholding"""
    
    def __init__(self, sample_rate=16000, frame_duration=20):
        self.sample_rate = sample_rate
        self.frame_duration = frame_duration
        self.frame_size = int(sample_rate * frame_duration / 1000)
        
        # Turn-taking parameters
        self.silence_frames = 0
        self.speech_frames = 0
        self.min_silence_frames = 15  # ~300ms of silence
        self.min_speech_frames = 3    # ~60ms of speech
        
        # Audio level threshold for speech detection
        self.speech_threshold = 1000  # Adjust based on testing
        self.silence_threshold = 500
        
        self.is_speaking = False
        self.speech_buffer = []
        
    def process_audio_frame(self, audio_data: bytes) -> bool:
        """Process audio frame and return True if speech detected"""
        try:
            # Convert bytes to numpy array
            audio_array = np.frombuffer(audio_data, dtype=np.int16)
            
            # Ensure frame size is correct
            if len(audio_array) != self.frame_size:
                return False
                
            # Calculate RMS (Root Mean Square) for audio level
            rms = np.sqrt(np.mean(audio_array.astype(np.float32) ** 2))
            
            # Simple threshold-based speech detection
            is_speech = rms > self.speech_threshold
            
            if is_speech:
                self.speech_frames += 1
                self.silence_frames = 0
                self.speech_buffer.append(audio_data)
                
                # Check if we should start speaking
                if not self.is_speaking and self.speech_frames >= self.min_speech_frames:
                    self.is_speaking = True
                    logger.info("Speech started")
                    
            else:
                self.silence_frames += 1
                self.speech_frames = 0
                
                # Check if we should stop speaking
                if self.is_speaking and self.silence_frames >= self.min_silence_frames:
                    self.is_speaking = False
                    logger.info("Speech ended")
                    return True  # Signal end of speech
                    
            return False
            
        except Exception as e:
            logger.error(f"VAD error: {e}")
            return False
    
    def get_speech_buffer(self) -> bytes:
        """Get accumulated speech buffer and clear it"""
        if self.speech_buffer:
            buffer = b''.join(self.speech_buffer)
            self.speech_buffer.clear()
            return buffer
        return b''

class LiveKitVoiceAgent:
    """Real LiveKit agent with voice processing"""
    
    def __init__(self):
        self.settings = get_settings()
        self.voice_ai = VoiceAIAgent()
        self.vad = VoiceActivityDetector()
        
        # Conversation state
        self.is_processing = False
        self.current_room = None
        self.participants = {}
        
        logger.info("LiveKit Voice Agent initialized")
    
    async def connect_to_room(self, room_name: str):
        """Connect to LiveKit room"""
        try:
            # For now, simulate room connection
            # In a real implementation, this would use LiveKit RTC
            logger.info(f"Connecting to room: {room_name}")
            self.current_room = room_name
            logger.info("Connected to LiveKit room")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to room: {e}")
            return False
    
    async def process_audio_chunk(self, audio_data: bytes, participant_id: str):
        """Process incoming audio chunk"""
        try:
            # Use VAD to detect speech
            speech_ended = self.vad.process_audio_frame(audio_data)
            
            if speech_ended and not self.is_processing:
                # Get accumulated speech buffer
                speech_buffer = self.vad.get_speech_buffer()
                
                if speech_buffer:
                    await self.handle_speech_input(speech_buffer, participant_id)
                    
        except Exception as e:
            logger.error(f"Error processing audio chunk: {e}")
    
    async def handle_speech_input(self, audio_data: bytes, participant_id: str):
        """Handle complete speech input"""
        if self.is_processing:
            logger.info("Already processing, ignoring speech input")
            return
            
        self.is_processing = True
        logger.info(f"Processing speech from participant: {participant_id}")
        
        try:
            # Process through voice AI pipeline
            result = await self.voice_ai.process_audio(audio_data)
            
            if result:
                transcript = result.get('transcript', '')
                response = result.get('response', '')
                audio_response = result.get('audio')
                
                logger.info(f"User said: {transcript}")
                logger.info(f"AI responded: {response}")
                
                # Send response back to room
                if audio_response:
                    await self.send_audio_response(audio_response, participant_id)
                    
        except Exception as e:
            logger.error(f"Error handling speech input: {e}")
        finally:
            self.is_processing = False
    
    async def send_audio_response(self, audio_data: bytes, participant_id: str):
        """Send AI audio response back to room"""
        try:
            # In a real implementation, this would publish audio to LiveKit room
            logger.info(f"Sending audio response to {participant_id} ({len(audio_data)} bytes)")
            
            # Simulate audio playback
            await asyncio.sleep(0.1)  # Simulate processing time
            
        except Exception as e:
            logger.error(f"Error sending audio response: {e}")
    
    async def run(self, room_name: str = "voice-ai-demo"):
        """Main agent loop"""
        logger.info("Starting LiveKit Voice Agent...")
        
        # Connect to room
        if not await self.connect_to_room(room_name):
            logger.error("Failed to connect to room")
            return
        
        # Simulate agent activity
        try:
            while True:
                logger.info("Voice agent is ready and listening...")
                logger.info("(In production, this would process real audio from LiveKit)")
                await asyncio.sleep(5)
                
        except KeyboardInterrupt:
            logger.info("Agent stopped by user")
        except Exception as e:
            logger.error(f"Agent error: {e}")

async def main():
    """Main entry point"""
    agent = LiveKitVoiceAgent()
    await agent.run()

if __name__ == "__main__":
    asyncio.run(main())
