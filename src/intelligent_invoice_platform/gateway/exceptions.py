class LLMGatewayError(Exception):
    """Base exception for all LLM gateway errors."""


class ProviderError(LLMGatewayError):
    """Base exception for provider-related failures."""


class ModelNotFoundError(ProviderError):
    """Requested model is unavailable."""


class ProviderConnectionError(ProviderError):
    """Connection to the LLM provider failed."""


class ProviderTimeoutError(ProviderError):
    """Provider request exceeded the configured timeout."""


class InvalidProviderResponseError(ProviderError):
    """Provider returned an invalid or unexpected response."""


class ContextBudgetExceededError(LLMGatewayError):
    """Request exceeds the configured model context budget."""


class ProviderQuotaError(ProviderError):
    """Provider quota exhausted."""
