"""
Realtime Processor Entry Point
"""

import asyncio
import logging
from livekit import rtc
from .config import get_settings
from .realtime_processor import RealtimeProcessor

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def main():
    """Main entry point for the LiveKit agent worker"""
    try:
        logger.info("Starting LiveKit Realtime Processor")
        
        # Get settings
        settings = get_settings()
        
        # Create the agent instance
        agent = RealtimeProcessor()
        
        # Connect to LiveKit
        logger.info(f"Connecting to LiveKit at {settings.livekit_url}")
        
        # Create LiveKit room connection
        room = rtc.Room()
        
        # Set up room event handlers (based on working implementation)
        @room.on("participant_connected")
        def on_participant_connected(participant: rtc.RemoteParticipant):
            logger.info(f"Participant connected: {participant.identity}")
            
            # Add participant to active participants
            agent.active_participants[participant.identity] = {
                'is_speaking': False,
                'last_activity': None
            }
        
        @room.on("participant_disconnected")
        def on_participant_disconnected(participant: rtc.RemoteParticipant):
            logger.info(f"Participant disconnected: {participant.identity}")
            
            # Remove participant from active participants
            if participant.identity in agent.active_participants:
                del agent.active_participants[participant.identity]
        
        @room.on("track_subscribed")
        def on_track_subscribed(track: rtc.Track, publication: rtc.TrackPublication, participant: rtc.RemoteParticipant):
            logger.info(f"Track subscribed: {track.kind} from {participant.identity}")
            
            # Handle audio tracks from participants (not agents)
            if track.kind == rtc.TrackKind.KIND_AUDIO and not participant.identity.startswith('agent'):
                logger.info(f"Starting VAD processing for {participant.identity}")
                
                # Store the track for cleanup
                agent.active_audio_tracks[participant.identity] = track
                
                # Set up LiveKit VAD for proper turn-taking
                asyncio.create_task(agent.setup_livekit_vad(track, participant.identity))
        
        @room.on("track_published")
        def on_track_published(publication: rtc.TrackPublication, participant: rtc.RemoteParticipant):
            logger.info(f"Track published: {publication.kind} by {participant.identity}")
        
        @room.on("data_received")
        def on_data_received(data, participant=None, kind=None, topic=None):
            participant_id = participant.identity if participant else "unknown"
            logger.info(f"Data received from {participant_id}: {len(data.data) if hasattr(data, 'data') else len(data)} bytes")
            
            # Extract topic from data object if available
            if hasattr(data, 'topic'):
                topic = data.topic
            elif hasattr(data, 'data') and isinstance(data.data, dict):
                topic = data.data.get('topic', 'unknown')
            else:
                topic = 'unknown'
            
            logger.info(f"Topic: {topic}")
            
            # Handle audio data sent via data channel
            if topic == "audio_data":
                # Extract actual data bytes
                if hasattr(data, 'data'):
                    actual_data = data.data
                else:
                    actual_data = data
                asyncio.create_task(agent.handle_audio_data_message(actual_data, participant_id))
        
        # Connect to LiveKit room using token-based authentication
        from .token_manager import create_token
        
        # Create agent token
        agent_token = create_token(
            api_key=settings.livekit_api_key,
            api_secret=settings.livekit_api_secret,
            room="voice-ai-demo",  # Use the same room name as frontend
            identity="voice-ai-agent",
            ttl_seconds=3600
        )
        
        logger.info("Agent token created")
        
        # Connect to room with token
        await room.connect(settings.livekit_url, agent_token)
        
        # Set the room in the agent
        agent.current_room = room
        
        logger.info("LiveKit agent connected and ready for voice processing")
        
        # Keep the process running
        while True:
            # Process any pending audio buffers that were rate-limited
            await agent.process_pending_audio_buffers()
            await asyncio.sleep(1)
        
    except Exception as e:
        logger.error(f"Error starting LiveKit agent worker: {e}")
        raise

if __name__ == "__main__":
    asyncio.run(main())

