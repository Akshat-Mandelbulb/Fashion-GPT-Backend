from datetime import datetime, timezone
from typing import Optional


def getCurrentTimeInUTC() -> float:
    return datetime.now(timezone.utc).timestamp()


def getCurrentEpochInUTC() -> int:
    return int(getCurrentTimeInUTC() * 1000)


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
