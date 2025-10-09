from dotenv import load_dotenv
load_dotenv()  # load .env for the agent process

from .config import get_settings
from .llm import LLM
from .stt import STT
import logging
from gtts import gTTS
import tempfile
import os

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ConversationPipeline:
    def __init__(self):
        self.settings = get_settings()
        self.conversation_history = []
        
        # Initialize LLM 
        self.llm = LLM()
        logger.info("LLM initialized")
        
        # Initialize  Whisper STT 
        try:
            self.stt = STT(model_size="base")  # base, small, medium, large
        except Exception as e:
            logger.error(f"Failed to initialize Whisper STT: {e}")
            self.stt = None
        
        # Initialize ElevenLabs TTS
        if self.settings.elevenlabs_api_key:
            try:
                from elevenlabs import ElevenLabs
                self.tts_client = ElevenLabs(api_key=self.settings.elevenlabs_api_key)
                self.tts_enabled = True
                logger.info("ElevenLabs TTS initialized")
            except Exception as e:
                logger.error(f"Failed to initialize ElevenLabs client: {e}")
                self.tts_enabled = False
                self.tts_client = None
        else:
            self.tts_enabled = False
            self.tts_client = None
            logger.warning("No ElevenLabs API key found - using gTTS fallback")
    
    async def process_audio(self, audio_data):
        """Process audio through STT → LLM → TTS pipeline"""
        try:
            # Step 1: Speech-to-Text (STT)
            logger.info("Processing audio through STT...")
            transcript = await self.speech_to_text(audio_data)
            if not transcript or transcript == "Sorry, I'm having trouble processing your speech right now.":
                logger.warning("No speech detected or STT failed")
                # Don't generate a response for failed STT to prevent loops
                return {
                    "transcript": None,
                    "response": None,
                    "audio": None
                }
            
            logger.info(f"User said: {transcript}")
            
            # Step 2: Language Model (LLM)
            logger.info("Generating AI response...")
            response = await self.generate_ai_response(transcript)
            if not response:
                logger.warning("No response generated")
                return None
            
            logger.info(f"AI response: {response}")
            
            # Step 3: Text-to-Speech (TTS)
            logger.info("Converting response to speech...")
            audio_response = await self.text_to_speech(response)
            
            result = {
                "transcript": transcript,
                "response": response,
                "audio": audio_response
            }
            logger.info(f"Agent process_audio result: transcript={bool(transcript)}, response={bool(response)}, audio={bool(audio_response)}")
            if audio_response:
                logger.info(f"Audio data size: {len(audio_response)} bytes")
            return result
            
        except Exception as e:
            logger.error(f"Error processing audio: {e}")
            return None
    
    async def speech_to_text(self, audio_data):
        """Convert audio to text using OpenAI Whisper"""
        try:
            if not self.stt:
                logger.warning("Whisper STT not available")
                return None
            
            # Check if we have valid audio data
            if not audio_data or len(audio_data) < 1000:
                logger.warning(f"Audio data too short or empty: {len(audio_data) if audio_data else 0} bytes")
                return None
            
            logger.info(f"Processing audio data with Whisper: {len(audio_data)} bytes")
            
            # Convert to WAV format for better Whisper compatibility
            wav_data = self.convert_to_wav(audio_data)
            if not wav_data:
                logger.warning("Failed to convert audio to WAV format")
                return None
            
            # Use Whisper for transcription
            transcript = await self.stt.transcribe(wav_data)
            
            if transcript and transcript.strip():
                logger.info(f"Whisper transcript: '{transcript}'")
                return transcript.strip()
            else:
                logger.warning("No transcript from Whisper")
                return None
            
        except Exception as e:
            logger.error(f"Whisper STT error: {e}")
            return None
    
    def convert_to_wav(self, audio_data: bytes) -> bytes:
        """Convert raw audio data to proper WAV format for Whisper"""
        try:
            import numpy as np
            import io
            import wave
            
            # Convert to numpy array
            audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
            
            # Audio preprocessing
            audio_array = audio_array - np.mean(audio_array)  # Remove DC offset
            
            # Normalize
            max_val = np.max(np.abs(audio_array))
            if max_val > 0:
                audio_array = audio_array / max_val * 0.7
            
            # Resample to 16kHz if needed
            if len(audio_array) > 0:
                try:
                    from scipy import signal
                    audio_resampled = signal.resample(audio_array, int(len(audio_array) * 16000 / 48000))
                except ImportError:
                    audio_resampled = audio_array[::3]  # Simple decimation
            else:
                audio_resampled = audio_array
            
            # Convert back to int16
            audio_int16 = (audio_resampled * 32767).astype(np.int16)
            
            # Create WAV file
            wav_buffer = io.BytesIO()
            with wave.open(wav_buffer, 'wb') as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(16000)
                wav_file.writeframes(audio_int16.tobytes())
            
            wav_data = wav_buffer.getvalue()
            wav_buffer.close()
            
            logger.info(f"Converted to WAV: {len(wav_data)} bytes")
            return wav_data
            
        except Exception as e:
            logger.error(f"Error converting to WAV: {e}")
            return b''
    
    async def generate_ai_response(self, user_input):
        """Generate AI response using LLM (Groq API) with conversation history management"""
        try:
            # Use LLM (Groq API)
            ai_response = await self.llm.generate_response(user_input, self.conversation_history)
            
            # Update conversation history
            self.conversation_history.append({"role": "user", "content": user_input})
            self.conversation_history.append({"role": "assistant", "content": ai_response})
            
            return ai_response
            
        except Exception as e:
            logger.error(f"LLM error: {e}")
            return "I'm having trouble processing that. Could you try again?"
    
    async def text_to_speech(self, text):
        """Convert text to speech using ElevenLabs (primary) or gTTS (fallback)"""
        try:
            # Try ElevenLabs first (better quality)
            if self.tts_enabled and self.tts_client:
                try:
                    logger.info("Using ElevenLabs TTS")
                    
                    # Generate audio using ElevenLabs client
                    audio_generator = self.tts_client.text_to_speech.convert(
                        voice_id=self.settings.elevenlabs_voice_id,  # Configurable voice
                        text=text,
                        model_id="eleven_monolingual_v1",  # Free tier model
                        output_format="mp3_44100_128"
                    )
                    
                    # Convert generator to bytes
                    audio_data = b"".join(audio_generator)
                    logger.info(f"ElevenLabs TTS generated {len(audio_data)} bytes")
                    return audio_data
                    
                except Exception as e:
                    logger.warning(f"ElevenLabs TTS failed: {e}, falling back to gTTS")
            
            # Fallback to gTTS
            logger.info("Using gTTS fallback")
            tmp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
            tmp_file.close()  # Close the file handle
            
            logger.info(f"Creating gTTS for text: '{text[:100]}...'")
            tts = gTTS(text=text, lang="en", slow=False)
            tts.save(tmp_file.name)
            logger.info(f"gTTS saved to {tmp_file.name}")
            
            # Read the audio file
            with open(tmp_file.name, "rb") as f:
                audio_data = f.read()
            
            # Clean up
            os.unlink(tmp_file.name)
            
            logger.info(f"gTTS generated {len(audio_data)} bytes")
            return audio_data
                
        except Exception as e:
            logger.error(f"TTS error: {e}")
            return None
