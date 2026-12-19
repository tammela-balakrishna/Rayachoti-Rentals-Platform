"""Local browser flows for public comparison and authenticated saved properties."""
import json
import os
from pathlib import Path
import threading
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import sync_playwright, expect
from auth_roles import Mock

BASE="http://127.0.0.1:3098"
ROOT="/api/v1/saved-properties"
SCREENS=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-saved-compare"))
SCREENS.mkdir(parents=True,exist_ok=True)
IDS=[f"00000000-0000-4000-8000-{i:012d}" for i in range(1,5)]
STAMP="2026-12-19T00:00:00Z"
PHOTO="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='640' height='480'%3E%3Crect width='640' height='480' fill='%23d1fae5'/%3E%3C/svg%3E"
PROPS=[dict(id=id,owner_id="11111111-1111-4111-8111-111111111111",slug=f"listing-{i+1}",
            title=f"Local rental property {i+1}",rent_amount=5000+i*1000,security_deposit=10000+i*1000,
            bhk_type="2BHK",target_tenant="Family",furnishing="Semi-Furnished",neighborhood="Masapeta",
            landmark=None,images=[PHOTO],video_url=None,amenities={"water_24x7":True},is_verified=i==0,
            plan_tier="Free",is_active=True,plan_expires_at=None,view_count=0,created_at=STAMP,
            updated_at=STAMP,description="A test home",owner={"id":"11111111-1111-4111-8111-111111111111",
            "name":"Test owner","is_phone_verified":True}) for i,id in enumerate(IDS)]
saved=[]
unavailable=set()

class DiscoveryMock(Mock):
    def reply(self,status,data):
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Access-Control-Allow-Origin","*")
        self.send_header("Access-Control-Allow-Headers","*")
        self.send_header("Access-Control-Allow-Methods","GET, POST, PUT, DELETE, OPTIONS")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    def tenant(self):
        return self.token_claims().get("email","").split("@")[0]=="tenant"
    def prop(self,id):
        return next((p for p in PROPS if p["id"]==id and id not in unavailable),None)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path == "/api/v1/properties":
            items=[p for p in PROPS if p["id"] not in unavailable]
            self.reply(200,dict(items=items,total=len(items),verified_total=1,page=1,page_size=12,total_pages=1))
        elif path.startswith("/api/v1/properties/"):
            slug=path.rsplit("/",1)[1]
            item=next((p for p in PROPS if p["slug"]==slug and p["id"] not in unavailable),None)
            self.reply(200,item) if item else self.reply(404,{"detail":"Unavailable"})
        elif path == "/api/v1/property-comparison":
            ids=parse_qs(urlsplit(self.path).query).get("property_id",[])
            self.reply(200,[{"property_id":id,"property":self.prop(id)} for id in ids])
        elif path in (ROOT,ROOT+"/ids"):
            if not self.tenant(): self.reply(403,{"detail":"Forbidden"});return
            self.reply(200,list(saved) if path.endswith("/ids") else [
                dict(property_id=id,saved_at=STAMP,property=self.prop(id)) for id in saved])
        else: super().do_GET()
    def do_PUT(self):
        id=urlsplit(self.path).path.rsplit("/",1)[1]
        if not self.tenant() or not self.prop(id): self.reply(403,{"detail":"Forbidden"});return
        if id not in saved: saved.insert(0,id)
        self.reply(200,{"property_id":id,"saved":True})
    def do_DELETE(self):
        id=urlsplit(self.path).path.rsplit("/",1)[1]
        if not self.tenant(): self.reply(403,{"detail":"Forbidden"});return
        if id in saved: saved.remove(id)
        self.reply(200,{"property_id":id,"saved":False})

def card(page,index):
    return page.locator("article").filter(has=page.get_by_role("heading",name=PROPS[index]["title"],exact=True))

