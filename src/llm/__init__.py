"""LLM Factory and Unified Interface for EMR Gossip Network.

Provides a unified interface for calling various LLM providers:
- OpenAI (GPT-4, GPT-3.5)
- Anthropic (Claude)
- Local models (Ollama, etc.)
- Mock mode for testing
"""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, TypeVar

try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

try:
    from ..config import get_config, validate_api_key
except ImportError:
    # When running as standalone module
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from config import get_config, validate_api_key

T = TypeVar('T')


class LLMProviderType(str, Enum):
    """Supported LLM provider types."""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    LOCAL = "local"
    MOCK = "mock"


@dataclass
class LLMResponse:
    """Standardized LLM response."""
    content: str
    provider: str
    model: str
    tokens_used: Optional[int] = None
    cost: Optional[float] = None
    latency_ms: Optional[float] = None
    raw_response: Any = None


@dataclass
class BatchLLMResponse:
    """Response for batch LLM calls."""
    responses: list[LLMResponse]
    total_tokens: int = 0
    total_cost: float = 0.0
    total_latency_ms: float = 0.0


class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""

    @abstractmethod
    def call(self, prompt: str, **kwargs) -> LLMResponse:
        """Call the LLM with a prompt."""
        pass

    @abstractmethod
    def batch_call(self, prompts: list[str], **kwargs) -> list[LLMResponse]:
        """Batch call the LLM with multiple prompts."""
        pass


class MockLLMClient(BaseLLMClient):
    """Mock LLM client for testing without API keys."""

    def call(self, prompt: str, **kwargs) -> LLMResponse:
        """Return a mock response."""
        return LLMResponse(
            content=f"[Mock Response] 已收到您的请求: {prompt[:50]}...",
            provider="mock",
            model="mock-model",
            tokens_used=0,
            cost=0.0,
            latency_ms=1.0,
        )

    def batch_call(self, prompts: list[str], **kwargs) -> list[LLMResponse]:
        """Return mock responses for batch."""
        return [self.call(p, **kwargs) for p in prompts]


