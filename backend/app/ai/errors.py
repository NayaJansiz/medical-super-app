"""Custom errors raised by the AI gateway."""


class AIGatewayError(Exception):
    """Base class for all gateway errors."""


class AIDisabledError(AIGatewayError):
    """The kill switch (AI_KILL_SWITCH) is on; AI calls are blocked."""


class UnknownProviderError(AIGatewayError):
    """AI_PROVIDER names a provider that is not registered."""


class AITimeoutError(AIGatewayError):
    """The provider did not answer within AI_TIMEOUT_SECONDS."""


class AIConfigError(AIGatewayError):
    """A gateway environment variable has an invalid value."""


class AIUnavailableError(AIGatewayError):
    """No real provider could answer, and a hosted app never uses the mock."""


class AIProviderError(AIGatewayError):
    """A real provider failed. `retryable` marks temporary failures."""

    def __init__(self, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable
