from datetime import datetime, timezone


def getCurrentTimeInUTC() -> float:
    return datetime.now(timezone.utc).timestamp()


def getCurrentEpochInUTC() -> int:
    return int(getCurrentTimeInUTC() * 1000)
