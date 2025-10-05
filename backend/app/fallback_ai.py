"""
FallbackAI system that can handle any conversation topic
Uses pattern matching and context awareness for natural responses
"""
import logging
from typing import List, Dict

logger = logging.getLogger(__name__)

class FallbackAI:
    """Fallback AI that provides helpful responses for any topic"""
    
    def __init__(self):
        self.conversation_context = []
        
    async def generate_response(self, user_input: str, conversation_history: List[Dict] = None) -> str:
        """Generate intelligent response based on user input and context"""
        try:
            # Update conversation context
            if conversation_history:
                self.conversation_context = conversation_history[-6:]  # Last 6 exchanges
            
            # Analyze the input
            response = self._analyze_and_respond(user_input)
            
            # Update context
            self.conversation_context.append({"role": "user", "content": user_input})
            self.conversation_context.append({"role": "assistant", "content": response})
            
            return response
            
        except Exception as e:
            logger.error(f"FallbackAI error: {e}")
            return "I'm here to help! Could you tell me more about what you'd like to know?"
    
    def _analyze_and_respond(self, user_input: str) -> str:
        """Analyze user input and generate appropriate response"""
        user_lower = user_input.lower()
        
        # Handle "continue" requests with context
        if any(word in user_lower for word in ["continue", "go on", "more", "tell me more"]):
            return self._handle_continue_request(user_input, user_lower)
        
        # Check for cooking/food topics
        if self._is_cooking_topic(user_lower):
            return self._handle_cooking(user_input, user_lower)
        
        # Check for technology/programming topics
        elif self._is_tech_topic(user_lower):
            return self._handle_technology(user_input, user_lower)
        
        # Check for travel topics
        elif self._is_travel_topic(user_lower):
            return self._handle_travel(user_input, user_lower)
        
        # Check for general questions
        elif self._is_question(user_input):
            return self._handle_questions(user_input, user_lower)
        
        # Check for greetings
        elif self._is_greeting(user_lower):
            return self._handle_greetings(user_input, user_lower)
        
        # Check for thanks
        elif self._is_thanks(user_lower):
            return self._handle_thanks(user_input, user_lower)
        
        # Default response
        else:
            return self._handle_general(user_input, user_lower)
    
    def _is_cooking_topic(self, user_lower: str) -> bool:
        """Check if the topic is about cooking/food"""
        cooking_keywords = [
            'cook', 'cooking', 'recipe', 'food', 'pasta', 'spaghetti', 'pizza', 'bake', 'baking',
            'ingredient', 'kitchen', 'meal', 'dinner', 'lunch', 'breakfast', 'sauce', 'soup',
            'salad', 'meat', 'chicken', 'beef', 'vegetable', 'spice', 'seasoning'
        ]
        return any(keyword in user_lower for keyword in cooking_keywords)
    
    def _is_tech_topic(self, user_lower: str) -> bool:
        """Check if the topic is about technology/programming"""
        tech_keywords = [
            'code', 'coding', 'programming', 'python', 'javascript', 'java', 'html', 'css',
            'computer', 'software', 'app', 'website', 'database', 'api', 'debug', 'algorithm',
            'machine learning', 'ai', 'artificial intelligence', 'data', 'tech', 'technology'
        ]
        return any(keyword in user_lower for keyword in tech_keywords)
    
    def _is_travel_topic(self, user_lower: str) -> bool:
        """Check if the topic is about travel"""
        travel_keywords = [
            'travel', 'trip', 'vacation', 'holiday', 'destination', 'hotel', 'flight', 'booking',
            'paris', 'tokyo', 'london', 'visit', 'tourist', 'attraction', 'culture', 'language'
        ]
        return any(keyword in user_lower for keyword in travel_keywords)
    
    def _is_question(self, user_input: str) -> bool:
        """Check if the input is a question"""
        return '?' in user_input or any(word in user_input.lower() for word in ['how', 'what', 'where', 'when', 'why', 'which', 'who'])
    
    def _is_greeting(self, user_lower: str) -> bool:
        """Check if the input is a greeting"""
        greetings = ['hello', 'hi', 'hey', 'good morning', 'good afternoon', 'good evening', 'greetings']
        return any(greeting in user_lower for greeting in greetings)
    
    def _is_thanks(self, user_lower: str) -> bool:
        """Check if the input is expressing thanks"""
        thanks_words = ['thank', 'thanks', 'appreciate', 'helpful', 'grateful']
        return any(word in user_lower for word in thanks_words)
    
    def _handle_cooking(self, user_input: str, user_lower: str) -> str:
        """Handle cooking/food related queries"""
        if 'pasta' in user_lower:
            # Check for specific pasta dishes
            if any(word in user_lower for word in ['garlic', 'aglio', 'olio']):
                return ("Perfect! For garlic pasta (aglio e olio): Cook spaghetti, sauté sliced garlic in olive oil, add red pepper flakes, toss with pasta and parmesan. Simple and delicious!")
            elif 'recipe' in user_lower:
                return ("Here's a basic pasta recipe: Boil salted water, cook pasta 8-12 minutes, drain, and toss with your favorite sauce. What sauce are you thinking?")
            else:
                return ("Great choice! What type of pasta sauce are you in the mood for - garlic oil, tomato, or cream-based?")
        
        elif 'recipe' in user_lower and any(word in user_lower for word in ['garlic', 'aglio']):
            return ("For garlic pasta: 8oz spaghetti, 4 cloves garlic (sliced), 1/3 cup olive oil, red pepper flakes, parmesan cheese. Cook pasta, sauté garlic in oil, combine!")
        
        elif 'recipe' in user_lower:
            return ("I can help with recipes! What dish would you like to make?")
        
        elif 'cook' in user_lower:
            return ("I'd love to help with cooking! What would you like to cook today?")
        
        else:
            return ("I enjoy talking about food! What culinary adventure are you planning?")
    
    def _handle_technology(self, user_input: str, user_lower: str) -> str:
        """Handle technology/programming related queries"""
        if 'python' in user_lower:
            return ("Python is a great programming language! I can help with Python syntax, "
                   "libraries, best practices, debugging, or specific coding challenges. "
                   "What Python topic would you like to explore?")
        
        elif 'code' in user_lower or 'programming' in user_lower:
            return ("Programming is fascinating! I can assist with coding concepts, "
                   "algorithms, debugging, best practices, or help with specific programming languages. "
                   "What programming challenge are you working on?")
        
        else:
            return ("Technology is constantly evolving! I can help with programming, "
                   "software development, computer concepts, or answer tech-related questions. "
                   "What technology topic interests you?")
    
    def _handle_travel(self, user_input: str, user_lower: str) -> str:
        """Handle travel related queries"""
        return ("Travel opens up amazing experiences! I can help with destination recommendations, "
               "travel planning, cultural insights, budgeting tips, or answer questions about "
               "specific places you'd like to visit. Where are you thinking of traveling?")
    
    def _handle_questions(self, user_input: str, user_lower: str) -> str:
        """Handle general questions"""
        return ("That's a great question! I'd be happy to help you find the answer. "
               "Could you provide a bit more detail about what you'd like to know? "
               "I can assist with a wide range of topics including cooking, technology, "
               "travel, general knowledge, and much more.")
    
    def _handle_greetings(self, user_input: str, user_lower: str) -> str:
        """Handle greetings"""
        return ("Hello! I'm here to help you with whatever you need. I can assist with "
               "cooking, programming, travel planning, general questions, or just have "
               "a friendly conversation. What can I help you with today?")
    
    def _handle_thanks(self, user_input: str, user_lower: str) -> str:
        """Handle expressions of thanks"""
        return ("You're very welcome! I'm glad I could help. I'm here whenever you need assistance. "
               "Is there anything else you'd like to know or discuss?")
    
    def _handle_general(self, user_input: str, user_lower: str) -> str:
        """Handle general input"""
        return ("That sounds interesting! I'd love to help you with that. "
               "I can assist with cooking, technology, travel, general knowledge, "
               "or just have a conversation. Could you tell me more about what you have in mind?")
    
    def _handle_continue_request(self, user_input: str, user_lower: str) -> str:
        """Handle continue requests with conversation context"""
        # Look at recent conversation context to understand what to continue
        if self.conversation_context:
            # Find the last AI response to understand context
            for msg in reversed(self.conversation_context):
                if msg.get("role") == "assistant":
                    last_response = msg.get("content", "").lower()
                    
                    # If last response was about food/cooking, continue with food
                    if any(word in last_response for word in ["food", "dish", "recipe", "cooking", "cuisine", "restaurant", "pasta", "sauce", "spaghetti", "tomato"]):
                        # Check if it was specifically about pasta
                        if "pasta" in last_response:
                            return "Continuing with pasta: You have great sauce options! Try marinara with tomatoes and basil, creamy alfredo, or simple garlic and olive oil. What sounds good?"
                        else:
                            return "Continuing with food recommendations: I can help with more recipes, cooking techniques, ingredient substitutions, or meal planning. What specific aspect of cooking would you like to explore further?"
                    
                    # If last response was about travel, continue with travel
                    elif any(word in last_response for word in ["travel", "destination", "trip", "vacation", "visit", "city"]):
                        return "Continuing with travel recommendations: What specific aspects of travel interest you? I can help with accommodation options, local attractions, cultural experiences, or practical travel tips. Where would you like to focus?"
                    
                    # If last response was about technology, continue with tech
                    elif any(word in last_response for word in ["code", "programming", "software", "technology", "computer"]):
                        return "Continuing with technology topics: I can help with programming concepts, software development, debugging tips, or explain specific technologies. What programming language or tech area would you like to explore?"
        
        # Default continue response
        return "I'd be happy to continue! Could you give me a bit more context about what specific topic you'd like me to elaborate on?"
