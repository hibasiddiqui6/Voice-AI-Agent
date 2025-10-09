"""
Simplified LiveKit Agent Implementation
Handles VAD, turn-taking, and real-time audio processing
"""

import asyncio
import os
import logging
from typing import Optional
import numpy as np
from livekit import rtc
from .config import get_settings
from .conversation_pipeline import ConversationPipeline

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RealtimeProcessor:
    """Simplified LiveKit Agent with VAD and turn-taking"""
    
    def __init__(self):
        self.voice_ai = ConversationPipeline()
        self.is_processing = False
        self.active_participants = {}
        self.active_audio_tracks = {}
        self.current_room = None  # Will be set by main process
        
        # Rate limiting for STT API calls
        self.last_stt_call_time = 0
        self.stt_call_interval = 0.5  # Minimum 0.5 seconds between STT calls for faster response
        self.pending_audio_buffers = {}  # Store pending audio for batching
        
        # Deduplication to prevent multiple processing of same speech
        self.processing_participants = set()  # Track which participants are currently being processed
        self.last_processed_audio_hash = {}  # Track last processed audio to prevent duplicates
        self.last_cleanup_time = 0  # Track when we last cleaned up old hashes
        self.processing_start_times = {}  # Track when processing started for timeout
    
    async def send_processing_state_to_frontend(self, participant_id: str, is_processing: bool):
        """Send processing state signal to frontend via LiveKit data channel"""
        try:
            logger.info(f"Sending processing state to frontend for {participant_id}: {is_processing}")
            
            import json
            
            # Create processing state data
            state_data = {
                "type": "processing_state",
                "is_processing": is_processing,
                "participant_id": participant_id
            }
            
            # Convert to bytes
            data_bytes = json.dumps(state_data).encode('utf-8')
            
            # Send via data channel
            if self.current_room:
                await self.current_room.local_participant.publish_data(
                    data_bytes,
                    topic="processing_state"
                )
                logger.info(f"Processing state sent to frontend: {len(data_bytes)} bytes")
            else:
                logger.warning("No room available to send processing state")
            
        except Exception as e:
            logger.error(f"Error sending processing state to frontend: {e}")

    async def send_response_to_frontend(self, transcript: str, ai_response: str, participant_id: str):
        """Send response data to frontend via LiveKit data channel"""
        try:
            logger.info(f"Sending response to frontend for {participant_id}")
            
            import json
            
            # Create response data
            response_data = {
                "type": "voice_ai_response",
                "transcript": transcript,
                "ai_response": ai_response,
                "participant_id": participant_id
            }
            
            # Convert to bytes
            data_bytes = json.dumps(response_data).encode('utf-8')
            
            # Send via data channel
            if self.current_room:
                await self.current_room.local_participant.publish_data(
                    data_bytes,
                    topic="voice_ai_response"
                )
                logger.info(f"Response data sent to frontend: {len(data_bytes)} bytes")
                logger.info(f"Transcript: {transcript}")
                logger.info(f"AI Response: {ai_response}")
            else:
                logger.warning("No room available to send response data")
            
        except Exception as e:
            logger.error(f"Error sending response to frontend: {e}")
    
    async def stream_audio_response(self, audio_data: bytes, participant_id: str):
        """Stream AI audio response back to room as LiveKit audio track"""
        try:
            logger.info(f"Streaming audio response to {participant_id} ({len(audio_data)} bytes)")
            
            if not audio_data:
                logger.error("No audio data provided for streaming")
                return
                
            if not self.current_room:
                logger.error("No room available for audio streaming")
                return
            
            # Convert MP3 audio data to WAV for LiveKit
            wav_data = await self.convert_mp3_to_wav(audio_data)
            logger.info(f"Converted to WAV: {len(wav_data)} bytes")
            
            # Create LiveKit audio track from the audio data
            audio_track = await self.create_audio_track_from_data(wav_data)
            
            if audio_track:
                # Publish the audio track to the room
                await self.current_room.local_participant.publish_track(
                    audio_track,
                    rtc.TrackPublishOptions(
                        name="ai-voice-response",
                        source=rtc.TrackSource.SOURCE_MICROPHONE
                    )
                )
                logger.info(f"Published AI audio track to room")
                
                # Store track reference for cleanup
                self.active_audio_tracks[participant_id] = audio_track
                
                # Set up track cleanup after playback
                asyncio.create_task(self.cleanup_audio_track(audio_track, participant_id, delay=10))
            else:
                # Audio was sent through data channel, no track to clean up
                logger.info("Audio sent through data channel (no track cleanup needed)")
            
        except Exception as e:
            logger.error(f"Error streaming audio response: {e}")
    
    async def convert_mp3_to_wav(self, mp3_data: bytes) -> bytes:
        """Convert MP3 audio data to WAV format for LiveKit"""
        try:
            from pydub import AudioSegment
            import io
            
            # Load MP3 data
            audio = AudioSegment.from_file(io.BytesIO(mp3_data), format="mp3")
            
            # Convert to WAV with LiveKit-compatible settings
            wav_io = io.BytesIO()
            audio.export(wav_io, format="wav", parameters=["-ac", "1", "-ar", "48000"])
            
            return wav_io.getvalue()
        except Exception as e:
            logger.error(f"Error converting MP3 to WAV: {e}")
            return mp3_data  # Return original if conversion fails
    
    async def create_audio_track_from_data(self, audio_data: bytes) -> rtc.LocalAudioTrack | None:
        """Create LiveKit audio track from audio data using data channel fallback with chunking"""
        try:
            # we'll send the audio data through the data channel for the frontend to handle
            logger.info("Sending audio data through data channel (chunked method)")
            
            # Send audio data through data channel with chunking
            if self.current_room:
                await self.send_audio_data_chunked(audio_data)
                return None  # No track to return, using data channel
            else:
                logger.error("No room available for data channel")
                return None
                
        except Exception as e:
            logger.error(f"Error sending audio through data channel: {e}")
            return None

    async def send_audio_data_chunked(self, audio_data: bytes):
        """Send large audio data through data channel by chunking it with aggressive reliability improvements"""
        try:
            # LiveKit data channel limit is 65535 bytes - use smaller chunks for better reliability
            MAX_CHUNK_SIZE = 40000  # Reduced from 60000 to 40000 for better reliability
            
            # Convert to base64 for easier handling
            import base64
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            
            # Split into chunks
            chunks = []
            for i in range(0, len(audio_base64), MAX_CHUNK_SIZE):
                chunk = audio_base64[i:i + MAX_CHUNK_SIZE]
                chunks.append(chunk)
            
            logger.info(f"Sending audio data in {len(chunks)} chunks (total: {len(audio_data)} bytes)")
            
            # Send chunk metadata first with aggressive retry
            metadata = {
                "type": "audio_chunks_metadata",
                "total_chunks": len(chunks),
                "total_size": len(audio_data),
                "chunk_size": MAX_CHUNK_SIZE
            }
            
            import json
            metadata_sent = await self.send_data_with_retry(
                json.dumps(metadata).encode('utf-8'),
                "ai_audio_metadata",
                "audio metadata",
                max_retries=5  # Increased retries for metadata
            )
            
            if not metadata_sent:
                logger.error("Failed to send audio metadata after retries")
                return
            
            logger.info(f"Sent audio metadata: {len(chunks)} chunks")
            
            # Send chunks with aggressive reliability and sequential confirmation
            successful_chunks = 0
            failed_chunks = []
            
            # Send chunks one by one with confirmation
            for i in range(len(chunks)):
                chunk = chunks[i]
                chunk_data = {
                    "type": "audio_chunk",
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "data": chunk,
                    "sequence_id": f"chunk_{i}_{len(chunks)}"  # Add sequence ID for tracking
                }
                
                # Send chunk with aggressive retry mechanism
                chunk_sent = await self.send_data_with_retry(
                    json.dumps(chunk_data).encode('utf-8'),
                    "ai_audio_chunk",
                    f"chunk {i+1}/{len(chunks)} (index {i})",
                    max_retries=5  # Increased retries per chunk
                )
                
                if chunk_sent:
                    successful_chunks += 1
                    logger.info(f"Sent chunk {i+1}/{len(chunks)} (index {i})")
                else:
                    failed_chunks.append(i)
                    logger.error(f"Failed to send chunk {i+1}/{len(chunks)} (index {i}) after 5 retries")
                
                # Longer delay between chunks for maximum reliability
                if i < len(chunks) - 1:  # Don't delay after the last chunk
                    await asyncio.sleep(0.1)  # 100ms delay for maximum reliability
            
            # Final delivery report
            if failed_chunks:
                logger.error(f"Chunk delivery FAILED - {successful_chunks}/{len(chunks)} successful, MISSING: {failed_chunks}")
                logger.error(f"Missing chunks will cause audio cutoffs: {failed_chunks}")
            else:
                logger.info(f"All {successful_chunks}/{len(chunks)} chunks sent successfully")
            
        except Exception as e:
            logger.error(f"Error sending chunked audio data: {e}")
            import traceback
            traceback.print_exc()
    
    async def send_data_with_retry(self, data: bytes, topic: str, description: str, max_retries: int = 3):
        """Send data through LiveKit data channel with aggressive retry mechanism"""
        for attempt in range(max_retries):
            try:
                if self.current_room:
                    # Add a small delay before each send attempt to prevent overwhelming the network
                    if attempt > 0:
                        await asyncio.sleep(0.05)  # 50ms delay between retry attempts
                    
                    await self.current_room.local_participant.publish_data(data, topic=topic)
                    
                    # Add a small delay after successful send to prevent network congestion
                    await asyncio.sleep(0.02)  # 20ms delay after successful send
                    
                    if attempt > 0:
                        logger.info(f"Successfully sent {description} on attempt {attempt + 1}/{max_retries}")
                    return True
                else:
                    logger.error(f"No room available for {description}")
                    return False
            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"Failed to send {description} (attempt {attempt + 1}/{max_retries}): {e}")
                    # Progressive backoff: 100ms, 200ms, 300ms, 400ms, 500ms
                    await asyncio.sleep(0.1 * (attempt + 1))
                else:
                    logger.error(f"FAILED to send {description} after {max_retries} attempts: {e}")
                    return False
        
        return False
    
    async def cleanup_audio_track(self, track: rtc.LocalAudioTrack, participant_id: str, delay: int = 10):
        """Clean up audio track after delay"""
        try:
            await asyncio.sleep(delay)
            
            if participant_id in self.active_audio_tracks:
                # Unpublish the track
                await self.current_room.local_participant.unpublish_track(track)
                del self.active_audio_tracks[participant_id]
                logger.info(f"Cleaned up audio track for {participant_id}")
                
        except Exception as e:
            logger.error(f"Error cleaning up audio track for {participant_id}: {e}")
    
    async def setup_livekit_vad(self, track: rtc.Track, participant_id: str):
        """Set up LiveKit VAD for proper turn-taking using simple audio level detection"""
        try:
            logger.info(f"Setting up LiveKit VAD with audio capture for {participant_id}")
            
            # Audio buffer to collect speech data
            audio_buffer = []
            is_speaking = False
            speech_start_time = None
            last_activity_time = None
            
            # VAD parameters - optimized for faster response
            speech_threshold = 0.01  # Audio level threshold for speech detection
            silence_duration = 1.0   # Seconds of silence before processing (reduced from 1.5s)
            min_speech_duration = 0.3  # Minimum speech duration to process (reduced from 0.5s)
            
            logger.info(f"VAD parameters: threshold={speech_threshold}, silence={silence_duration}s, min_speech={min_speech_duration}s")
            
            # Process audio stream and capture data during speech
            audio_stream = rtc.AudioStream(track)
            async for audio_event in audio_stream:
                current_time = asyncio.get_event_loop().time()
                
                # Calculate audio level (simple RMS)
                audio_level = self.calculate_audio_level(audio_event.frame)
                
                # Capture audio data during speech periods FIRST
                if is_speaking:
                    # Try a simpler approach - just store raw audio data
                    try:
                        import numpy as np
                        frame = audio_event.frame
                            
                            # Get raw audio data from LiveKit frame
                        try:
                            # Try different methods to get audio data from LiveKit frame
                            if hasattr(frame, 'data'):
                                # Method 1: Use data attribute
                                raw_data = frame.data
                                if isinstance(raw_data, bytes):
                                    # Convert bytes to numpy array
                                    raw_samples = np.frombuffer(raw_data, dtype=np.int16)
                                    audio_buffer.append(raw_samples)
                                    # Reduce logging frequency - only log every 50th chunk
                                    if len(audio_buffer) % 50 == 0:
                                        logger.info(f"Capturing audio for {participant_id} ({len(audio_buffer)} chunks)")
                                elif isinstance(raw_data, memoryview):
                                    # Convert memoryview to bytes then to numpy array
                                    raw_bytes = bytes(raw_data)
                                    raw_samples = np.frombuffer(raw_bytes, dtype=np.int16)
                                    audio_buffer.append(raw_samples)
                                    # Reduce logging frequency - only log every 50th chunk
                                    if len(audio_buffer) % 50 == 0:
                                        logger.info(f"Capturing audio for {participant_id} ({len(audio_buffer)} chunks)")
                                else:
                                    logger.warning(f"Frame data is not bytes or memoryview: {type(raw_data)}")
                            elif hasattr(frame, 'to_wav_bytes'):
                                # Method 2: Use to_wav_bytes and extract samples
                                wav_data = frame.to_wav_bytes()
                                # Parse WAV to get samples
                                import wave
                                import io
                                wav_buffer = io.BytesIO(wav_data)
                                with wave.open(wav_buffer, 'rb') as wav_file:
                                    frames = wav_file.readframes(wav_file.getnframes())
                                    raw_samples = np.frombuffer(frames, dtype=np.int16)
                                    audio_buffer.append(raw_samples)
                                    # Reduce logging frequency - only log every 50th chunk
                                    if len(audio_buffer) % 50 == 0:
                                        logger.info(f"Capturing audio for {participant_id} ({len(audio_buffer)} chunks)")
                            else:
                                logger.warning(f"No suitable audio data method found for {participant_id}")
                        except Exception as e:
                            logger.error(f"Error extracting audio data: {e}")
                    except Exception as e:
                        logger.error(f"Error capturing audio: {e}")
                
                # Speech detection logic
                if audio_level > speech_threshold and not is_speaking:
                    # Speech started
                    logger.info(f"Speech detected for {participant_id} (audio level: {audio_level:.3f})")
                    is_speaking = True
                    speech_start_time = current_time
                    last_activity_time = current_time
                    audio_buffer = []  # Clear buffer for new speech
                    
                    if participant_id in self.active_participants:
                        self.active_participants[participant_id]['is_speaking'] = True
                        self.active_participants[participant_id]['last_activity'] = speech_start_time
                
                elif audio_level > speech_threshold and is_speaking:
                    # Speech continuation
                    last_activity_time = current_time
                
                elif audio_level <= speech_threshold and is_speaking:
                    # Check for silence duration
                    if last_activity_time and (current_time - last_activity_time) > silence_duration:
                        speech_duration = current_time - speech_start_time
                        if speech_duration >= min_speech_duration:
                            logger.info(f"Speech ended for {participant_id} (duration: {speech_duration:.2f}s, chunks: {len(audio_buffer)})")
                            is_speaking = False
                            
                            if participant_id in self.active_participants:
                                self.active_participants[participant_id]['is_speaking'] = False
                            
                            # Send processing state signal to frontend immediately when speech ends
                            asyncio.create_task(self.send_processing_state_to_frontend(participant_id, True))
                            
                            # Process the captured audio after silence is detected
                            if audio_buffer:
                                logger.info(f"Processing {len(audio_buffer)} audio chunks for {participant_id}")
                                asyncio.create_task(self.process_captured_audio(audio_buffer.copy(), participant_id))
                        else:
                            logger.info(f"Speech too short ({speech_duration:.2f}s), ignoring")
                            is_speaking = False
                            audio_buffer = []
            
            logger.info(f"LiveKit VAD with audio capture started for {participant_id}")
            
        except Exception as e:
            logger.error(f"Error setting up LiveKit VAD for {participant_id}: {e}")
    
    def calculate_audio_level(self, audio_frame) -> float:
        """Calculate audio level (RMS) from audio frame"""
        try:
            # Get audio data from frame
            if hasattr(audio_frame, 'data'):
                audio_data = audio_frame.data
            else:
                audio_data = audio_frame
            
            # Convert to numpy array if needed
            import numpy as np
            if not isinstance(audio_data, np.ndarray):
                if hasattr(audio_data, 'tobytes'):
                    audio_data = np.frombuffer(audio_data.tobytes(), dtype=np.int16)
                else:
                    audio_data = np.frombuffer(audio_data, dtype=np.int16)
            
            # Calculate RMS (Root Mean Square) for audio level
            if len(audio_data) > 0:
                rms = np.sqrt(np.mean(audio_data.astype(np.float32) ** 2))
                return rms / 32768.0  # Normalize to 0-1 range
            else:
                return 0.0
                
        except Exception as e:
            logger.error(f"Error calculating audio level: {e}")
            return 0.0
    
    def create_proper_wav(self, samples: np.ndarray) -> bytes:
        """Create a properly formatted WAV file that works with all STT services"""
        try:
            import numpy as np
            import io
            import wave
            import struct
            
            # Ensure samples are int16
            if samples.dtype != np.int16:
                samples = samples.astype(np.int16)
            
            # Create WAV file with explicit headers for maximum compatibility
            wav_buffer = io.BytesIO()
            
            # WAV parameters
            sample_rate = 16000
            channels = 1
            bits_per_sample = 16
            byte_rate = sample_rate * channels * bits_per_sample // 8
            block_align = channels * bits_per_sample // 8
            data_size = len(samples) * 2
            file_size = 36 + data_size
            
            # Write WAV header manually for maximum compatibility
            wav_buffer.write(b'RIFF')
            wav_buffer.write(struct.pack('<I', file_size))
            wav_buffer.write(b'WAVE')
            
            # fmt chunk
            wav_buffer.write(b'fmt ')
            wav_buffer.write(struct.pack('<I', 16))  # fmt chunk size
            wav_buffer.write(struct.pack('<H', 1))  # PCM format
            wav_buffer.write(struct.pack('<H', channels))
            wav_buffer.write(struct.pack('<I', sample_rate))
            wav_buffer.write(struct.pack('<I', byte_rate))
            wav_buffer.write(struct.pack('<H', block_align))
            wav_buffer.write(struct.pack('<H', bits_per_sample))
            
            # data chunk
            wav_buffer.write(b'data')
            wav_buffer.write(struct.pack('<I', data_size))
            wav_buffer.write(samples.tobytes())
            
            wav_data = wav_buffer.getvalue()
            wav_buffer.close()
            
            # Verify the WAV file is valid
            try:
                verify_buffer = io.BytesIO(wav_data)
                with wave.open(verify_buffer, 'rb') as verify_wav:
                    verify_frames = verify_wav.readframes(verify_wav.getnframes())
                    verify_samples = len(verify_frames) // 2
                    logger.info(f"WAV verification: {verify_samples} samples, {verify_wav.getframerate()}Hz, {verify_wav.getnchannels()} channels")
                    
                    # Additional verification - check if we can read it back
                    test_samples = np.frombuffer(verify_frames, dtype=np.int16)
                    logger.info(f"WAV readback test: {len(test_samples)} samples, max: {np.max(np.abs(test_samples))}")
                    
            except Exception as e:
                logger.warning(f"WAV verification failed: {e}")
            
            logger.info(f"Created proper WAV: {len(wav_data)} bytes, {len(samples)} samples at 16000Hz")
            return wav_data
            
        except Exception as e:
            logger.error(f"Error creating proper WAV: {e}")
            return b''
    
    async def process_captured_audio(self, audio_buffer: list, participant_id: str):
        """Process captured audio data through STT pipeline with rate limiting and deduplication"""
        try:
            logger.info(f"Processing captured audio for {participant_id}: {len(audio_buffer)} chunks")
            
            if not audio_buffer:
                logger.warning(f"No audio data captured for {participant_id}")
                return
            
            # Check if this participant is already being processed
            if participant_id in self.processing_participants:
                logger.info(f"Participant {participant_id} already being processed, skipping duplicate")
                return
            
            # Rate limiting check
            current_time = asyncio.get_event_loop().time()
            time_since_last_call = current_time - self.last_stt_call_time
            
            if time_since_last_call < self.stt_call_interval:
                logger.info(f"Rate limiting: {self.stt_call_interval - time_since_last_call:.1f}s until next STT call allowed")
                # Store this audio buffer for later processing
                self.pending_audio_buffers[participant_id] = audio_buffer
                return
            
            # Combine all raw sample arrays into single array
            import numpy as np
            import hashlib
            combined_samples = np.concatenate(audio_buffer)
            logger.info(f"Combined audio samples: {len(combined_samples)} samples")
            
            if len(combined_samples) < 1000:  # Need at least 1000 samples for STT
                logger.info(f"Audio too short ({len(combined_samples)} samples), skipping")
                return
            
            # Create audio hash for deduplication
            audio_hash = hashlib.md5(combined_samples.tobytes()).hexdigest()
            
            # Check if we've already processed this exact audio
            if participant_id in self.last_processed_audio_hash and self.last_processed_audio_hash[participant_id] == audio_hash:
                logger.info(f"Duplicate audio detected for {participant_id}, skipping")
                return
            
            # Mark participant as being processed
            self.processing_participants.add(participant_id)
            self.processing_start_times[participant_id] = current_time
            
            try:
                # Create proper WAV file from combined samples
                wav_audio = self.create_proper_wav(combined_samples)
                if not wav_audio:
                    logger.warning("Failed to create WAV from samples")
                    return
                
                logger.info(f"Created WAV file: {len(wav_audio)} bytes from {len(combined_samples)} samples")
                
                # Update last call time for rate limiting
                self.last_stt_call_time = current_time
                
                # Store this audio hash to prevent duplicates
                self.last_processed_audio_hash[participant_id] = audio_hash
                
                # Clean up old audio hashes periodically (every 30 seconds)
                if current_time - self.last_cleanup_time > 30:
                    self.last_cleanup_time = current_time
                    # Keep only the most recent hash for each participant
                    if len(self.last_processed_audio_hash) > 10:
                        # Keep only the last 5 participants' hashes
                        recent_participants = list(self.last_processed_audio_hash.keys())[-5:]
                        self.last_processed_audio_hash = {p: self.last_processed_audio_hash[p] for p in recent_participants}
                
                # Process through VoiceAI pipeline
                result = await self.voice_ai.process_audio(wav_audio)
                
                if result and result.get('transcript') and result.get('response'):
                    transcript = result['transcript']
                    ai_response = result['response']
                    
                    logger.info(f"STT Result: {transcript}")
                    logger.info(f"AI Response: {ai_response}")
                    
                    # Send response to frontend
                    await self.send_response_to_frontend(transcript, ai_response, participant_id)
                    
                    # Stream audio response
                    if result.get('audio'):
                        logger.info(f"Audio data available, streaming to {participant_id}")
                        await self.stream_audio_response(result['audio'], participant_id)
                    else:
                        logger.warning(f"No audio data in result for {participant_id}")
                else:
                    logger.info(f"STT failed or no valid response for {participant_id} - skipping to prevent loops")
                    
            finally:
                # Always remove participant from processing set
                self.processing_participants.discard(participant_id)
                if participant_id in self.processing_start_times:
                    del self.processing_start_times[participant_id]
                
        except Exception as e:
            logger.error(f"Error processing captured audio for {participant_id}: {e}")
            # Ensure participant is removed from processing set on error
            self.processing_participants.discard(participant_id)
            if participant_id in self.processing_start_times:
                del self.processing_start_times[participant_id]
    
    async def process_pending_audio_buffers(self):
        """Process any pending audio buffers that were rate-limited and cleanup timeouts"""
        try:
            current_time = asyncio.get_event_loop().time()
            
            # Cleanup participants that have been processing too long (30 seconds timeout)
            timeout_participants = []
            for participant_id, start_time in self.processing_start_times.items():
                if current_time - start_time > 30:
                    timeout_participants.append(participant_id)
            
            for participant_id in timeout_participants:
                logger.warning(f"Processing timeout for {participant_id}, cleaning up")
                self.processing_participants.discard(participant_id)
                del self.processing_start_times[participant_id]
            
            time_since_last_call = current_time - self.last_stt_call_time
            if time_since_last_call >= self.stt_call_interval and self.pending_audio_buffers:
                logger.info(f"Processing {len(self.pending_audio_buffers)} pending audio buffers")
                
                # Process the most recent pending buffer for each participant
                for participant_id, audio_buffer in self.pending_audio_buffers.items():
                    await self.process_captured_audio(audio_buffer, participant_id)
                
                # Clear pending buffers
                self.pending_audio_buffers.clear()
                
        except Exception as e:
            logger.error(f"Error processing pending audio buffers: {e}")
    
    async def handle_audio_data_message(self, data: bytes, participant_id: str):
        """Handle audio data received via LiveKit data channel"""
        try:
            # Check if this participant is already being processed to prevent duplicates
            if participant_id in self.processing_participants:
                logger.info(f"Participant {participant_id} already being processed via VAD, skipping data channel processing")
                return
            logger.info(f"Received audio data via data channel from {participant_id}: {len(data)} bytes")
            
            # Validate data
            if not data or len(data) == 0:
                logger.warning(f"Empty audio data received from {participant_id}")
                return
            
            # Store audio data in buffer for processing
            if not hasattr(self, 'audio_data_buffers'):
                self.audio_data_buffers = {}
            if participant_id not in self.audio_data_buffers:
                self.audio_data_buffers[participant_id] = []
            
            self.audio_data_buffers[participant_id].append(data)
            logger.info(f"Audio data buffered for {participant_id}")
            
            # Process the audio data immediately
            await self.process_audio_data_from_buffer(participant_id)
            
        except Exception as e:
            logger.error(f"Error handling audio data message from {participant_id}: {e}")
            import traceback
            traceback.print_exc()
    
    async def process_audio_data_from_buffer(self, participant_id: str):
        """Process audio data from buffer using VoiceAI pipeline"""
        try:
            if participant_id not in self.audio_data_buffers or not self.audio_data_buffers[participant_id]:
                logger.warning(f"No audio data in buffer for {participant_id}")
                return
            
            # Get the audio data
            audio_chunks = self.audio_data_buffers[participant_id]
            logger.info(f"Processing {len(audio_chunks)} audio chunks for {participant_id}")
            
            # Clear the buffer
            self.audio_data_buffers[participant_id] = []
            
            # Combine audio chunks
            combined_audio = b''.join(audio_chunks)
            logger.info(f"Combined audio data: {len(combined_audio)} bytes")
            
            # Process through VoiceAI pipeline
            result = await self.voice_ai.process_audio(combined_audio)
            logger.info(f"VoiceAI result: {result}")
            
            if result and result.get('transcript'):
                transcript = result['transcript']
                ai_response = result.get('response', '')
                
                logger.info(f"STT Result: {transcript}")
                logger.info(f"AI Response: {ai_response}")
                
                # Send response to frontend
                await self.send_response_to_frontend(transcript, ai_response, participant_id)
                
                # Stream audio response
                if result.get('audio'):
                    logger.info(f"Audio data available, streaming to {participant_id}")
                    await self.stream_audio_response(result['audio'], participant_id)
                else:
                    logger.warning(f"🎵 No audio data in result for {participant_id}")
            else:
                logger.warning(f"No transcript generated for {participant_id}")
                
        except Exception as e:
            logger.error(f"Error processing audio data from buffer for {participant_id}: {e}")
    

# Create the agent instance
agent = RealtimeProcessor()