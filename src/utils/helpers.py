import re
from typing import Any, Dict, List, Union


def snake_to_camel(snake_str: str) -> str:
    """
    Converts a snake_case string to camelCase.
    """
    components = snake_str.split('_')
    # We capitalize the first letter of each component except the first one
    # with the 'title' method and join them together.
    return components[0] + ''.join(x.title() for x in components[1:])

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
