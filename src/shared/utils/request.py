from typing import Any, Dict

from quart import Request
from user_agents import parse as parse_user_agents


def get_ip_address_from_request(request: Request) -> str | None:
    return request.headers.get("remote-addr") or None


def get_device_info_from_request_headers(request: Request) -> Dict[str, Any]:
    user_agent_string = request.headers.get("User-Agent")
    user_agent = parse_user_agents(user_agent_string)

    return {
        "browser": user_agent.browser.family,
        "version": user_agent.browser.version_string,
        "os": user_agent.os.family,
        "platform": (
            "Mobile"
            if user_agent.is_mobile
            else "Tablet" if user_agent.is_tablet else "Desktop"
        ),
        "is_mobile": user_agent.is_mobile,
        "is_tablet": user_agent.is_tablet,
        "is_desktop": user_agent.is_pc,
        "user_agent_string": user_agent_string,
    }
