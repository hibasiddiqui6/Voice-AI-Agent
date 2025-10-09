from livekit.api import AccessToken, VideoGrants
from datetime import timedelta

def create_token(api_key: str, api_secret: str, room: str, identity: str, ttl_seconds: int = 3600) -> str:
    token = AccessToken(api_key, api_secret)
    grants = VideoGrants(room_join=True, room=room)
    token = token.with_identity(identity).with_grants(grants).with_ttl(timedelta(seconds=ttl_seconds))
    return token.to_jwt()
