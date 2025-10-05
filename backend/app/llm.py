"""
AI Language Model using Groq API (free, fast, reliable) with smart fallback
Handles ANY conversation topic - not just travel
"""
import logging
import aiohttp
from typing import Optional, List, Dict

logger = logging.getLogger(__name__)

class LLM:
    """AI Language Model using Groq API with FallbackAI"""
    
    def __init__(self):
        from .config import get_settings
        settings = get_settings()
        
        self.settings = settings
        self.conversation_context = []
        
        # Primary: Groq API (free, fast, reliable)
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        self.groq_headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.groq_api_key}" if settings.groq_api_key else None
        }
        
        # Log setup
        if settings.groq_api_key:
            logger.info("Using Groq API as primary LLM")
        else:
            logger.warning("No Groq API key - using FallbackAI only")
        
    async def generate_response(self, user_input: str, conversation_history: List[Dict] = None) -> str:
        """Generate AI response using Groq API or FallbackAI"""
        
        # Check if this is a continue request
        user_lower = user_input.lower()
        is_continue_request = any(word in user_lower for word in ["continue", "go on", "more", "tell me more", "please continue"])
        
        # Try Groq API first (fast, reliable, free)
        if self.settings.groq_api_key:
            try:
                response = await self._call_groq_api(user_input, conversation_history, is_continue_request)
                if response:
                    return response
            except Exception as e:
                logger.warning(f"Groq API failed: {e}")
        
        # Using FallbackAI
        logger.info("Using FallbackAI - providing intelligent responses")
        return await self.fallback_ai(user_input, conversation_history)
    
    async def _call_groq_api(self, user_input: str, conversation_history: List[Dict] = None, is_continue_request: bool = False) -> Optional[str]:
        """Call Groq API (free, fast, reliable)"""
        try:
            # Build messages for Groq
            messages = []
            
            # Add system prompt with special instruction for continue requests
            if is_continue_request:
                system_prompt = f"{self.settings.system_prompt}\n\nIMPORTANT: The user is asking you to continue from where you left off. Look at the conversation history and continue the previous topic naturally. Keep your response conversational and concise (2-3 sentences max). Do NOT start a new conversation or topic."
            else:
                system_prompt = f"{self.settings.system_prompt}\n\nIMPORTANT: Keep your responses conversational and concise (2-3 sentences max) so the user can easily interrupt if needed. Be helpful but brief."
            
            messages.append({
                "role": "system",
                "content": system_prompt
            })
            
            # Add conversation history
            if conversation_history:
                messages.extend(conversation_history[-8:])  # Last 8 exchanges for better context
                logger.info(f"Added {len(conversation_history[-8:])} conversation history messages to Groq API")
                logger.info(f"Continue request: {is_continue_request}")
                # Log the last few messages for debugging
                for i, msg in enumerate(conversation_history[-4:]):
                    logger.info(f"History {i}: {msg.get('role')} - {msg.get('content', '')[:100]}...")
            else:
                logger.warning("No conversation history provided to Groq API")
            
            # Add current user input
            messages.append({
                "role": "user",
                "content": user_input
            })
            
            # Prepare payload
            payload = {
                "model": "llama-3.1-8b-instant",  # Available free model on Groq
                "messages": messages,
                "max_tokens": 120,  # Enough tokens for complete responses but encourages conciseness
                "temperature": 0.7
            }
            
            # Make request
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.groq_url, 
                    headers=self.groq_headers, 
                    json=payload, 
                    timeout=10
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        content = result['choices'][0]['message']['content'].strip()
                        if content:
                            logger.info("Successfully got response from Groq API")
                            return content
                    else:
                        error_text = await response.text()
                        logger.warning(f"Groq API failed with status {response.status}: {error_text}")
                        
        except Exception as e:
            logger.warning(f"Groq API error: {e}")
            
        return None
    
    async def fallback_ai(self, user_input: str, conversation_history: List[Dict] = None) -> str:
        """FallbackAI - provides intelligent responses when external APIs fail"""
        from .fallback_ai import FallbackAI
        fallback_ai = FallbackAI()
        return await fallback_ai.generate_response(user_input, conversation_history)

def get_simple_response(user_input: str, conversation_history: List[Dict] = None) -> str:
    """Legacy function - now just calls the new LLM"""
    llm = LLM()
    import asyncio
    return asyncio.run(llm.generate_response(user_input, conversation_history))
