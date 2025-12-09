from typing import Optional, List, Dict, Any, AsyncGenerator, Union
from openai import AsyncOpenAI
from loguru import logger
import json
import asyncio
from abc import ABC, abstractmethod
from enum import Enum

from app.config import get_settings

settings = get_settings()


class LLMModel(str, Enum):
    """Supported LLM models."""
    GPT_4O = "gpt-4o"
    GPT_4O_MINI = "gpt-4o-mini"
    GPT_4_TURBO = "gpt-4-turbo"
    GPT_4 = "gpt-4"
    GPT_35_TURBO = "gpt-3.5-turbo"


class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""
    
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1000,
        temperature: float = 0.7
    ) -> str:
        """Generate a completion."""
        pass
    
    @abstractmethod
    async def generate_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1000,
        temperature: float = 0.7
    ) -> Dict[str, Any]:
        """Generate a JSON completion."""
        pass


class OpenAIClient(BaseLLMClient):
    """
    OpenAI API client for LLM operations.
    
    Supports:
    - GPT-4o, GPT-4o-mini, GPT-4, GPT-3.5-turbo
    - JSON mode
    - Streaming
    - Function calling
    - Embeddings
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-mini",
        default_max_tokens: int = 1000,
        default_temperature: float = 0.7
    ):
        """
        Initialize OpenAI client.
        
        Args:
            api_key: OpenAI API key (defaults to settings)
            model: Default model to use
            default_max_tokens: Default max tokens for completions
            default_temperature: Default temperature for completions
        """
        self.api_key = api_key or settings.openai_api_key
        self.model = model
        self.default_max_tokens = default_max_tokens
        self.default_temperature = default_temperature
        
        self.client = AsyncOpenAI(api_key=self.api_key)
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        model: Optional[str] = None
    ) -> str:
        """
        Generate a text completion.
        
        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            max_tokens: Max tokens (defaults to instance default)
            temperature: Temperature (defaults to instance default)
            model: Model to use (defaults to instance default)
        
        Returns:
            Generated text
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = await self.client.chat.completions.create(
                model=model or self.model,
                messages=messages,
                max_tokens=max_tokens or self.default_max_tokens,
                temperature=temperature if temperature is not None else self.default_temperature
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"OpenAI generation error: {e}")
            raise
    
    async def generate_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate a JSON completion.
        
        Args:
            prompt: User prompt (should request JSON output)
            system_prompt: Optional system prompt
            max_tokens: Max tokens
            temperature: Temperature
            model: Model to use
        
        Returns:
            Parsed JSON dictionary
        """
        messages = []
        
        base_system = system_prompt or "You are a helpful assistant."
        json_system = f"{base_system}\n\nAlways respond with valid JSON."
        messages.append({"role": "system", "content": json_system})
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = await self.client.chat.completions.create(
                model=model or self.model,
                messages=messages,
                max_tokens=max_tokens or self.default_max_tokens,
                temperature=temperature if temperature is not None else self.default_temperature,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            return json.loads(content)
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            raise ValueError(f"Failed to parse JSON response: {e}")
        except Exception as e:
            logger.error(f"OpenAI JSON generation error: {e}")
            raise
    
    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        model: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """
        Generate a streaming completion.
        
        Yields:
            Text chunks as they're generated
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        try:
            stream = await self.client.chat.completions.create(
                model=model or self.model,
                messages=messages,
                max_tokens=max_tokens or self.default_max_tokens,
                temperature=temperature if temperature is not None else self.default_temperature,
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.error(f"OpenAI streaming error: {e}")
            raise
    
    async def generate_with_functions(
        self,
        prompt: str,
        functions: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        function_call: Union[str, Dict[str, str]] = "auto",
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate completion with function calling.
        
        Args:
            prompt: User prompt
            functions: List of function definitions
            system_prompt: Optional system prompt
            function_call: "auto", "none", or {"name": "function_name"}
            max_tokens: Max tokens
            temperature: Temperature
            model: Model to use
        
        Returns:
            Dictionary with 'content' and/or 'function_calls'
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        tools = [
            {"type": "function", "function": func}
            for func in functions
        ]
        
        try:
            response = await self.client.chat.completions.create(
                model=model or self.model,
                messages=messages,
                tools=tools,
                tool_choice=function_call,
                max_tokens=max_tokens or self.default_max_tokens,
                temperature=temperature if temperature is not None else self.default_temperature
            )
            
            message = response.choices[0].message
            result = {"content": message.content}
            
            if message.tool_calls:
                result["function_calls"] = [
                    {
                        "name": tc.function.name,
                        "arguments": json.loads(tc.function.arguments)
                    }
                    for tc in message.tool_calls
                ]
            
            return result
            
        except Exception as e:
            logger.error(f"OpenAI function calling error: {e}")
            raise
    
    async def generate_embeddings(
        self,
        texts: Union[str, List[str]],
        model: str = "text-embedding-3-small"
    ) -> List[List[float]]:
        """
        Generate embeddings for text(s).
        
        Args:
            texts: Single text or list of texts
            model: Embedding model to use
        
        Returns:
            List of embedding vectors
        """
        if isinstance(texts, str):
            texts = [texts]
        
        try:
            response = await self.client.embeddings.create(
                model=model,
                input=texts
            )
            
            return [item.embedding for item in response.data]
            
        except Exception as e:
            logger.error(f"OpenAI embeddings error: {e}")
            raise
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        model: Optional[str] = None
    ) -> str:
        """
        Multi-turn chat completion.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            max_tokens: Max tokens
            temperature: Temperature
            model: Model to use
        
        Returns:
            Assistant's response
        """
        try:
            response = await self.client.chat.completions.create(
                model=model or self.model,
                messages=messages,
                max_tokens=max_tokens or self.default_max_tokens,
                temperature=temperature if temperature is not None else self.default_temperature
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"OpenAI chat error: {e}")
            raise
    
    async def count_tokens(self, text: str, model: Optional[str] = None) -> int:
        """
        Estimate token count for text.
        
        Note: This is an approximation. For exact counts, use tiktoken library.
        """
        # Rough approximation: ~4 characters per token for English
        return len(text) // 4


class LLMClientFactory:
    """Factory for creating LLM clients."""
    
    _instances: Dict[str, BaseLLMClient] = {}
    
    @classmethod
    def get_client(
        cls,
        provider: str = "openai",
        model: Optional[str] = None,
        **kwargs
    ) -> BaseLLMClient:
        """
        Get or create an LLM client.
        
        Args:
            provider: LLM provider ("openai")
            model: Model to use
            **kwargs: Additional arguments for client
        
        Returns:
            LLM client instance
        """
        cache_key = f"{provider}:{model or 'default'}"
        
        if cache_key not in cls._instances:
            if provider == "openai":
                cls._instances[cache_key] = OpenAIClient(
                    model=model or "gpt-4o-mini",
                    **kwargs
                )
            else:
                raise ValueError(f"Unknown provider: {provider}")
        
        return cls._instances[cache_key]
    
    @classmethod
    def clear_cache(cls):
        """Clear cached client instances."""
        cls._instances.clear()


# Convenience function
def get_llm_client(
    model: str = "gpt-4o-mini",
    **kwargs
) -> OpenAIClient:
    """
    Get an OpenAI client instance.
    
    Usage:
        client = get_llm_client()
        response = await client.generate("Hello!")
    """
    return LLMClientFactory.get_client(provider="openai", model=model, **kwargs)


# Pre-configured clients for common use cases
class LLMClients:
    """Pre-configured LLM clients."""
    
    _fast: Optional[OpenAIClient] = None
    _smart: Optional[OpenAIClient] = None
    _embedding: Optional[OpenAIClient] = None
    
    @classmethod
    def fast(cls) -> OpenAIClient:
        """Fast, cost-effective model (gpt-4o-mini)."""
        if cls._fast is None:
            cls._fast = OpenAIClient(
                model="gpt-4o-mini",
                default_max_tokens=1000,
                default_temperature=0.7
            )
        return cls._fast
    
    @classmethod
    def smart(cls) -> OpenAIClient:
        """More capable model (gpt-4o)."""
        if cls._smart is None:
            cls._smart = OpenAIClient(
                model="gpt-4o",
                default_max_tokens=2000,
                default_temperature=0.7
            )
        return cls._smart
    
    @classmethod
    def embedding(cls) -> OpenAIClient:
        """Client configured for embeddings."""
        if cls._embedding is None:
            cls._embedding = OpenAIClient(model="gpt-4o-mini")
        return cls._embedding


# Example usage and helper functions
async def summarize_text(text: str, max_length: int = 100) -> str:
    """Summarize text using LLM."""
    client = LLMClients.fast()
    
    prompt = f"""Summarize the following text in {max_length} words or less:

{text}

Summary:"""
    
    return await client.generate(
        prompt=prompt,
        temperature=0.5,
        max_tokens=max_length * 2
    )


async def extract_keywords(text: str, max_keywords: int = 10) -> List[str]:
    """Extract keywords from text using LLM."""
    client = LLMClients.fast()
    
    prompt = f"""Extract the {max_keywords} most important keywords from this text.
Return as a JSON object with a "keywords" array.

Text: {text}"""
    
    result = await client.generate_json(
        prompt=prompt,
        temperature=0.3
    )
    
    return result.get("keywords", [])


async def improve_writing(text: str, style: str = "professional") -> str:
    """Improve writing quality using LLM."""
    client = LLMClients.fast()
    
    prompt = f"""Improve the following text to be more {style}.
Keep the same meaning but enhance clarity, grammar, and style.

Original text:
{text}

Improved text:"""
    
    return await client.generate(
        prompt=prompt,
        temperature=0.6
    )