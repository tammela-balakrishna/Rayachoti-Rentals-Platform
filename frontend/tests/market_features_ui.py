"""Mocked browser coverage for the signature feature pages; never contact production."""
import json,os,threading
from datetime import datetime,timedelta,timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from alerts_discovery_ui import Mock,login
from saved_comparison_ui import BASE,PROPS,width_check
SCREEN=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-market-features"));SCREEN.mkdir(parents=True,exist_ok=True)
ROOT="/api/v1/automation";pid=PROPS[0]["id"]
PREF={"enabled":False,"cadence":"daily","neighborhood_slug":None,"bhk_type":None,"max_rent":None,"amenities":[],"quiet_start":22,"quiet_end":8}
points=[dict(property_id=p["id"],title=p["title"],neighborhood=p["neighborhood"],lat=14.05+i*.01,lon=78.75,starts_at=None,booking_id=None) for i,p in enumerate(PROPS[:2])]
class MarketMock(Mock):
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/api/v1/market/qr/"+pid:self.reply(200,{"state":"available_now","title":PROPS[0]["title"],"neighborhood":"Masapeta","property_path":"/properties/"+pid,"available_from":None})
        elif path==ROOT+"/digest":self.reply(200,PREF)
        elif path==ROOT+"/digest/issues":self.reply(200,[])
        elif path==ROOT+"/visit-plan":self.reply(200,{"appointments":[],"shortlist":points})
        elif path=="/api/v1/market/reports":self.reply(200,{"items":[],"has_more":False})
        elif path=="/api/v1/intelligence/passport/"+pid:self.reply(200,{"property_id":pid,"facts":{"car_parking":True},"verified_fields":[],"rent_amount":5000,"security_deposit":10000,"furnishing":"Semi-Furnished"})
        else:super().do_GET()
    def do_PUT(self):
        if self.path==ROOT+"/digest":
            PREF.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))));self.reply(200,PREF)
        else:super().do_PUT()
    def do_POST(self):
        if self.path==ROOT+"/visit-route":self.reply(200,{"source":"unavailable","legs":[]})
        elif self.path=="/api/v1/market/qr/"+pid+"/scan":self.reply(200,{"ok":True})
        elif self.path=="/api/v1/market/reports":self.reply(201,{"id":pid})
        else:super().do_POST()
def flow(page,width):
    page.goto(BASE+"/p/"+pid)
    expect(page.get_by_role("link",name="View rental")).to_be_visible()
    width_check(page)
    login(page,"/digest","tenant")
    expect(page.get_by_role("heading",name="Rental digest")).to_be_visible()
    page.get_by_label("Enable rental digest").check()
    page.get_by_label("Frequency").select_option("weekly")
    page.get_by_label("Maximum rent (₹)").fill("8500")
    page.get_by_role("button",name="Save preferences").click()
    expect(page.get_by_text("Preferences saved.",exact=True)).to_be_visible()
    assert PREF["enabled"] and PREF["cadence"]=="weekly"
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"digest-{width}.png"),full_page=True)
    page.goto(BASE+"/visit-plan")
    expect(page.get_by_role("heading",name="Smart visit planner")).to_be_visible()
    page.get_by_role("checkbox").nth(0).check()
    page.get_by_role("checkbox").nth(1).check()
    page.get_by_role("button",name="Estimate road travel").click()
    expect(page.get_by_text("Road routing unavailable.",exact=False)).to_be_visible()
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"visit-plan-{width}.png"),full_page=True)
    page.goto(BASE+"/reports")
    page.get_by_label("Public landmark").fill("Near local park")
    page.get_by_role("button",name="Submit report").click()
    expect(page.get_by_text("Saved successfully.",exact=True)).to_be_visible()
    width_check(page)
if __name__=="__main__":
    for port in (54321,8000):
        server=ThreadingHTTPServer(("127.0.0.1",port),MarketMock)
        threading.Thread(target=server.serve_forever,daemon=True).start()
    passed=failed=0
    with sync_playwright() as p:
        exe=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":exe} if exe else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1024,768),(1440,900)]:
            PREF.update(enabled=False,cadence="daily",max_rent=None)
            ctx=browser.new_context(viewport={"width":width,"height":height})
            ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:","data:")) else route.abort())
            page=ctx.new_page();page.set_default_timeout(30000)
            try:flow(page,width);passed+=1;print("PASS market features",width,flush=True)
            except Exception as e:failed+=1;print("FAIL market features",width,str(e)[:1800],flush=True)
            finally:ctx.close()
        browser.close()
    print("MARKET FEATURE UI RESULTS",passed,"passed",failed,"failed",flush=True)
    raise SystemExit(bool(failed))
