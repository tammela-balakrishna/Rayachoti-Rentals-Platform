"""Admin MFA, mobile and desktop operations page using mocked HTTP only."""
import os, threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright, expect
from alerts_discovery_ui import Mock, login
from saved_comparison_ui import BASE, width_check

SCREEN=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-operations"))
SCREEN.mkdir(parents=True,exist_ok=True)
DATE="2026-12-21T04:30:00Z"
ROWS=[{"id":f"60000000-0000-0000-0000-{i:012d}","actor_id":"10000000-0000-0000-0000-000000000001",
       "actor_role":"admin","target_id":"10000000-0000-0000-0000-000000000002",
       "action":"user_updated","fields":["role"],"created_at":DATE} for i in range(25)]
class OperationsMock(Mock):
    def do_GET(self):
        url=urlsplit(self.path)
        if url.path=="/api/v1/admin/operations":
            assert self.token_claims().get("aal")=="aal2"
            self.reply(200,{"checked_at":DATE,"database":{"status":"healthy","query_ms":5},
                "jobs":[{"job":"reminders","status":"failed","observed_at":DATE,"last_success_at":None,"duration_ms":10},
                        {"job":"digests","status":"healthy","observed_at":DATE,"last_success_at":DATE,"duration_ms":5}],
                "providers":{"gemini":"configured","razorpay":"not_configured"}})
        elif url.path=="/api/v1/admin/audit-events":
            assert self.token_claims().get("aal")=="aal2"
            query=parse_qs(url.query)
            self.reply(200,[] if "before" in query or query.get("action")==["user_created"] else ROWS)
        else:super().do_GET()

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
    page.get_by_role("link",name="System health & audit",exact=True).click()
    expect(page.get_by_role("heading",name="System health & audit")).to_be_visible()
    expect(page.get_by_text("1 scheduled job requires attention.")).to_be_visible()
    expect(page.get_by_role("list",name="Audit events")).to_be_visible()
    width_check(page)
    page.screenshot(path=str(SCREEN/f"admin-operations-{width}.png"),full_page=True)
    page.get_by_role("button",name="Older events").click()
    expect(page.get_by_text("No audit events found.")).to_be_visible()
    page.get_by_role("button",name="Newest").click()
    expect(page.get_by_role("list",name="Audit events")).to_be_visible()
    page.get_by_label("Action",exact=True).select_option("user_created")
    expect(page.get_by_text("No audit events found.")).to_be_visible()

if __name__=="__main__":
    for port in (54321,8000):
        srv=ThreadingHTTPServer(("127.0.0.1",port),OperationsMock)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
            ctx=browser.new_context(viewport={"width":width,"height":height})
            ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:","data:")) else r.abort())
            page=ctx.new_page()
            admin(page,width)
            ctx.close()
            print("PASS operations dashboard",width,flush=True)
        ctx=browser.new_context(viewport={"width":390,"height":844})
        ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:","data:")) else r.abort())
        page=ctx.new_page()
        login(page,"/","tenant")
        page.goto(BASE+"/admin/operations")
        expect(page.get_by_role("heading",name="Administrator access required")).to_be_visible()
        ctx.close()
        browser.close()
    print("Operations dashboard: 5 passed, 0 failed",flush=True)
