from datetime import datetime, timedelta, timezone
from typing import Optional


def getCurrentTimeInUTC() -> float:
    return datetime.now(timezone.utc).timestamp()


def getCurrentEpochInUTC() -> int:
    return int(getCurrentTimeInUTC() * 1000)


def utc_now() -> datetime:
    """
    Returns the current datetime in UTC.
    Use as default for MongoEngine DateTimeField.

    Returns:
        datetime: Current UTC datetime.
    """
    return datetime.now(timezone.utc)


def is_epoch_in_future(timestamp: Optional[int]) -> bool:
    """
    Checks if a given Unix epoch timestamp is in the future.

    Args:
        timestamp: The epoch time to check (in seconds or milliseconds).
                    Note: Ensure units match your system standard (seconds vs ms).

    Returns:
        bool: True if the timestamp is greater than the current time, False otherwise.
    """
    if timestamp is None:
        return False

    current_now = getCurrentEpochInUTC()

    return timestamp > current_now


def get_expiry_epoch(minutes: int) -> int:
    """
    Generates an expiry time in epoch (milliseconds) given a duration in minutes.

    Args:
        minutes: The duration in minutes.

    Returns:
        int: The expiry time in epoch milliseconds.
    """
    return getCurrentEpochInUTC() + (minutes * 60 * 1000)


def is_expired(dt: Optional[datetime]) -> bool:
    """
    Checks if a given datetime is expired (in the past or now).

    Args:
        dt: The datetime to check.

    Returns:
        bool: True if the datetime is <= current time or None.
    """
    if dt is None:
        return True

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return dt <= utc_now()


def get_expiry_datetime(minutes: int) -> datetime:
    """
    Generates an expiry datetime object given a duration in minutes.
    Compatible with MongoEngine DateTimeField for TTL indexes.

    Args:
        minutes: The duration in minutes from now.

    Returns:
        datetime: The expiry datetime in UTC.
    """
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


def epoch_to_datetime(epoch_ms: int) -> datetime:
    """
    Converts epoch milliseconds to a datetime object.

    Args:
        epoch_ms: Epoch time in milliseconds.

    Returns:
        datetime: The corresponding UTC datetime.
    """
    return datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)


def datetime_to_epoch(dt: datetime) -> int:
    """
    Converts a datetime object to epoch milliseconds.

    Args:
        dt: The datetime object.

    Returns:
        int: Epoch time in milliseconds.
    """
    return int(dt.timestamp() * 1000)
