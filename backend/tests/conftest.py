import ipaddress
from pathlib import Path

import pytest

from app import url_guard

FIXTURES = Path(__file__).parent / "fixtures"

PUBLIC_IP = ipaddress.ip_address("93.184.215.14")

# Hostnames used in tests and what they "resolve" to. Anything not listed
# resolves to a public address, so tests never touch real DNS.
FAKE_DNS = {
    "internal.example": [ipaddress.ip_address("10.0.0.5")],
    "mixed.example": [PUBLIC_IP, ipaddress.ip_address("192.168.1.10")],
}


@pytest.fixture(autouse=True)
def fake_dns(monkeypatch):
    async def resolve(host: str, port: int):
        try:
            return [ipaddress.ip_address(host.strip("[]"))]
        except ValueError:
            return FAKE_DNS.get(host, [PUBLIC_IP])

    monkeypatch.setattr(url_guard, "resolve_host", resolve)


def fixture_html(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")
