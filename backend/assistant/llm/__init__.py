"""Pick the LLM provider from settings. The rest of the app calls get_llm() and nothing else.

    LLM_PROVIDER=gemini | openai | anthropic   (default gemini)
    LLM_MODEL=<model id>                       (optional; each adapter has a default)
"""

from django.conf import settings

from .base import LLMClient, LLMError, LLMNotConfigured

PROVIDERS = ('gemini', 'openai', 'anthropic')


def get_llm() -> LLMClient:
    provider = (settings.LLM_PROVIDER or 'gemini').lower()
    model = settings.LLM_MODEL or None
    # Imports are lazy so a missing SDK for an unused provider never breaks the app.
    if provider == 'gemini':
        from .gemini_llm import GeminiLLM
        return GeminiLLM(model)
    if provider == 'openai':
        from .openai_llm import OpenAILLM
        return OpenAILLM(model)
    if provider == 'anthropic':
        from .anthropic_llm import AnthropicLLM
        return AnthropicLLM(model)
    raise LLMNotConfigured(f'Unknown LLM_PROVIDER "{provider}". Use one of: {", ".join(PROVIDERS)}.')


__all__ = ['get_llm', 'LLMClient', 'LLMError', 'LLMNotConfigured', 'PROVIDERS']
