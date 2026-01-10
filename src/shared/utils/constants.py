"""
This module contains constants for error codes and error messages used throughout the application.
"""

from config import Config

IS_PRODUCTION = Config.ENVIRONMENT == "production"

VERIFICATION_EMAIL_VALIDITY = 10


class ErrorCodes:
    """
    Constants for error codes.
    """

    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    DATABASE_ERROR = "DATABASE_ERROR"
    DATABASE_CONNECTION_ERROR = "DATABASE_CONNECTION_ERROR"
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"
    INVALID_REQUEST = "INVALID_REQUEST"
    USER_ALREADY_EXISTS = "USER_ALREADY_EXISTS"
    USER_NOT_EXISTS = "USER_NOT_EXISTS"
    OTP_EXPIRED = "OTP_EXPIRED"
    INVALID_OTP = "INVALID_OTP"
    UNVERIFIED = "UNVERIFIED"
    ALREADY_VERIFIED = "ALREADY_VERIFIED"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    TOO_MANY_REQUESTS = "TOO_MANY_REQUESTS"
    PASSWORD_REUSED = "PASSWORD_REUSED"
    CODE_EXPIRED = "CODE_EXPIRED"
    INVALID_CODE = "INVALID_CODE"
    INCORRECT_CURRENT_PASSWORD = "INCORRECT_CURRENT_PASSWORD"
    UNAUTHORIZED = "UNAUTHORIZED"
    STRONG_PASSWORD = "STRONG_PASSWORD"
    REQUEST_MALFORMED = "REQUEST_MALFORMED"


class ErrorMessages:
    """
    Constants for error messages.
    """

    INVALID_PAGINATION = "Limit and offset parameters must be valid integers."
    LIMIT_EXCEEDED = (
        "Requested limit ({limit}) exceeds the maximum allowed limit of {max_limit}."
    )
    RESOURCE_NOT_FOUND = "Resource not found"
    VALIDATION_FAILED = "Validation failed"
    DATABASE_ERROR = "Database error occurred"
    DATABASE_CONNECTION_ERROR = "Database connection failed unexpectedly."
    INTERNAL_SERVER_ERROR = "An unexpected error occurred."
    INVALID_REQUEST = "The request was malformed or missing required parameters."
    NO_SELECTED_FILE = "No selected file"
    INVALID_IMAGE_TYPE = "File must be an image"
    IMAGE_SIZE_LIMIT_EXCEEDED = "Image must be less than 10MB"
    USER_EMAIL_ALREADY_EXISTS = "User with this email already exists"
    USER_NOT_EXISTS = "User does not exists"
    OTP_EXPIRED = "OTP has expired"
    INVALID_OTP = "OTP is incorrect"
    UNVERIFIED = "Email not verified"
    ALREADY_VERIFIED = "Email already verified, Please login to continue"
    INVALID_CREDENTIALS = "User credentials are incorrect"
    TOO_MANY_REQUESTS = "Too many requests"
    TOO_MANY_EMAIL_REQUESTS = "Please wait 2 minute before requesting another email."
    PASSWORD_REUSED = "You cannot use one of your last 3 passwords."
    CODE_EXPIRED = "Code has expired"
    INVALID_CODE = "Code is invalid"
    INCORRECT_CURRENT_PASSWORD = "Current password is incorrect"
    UNAUTHORIZED = "Unauthorized access"
    STRONG_PASSWORD = "Strong password required"
    REQUEST_MALFORMED = "Request is malformed"


class ThumbnailSizes:
    """
    Constants for thumbnail sizes.
    """

    SMALL = "300x300"
    MEDIUM = "600x600"
    LARGE = "1200x1200"


class Regex:
    EMAIL = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
