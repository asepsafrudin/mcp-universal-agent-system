"""Tes Fase 1B.4 — HIGH-A03 (web.py). Tanpa koneksi jaringan nyata."""
import asyncio
import ipaddress

import pytest

from servers.core.tools import web


def run(c):
    return asyncio.run(c)


class FakeContent:
    def __init__(self, data: bytes):
        self._d = data

    async def iter_chunked(self, n):
        for i in range(0, len(self._d), n):
            yield self._d[i:i + n]


class FakeResp:
    def __init__(self, status=200, headers=None, body=b"hello", charset="utf-8"):
        self.status, self.headers, self.charset = status, headers or {}, charset
        self.content = FakeContent(body)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


class FakeSession:
    def __init__(self, script):
        self.script, self.calls = list(script), []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def request(self, **kw):
        self.calls.append(kw)
        return self.script.pop(0) if len(self.script) > 1 else self.script[0]


@pytest.fixture
def sess(monkeypatch):
    holder = {}

    def install(script):
        s = FakeSession(script)
        holder["s"] = s
        monkeypatch.setattr(web, "_make_session", lambda timeout: s)
        return s
    return install


@pytest.mark.parametrize("url", [
    "http://localhost./", "http://LOCALHOST/", "http://2130706433/", "http://0x7f.1/",
    "http://[::ffff:127.0.0.1]/", "http://100.64.0.1/", "http://169.254.169.254/latest/meta-data",
    "ftp://example.com/", "http://metadata.google.internal/", "http://10.0.0.1/", "http://192.168.1.1/",
])
def test_validate_negative(url):
    assert web._validate_url(url)[0] is False


def test_validate_positive():
    assert web._validate_url("https://example.com/x")[0] is True


class FakeInner:
    def __init__(self, ips):
        self.ips = ips

    async def resolve(self, host, port=0, family=0):
        return [{"hostname": host, "host": ip, "port": port, "family": 2, "proto": 0, "flags": 0} for ip in self.ips]

    async def close(self):
        pass


def test_resolver_public_ok():
    r = web._SafeResolver(FakeInner(["93.184.216.34"]))
    assert run(r.resolve("example.com", 80))[0]["host"] == "93.184.216.34"


def test_resolver_blocks_loopback_rebinding():
    r = web._SafeResolver(FakeInner(["127.0.0.1"]))
    with pytest.raises(OSError, match="SSRF_BLOCKED"):
        run(r.resolve("evil.example", 80))


def test_resolver_filters_mixed():
    r = web._SafeResolver(FakeInner(["8.8.8.8", "10.0.0.1"]))
    assert [x["host"] for x in run(r.resolve("x.example", 80))] == ["8.8.8.8"]


def test_ip_forbidden_variants():
    for ip in ("127.0.0.1", "::1", "100.64.0.1", "169.254.1.1", "224.0.0.1", "::ffff:10.0.0.1", "fe80::1"):
        assert web._ip_is_forbidden(ipaddress.ip_address(ip))
    assert not web._ip_is_forbidden(ipaddress.ip_address("8.8.8.8"))


def test_success_tagged_and_disallows_redirects(sess):
    s = sess([FakeResp(body=b"hi")])
    r = run(web.http_request_impl("https://example.com"))
    assert r["success"] and r["content"] == "hi" and r["_security_context"]["untrusted_external_data"]
    assert s.calls[0]["allow_redirects"] is False


def test_redirect_to_loopback_blocked(sess):
    sess([FakeResp(302, {"Location": "http://127.0.0.1:8002/tools/call"})])
    r = run(web.http_request_impl("https://example.com"))
    assert r["error_code"] == "SSRF_BLOCKED"


def test_redirect_followed_when_public(sess):
    s = sess([FakeResp(302, {"Location": "/next"}), FakeResp(200, body=b"done")])
    r = run(web.http_request_impl("https://example.com/a"))
    assert r["success"] and s.calls[1]["url"] == "https://example.com/next"


def test_too_many_redirects(sess):
    sess([FakeResp(302, {"Location": "https://example.com/again"})])
    r = run(web.http_request_impl("https://example.com"))
    assert r["error_code"] == "TOO_MANY_REDIRECTS"


def test_body_truncated_streaming(sess):
    sess([FakeResp(body=b"a" * (12 * 1024 * 1024))])
    r = run(web.http_request_impl("https://example.com"))
    assert r["success"] and r["truncated"] and r["content_length"] == web.MAX_RESPONSE_SIZE


def test_bad_content_length_ignored(sess):
    sess([FakeResp(headers={"Content-Length": "abc"}, body=b"ok")])
    assert run(web.http_request_impl("https://example.com"))["success"]


def test_method_not_allowed():
    assert run(web.http_request_impl("https://example.com", method="TRACE"))["error_code"] == "METHOD_NOT_ALLOWED"


def test_timeout_clamped_and_invalid(sess):
    seen = {}
    import servers.core.tools.web as w
    orig = w._make_session

    def spy(timeout):
        seen["t"] = timeout
        return FakeSession([FakeResp()])
    w._make_session = spy
    try:
        run(web.http_request_impl("https://example.com", timeout=99999))
        assert seen["t"] == 60
        assert run(web.http_request_impl("https://example.com", timeout="abc"))["error_code"] == "INVALID_PARAMETER"
    finally:
        w._make_session = orig


def test_caller_host_header_stripped(sess):
    s = sess([FakeResp()])
    run(web.http_request_impl("https://example.com", headers={"Host": "evil", "Proxy-Authorization": "x", "X-A": "1"}))
    h = s.calls[0]["headers"]
    assert "Host" not in h and "Proxy-Authorization" not in h and h["X-A"] == "1"
