"""Local mocked Phase 2 workspace, PDF and viewport smoke test; no live services."""
import os
import threading
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from alerts_discovery_ui import Mock, login
from saved_comparison_ui import width_check

ROOT = "/api/v1/rental-operations"
TID = "33333333-3333-4333-8333-333333333333"
MID = "44444444-4444-4444-8444-444444444444"
FACTS = dict(tenancy_id=TID, owner_name="Sample Owner", tenant_name="Sample Tenant",
             property_title="Sample apartment", property_address="Test locality, Rayachoti",
             monthly_rent_paise=750000, deposit_paise=1500000, start_date="2026-12-01",
             end_date=None, due_day=5, auto_invoice_enabled=True,
             confirmed_at="2026-12-01T10:00:00Z",
             terms="Sample terms. అద్దె ఒప్పందం వివరాలు. " * 90)
TENANCY = dict(FACTS, id=TID, status="active", terms="Sample terms",
               created_at="2026-12-01T10:00:00Z")
class CompletionMock(Mock):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == ROOT + "/overview":
            self.reply(200, dict(open_enquiries=1, active_tenancies=1, pending_tenancies=0,
                                 unread_messages=2, open_maintenance=1, outstanding_invoices=1))
        elif path == ROOT + "/tenancies":
            self.reply(200, dict(items=[TENANCY], has_more=False))
        elif path == ROOT + "/tenancies/" + TID + "/agreement":
            self.reply(200, dict(facts=FACTS, source="confirmation_snapshot", status="active", current_end_date=None))
        elif path == ROOT + "/maintenance":
            self.reply(200, dict(items=[dict(id=MID, description="Test leaking tap",
                category="plumbing", priority="normal", status="open",
                created_at="2026-12-01T10:00:00Z", tenancy_id=TID)], has_more=False))
        elif path == ROOT + "/maintenance/" + MID + "/attachments":
            self.reply(200, dict(items=[]))
        elif path.startswith(ROOT):
            self.reply(200, dict(items=[], has_more=False))
        elif path == "/api/v1/properties/me/listings":
            self.reply(200, [])
        else:
            super().do_GET()

def flow(page, role, width):
    login(page, "/rental-workspace", role)
    page.get_by_role("navigation", name="Rental workspace").get_by_role("button", name="Tenancies").click()
    expect(page.get_by_text("Automatic monthly invoices: On", exact=True)).to_be_visible()
    if role == "landlord":
        expect(page.get_by_role("button", name="Turn off recurring invoices")).to_be_visible()
    width_check(page)
    if width == 390:
        with page.expect_download() as download:
            page.get_by_role("button", name="Download agreement PDF").click()
        data = download.value.path().read_bytes()
        assert data.startswith(b"%PDF-1.4")
        assert b"/Count 1 /Kids" not in data
        assert data[int(data.split(b"startxref\n")[-1].splitlines()[0]):].startswith(b"xref")
    page.get_by_role("link", name="1 Open maintenance").click()
    expect(page.get_by_text("Test leaking tap")).to_be_visible()
    expect(page.get_by_text("No photos attached.")).to_be_visible()
    width_check(page)
    if width < 1280:
        page.get_by_role("button", name="Open menu").click()
    page.get_by_role("button", name="తెలుగు", exact=True).click()
    expect(page.get_by_role("heading", name="ప్రైవేట్ ఫోటోలు")).to_be_visible()
    width_check(page)
    if width == 390:
        page.get_by_role("navigation", name="అద్దె నిర్వహణ").get_by_role("button", name="అద్దె ఒప్పందాలు").click()
        with page.expect_download() as download:
            page.get_by_role("button", name="అద్దె ఒప్పంద PDF డౌన్‌లోడ్").click()
        assert download.value.path().read_bytes().startswith(b"%PDF-1.4")

if __name__ == "__main__":
    for port in (54321, 8000):
        server = ThreadingHTTPServer(("127.0.0.1", port), CompletionMock)
        threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        exe = os.getenv("CHROMIUM_EXECUTABLE")
        browser = p.chromium.launch(**({"executable_path": exe} if exe else {}), headless=True, args=["--no-sandbox"])
        for width in (320, 390, 1440):
            for role in ("tenant", "landlord"):
                context = browser.new_context(viewport={"width": width, "height": 844}, accept_downloads=True)
                context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("http://127.0.0.1:", "data:", "blob:")) else r.abort())
                page = context.new_page()
                page.set_default_timeout(20000)
                try:
                    flow(page, role, width)
                    print("PASS", role, width, flush=True)
                finally:
                    context.close()
        browser.close()
