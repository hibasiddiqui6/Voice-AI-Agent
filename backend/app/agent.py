from dotenv import load_dotenv
load_dotenv()  # load .env for the agent process

from .config import get_settings
from .llm import LLM
import asyncio
import logging
from gtts import gTTS
import tempfile
import os
from deepgram import DeepgramClient, PrerecordedOptions, FileSource

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VoiceAIAgent:
    def __init__(self):
        self.settings = get_settings()
        self.conversation_history = []
        
        # Initialize LLM alternative
        self.llm = LLM()
        logger.info("LLM alternative initialized")
        
        # Initialize Deepgram
        if self.settings.deepgram_api_key:
            try:
                self.deepgram = DeepgramClient(self.settings.deepgram_api_key)
                logger.info("Deepgram API key loaded")
            except Exception as e:
                logger.error(f"Failed to initialize Deepgram client: {e}")
                self.deepgram = None
        else:
            self.deepgram = None
            logger.warning("No Deepgram API key found - STT will be limited")
        
        # Initialize ElevenLabs TTS
        if self.settings.elevenlabs_api_key:
            try:
                from elevenlabs import ElevenLabs
                self.elevenlabs_client = ElevenLabs(api_key=self.settings.elevenlabs_api_key)
                self.elevenlabs_enabled = True
                logger.info("ElevenLabs TTS initialized")
            except Exception as e:
                logger.error(f"Failed to initialize ElevenLabs client: {e}")
                self.elevenlabs_enabled = False
                self.elevenlabs_client = None
        else:
            self.elevenlabs_enabled = False
            self.elevenlabs_client = None
            logger.warning("No ElevenLabs API key found - using gTTS fallback")
    
    async def process_audio(self, audio_data):
        """Process audio through STT → LLM → TTS pipeline"""
        try:
            # Step 1: Speech-to-Text (STT)
            logger.info("Processing audio through STT...")
            transcript = await self.speech_to_text(audio_data)
            if not transcript:
                logger.warning("No speech detected")
                # Return a response for no speech detected
                response = "I didn't catch that. Could you please speak again?"
                audio_response = await self.text_to_speech(response)
                return {
                    "transcript": None,
                    "response": response,
                    "audio": audio_response
                }
            
            logger.info(f"User said: {transcript}")
            
            # Step 2: Language Model (LLM)
            logger.info("Generating AI response...")
            response = await self.generate_response(transcript)
            if not response:
                logger.warning("No response generated")
                return None
            
            logger.info(f"AI response: {response}")
            
            # Step 3: Text-to-Speech (TTS)
            logger.info("Converting response to speech...")
            audio_response = await self.text_to_speech(response)
            
            return {
                "transcript": transcript,
                "response": response,
                "audio": audio_response
            }
            
        except Exception as e:
            logger.error(f"Error processing audio: {e}")
            return None
    
    async def speech_to_text(self, audio_data):
        """Convert audio to text using Deepgram"""
        try:
            if not self.deepgram:
                return "Sorry, I need a Deepgram API key to process speech."
            
            # Check if we have valid audio data
            if not audio_data or len(audio_data) < 100:
                logger.warning("Audio data too short or empty")
                return "Please speak a bit longer."
            
            logger.info(f"Processing audio data: {len(audio_data)} bytes")
            
            # Prepare audio for Deepgram with proper MIME type
            payload: FileSource = {
                "buffer": audio_data,
                "mimetype": "audio/webm;codecs=opus"
            }
            
            # Use more permissive options for better speech detection
            options = PrerecordedOptions(
                model="nova-2",
                smart_format=True,
                language="en-US",
                punctuate=True,
                profanity_filter=False,
                diarize=False,
                utterances=False
            )
            
            response = self.deepgram.listen.prerecorded.v("1").transcribe_file(
                payload, options
            )
            
            logger.info(f"Deepgram response: {response}")
            
            if response.results and response.results.channels:
                transcript = response.results.channels[0].alternatives[0].transcript
                confidence = response.results.channels[0].alternatives[0].confidence
                logger.info(f"Transcript: '{transcript}' (confidence: {confidence})")
                
                if transcript and transcript.strip():
                    return transcript.strip()
                else:
                    logger.warning("Empty transcript from Deepgram")
                    return None  # Return None instead of error message
            else:
                logger.warning("No results returned from Deepgram")
                return None  # Return None instead of error message
            
        except Exception as e:
            logger.error(f"Deepgram STT error: {e}")
            return "Sorry, I'm having trouble processing your speech right now."
    
    async def generate_response(self, user_input):
        """Generate AI response using LLM (Groq API or FallbackAI)"""
        try:
            # Use LLM (Groq API or FallbackAI)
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
            if self.elevenlabs_enabled and self.elevenlabs_client:
                try:
                    logger.info("Using ElevenLabs TTS")
                    
                    # Generate audio using ElevenLabs client
                    audio_generator = self.elevenlabs_client.text_to_speech.convert(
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
            
            tts = gTTS(text=text, lang="en", slow=False)
            tts.save(tmp_file.name)
            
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

async def run_agent():
    """Voice AI agent with real processing"""
    agent = VoiceAIAgent()
    
    logger.info("Voice AI Agent starting...")
    logger.info(f"System prompt: {agent.settings.system_prompt}")
        
    # Simulate processing (in a real implementation, this would connect to LiveKit)
    try:
        while True:
            logger.info("Voice AI Agent is ready and waiting for voice input...")
            logger.info("(This is a simulation - in production, this would connect to LiveKit)")
            
            # Simulate processing a voice input
            logger.info("Ready to process: STT → LLM → TTS")
            
            await asyncio.sleep(10)
            
    except KeyboardInterrupt:
        logger.info("Agent stopped by user")
    except Exception as e:
        logger.error(f"Error in agent: {e}")
        import traceback
        traceback.print_exc()

def run_worker():
    """Run the Voice AI agent"""
    asyncio.run(run_agent())