class OpenAIClient(BaseLLMClient):
    """OpenAI API client."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4",
        base_url: Optional[str] = None,
        timeout: int = 60,
    ):
        if not OPENAI_AVAILABLE:
            raise ImportError("openai package not installed. Run: pip install openai")

        self.api_key = api_key
        self.model = model
        self.client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
        )

    def call(self, prompt: str, **kwargs) -> LLMResponse:
        """Call OpenAI API."""
        start_time = time.time()

        messages = kwargs.get("messages", [
            {"role": "system", "content": kwargs.get("system_prompt", "You are a helpful assistant.")},
            {"role": "user", "content": prompt},
        ])

        temperature = kwargs.get("temperature", 0.3)
        max_tokens = kwargs.get("max_tokens", 2000)

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        latency_ms = (time.time() - start_time) * 1000

        return LLMResponse(
            content=response.choices[0].message.content,
            provider="openai",
            model=self.model,
            tokens_used=response.usage.total_tokens if hasattr(response, 'usage') else None,
            latency_ms=latency_ms,
            raw_response=response,
        )

    def batch_call(self, prompts: list[str], **kwargs) -> list[LLMResponse]:
        """Batch call OpenAI API with rate limiting."""
        responses = []
        batch_size = kwargs.get("batch_size", 5)
        delay_between_batches = kwargs.get("delay", 1.0)

        for i in range(0, len(prompts), batch_size):
            batch = prompts[i:i + batch_size]
            for prompt in batch:
                try:
                    response = self.call(prompt, **kwargs)
                    responses.append(response)
                except Exception as e:
                    # Create error response
                    responses.append(LLMResponse(
                        content=f"Error: {str(e)}",
                        provider="openai",
                        model=self.model,
                    ))
            # Rate limiting delay between batches
            if i + batch_size < len(prompts):
                time.sleep(delay_between_batches)

        return responses


class AnthropicClient(BaseLLMClient):
    """Anthropic Claude API client."""

    def __init__(
        self,
        api_key: str,
        model: str = "claude-3-opus-20240229",
        timeout: int = 60,
    ):
        if not ANTHROPIC_AVAILABLE:
            raise ImportError("anthropic package not installed. Run: pip install anthropic")

        self.api_key = api_key
        self.model = model
        self.client = anthropic.Anthropic(
            api_key=api_key,
            timeout=timeout,
        )

    def call(self, prompt: str, **kwargs) -> LLMResponse:
        """Call Anthropic Claude API."""
        start_time = time.time()

        system_prompt = kwargs.get("system_prompt", "You are a helpful assistant.")
        max_tokens = kwargs.get("max_tokens", 2000)
        temperature = kwargs.get("temperature", 0.3)

        messages = [{"role": "user", "content": prompt}]
        if system_prompt:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=messages,
            )
        else:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                temperature=temperature,
                messages=messages,
            )

        latency_ms = (time.time() - start_time) * 1000

        return LLMResponse(
            content=response.content[0].text,
            provider="anthropic",
            model=self.model,
            tokens_used=response.usage.input_tokens + response.usage.output_tokens if hasattr(response, 'usage') else None,
            latency_ms=latency_ms,
            raw_response=response,
        )

    def batch_call(self, prompts: list[str], **kwargs) -> list[LLMResponse]:
        """Batch call Anthropic API with rate limiting."""
        responses = []
        delay_between_calls = kwargs.get("delay", 1.0)

        for prompt in prompts:
            try:
                response = self.call(prompt, **kwargs)
                responses.append(response)
            except Exception as e:
                responses.append(LLMResponse(
                    content=f"Error: {str(e)}",
                    provider="anthropic",
                    model=self.model,
                ))
            time.sleep(delay_between_calls)

        return responses


class LocalLLMClient(BaseLLMClient):
    """Local LLM client (Ollama, etc.)."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434/v1",
        model: str = "llama2",
        api_key: str = "sk-mock",
    ):
        if not OPENAI_AVAILABLE:
            raise ImportError("openai package not installed. Run: pip install openai")

        self.base_url = base_url
        self.model = model
        self.api_key = api_key
        self.client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url,
        )

    def call(self, prompt: str, **kwargs) -> LLMResponse:
        """Call local LLM API."""
        start_time = time.time()

        messages = kwargs.get("messages", [
            {"role": "system", "content": kwargs.get("system_prompt", "You are a helpful assistant.")},
            {"role": "user", "content": prompt},
        ])

        temperature = kwargs.get("temperature", 0.3)
        max_tokens = kwargs.get("max_tokens", 2000)

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        latency_ms = (time.time() - start_time) * 1000

        return LLMResponse(
            content=response.choices[0].message.content,
            provider="local",
            model=self.model,
            tokens_used=None,
            latency_ms=latency_ms,
            raw_response=response,
        )

    def batch_call(self, prompts: list[str], **kwargs) -> list[LLMResponse]:
        """Batch call local LLM."""
        responses = []

        for prompt in prompts:
            try:
                response = self.call(prompt, **kwargs)
                responses.append(response)
            except Exception as e:
                responses.append(LLMResponse(
                    content=f"Error: {str(e)}",
                    provider="local",
                    model=self.model,
                ))

        return responses


