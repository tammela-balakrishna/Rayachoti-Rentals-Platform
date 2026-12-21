"""Mocked responsive Radar, upcoming map and subscription interactions."""
import json
import os
import threading
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright, expect
from alerts_discovery_ui import Mock, login
from saved_comparison_ui import BASE, PROPS, width_check

SCREEN = Path(os.getenv("RR_SCREEN_DIR", "/tmp/rr-signature"))
SCREEN.mkdir(parents=True, exist_ok=True)
NOW = datetime.now(timezone.utc)
DATE = (NOW + timedelta(days=8)).date().isoformat()
PROPERTY = dict(PROPS[0], rental_status="available", availability_state="upcoming",
                available_from=DATE, availability_confirmed_at=NOW.isoformat(),
                availability_expires_at=(NOW+timedelta(days=14)).isoformat())
INTEREST = "/api/v1/properties/"+PROPERTY["id"]+"/interest"
subscribed = False

class LifecycleMock(Mock):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/api/v1/properties":
            window = parse_qs(url.query).get("upcoming_days", ["0"])[0]
            items = [PROPERTY] if int(window) >= 8 else []
            self.reply(200, dict(items=items,total=len(items),verified_total=0,page=1,page_size=12,total_pages=int(bool(items))))
        elif url.path == INTEREST:
            self.reply(200, {"subscribed":subscribed})
        elif url.path == "/api/v1/properties/me/interests":
            self.reply(200, [{"id":PROPERTY["id"],"title":PROPERTY["title"]}] if subscribed else [])
        elif url.path in ("/api/v1/properties/"+PROPERTY["slug"],"/api/v1/properties/"+PROPERTY["id"]):
            self.reply(200,PROPERTY)
        elif url.path == "/api/v1/discovery/nearby":
            params = parse_qs(url.query)
            assert params["upcoming_days"] == ["15"]
            self.reply(200,{"items":[dict(id=PROPERTY["id"],slug=PROPERTY["slug"],title=PROPERTY["title"],rent_amount=5000,
                neighborhood="Masapeta",bhk_type="2BHK",lat=14.06,lon=78.75,availability_state="upcoming",available_from=DATE)],"truncated":False})
        else:
            super().do_GET()
    def do_PUT(self):
        global subscribed
        if self.path == INTEREST:
            subscribed = True
            self.reply(200,{"subscribed":True})
        else:
            super().do_PUT()
    def do_DELETE(self):
        global subscribed
        if self.path == INTEREST:
            subscribed = False
            self.reply(200,{"subscribed":False})
        else:
            super().do_DELETE()

def flow(page,width):
    page.goto(BASE,wait_until="domcontentloaded",timeout=90000)
    expect(page.get_by_role("heading",name="Live To-Let Radar")).to_be_visible()
    page.get_by_label("Availability",exact=True).select_option("15")
    page.get_by_role("button",name="Search",exact=True).click()
    expect(page.get_by_role("heading",name="Upcoming vacancies")).to_be_visible(timeout=20000)
    expect(page.get_by_text("Expected from "+DATE,exact=True)).to_be_visible()
    width_check(page)
    if width in (390,1440):
        page.screenshot(path=str(SCREEN/f"upcoming-radar-{width}.png"),full_page=True)
    page.get_by_role("link",name="Map view",exact=True).click()
    expect(page.get_by_label("Availability",exact=True)).to_have_value("15")
    page.get_by_role("button",name="Find nearby rentals").click()
    expect(page.get_by_text("Expected from: "+DATE,exact=True)).to_be_visible()
    width_check(page)
    login(page,"/properties/"+PROPERTY["slug"],"tenant")
    page.get_by_role("button",name="Notify me when available").click()
    expect(page.get_by_text("Alert enabled.",exact=True)).to_be_visible()
    width_check(page)
    if width in (390,1440):
        page.screenshot(path=str(SCREEN/f"upcoming-detail-{width}.png"),full_page=True)
    page.goto(BASE+"/notifications")
    expect(page.get_by_role("heading",name="Upcoming property alerts")).to_be_visible()
    page.get_by_role("button",name="Remove alert").click()
    expect(page.get_by_text("Alert removed.",exact=True)).to_be_visible()
    assert subscribed is False

if __name__ == "__main__":
    for port in (54321,8000):
        server=ThreadingHTTPServer(("127.0.0.1",port),LifecycleMock)
        threading.Thread(target=server.serve_forever,daemon=True).start()
    passed=failed=0
    with sync_playwright() as p:
        exe=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":exe} if exe else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
            subscribed=False
            ctx=browser.new_context(viewport={"width":width,"height":height})
            ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:","data:")) else route.abort())
            page=ctx.new_page();page.set_default_timeout(30000)
            try:
                flow(page,width);passed+=1;print("PASS signature lifecycle",width,flush=True)
            except Exception as exc:
                failed+=1;print("FAIL signature lifecycle",width,str(exc)[:1600],flush=True)
            finally:
                ctx.close()
        browser.close()
    print("SIGNATURE UI RESULTS",passed,"passed",failed,"failed",flush=True)
    raise SystemExit(bool(failed))
