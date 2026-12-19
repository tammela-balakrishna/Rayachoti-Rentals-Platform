"""Isolated viewing appointment UI flows with mocked API and authentication."""
import json
import os
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
import threading
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from saved_comparison_ui import DiscoveryMock, PROPS, BASE, width_check

ROOT="/api/v1/property-visits"
PID=PROPS[0]["id"]
SID="33333333-3333-4333-8333-333333333333"
BID="44444444-4444-4444-8444-444444444444"
START=(datetime.now(timezone.utc)+timedelta(days=1)).replace(hour=5,minute=30,second=0,microsecond=0).isoformat()
SCREEN=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-visits"))
SCREEN.mkdir(parents=True,exist_ok=True)
slots=[]
bookings=[]


class VisitMock(DiscoveryMock):
    def reply(self,status,data):
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Access-Control-Allow-Origin","*")
        self.send_header("Access-Control-Allow-Headers","*")
        self.send_header("Access-Control-Allow-Methods","GET, POST, PATCH, PUT, DELETE, OPTIONS")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/api/v1/properties/me/listings":
            self.reply(200,[dict(PROPS[0],owner_id="22222222-2222-4222-8222-222222222222",inquiry_count=0,full_address="Test address",rental_status="available",available_from=None)])
        elif path==ROOT+"/properties/"+PID+"/slots":
            self.reply(200,[s for s in slots if not s["reserved"]])
        elif path==ROOT+"/slots":
            self.reply(200,slots)
        elif path==ROOT+"/bookings":
            self.reply(200,{"items":bookings,"has_more":False})
        else:
            super().do_GET()

    def do_POST(self):
        path=urlsplit(self.path).path
        if not path.startswith(ROOT):
            return super().do_POST()
        body=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or "{}")
        if path==ROOT+"/properties/"+PID+"/slots":
            assert body["starts_at"].endswith("+05:30")
            slots.append(dict(id=SID,property_id=PID,starts_at=START,is_open=True,reserved=False))
            self.reply(201,slots[-1])
        elif path==ROOT+"/bookings":
            assert body=={"slot_id":SID}
            slots[0]["reserved"]=True
            bookings.append(dict(id=BID,property_id=PID,title=PROPS[0]["title"],slug=PROPS[0]["slug"],starts_at=START,status="pending",stored_status="pending",tenant_name="Test Tenant",ended=False))
            self.reply(201,bookings[-1])
        else:
            self.reply(404,{})

    def do_PATCH(self):
        path=urlsplit(self.path).path
        body=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or "{}")
        if path==ROOT+"/bookings/"+BID:
            status={"confirm":"confirmed","cancel":"cancelled"}[body["action"]]
            bookings[0].update(status=status,stored_status=status)
            self.reply(200,bookings[0])
        elif path=="/api/v1/properties/"+PID+"/rental-availability":
            self.reply(200,dict(PROPS[0],rental_status=body["status"]))
        else:self.reply(404,{})


def login(page,role):
    page.get_by_label("Email address").fill(role+"@example.com")
    page.get_by_label("Password",exact=True).fill("mock-only-password")
    page.get_by_role("button",name="Sign in",exact=True).click()


def tenant_flow(page,width):
    slots.append(dict(id=SID,property_id=PID,starts_at=START,is_open=True,reserved=False))
    page.goto(BASE+"/properties/"+PROPS[0]["slug"])
    card=page.locator("#visit-scheduling")
    expect(card.get_by_role("heading",name="Schedule a property visit")).to_be_visible()
    card.get_by_role("link",name="Sign in to request a visit").click()
    login(page,"tenant")
    page.wait_for_url(BASE+"/properties/"+PROPS[0]["slug"]+"#visit-scheduling")
    expect(card.get_by_role("button",name="Request visit",exact=True)).to_be_disabled()
    card.get_by_role("button",name="IST").click()
    card.get_by_role("button",name="Request visit",exact=True).click()
    expect(card.get_by_text("Request sent. Wait for owner confirmation.")).to_be_visible()
    card.get_by_role("link",name="My visits").click()
    page.wait_for_url(BASE+"/visits")
    expect(page.get_by_role("heading",name="My property visits")).to_be_visible()
    expect(page.get_by_text("Awaiting confirmation",exact=True)).to_be_visible()
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"tenant-visits-{width}.png"),full_page=True)
    page.get_by_role("button",name="Cancel visit",exact=True).click()
    expect(page.get_by_text("Cancelled",exact=True)).to_be_visible()


def owner_flow(page,width):
    page.goto(BASE+"/visits")
    page.locator("main").get_by_role("link",name="Sign in",exact=True).click()
    login(page,"landlord")
    page.wait_for_url(BASE+"/visits")
    expect(page.get_by_role("heading",name="Manage property visits")).to_be_visible()
    page.get_by_label("Property",exact=True).select_option(PID)
    page.get_by_label("Date",exact=True).fill((datetime.now(timezone.utc)+timedelta(days=1)).date().isoformat())
    page.get_by_role("button",name="Add visit time").click()
    expect(page.get_by_role("button",name="Close slot")).to_be_visible()
    bookings.append(dict(id=BID,property_id=PID,title=PROPS[0]["title"],slug=PROPS[0]["slug"],starts_at=START,status="pending",stored_status="pending",tenant_name="Test Tenant",ended=False))
    slots[0]["reserved"]=True
    page.get_by_role("button",name="Refresh",exact=True).click()
    expect(page.get_by_text("Awaiting confirmation",exact=True)).to_be_visible()
    page.get_by_role("button",name="Confirm visit").click()
    expect(page.get_by_text("Confirmed",exact=True)).to_be_visible()
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"landlord-visits-{width}.png"),full_page=True)


if __name__=="__main__":
    for port in (54321,8000):
        srv=ThreadingHTTPServer(("127.0.0.1",port),VisitMock)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
    passed=failed=0
    with sync_playwright() as p:
        exe=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":exe} if exe else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
            for name,flow in [("tenant visits",tenant_flow),("landlord visits",owner_flow)]:
                slots.clear();bookings.clear()
                ctx=browser.new_context(viewport={"width":width,"height":height})
                ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:","data:")) else route.abort())
                page=ctx.new_page();page.set_default_timeout(12000)
                try:
                    flow(page,width);passed+=1;print("PASS",name,width,flush=True)
                except Exception as exc:
                    failed+=1;print("FAIL",name,width,str(exc)[:1400],flush=True)
                finally:ctx.close()
        browser.close()
    print("VISITS UI RESULTS",passed,"passed",failed,"failed",flush=True)
    raise SystemExit(bool(failed))