class LLMFactory:
    """Factory for creating and managing LLM clients.

    Supports multiple providers with a unified interface.
    """

    _instance: Optional["LLMFactory"] = None

    def __init__(
        self,
        provider: str = "mock",
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        **kwargs,
    ):
        """Initialize LLM Factory.

        Args:
            provider: Provider type ("openai", "anthropic", "local", "mock")
            model: Model name (provider-specific defaults apply)
            api_key: API key for the provider
            base_url: Base URL for local models
            **kwargs: Additional provider-specific arguments
        """
        self.provider = LLMProviderType(provider.lower())
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self._client: Optional[BaseLLMClient] = None

    @classmethod
    def from_config(cls, config=None) -> "LLMFactory":
        """Create factory from AppConfig.

        Args:
            config: AppConfig instance (if None, loads from environment)

        Returns:
            LLMFactory instance
        """
        if config is None:
            config = get_config()

        return cls(
            provider=config.llm.provider,
            model=config.llm.model,
            api_key=config.llm.api_key,
            base_url=config.llm.base_url,
            timeout=config.llm.timeout,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
        )

    def _create_client(self) -> BaseLLMClient:
        """Create the appropriate LLM client based on provider."""
        if self.provider == LLMProviderType.OPENAI:
            if not self.api_key:
                raise ValueError("OpenAI API key required")
            return OpenAIClient(
                api_key=self.api_key,
                model=self.model or "gpt-4",
                base_url=self.base_url,
            )

        elif self.provider == LLMProviderType.ANTHROPIC:
            if not self.api_key:
                raise ValueError("Anthropic API key required")
            return AnthropicClient(
                api_key=self.api_key,
                model=self.model or "claude-3-opus-20240229",
            )

        elif self.provider == LLMProviderType.LOCAL:
            return LocalLLMClient(
                base_url=self.base_url or "http://localhost:11434/v1",
                model=self.model or "llama2",
            )

        else:  # MOCK
            return MockLLMClient()

    def get_client(self) -> BaseLLMClient:
        """Get or create the LLM client.

        Returns:
            BaseLLMClient instance
        """
        if self._client is None:
            self._client = self._create_client()
        return self._client

    def call_llm(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> LLMResponse:
        """Call the LLM with a prompt.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            **kwargs: Additional arguments (temperature, max_tokens, etc.)

        Returns:
            LLMResponse with the model's response
        """
        client = self.get_client()

        if system_prompt:
            kwargs["system_prompt"] = system_prompt

        return client.call(prompt, **kwargs)

    def batch_call_llm(
        self,
        prompts: list[str],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> BatchLLMResponse:
        """Batch call the LLM with multiple prompts.

        Optimizes API calls by batching requests where supported.

        Args:
            prompts: List of user prompts
            system_prompt: Optional system prompt for all calls
            **kwargs: Additional arguments (batch_size, delay, etc.)

        Returns:
            BatchLLMResponse containing all responses and statistics
        """
        client = self.get_client()

        if system_prompt:
            kwargs["system_prompt"] = system_prompt

        responses = client.batch_call(prompts, **kwargs)

        total_tokens = sum(r.tokens_used or 0 for r in responses)
        total_cost = sum(r.cost or 0.0 for r in responses)
        total_latency = sum(r.latency_ms or 0.0 for r in responses)

        return BatchLLMResponse(
            responses=responses,
            total_tokens=total_tokens,
            total_cost=total_cost,
            total_latency_ms=total_latency,
        )

    def is_available(self) -> bool:
        """Check if the LLM provider is available and configured.

        Returns:
            True if the provider can make actual API calls
        """
        if self.provider == LLMProviderType.MOCK:
            return True

        if self.provider == LLMProviderType.LOCAL:
            # Try to make a simple request
            try:
                self.call_llm("test")
                return True
            except Exception:
                return False

        # For OpenAI/Anthropic, check if API key is valid
        if self.api_key and validate_api_key(self.provider.value, self.api_key):
            return True

        return False


def create_llm_factory(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
) -> LLMFactory:
    """Convenience function to create an LLM factory.

    Args:
        provider: Provider name (uses env LLM_PROVIDER if not specified)
        model: Model name (uses provider default if not specified)
        api_key: API key (uses env variable if not specified)

    Returns:
        Configured LLMFactory instance
    """
    config = get_config()

    if provider is None:
        provider = config.llm.provider
    if model is None:
        model = config.llm.model
    if api_key is None:
        api_key = config.llm.api_key

    return LLMFactory(
        provider=provider,
        model=model,
        api_key=api_key,
        base_url=config.llm.base_url,
    )


# Module-level convenience functions
_default_factory: Optional[LLMFactory] = None


def get_default_factory() -> LLMFactory:
    """Get or create the default LLM factory."""
    global _default_factory
    if _default_factory is None:
        _default_factory = create_llm_factory()
    return _default_factory


def call_llm(prompt: str, **kwargs) -> LLMResponse:
    """Call the default LLM with a prompt.

    Uses the default factory created from environment configuration.
    """
    return get_default_factory().call_llm(prompt, **kwargs)


def batch_call_llm(prompts: list[str], **kwargs) -> BatchLLMResponse:
    """Batch call the default LLM with multiple prompts."""
    return get_default_factory().batch_call_llm(prompts, **kwargs)
