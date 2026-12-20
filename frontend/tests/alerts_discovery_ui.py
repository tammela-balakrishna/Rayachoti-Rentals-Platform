"""Isolated browser tests for notifications, map results and smart-search fallbacks."""
import json
import os
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from saved_comparison_ui import DiscoveryMock, BASE, PROPS, width_check

ROOT="/api/v1/notifications"
D="/api/v1/discovery"
SCREEN=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-discovery"))
SCREEN.mkdir(parents=True,exist_ok=True)
PREF={"enabled":False,"neighborhood_slug":None,"bhk_type":None,"max_rent":None}
nid="33333333-3333-4333-8333-333333333333"
notices=[]
captured=[]


class Mock(DiscoveryMock):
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
        if path==ROOT:
            self.reply(200,{"items":notices,"has_more":False,"unread":sum(not n["read_at"] for n in notices)})
        elif path==ROOT+"/unread-count":
            self.reply(200,{"unread":sum(not n["read_at"] for n in notices)})
        elif path=="/api/v1/properties/me/interests":
            self.reply(200,[])
        elif path==ROOT+"/preferences":
            self.reply(200,PREF)
        elif path==ROOT+"/push-status":
            self.reply(200,{"configured":False})
        elif path==D+"/landmarks":
            self.reply(200,{"source":"geoapify","items":[{"label":"RTC Bus Stand, Rayachoti","lat":14.06,"lon":78.75}]})
        elif path==D+"/nearby":
            captured.append(self.path)
            self.reply(200,{"items":[dict(id=PROPS[0]["id"],slug=PROPS[0]["slug"],title=PROPS[0]["title"],
                    rent_amount=5000,neighborhood="Masapeta",bhk_type="2BHK",lat=14.06,lon=78.75)],"truncated":False})
        else:super().do_GET()

    def do_PUT(self):
        if self.path==ROOT+"/preferences":
            PREF.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.reply(200,PREF)
        else:super().do_PUT()

    def do_POST(self):
        path=urlsplit(self.path).path
        if path==D+"/interpret":
            body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert body["query"]
            self.reply(200,{"source":"basic","filters":{"neighborhood":"masapeta","bhk_type":"2BHK","max_rent":8000}})
        elif path==ROOT+"/read-all" or path==ROOT+"/"+nid+"/read":
            for n in notices:n["read_at"]="2026-12-19T12:00:00Z"
            self.reply(200,{"ok":True})
        else:super().do_POST()


def login(page,path,role):
    page.goto(BASE+"/login?next="+path.replace("/","%2F"))
    page.get_by_label("Email address").fill(role+"@example.com")
    page.get_by_label("Password",exact=True).fill("mock-only-password")
    page.get_by_role("button",name="Sign in",exact=True).click()
    page.wait_for_url(BASE+path)


def alert_flow(page,width):
    notices.append({"id":nid,"kind":"new_listing","path":"/properties/"+PROPS[0]["slug"],"created_at":"2026-12-19T12:00:00Z","read_at":None})
    login(page,"/notifications","tenant")
    expect(page.get_by_role("heading",name="New listing alerts")).to_be_visible()
    page.get_by_role("checkbox",name="Notify me about matching new rentals").check()
    page.get_by_role("combobox",name="Locality",exact=True).select_option("masapeta")
    page.get_by_role("combobox",name="Rental type",exact=True).select_option("2BHK")
    page.get_by_label("Maximum monthly rent (₹)").fill("8000")
    page.get_by_role("button",name="Save alert",exact=True).click()
    expect(page.get_by_text("Alert preferences saved.",exact=True)).to_be_visible()
    assert PREF=={"enabled":True,"neighborhood_slug":"masapeta","bhk_type":"2BHK","max_rent":8000}
    expect(page.get_by_text("New rental matches your alert",exact=True)).to_be_visible()
    expect(page.get_by_text("Push is not configured yet.",exact=False)).to_be_visible()
    page.get_by_role("button",name="Mark all read",exact=True).click()
    expect(page.get_by_text("0 unread updates",exact=True)).to_be_visible()
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"notifications-{width}.png"),full_page=True)


def discover_flow(page,width):
    login(page,"/discover","tenant")
    expect(page.get_by_role("heading",name="Find rentals your way")).to_be_visible()
    page.get_by_label("Describe your rental").fill("2BHK in Masapeta under 8000")
    page.get_by_role("button",name="Interpret search").click()
    expect(page.get_by_text("Basic search fallback",exact=True)).to_be_visible()
    link=page.get_by_role("link",name="Show matching rentals")
    expect(link).to_have_attribute("href","/?neighborhood=masapeta&bhk_type=2BHK&max_rent=8000#listings-grid")
    page.get_by_label("Landmark or locality").fill("RTC Bus Stand")
    page.get_by_role("button",name="Find landmark").click()
    page.get_by_role("button",name="RTC Bus Stand, Rayachoti").click()
    page.get_by_role("combobox",name="Search radius (approximate)").select_option("3")
    page.get_by_role("button",name="Find nearby rentals").click()
    expect(page.get_by_role("heading",name="1 approximate-area matches")).to_be_visible()
    expect(page.get_by_role("link",name="View rental",exact=True)).to_be_visible()
    assert "radius_km=3" in captured[-1]
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"smart-discovery-{width}.png"),full_page=True)


if __name__=="__main__":
    for port in (54321,8000):
        srv=ThreadingHTTPServer(("127.0.0.1",port),Mock)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
    passed=failed=0
    with sync_playwright() as p:
        exe=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":exe} if exe else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
            for name,flow in [("alerts",alert_flow),("smart discovery",discover_flow)]:
                PREF.update(enabled=False,neighborhood_slug=None,bhk_type=None,max_rent=None);notices.clear();captured.clear()
                ctx=browser.new_context(viewport={"width":width,"height":height})
                ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:","data:")) else route.abort())
                page=ctx.new_page();page.set_default_timeout(12000)
                try:flow(page,width);passed+=1;print("PASS",name,width,flush=True)
                except Exception as exc:failed+=1;print("FAIL",name,width,str(exc)[:1600],flush=True)
                finally:ctx.close()
        browser.close()
    print("ALERTS / DISCOVERY UI RESULTS",passed,"passed",failed,"failed",flush=True)
    raise SystemExit(bool(failed))
