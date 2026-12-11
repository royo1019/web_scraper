import ipaddress

import pytest

from app.errors import AppError
from app.url_guard import check_url, is_public_ip, normalize_url


class TestNormalizeUrl:
    def test_adds_https_when_scheme_missing(self):
        assert normalize_url("example.com/page") == "https://example.com/page"

    def test_trims_whitespace(self):
        assert normalize_url("  https://example.com  ") == "https://example.com"

    def test_keeps_http(self):
        assert normalize_url("http://example.com") == "http://example.com"

    @pytest.mark.parametrize("raw", ["", "   ", None])
    def test_empty_is_invalid(self, raw):
        with pytest.raises(AppError) as exc:
            normalize_url(raw)
        assert exc.value.code == "INVALID_URL"

    @pytest.mark.parametrize(
        "raw",
        [
            "ftp://example.com/file",
            "file:///etc/passwd",
            "javascript://alert(1)",
            "https://",
            "https://exa mple.com",
            "https://example.com:99999/",
        ],
    )
    def test_rejects_bad_urls(self, raw):
        with pytest.raises(AppError) as exc:
            normalize_url(raw)
        assert exc.value.code == "INVALID_URL"
        assert exc.value.status == 400

    def test_rejects_overlong_url(self):
        with pytest.raises(AppError) as exc:
            normalize_url("https://example.com/" + "a" * 2100)
        assert exc.value.code == "INVALID_URL"


class TestIsPublicIp:
    @pytest.mark.parametrize(
        "ip",
        [
            "127.0.0.1",
            "10.1.2.3",
            "172.16.0.1",
            "192.168.0.1",
            "169.254.169.254",  # cloud metadata
            "100.64.0.1",  # carrier-grade NAT
            "0.0.0.0",
            "224.0.0.1",  # multicast
            "::1",
            "fe80::1",
            "fc00::1",
            "::ffff:127.0.0.1",  # IPv4-mapped loopback
        ],
    )
    def test_non_public(self, ip):
        assert not is_public_ip(ipaddress.ip_address(ip))

    @pytest.mark.parametrize("ip", ["93.184.215.14", "8.8.8.8", "2606:4700:4700::1111"])
    def test_public(self, ip):
        assert is_public_ip(ipaddress.ip_address(ip))


class TestCheckUrl:
    async def test_public_host_allowed(self):
        await check_url("https://example.com/article")

    @pytest.mark.parametrize(
        "url",
        [
            "http://localhost:8000/",
            "http://app.localhost/",
            "http://127.0.0.1/",
            "http://[::1]/",
            "http://169.254.169.254/latest/meta-data",
            "http://internal.example/",  # resolves to 10.0.0.5
            "http://mixed.example/",  # one public and one private address
        ],
    )
    async def test_private_targets_blocked(self, url):
        with pytest.raises(AppError) as exc:
            await check_url(url)
        assert exc.value.code == "BLOCKED_URL"
        assert exc.value.status == 400
