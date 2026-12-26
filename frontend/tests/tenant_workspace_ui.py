"""Local-only tenant workspace and guided owner form browser smoke tests."""
import os,threading,json
from pathlib import Path
from urllib.parse import urlsplit
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
from alerts_discovery_ui import Mock,login
from saved_comparison_ui import BASE,PROPS,width_check
from signature_polish_ui import SNAP
SCREEN=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-workspace"))
SCREEN.mkdir(parents=True,exist_ok=True)

class WorkspaceMock(Mock):
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/api/v1/automation/tenant-overview":
            self.reply(200,{"saved_count":3,"open_requirements":1,"vacancy_subscriptions":2,"future_visits":1,"unread_notifications":4,"listing_alerts_enabled":True,"digest_enabled":True,"digest_cadence":"weekly","next_digest_at":"2027-01-02T04:30:00Z"})
        elif path=="/api/v1/intelligence/demand":
            self.reply(200,SNAP)
        elif path=="/api/v1/intelligence/operations":
            self.reply(200,dict(provider_responses_30d=[],survey_coverage=[],active_flagged=2,available_now=1,not_available_now=1,report_status={},agent_queue=[],push_pending=0,push_closed=0,push_retried=0))
        elif path=="/api/v1/intelligence/listing-review":
            assert self.token_claims().get("aal")=="aal2"
            self.reply(200,dict(items=[dict(id=PROPS[0]["id"],title="Upcoming local apartment",neighborhood="Masapeta",state="upcoming",verified=False,confirmed_at=None,expected_date="2027-01-04",confirmation_expires_at=None)],has_more=False))
        elif path=="/api/v1/properties/"+PROPS[0]["id"]+"/history":
            self.reply(200,dict(items=[],has_more=False,created_at="2026-12-19T00:00:00Z",observed_days=None,observed_period_count=0))
        elif path=="/api/v1/properties/me/listings":
            self.reply(200,[])
        else:super().do_GET()
    def do_POST(self):
        if self.path=="/api/v1/automation/voice-draft":
            payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert "Masapeta" in payload["text"]
            self.reply(200,{"draft":{"title":"2BHK rental in Masapeta","title_te":"మాసపేటలో 2BHK అద్దెకు","bhk_type":"2BHK","neighborhood_slug":"masapeta","rent_amount":8500},"source":"basic","missing":["security_deposit","furnishing"]})
        elif self.path=="/api/v1/properties":
            raise AssertionError("Draft test must never publish")
        else:super().do_POST()

def workspace(page,width):
    login(page,"/my-rentals","tenant")
    expect(page.get_by_role("heading",name="My rentals",exact=True)).to_be_visible()
    expect(page.get_by_role("link",name="4 unread updates")).to_be_visible()
    for name in ["Saved properties","Rental requirements","Upcoming visits","Vacancy alerts","Plan a visit route","Rental digest"]:
        expect(page.get_by_role("heading",name=name,exact=True)).to_be_visible()
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"tenant-workspace-{width}.png"),full_page=True)
    page.get_by_role("button",name="Refresh",exact=True).click()
    expect(page.get_by_role("link",name="4 unread updates")).to_be_visible()
    # Localized UI via the header language switch. Open mobile menu if required.
    if width<1280:page.get_by_role("button",name="Open menu").click()
    page.get_by_role("button",name="తెలుగు",exact=True).click()
    expect(page.get_by_role("heading",name="నా అద్దె ఆస్తులు",exact=True)).to_be_visible()
    width_check(page)

def owner(page,width):
    login(page,"/dashboard","landlord")
    page.get_by_role("button",name="Add property using voice",exact=False).click()
    details=page.locator("details").filter(has_text="Create a listing by voice").first
    details.locator("summary").first.click()
    details.get_by_label("Property description").fill("2BHK in Masapeta rent 8500")
    details.get_by_role("button",name="Prepare draft").click()
    expect(details.get_by_role("heading",name="Review your draft")).to_be_visible()
    details.get_by_label("Deposit (₹)",exact=True).fill("17000")
    details.get_by_label("Furnishing",exact=True).select_option("Semi-Furnished")
    details.get_by_label("Monthly rent (₹)",exact=True).fill("8000")
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"voice-review-{width}.png"),full_page=True)
    details.get_by_role("button",name="Use draft in listing form").click()
    expect(page.get_by_placeholder("Monthly Rent (₹)",exact=True)).to_have_value("8000")
    expect(page.get_by_placeholder("Deposit (₹)",exact=True)).to_have_value("17000")
    expect(page.get_by_placeholder("Door No, Street, Colony, Rayachoti")).to_have_value("")
    width_check(page)

def admin(page,width):
    page.goto(BASE+"/login")
    page.get_by_label("Email address").fill("admin@example.com")
    page.get_by_label("Password",exact=True).fill("mock-only-password")
    page.get_by_role("button",name="Sign in",exact=True).click()
    page.wait_for_url("**/account/security")
    page.get_by_role("button",name="Set up or verify authenticator").click()
    page.get_by_label("Authenticator code").fill("123456")
    page.get_by_role("button",name="Verify code").click()
    page.wait_for_url(BASE+"/admin")
    page.goto(BASE+"/market-intelligence")
    expect(page.get_by_role("heading",name="Listing freshness and property audit")).to_be_visible()
    expect(page.get_by_role("heading",name="Upcoming local apartment")).to_be_visible()
    page.get_by_label("Review scope").select_option("all")
    expect(page.get_by_role("heading",name="Upcoming local apartment")).to_be_visible()
    page.get_by_text("Property timeline",exact=True).click()
    expect(page.get_by_text("No recorded lifecycle events yet.",exact=False)).to_be_visible()
    width_check(page)
    page.screenshot(path=str(SCREEN/f"admin-review-{width}.png"),full_page=True)

if __name__=="__main__":
    for port in (54321,8000):
        srv=ThreadingHTTPServer(("127.0.0.1",port),WorkspaceMock)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
    passed=failed=0
    with sync_playwright() as p:
        exe=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":exe} if exe else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1024,768),(1440,900)]:
            for flow in ((workspace,owner,admin) if width in (390,1440) else (workspace,owner)):
                ctx=browser.new_context(viewport={"width":width,"height":height})
                ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:","data:")) else r.abort())
                page=ctx.new_page();page.set_default_timeout(15000)
                try:flow(page,width);passed+=1;print("PASS",flow.__name__,width,flush=True)
                except Exception as e:failed+=1;print("FAIL",flow.__name__,width,str(e)[:1800],flush=True)
                finally:ctx.close()
        browser.close()
    print("TENANT WORKSPACE UI RESULTS",passed,"passed",failed,"failed",flush=True)
    raise SystemExit(bool(failed))

