"""Custom errors raised by the AI gateway."""


class AIGatewayError(Exception):
    """Base class for all gateway errors."""


class AIDisabledError(AIGatewayError):
    """The kill switch (AI_KILL_SWITCH) is on; AI calls are blocked."""


class UnknownProviderError(AIGatewayError):
    """AI_PROVIDER has a value that is not known."""


class AITimeoutError(AIGatewayError):
    """The provider did not answer in the time it had."""


class AIConfigError(AIGatewayError):
    """A gateway environment variable has an invalid value."""


class AIUnavailableError(AIGatewayError):
    """No real provider could answer, and a hosted app never uses the mock."""


class AIProviderError(AIGatewayError):
    """A real provider failed."""


class AILimitReachedError(AIGatewayError):
    """Today's questions are used up, for this person or for the whole app."""
