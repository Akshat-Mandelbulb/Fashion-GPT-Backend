from typing import Any, Dict, Optional


class AppError(Exception):
    """Base class for all application exceptions."""
    def __init__(self, message: str, status_code: int = 500, payload: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.payload = payload

    def to_dict(self) -> Dict[str, Any]:
        rv = dict(self.payload or ())
        rv['message'] = self.message
        rv['code'] = self.__class__.__name__
        return rv

class ResourceNotFoundError(AppError):
    """Raised when a requested resource is not found."""
    def __init__(self, message: str = "Resource not found", payload: Optional[Dict[str, Any]] = None):
        super().__init__(message, status_code=404, payload=payload)

class ValidationError(AppError):
    """Raised when input validation fails."""
    def __init__(self, message: str = "Validation failed", payload: Optional[Dict[str, Any]] = None):
        super().__init__(message, status_code=400, payload=payload)

class DatabaseError(AppError):
    """Raised when a database operation fails."""
    def __init__(self, message: str = "Database error occurred", payload: Optional[Dict[str, Any]] = None):
        super().__init__(message, status_code=500, payload=payload)

class DatabaseConnectionError(DatabaseError):
    """Raised when the database connection is unavailable."""
    def __init__(self, message: str = "Database connection failed unexpectedly.", payload: Optional[Dict[str, Any]] = None):
        super().__init__(message, payload=payload)

class ConversationNotFoundError(ResourceNotFoundError):
    """Raised when the conversation_id is not found in db."""
    def __init__(self, message: str = "Conversation not found.", payload: Optional[Dict[str, Any]] = None):
        super().__init__(message, payload=payload)