def width_check(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"horizontal page overflow"
    bad=page.locator("main button:visible, main a:visible").evaluate_all(
        "(els)=>els.filter(e=>{if(e.closest('[role=region]'))return false;let r=e.getBoundingClientRect();return r.left < -1 || r.right > innerWidth+1}).length")
    assert bad==0,"visible controls overflow"

def guest_flow(page,width):
    page.goto(BASE)
    for i in range(3):
        card(page,i).get_by_role("button",name="Compare",exact=True).click()
        expect(card(page,i).get_by_role("button",name="Added to compare")).to_have_attribute("aria-pressed","true")
    expect(card(page,3).get_by_role("button",name="Compare full (3)")).to_be_disabled()
    card(page,0).get_by_role("link",name="View comparison (3)",exact=True).click()
    expect(page.get_by_role("heading",name="Compare properties")).to_be_visible()
    expect(page.get_by_role("table")).to_be_visible()
    expect(page.get_by_text("Lowest among selected",exact=True)).to_have_count(1)
    expect(page.get_by_text("First month + deposit",exact=True)).to_be_visible()
    expect(page.get_by_text("Not specified",exact=True).first).to_be_visible()
    expect(page.get_by_role("link",name=PROPS[0]["title"],exact=True).last).to_be_visible()
    width_check(page)
    if width in (390,1440):
        page.screenshot(path=str(SCREENS/f"property-comparison-{width}.png"),full_page=True)
    page.reload()
    expect(page.get_by_text("3 / 3 selected",exact=True)).to_be_visible()
    expect(page.get_by_role("table")).to_be_visible()
    unavailable.add(IDS[1])
    page.get_by_role("button",name="Refresh",exact=True).click()
    expect(page.get_by_text("Property unavailable",exact=True)).to_be_visible()
    expect(page.get_by_role("link",name=PROPS[1]["title"],exact=True)).to_have_count(0)
    page.get_by_role("button",name="Remove property 2",exact=True).click()
    expect(page.get_by_text("2 / 3 selected",exact=True)).to_be_visible()
    expect(page.get_by_role("table")).to_be_visible()
    if width<1280: page.get_by_role("button",name="Open menu").click()
    page.get_by_role("button",name="తెలుగు",exact=True).click()
    if width<1280: page.get_by_role("button",name="Close menu").click()
    expect(page.get_by_role("heading",name="ఆస్తులను పోల్చండి")).to_be_visible()
    width_check(page)
    page.get_by_role("button",name="పోలిక తొలగించండి",exact=True).click()
    expect(page.get_by_role("heading",name="పోల్చడానికి ఆస్తులను ఎంచుకోండి")).to_be_visible()

def tenant_flow(page,width):
    page.goto(BASE+"/saved")
    page.get_by_role("link",name="Sign in",exact=True).last.click()
    page.get_by_label("Email address").fill("tenant@example.com")
    page.get_by_label("Password",exact=True).fill("mock-only-password")
    page.get_by_role("button",name="Sign in",exact=True).click()
    page.wait_for_url(BASE+"/saved")
    expect(page.get_by_role("heading",name="Your shortlist is empty")).to_be_visible()
    page.get_by_role("link",name="Browse rentals",exact=True).click()
    card(page,0).get_by_role("button",name="Save",exact=True).click()
    expect(card(page,0).get_by_role("button",name="Remove saved")).to_have_attribute("aria-pressed","true")
    card(page,1).get_by_role("heading",name=PROPS[1]["title"],exact=True).get_by_role("link").click()
    page.wait_for_url(BASE+"/properties/"+PROPS[1]["slug"])
    expect(page.get_by_role("heading",name=PROPS[1]["title"],exact=True,level=1)).to_be_visible()
    save_button=page.locator("main").get_by_role("button",name="Save",exact=True)
    expect(save_button).to_have_count(1)
    save_button.click()
    expect(page.locator("main").get_by_role("button",name="Remove saved")).to_have_attribute("aria-pressed","true")
    page.goto(BASE+"/saved")
    expect(page.get_by_text("2 / 100 saved",exact=True)).to_be_visible()
    expect(card(page,0)).to_be_visible();expect(card(page,1)).to_be_visible()
    card(page,0).get_by_role("button",name="Compare",exact=True).click()
    expect(card(page,0).get_by_role("button",name="Added to compare")).to_be_visible()
    width_check(page)
    if width in (390,1440):
        page.screenshot(path=str(SCREENS/f"saved-properties-{width}.png"),full_page=True)
    unavailable.add(IDS[1])
    page.get_by_role("button",name="Refresh",exact=True).click()
    expect(page.get_by_role("heading",name="Property unavailable")).to_be_visible()
    page.locator("article").filter(has=page.get_by_role("heading",name="Property unavailable")).get_by_role("button",name="Remove saved").click()
    expect(page.get_by_text("1 / 100 saved",exact=True)).to_be_visible()
    expect(page.get_by_role("heading",name="Property unavailable")).to_have_count(0)
    card(page,0).get_by_role("button",name="Remove saved").click()
    expect(page.get_by_role("heading",name="Your shortlist is empty")).to_be_visible()
    assert saved==[]

if __name__=="__main__":
    for port in (54321,8000):
        srv=ThreadingHTTPServer(("127.0.0.1",port),DiscoveryMock)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
    passed=failed=0
    with sync_playwright() as p:
        executable=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":executable} if executable else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
            for name,flow in [("guest comparison",guest_flow),("tenant saved",tenant_flow)]:
                saved.clear();unavailable.clear()
                ctx=browser.new_context(viewport={"width":width,"height":height})
                ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:","data:")) else route.abort())
                page=ctx.new_page();page.set_default_timeout(10000)
                try:
                    flow(page,width)
                    passed+=1;print("PASS",name,width,flush=True)
                except Exception as exc:
                    failed+=1;print("FAIL",name,width,str(exc)[:1400],flush=True)
                finally:ctx.close()
        browser.close()
    print("SAVED / COMPARISON UI RESULTS",passed,"passed",failed,"failed",flush=True)
    raise SystemExit(bool(failed))
