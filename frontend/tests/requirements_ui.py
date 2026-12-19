"""Test request posting, owner responses and mobile layout using local mocks."""
import json
import os
from pathlib import Path
import threading
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from auth_roles import Mock

BASE = "http://127.0.0.1:3098"
ROOT = "/api/v1/rental-requirements"
SCREENS = Path(os.getenv("RR_SCREEN_DIR", "/tmp/rr-requirements-screens"))
SCREENS.mkdir(parents=True, exist_ok=True)
REQUEST = dict(id="req-1", bhk_type="1BHK", neighborhood_slug="masapeta", max_rent=8000,
               move_in_date=None, created_at="2026-12-19T00:00:00Z", expires_at="2027-01-18T00:00:00Z", status="open")
MATCH = dict(property_id="prop-1", title="Available 1BHK in Masapeta", slug="masapeta-home",
             rent_amount=7500, security_deposit=15000, neighborhood="Masapeta", already_offered=False)
posted = None
sent = False

class RequirementsMock(Mock):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith(ROOT):
            role = self.token_claims().get("email","").split("@")[0]
            if path == ROOT+"/mine" and role == "tenant":
                self.reply(200, {"items": [posted] if posted else [], "has_more":False})
            elif path == ROOT+"/open" and role == "landlord":
                self.reply(200, {"items":[REQUEST], "has_more":False})
            elif path == ROOT+"/req-1/eligible-properties" and role == "landlord":
                self.reply(200, [MATCH | {"already_offered":sent}])
            elif path == ROOT+"/req-1/offers" and role == "tenant":
                self.reply(200, [MATCH | {"already_offered":True}])
            else:
                self.reply(403, {"detail":"Forbidden"})
        else:
            super().do_GET()

    def do_POST(self):
        global posted, sent
        path = urlsplit(self.path).path
        if not path.startswith(ROOT):
            return super().do_POST()
        role = self.token_claims().get("email","").split("@")[0]
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or "{}")
        if path == ROOT and role == "tenant" and body == {
            "bhk_type":"1BHK","neighborhood_slug":"masapeta","max_rent":8000,
            "move_in_date":None,"share_with_owners":True,
        }:
            posted = REQUEST
            self.reply(201, posted)
        elif path == ROOT+"/req-1/close" and role == "tenant":
            posted = REQUEST | {"status":"closed"}
            self.reply(200, posted)
        elif path == ROOT+"/req-1/offers" and role == "landlord" and body == {"property_id":"prop-1"}:
            sent = True
            self.reply(200, MATCH | {"already_offered":True})
        else:
            self.reply(400, {"detail":"Invalid test action"})

def sign_in(page, role):
    page.goto(BASE+"/requirements")
    page.get_by_role("link",name="Sign in to continue").click()
    page.get_by_label("Email address").fill(role+"@example.com")
    page.get_by_label("Password",exact=True).fill("mock-only-password")
    page.get_by_role("button",name="Sign in",exact=True).click()
    page.wait_for_url(BASE+"/requirements")

def width_check(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "horizontal page overflow"
    bad = page.locator("main input:visible, main select:visible").evaluate_all(
        "(els)=>els.filter(e=>{let r=e.getBoundingClientRect();return r.left < -1 || r.right > innerWidth+1}).length")
    assert bad == 0, "form control overflow"

def tenant_flow(page, width):
    sign_in(page,"tenant")
    expect(page.get_by_role("heading",name="Post a rental request")).to_be_visible()
    expect(page.get_by_role("button",name="Publish request")).to_be_disabled()
    page.get_by_label("Preferred locality").select_option("masapeta")
    page.get_by_label("Maximum monthly rent (₹)").fill("8000")
    page.get_by_role("checkbox",name="Share these rental criteria",exact=False).check()
    page.get_by_role("button",name="Publish request").click()
    expect(page.get_by_text("Rental request published.",exact=True)).to_be_visible()
    page.get_by_role("button",name="View owner responses").click()
    expect(page.get_by_text(MATCH["title"],exact=True)).to_be_visible()
    expect(page.get_by_role("link",name="View property")).to_have_attribute("href","/properties/masapeta-home")
    width_check(page)
    if width in (390,1440):
        page.screenshot(path=str(SCREENS/f"rental-request-tenant-{width}.png"),full_page=True)
    page.once("dialog",lambda d:d.accept())
    page.get_by_role("button",name="Close request").click()
    expect(page.get_by_text("Rental request closed.",exact=True)).to_be_visible()
    expect(page.get_by_text("Closed",exact=True)).to_be_visible()
    if width < 1280: page.get_by_role("button",name="Open menu").click()
    page.get_by_role("button",name="తెలుగు",exact=True).click()
    if width < 1280: page.get_by_role("button",name="Close menu").click()
    expect(page.get_by_role("heading",name="నా అద్దె అభ్యర్థనలు")).to_be_visible()
    width_check(page)

def owner_flow(page, width):
    sign_in(page,"landlord")
    expect(page.get_by_role("heading",name="Local rental requests")).to_be_visible()
    expect(page.get_by_role("heading",name="Post a rental request")).to_have_count(0)
    page.get_by_role("button",name="View matching listings").click()
    expect(page.get_by_text(MATCH["title"],exact=True)).to_be_visible()
    page.get_by_role("button",name="Send listing").click()
    expect(page.get_by_text("Listing sent to the tenant.",exact=True)).to_be_visible()
    expect(page.get_by_role("button",name="Sent",exact=True)).to_be_disabled()
    width_check(page)
    if width in (390,1440):
        page.screenshot(path=str(SCREENS/f"rental-request-owner-{width}.png"),full_page=True)

if __name__ == "__main__":
    for port in (54321,8000):
        srv = ThreadingHTTPServer(("127.0.0.1",port),RequirementsMock)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
    passed = failed = 0
    with sync_playwright() as p:
        executable = os.getenv("CHROMIUM_EXECUTABLE")
        browser = p.chromium.launch(**({"executable_path":executable} if executable else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
            for role, flow in [("tenant",tenant_flow),("landlord",owner_flow)]:
                posted = None; sent = False
                ctx = browser.new_context(viewport={"width":width,"height":height})
                ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:", "data:")) else route.abort())
                page = ctx.new_page()
                page.set_default_timeout(10000)
                try:
                    flow(page,width)
                    passed += 1
                    print("PASS",role,width,flush=True)
                except Exception as exc:
                    failed += 1
                    print("FAIL",role,width,str(exc)[:1000],flush=True)
                finally: ctx.close()
        browser.close()
    print("REQUIREMENTS UI RESULTS",passed,"passed",failed,"failed",flush=True)
    raise SystemExit(bool(failed))
