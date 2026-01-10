import re
from typing import List

MIN_LENGTH = 6
MAX_LENGTH = 20


def validate_strong_password(password: str) -> List[str]:
    password_errors: List[str] = []

    if not password:
        return ["Password is required."]

    if password.startswith(" ") or password.endswith(" "):
        return ["Password cannot start or end with a blank space."]

    # Min Length = MIN_LENGTH
    if len(password) < MIN_LENGTH:
        password_errors.append(
            f"Password must be at least {MIN_LENGTH} characters long."
        )

    # Max Length = MAX_LENGTH
    if len(password) > MAX_LENGTH:
        password_errors.append(
            f"Password is too long. Please limit it to {MAX_LENGTH} characters."
        )

    # Atleast 1 upper case
    if not re.search(r"[A-Z]", password):
        password_errors.append("Password must contain at least one uppercase letter.")

    # Atleast 1 lower case
    if not re.search(r"[a-z]", password):
        password_errors.append("Password must contain at least one lowercase letter.")

    # Atleast 1 digit
    if not re.search(r"\d", password):
        password_errors.append("Password must contain at least one number.")

    # Atleast 1 special character
    if not re.search(r"[@.#$!%^&*?]", password):
        password_errors.append(
            "Password must contain at least one special character (e.g., ! @ # $)."
        )

    return password_errors
