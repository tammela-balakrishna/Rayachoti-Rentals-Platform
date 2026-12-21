"""Bounded public read-only release checks. No user token, payment or external generation."""
import argparse
import json
import urllib.request
import urllib.error
from urllib.parse import urlsplit
import time


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def origin(value: str, loopback: bool = False) -> str:
    url = urlsplit(value)
    local = loopback and url.scheme == "http" and url.hostname in ("127.0.0.1", "localhost")
    if ((url.scheme != "https" and not local) or not url.hostname or url.username or url.password
            or url.query or url.fragment or url.path not in ("", "/")):
        raise ValueError("Expected an HTTPS origin")
    return value.rstrip("/")


def request(url, method="GET", headers=None):
    opener = urllib.request.build_opener(NoRedirect())
    try:
        response = opener.open(urllib.request.Request(url, method=method, headers=headers or {}), timeout=12)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        body = response.read(524289)
        if len(body) > 524288:
            raise ValueError("Response too large")
        return response.status, response.headers, body


def verify(base, site=None, require_ready=False, allow_loopback=False):
    base = origin(base, allow_loopback)
    if site:
        site = origin(site, allow_loopback)
    paths = ["/live", "/health"] + (["/ready"] if require_ready else [])
    for path in paths:
        code, _, body = request(base + path)
        if code != 200 or json.loads(body).get("status") != "ok":
            raise RuntimeError("Health check failed: " + path)
        print(path, "ok", flush=True)
    code, _, body = request(base + "/api/v1/properties?page_size=1")
    if code != 200:
        raise RuntimeError("Listing endpoint failed")
    payload = json.loads(body)
    if not isinstance(payload.get("items"), list) or not isinstance(payload.get("total"), int):
        raise RuntimeError("Unexpected listing schema")
    print("Public listing response ok", flush=True)
    code, _, _ = request(base + "/api/v1/auth/me")
    if code != 401:
        raise RuntimeError("Unauthenticated API access did not return 401")
    print("Anonymous auth rejection ok", flush=True)
    if site:
        code, headers, _ = request(base + "/api/v1/auth/me", "OPTIONS", {
            "Origin": site, "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        })
        if code != 200 or headers.get("Access-Control-Allow-Origin") != site:
            raise RuntimeError("Expected frontend origin was not allowed")
        print("Frontend CORS ok", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", required=True)
    parser.add_argument("--site")
    parser.add_argument("--require-ready", action="store_true")
    parser.add_argument("--attempts", type=int, choices=range(1,6), default=1)
    args = parser.parse_args()
    for index in range(args.attempts):
        try:
            verify(args.backend, args.site, args.require_ready)
            return 0
        except Exception as exc:
            # No response bodies or URL/query values are emitted.
            print("Release verification failed:", type(exc).__name__, flush=True)
            if index + 1 < args.attempts:
                time.sleep(5)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
