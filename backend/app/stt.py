"""
STT Implementation
"""

import asyncio
import logging
import numpy as np
from typing import Optional

logger = logging.getLogger(__name__)

class STT:
    """Whisper Speech-to-Text implementation with advanced anti-hallucination"""
    
    def __init__(self, model_size: str = "base"):
        self.model_size = model_size
        self.model = None
        self._initialize_model()
    
    def _initialize_model(self):
        """Initialize local Whisper model"""
        try:
            import whisper
            self.model = whisper.load_model(self.model_size)
            logger.info("Local Whisper model loaded successfully")
        except ImportError:
            logger.error("Whisper package not installed. Run: pip install openai-whisper")
            self.model = None
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            self.model = None
    
    async def transcribe(self, audio_data: bytes) -> Optional[str]:
        """
        Transcribe audio data using local Whisper with advanced processing
        With anti-hallucination features
        """
        if not self.model:
            logger.error("Whisper model not loaded")
            return None
        
        if not audio_data or len(audio_data) < 1000:
            logger.warning(f"Audio data too short: {len(audio_data) if audio_data else 0} bytes")
            return None
        
        try:
            logger.info(f"Transcribing audio with local Whisper: {len(audio_data)} bytes")
            
            # Run transcription in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, 
                self._transcribe_bytes_directly, 
                audio_data
            )
            
            if result:
                transcript = result.strip()
                logger.info(f"Local Whisper transcript: '{transcript}'")
                return transcript
            else:
                logger.warning("No transcript from local Whisper")
                return None
                    
        except Exception as e:
            logger.error(f"Local Whisper transcription error: {e}")
            return None
    
    def _transcribe_bytes_directly(self, audio_bytes: bytes) -> Optional[str]:
        """Transcribe audio bytes directly using local Whisper"""
        try:
            # Convert raw PCM to numpy array
            audio_data = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32) / 32768.0
            
            logger.info(f"Original audio: {len(audio_data)} samples, {len(audio_data)/16000:.2f}s at 16kHz")
            
            # Audio preprocessing for better compatibility
            # 1. Remove DC offset
            audio_data = audio_data - np.mean(audio_data)
            
            # 2. Gentle normalization to preserve dynamics
            max_val = np.max(np.abs(audio_data))
            if max_val > 0:
                audio_data = audio_data / max_val * 0.7
            
            # 3. Audio analysis
            rms_energy = np.sqrt(np.mean(audio_data**2))
            max_amplitude = np.max(np.abs(audio_data))
            logger.info(f"Audio stats: RMS={rms_energy:.6f}, Max={max_amplitude:.6f}")
            
            if rms_energy < 0.0001:
                logger.info("Audio energy too low, likely silence")
                return ""
            
            logger.info(f"Audio energy sufficient: {rms_energy:.6f}")
            
            # 4. Additional audio quality check and cleanup
            if len(audio_data) < 1600:  # Less than 0.1 seconds at 16kHz
                logger.info("Audio too short for reliable transcription")
                return ""
            
            # 5. Ensure audio is properly normalized for Whisper
            audio_whisper = audio_data.copy()
            
            # Remove any remaining DC bias
            audio_whisper = audio_whisper - np.mean(audio_whisper)
            
            # Check for clipping/saturation in original audio
            max_val = np.max(np.abs(audio_whisper))
            clipped_samples = np.sum(np.abs(audio_whisper) > 0.95)
            clipping_ratio = clipped_samples / len(audio_whisper) if len(audio_whisper) > 0 else 0
            
            if clipping_ratio > 0.1:  # More than 10% clipped
                logger.warning(f"WARNING: Audio appears clipped ({clipping_ratio:.1%} of samples at max)")
            
            # More conservative normalization to prevent artifacts
            if max_val > 0:
                if max_val > 0.95:  # Likely clipped
                    audio_whisper = audio_whisper / max_val * 0.7  # More conservative
                else:
                    audio_whisper = audio_whisper / max_val * 0.8  # Normal case
            
            # Check for silence again after processing
            final_rms = np.sqrt(np.mean(audio_whisper**2))
            if final_rms < 0.001:
                logger.info("Audio still too quiet after processing")
                return ""
            
            logger.info(f"Final audio stats: RMS={final_rms:.6f}, Length={len(audio_whisper)/16000:.2f}s")
            
            # 6. Anti-hallucination Whisper parameters
            result = self.model.transcribe(
                audio_whisper,
                temperature=0.0,  # Completely deterministic
                language="en",
                condition_on_previous_text=False, # Disable problematic features
                compression_ratio_threshold=2.0,  # Stricter compression check
                logprob_threshold=-0.5,  # Much stricter quality threshold
                no_speech_threshold=0.8,  # Very high no-speech threshold
                word_timestamps=False, # Disable timestamps to reduce artifacts
            )
            
            # Extract segments and language info from result dictionary
            segments = result.get("segments", [])
            language = result.get("language", "unknown")
            
            logger.info(f"Whisper detected language: {language}")
            
            # 7. More strict segment filtering for quality
            filtered_segments = []
            for segment in segments:
                # Extract text from segment (could be dict or object)
                segment_text = segment.get("text", "") if isinstance(segment, dict) else getattr(segment, "text", "")
                segment_text = segment_text.strip()
                
                # Check log probability if available
                if isinstance(segment, dict):
                    avg_logprob = segment.get("avg_logprob", None)
                else:
                    avg_logprob = getattr(segment, "avg_logprob", None)
                
                if avg_logprob is not None:
                    if avg_logprob > -1.0:  # Stricter threshold
                        filtered_segments.append(segment_text)
                    else:
                        logger.warning(f"Rejected segment '{segment_text}' (low confidence: {avg_logprob:.3f})")
                else:
                    # If no log prob, check text quality
                    if len(segment_text) > 0 and not self._is_likely_hallucination(segment_text):
                        filtered_segments.append(segment_text)
                    else:
                        logger.warning(f"Rejected segment '{segment_text}' (likely hallucination)")
            
            text = " ".join(filtered_segments)
            logger.info(f"Whisper transcription: '{text}' ({len(filtered_segments)} segments)")
            
            return text.strip()
            
        except Exception as e:
            logger.error(f"Local Whisper direct transcription error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _is_likely_hallucination(self, text: str) -> bool:
        """Detect likely hallucinated text from Whisper"""
        text_lower = text.lower().strip()
        
        # Empty or very short
        if len(text_lower) < 2:
            return True
        
        # Common hallucination patterns
        hallucination_patterns = [
            "thank you",
            "thanks for watching",
            "subscribe",
            "like and subscribe",
            "uh",
            "um",
            "...",
            "music",
            "[music]",
            "(music)",
            "applause",
            "[applause]",
            "laughter",
            "[laughter]",
        ]
        
        # Check for exact matches (standalone hallucinations)
        for pattern in hallucination_patterns:
            if text_lower == pattern:
                return True
            
            # For short texts, check if they're mostly the pattern
            if len(text_lower) <= len(pattern) + 3:
                return True
        
        # Check for repetitive word patterns (like "no, no, no...")
        words = text_lower.replace(",", "").replace(".", "").split()
        if len(words) > 3:
            # Count most common word
            word_counts = {}
            for word in words:
                word_counts[word] = word_counts.get(word, 0) + 1
            
            if word_counts:
                max_count = max(word_counts.values())
                total_words = len(words)
                repetition_ratio = max_count / total_words
                
                # If one word makes up more than 70% of the text, it's likely a hallucination
                if repetition_ratio > 0.7:
                    most_common_word = max(word_counts, key=word_counts.get)
                    logger.warning(f"Detected repetitive pattern: '{most_common_word}' appears {max_count}/{total_words} times ({repetition_ratio:.1%})")
                    return True
        
        # Check for repetitive characters
        if len(set(text_lower.replace(" ", ""))) < 3 and len(text_lower) > 5:
            return True
        
        # Check for nonsensical character combinations
        vowels = "aeiou"
        consonants = "bcdfghjklmnpqrstvwxyz"
        if len(text_lower) > 3:
            clean_text = text_lower.replace(" ", "").replace(",", "").replace(".", "")
            if clean_text:
                vowel_ratio = sum(1 for c in clean_text if c in vowels) / len(clean_text)
                consonant_ratio = sum(1 for c in clean_text if c in consonants) / len(clean_text)
                
                # Too many consonants or too few vowels suggests garbled text
                if consonant_ratio > 0.8 or vowel_ratio < 0.1:
                    return True
        
        return False
