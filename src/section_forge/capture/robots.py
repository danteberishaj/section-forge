"""robots.txt check before capturing a page."""

from __future__ import annotations

from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

USER_AGENT_TOKEN = "SectionForgeBot"


class RobotsDisallowed(Exception):
    pass


def check_allowed(url: str, agent: str = USER_AGENT_TOKEN) -> None:
    """Raise RobotsDisallowed if robots.txt forbids `url` for `agent`. Unreachable robots.txt counts as allowed."""
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        return
    rp = RobotFileParser()
    rp.set_url(f"{p.scheme}://{p.netloc}/robots.txt")
    try:
        rp.read()
    except OSError:
        return
    if not rp.can_fetch(agent, url):
        raise RobotsDisallowed(f"robots.txt at {p.netloc} disallows {p.path or '/'} for {agent}")
