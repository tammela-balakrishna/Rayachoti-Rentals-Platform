"""SSR regression checks against a local, disposable API; no browser/credentials needed."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen

BASE = "http://127.0.0.1:3098"
state = {"offline": False, "detail_reads": 0}
PROP = {
    "id": "00000000-0000-4000-8000-000000000001",
    "owner_id": "11111111-1111-4111-8111-111111111111",
    "slug": "test-home", "title": "Isolated Masapeta Home", "rent_amount": 5000,
    "security_deposit": 10000, "bhk_type": "2BHK", "target_tenant": "Family",
    "furnishing": "Unfurnished", "neighborhood": "Masapeta", "landmark": None,
    "images": [], "video_url": None, "amenities": {}, "is_verified": False,
    "plan_tier": "Free", "is_active": True, "plan_expires_at": None, "view_count": 0,
    "rental_status": "available", "availability_state": "available_now",
    "created_at": "2026-12-19T00:00:00Z", "updated_at": "2026-12-19T00:00:00Z",
    "description": "Local rental fixture", "owner": {
        "id": "11111111-1111-4111-8111-111111111111", "name": "Test owner",
        "is_phone_verified": False,
    },
}


class MockAPI(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/v1/properties/test-home":
            state["detail_reads"] += 1
            status, body = (503, {"detail": "Temporary outage"}) if state["offline"] else (200, PROP)
        elif path == "/api/v1/properties":
            status, body = (503, {"detail": "Temporary outage"}) if state["offline"] else (200, {
                "items": [PROP], "total": 1, "verified_total": 0, "page": 1,
                "page_size": 12, "total_pages": 1,
            })
        else:
            status, body = 404, {"detail": "Not found"}
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())


def get(path):
    try:
        with urlopen(BASE + path, timeout=20) as response:
            return response.status, response.read().decode()
    except HTTPError as exc:
        return exc.code, exc.read().decode()


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8000), MockAPI) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        status, page = get("/")
        assert status == 200 and "Isolated Masapeta Home" in page
        assert "Listings are temporarily unavailable" not in page
        status, page = get("/properties/test-home")
        assert status == 200 and "Isolated Masapeta Home" in page
        assert state["detail_reads"] == 1, state  # same-render metadata + detail
        state["offline"] = True
        status, page = get("/")
        assert status == 200 and "Listings are temporarily unavailable" in page
        assert "Listing count unavailable" in page
        assert "No matching rental properties found" not in page
        status, page = get("/properties/test-home")
        assert status == 200 and "Property details are temporarily unavailable" in page
        assert "Property Not Found" not in page
        assert state["detail_reads"] == 2, state  # no cross-request stale cache
        _, page = get("/properties/does-not-exist")
        assert "Property Not Found" in page
        state["offline"] = False
        status, page = get("/properties/test-home")
        assert status == 200 and "Isolated Masapeta Home" in page
        assert state["detail_reads"] == 3, state
        server.shutdown()
    print("Public read SSR: 6 passed")
