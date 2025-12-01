from openai import AzureOpenAI
from config import settings
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)


class AzureOpenAIService:
    """Handle Azure OpenAI operations for chat completions"""
    
    def __init__(self):
        self.client = AzureOpenAI(
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_key=settings.AZURE_OPENAI_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION
        )
    
    def chat_completion_text(self, messages: List[Dict[str, str]], max_tokens: int = 800) -> tuple[str, int]:
        """
        Generate chat completion using GPT-4 (text only)
        
        Args:
            messages: List of message dictionaries
            max_tokens: Maximum tokens to generate
            
        Returns:
            Tuple of (response_text, tokens_used)
        """
        try:
            response = self.client.chat.completions.create(
                model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                messages=messages,
                max_tokens=max_tokens,
                temperature=0.7
            )
            
            answer = response.choices[0].message.content
            tokens_used = response.usage.total_tokens
            
            logger.info(f"GPT-4 text completion: {tokens_used} tokens used")
            return answer, tokens_used
            
        except Exception as e:
            logger.error(f"Error in chat completion: {str(e)}")
            raise Exception(f"Failed to generate response: {str(e)}")