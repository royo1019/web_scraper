"""URL validation and SSRF protection.

The server fetches whatever URL a user submits, so every URL (and every
redirect hop) must resolve only to public internet addresses.
"""

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

from . import errors
from .config import get_settings

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


def normalize_url(raw: str) -> str:
    """Trim the input, add https:// when no scheme is given, and validate it."""
    url = (raw or "").strip()
    if not url:
        raise errors.invalid_url("Please enter a web address.")
    if "://" not in url:
        url = "https://" + url
    validate_url(url)
    return url


def validate_url(url: str) -> None:
    """Check length, scheme and hostname. Does not touch the network."""
    if len(url) > get_settings().max_url_length:
        raise errors.invalid_url("That web address is too long.")
    try:
        parts = urlsplit(url)
        _ = parts.port  # raises ValueError for an invalid port
    except ValueError:
        raise errors.invalid_url() from None
    if parts.scheme not in ("http", "https"):
        raise errors.invalid_url("Only http and https web addresses are supported.")
    if not parts.hostname or any(c.isspace() for c in url):
        raise errors.invalid_url()


def is_public_ip(ip: IPAddress) -> bool:
    """True only for globally routable unicast addresses."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


async def resolve_host(host: str, port: int) -> list[IPAddress]:
    """Resolve a hostname to all of its IP addresses."""
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise errors.fetch_failed("Couldn't find that website.") from None
    # Strip any IPv6 zone id ("fe80::1%eth0") before parsing.
    return [ipaddress.ip_address(info[4][0].split("%")[0]) for info in infos]


async def check_url(url: str) -> None:
    """Validate the URL and make sure its host resolves only to public IPs.

    Called for the submitted URL and again for every redirect target.
    """
    validate_url(url)
    parts = urlsplit(url)
    host = parts.hostname or ""
    port = parts.port or (443 if parts.scheme == "https" else 80)

    if host == "localhost" or host.endswith(".localhost"):
        raise errors.blocked_url()

    addresses = await resolve_host(host, port)
    if not addresses or not all(is_public_ip(ip) for ip in addresses):
        raise errors.blocked_url()
