import hashlib
from typing import Any


def snake_to_camel(snake_str: str) -> str:
    """
    Converts a snake_case string to camelCase.
    """
    components = snake_str.split("_")
    # We capitalize the first letter of each component except the first one
    # with the 'title' method and join them together.
    return components[0] + "".join(x.title() for x in components[1:])


def to_camel_case_dict(data: Any) -> Any:
    """
    Recursively converts dictionary keys from snake_case to camelCase.
    Handles dictionaries and lists of dictionaries.
    """
    if isinstance(data, dict):
        new_dict = {}
        for key, value in data.items():
            new_key = snake_to_camel(key) if isinstance(key, str) else key
            new_dict[new_key] = to_camel_case_dict(value)
        return new_dict
    elif isinstance(data, list):
        return [to_camel_case_dict(item) for item in data]
    else:
        return data


def create_cryptographic_hash_of_string(string: str, algorithm="sha256") -> str | None:
    """
    Generates a hexadecimal cryptographic hash from image bytes.

    Args:
        image_bytes: The image data as a bytes object.
        algorithm: The hashing algorithm to use (e.g., 'md5', 'sha256', 'sha512').

    Returns:
        The hash as a hexadecimal string.
    """
    try:
        encoded_s = string.encode("utf-8")
        hash_func = hashlib.sha256(encoded_s)
        return hash_func.hexdigest()
    except ValueError:
        return None
