from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from app.config import settings


class UnsafeURLError(ValueError):
    pass


def _is_allowed_host(host: str) -> bool:
    host = host.lower().rstrip(".")
    for domain in settings.allowed_source_domains:
        if host == domain or host.endswith(f".{domain}"):
            return True
    return False


async def validate_source_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeURLError("Only http(s) media sources are allowed")
    if parsed.username or parsed.password:
        raise UnsafeURLError("URLs with embedded credentials are not allowed")
    host = (parsed.hostname or "").lower()
    if not host or not _is_allowed_host(host):
        raise UnsafeURLError("This media source is not on the allowlist")
    if parsed.port and parsed.port not in {80, 443}:
        raise UnsafeURLError("Only standard web ports are allowed")
    try:
        addresses = await __import__("asyncio").get_running_loop().getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise UnsafeURLError("Media source host could not be resolved") from exc
    for info in addresses:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise UnsafeURLError("Media source resolved to a non-public address")
    return parsed.geturl()


def safe_media_filename(file_id: str) -> bool:
    if not file_id.endswith(".mp4"):
        return False
    stem = file_id[:-4]
    return bool(stem) and len(stem) <= 80 and all(char.isalnum() or char in "_-" for char in stem)

