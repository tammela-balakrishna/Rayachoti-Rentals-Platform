"""Populated, local-only responsive checks across the public and staff application."""
import os
import faulthandler
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright, expect
from auth_roles import Mock

BASE = "http://127.0.0.1:3098"
SCREENS = Path(os.getenv("RR_SCREEN_DIR", "/tmp/rr-responsive-screens"))
SCREENS.mkdir(parents=True, exist_ok=True)
STAMP = "2026-12-17T00:00:00Z"
TITLE = "Spacious 3BHK independent family house near S.N. Colony Park"
LONG_EMAIL = "long-test-account-name-for-small-screens-and-wrapping@example.test"
NAME = "Responsive Test Account with a Long Display Name"
# In-memory placeholder image; no production photos or remote asset requests.
PHOTO = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='640' height='480'%3E%3Crect width='640' height='480' fill='%23d1fae5'/%3E%3C/svg%3E"
PROPERTY = dict(
    id="property-1", owner_id="owner-1", slug="responsive-house", title=TITLE,
    rent_amount=12500, security_deposit=25000, bhk_type="3BHK", target_tenant="Family",
    furnishing="Fully Furnished", neighborhood="S.N. Colony", landmark="Near Community Park",
    images=[PHOTO, PHOTO+"#2", PHOTO+"#3"], video_url=None,
    amenities={"water_24x7": True, "car_parking": True, "power_backup": True},
    is_verified=True, plan_tier="Assisted", is_active=True, plan_expires_at=None,
    view_count=12345, inquiry_count=123, created_at=STAMP, updated_at=STAMP,
    owner={"id":"owner-1", "name":NAME, "is_phone_verified":True},
    description="Well maintained home. " + "LongDescriptionWithoutSpaces"*5,
    full_address="Door number 21, S.N. Colony, Rayachoti, Andhra Pradesh", latitude=None, longitude=None,
)
USERS = [
    dict(id="user-"+role, name=NAME+" "+role, email=LONG_EMAIL, phone=None if role=="admin" else "9876543210",
         role=role,is_phone_verified=False,preferred_lang="en",created_at=STAMP,property_count=1,
         inquiry_count=1,assigned_verification_count=1)
    for role in ("admin","landlord","tenant","field_agent")
]
TASK = dict(id="task-1",property_id=PROPERTY["id"],requested_by_id="user-landlord",
            assigned_agent_id="user-field_agent",property_title=TITLE,property_neighborhood="S.N. Colony",
            assigned_agent_name=NAME,status="Assigned",visit_notes="Mock visit notes",
            scheduled_at=None,completed_at=None,created_at=STAMP,updated_at=STAMP)

SEARCH_CALLS = []

class PopulatedMock(Mock):
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/api/v1/properties":
            query=parse_qs(urlsplit(self.path).query)
            SEARCH_CALLS.append(query)
            paginate=query.get("q")==["pagination-fixture"]
            self.reply(200,dict(items=[PROPERTY],total=13 if paginate else 1,
                                verified_total=1,page=int(query.get("page",["1"])[0]),
                                page_size=12,total_pages=2 if paginate else 1))
        elif path=="/api/v1/properties/me/listings":
            self.reply(200,[PROPERTY])
        elif path.startswith("/api/v1/properties/"):
            self.reply(200,PROPERTY)
        elif path=="/api/v1/admin/overview":
            self.reply(200,dict(total_users=4,tenants_count=1,landlords_count=1,field_agents_count=1,admins_count=1,total_properties=1,verified_properties=1,pending_verifications=1))
        elif path=="/api/v1/admin/users":
            self.reply(200,USERS)
        elif path=="/api/v1/admin/verifications":
            self.reply(200,[TASK])
        elif path=="/api/v1/legal/admin/grievances":
            self.reply(200,[dict(id="complaint-1",category="listing",status="in_review",
                                 description="LongGrievanceDescriptionWithoutSpaces"*6,resolution=None)])
        else:
            super().do_GET()

for port in (54321,8000):
    srv=ThreadingHTTPServer(("127.0.0.1",port),PopulatedMock)
    threading.Thread(target=srv.serve_forever,daemon=True).start()

passed=failed=0
# Emit a diagnostic stack before the CI process timeout if the browser transport stalls.
faulthandler.dump_traceback_later(120, repeat=True)
def run(label, fn):
    global passed,failed
    print("START",label,flush=True)
    try:
        fn();passed+=1;print("PASS",label,flush=True)
    except Exception as exc:
        failed+=1;print("FAIL",label,str(exc)[:650],flush=True)

def width_check(page):
    sizes=page.evaluate("({viewport:innerWidth, document:document.documentElement.scrollWidth})")
    assert sizes["document"] <= sizes["viewport"], {
        **sizes,
        "overflowing":page.evaluate("""() => Array.from(document.querySelectorAll('body *')).filter(e=>{
          const r=e.getBoundingClientRect();
          if(r.right<=innerWidth+1||r.width===0)return false;
          return !e.closest('[aria-label="Rental types"]');
        }).slice(0,12).map(e=>({tag:e.tagName,cls:typeof e.className==='string'?e.className.slice(0,150):'',right:Math.round(e.getBoundingClientRect().right)}))""")
    }
    # All visible form controls must fit within the horizontal viewport.
    bad=page.locator("main input:visible, main select:visible, main textarea:visible").evaluate_all(
        "(els)=>els.filter(e=>{let r=e.getBoundingClientRect();return r.left < -1 || r.right > innerWidth+1}).map(e=>e.outerHTML.slice(0,150))"
    )
    assert not bad,bad

def sign_in(page, role):
    page.goto(BASE+"/login")
    page.get_by_label("Email address").fill(role+"@example.com")
    page.get_by_label("Password",exact=True).fill("mock-only-password")
    page.get_by_role("button",name="Sign in",exact=True).click()
    target={"landlord":"/dashboard","admin":"/account/security","field_agent":"/admin/verifications"}[role]
    page.wait_for_url(BASE+target,timeout=15000)
    if role=="admin":
        page.get_by_role("button",name="Set up or verify authenticator").click()
        page.get_by_label("Authenticator code").fill("123456")
        page.get_by_role("button",name="Verify code").click()
        page.wait_for_url(BASE+"/admin",timeout=15000)

def dialog_check(page, title, submit):
    dialog=page.get_by_role("dialog",name=title)
    expect(dialog).to_be_visible()
    assert dialog.evaluate("(el)=>el.matches(':modal')"), "not a native modal"
    bounds=dialog.bounding_box()
    vp=page.viewport_size
    assert bounds["x"]>=0 and bounds["y"]>=0 and bounds["x"]+bounds["width"]<=vp["width"]+1 and bounds["y"]+bounds["height"]<=vp["height"]+1,bounds
    assert dialog.evaluate("(el)=>el.scrollWidth <= el.clientWidth+1"), "dialog horizontal overflow"
    button=dialog.get_by_role("button",name=submit)
    button.scroll_into_view_if_needed()
    expect(button).to_be_in_viewport()
    width_check(page)
    page.keyboard.press("Escape")
    expect(dialog).not_to_be_visible()

with sync_playwright() as p:
    executable=os.getenv("CHROMIUM_EXECUTABLE")
    browser=p.chromium.launch(**({"executable_path":executable} if executable else {}),headless=True,args=["--no-sandbox"])
    for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
        ctx=browser.new_context(viewport={"width":width,"height":height},has_touch=width<768)
        # Block outbound requests; only the local fixture servers are used.
        ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:", "data:")) else r.abort())
        page=ctx.new_page()
        page.set_default_timeout(10000)
        def visit(path, marker, name=None):
            response=page.goto(BASE+path,wait_until="domcontentloaded")
            assert response.status==200,response.status
            page.get_by_text(marker,exact=False).first.wait_for()
            width_check(page)
            if name and width in (390,768,1440):page.screenshot(path=str(SCREENS/f"{name}-{width}.png"),full_page=True,animations="disabled")
        run(f"{width} home",lambda:visit("/",TITLE,"home"))
        def branding():
            for selector in (
                'header img[src="/brand/rayachoti-rentals-mark.svg"]',
                'footer img[src="/brand/rayachoti-rentals-mark-inverse.svg"]',
            ):
                mark=page.locator(selector)
                print("CHECK brand image",selector,flush=True)
                expect(mark).to_be_visible(timeout=10000)
                mark.scroll_into_view_if_needed(timeout=10000)
                page.wait_for_function(
                    """selector => {
                        const image = document.querySelector(selector);
                        return Boolean(image && image.complete && image.naturalWidth > 0);
                    }""",
                    arg=selector,
                    polling=100,
                    timeout=10000,
                )
            icon=page.locator('link[rel="icon"][href^="/icon.svg"]').first
            href=icon.get_attribute("href")
            print("CHECK favicon",flush=True)
            assert href and href.startswith("/icon.svg"), href
            response=page.request.get(BASE+href,timeout=10000)
            assert response.ok and "image/svg+xml" in response.headers["content-type"]
            width_check(page)
        run(f"{width} SVG branding and favicon",branding)
        def pagination():
            visit("/?q=pagination-fixture",TITLE)
            expect(page.get_by_text("13 Matching rental listings",exact=True)).to_be_visible()
            expect(page.get_by_text("1 field verified",exact=True)).to_be_visible()
            page.get_by_role("link",name="Next",exact=True).click()
            page.wait_for_url(lambda url: "q=pagination-fixture" in url and "page=2" in url)
            expect(page.get_by_text("Page 2 / 2",exact=True)).to_be_visible()
            expect(page.get_by_role("link",name="Previous",exact=True)).to_be_visible()
            width_check(page)
            visit("/",TITLE)
            expect(page.get_by_text("1 Matching rental listings",exact=True)).to_be_visible()
            expect(page.locator("#advanced-filters")).to_have_count(1)
            expect(page.locator("#advanced-filters")).to_be_hidden()
        run(f"{width} accurate counts and pagination",pagination)
        def filters():
            toggle=page.get_by_role("button",name="Filters",exact=True)
            expect(toggle).to_have_attribute("aria-expanded","false")
            rent=page.get_by_role("spinbutton",name="Max Rent (₹)",exact=True)
            expect(rent).to_have_count(1)
            rent.fill("15000")
            toggle.click();expect(toggle).to_have_attribute("aria-expanded","true")
            expect(page.get_by_role("dialog",name="Advanced filters")).to_be_visible()
            page.keyboard.press("Escape")
            expect(toggle).to_be_focused()
            toggle.click()
            panel=page.locator("#advanced-filters")
            expect(panel).to_have_count(1)
            expect(panel).to_be_visible()
            page.get_by_label("Minimum rent (₹)",exact=True).fill("3000")
            page.get_by_label("Maximum rent + deposit (₹)",exact=True).fill("50000")
            page.get_by_label("Furnishing",exact=True).select_option("Fully Furnished")
            page.get_by_label("Sort by",exact=True).select_option("move_in_asc")
            page.get_by_label("Car Parking",exact=True).check()
            width_check(page)
            search=page.get_by_role("button",name="Apply filters",exact=True)
            expect(search).to_have_count(1)
            search.click()
            page.wait_for_url("**/*max_rent=15000*")
            params=parse_qs(urlsplit(page.url).query)
            assert params["min_rent"]==["3000"] and params["max_move_in"]==["50000"]
            assert params["furnishing"]==["Fully Furnished"] and params["sort_by"]==["move_in_asc"] and params["amenity"]==["car_parking"]
            assert any(all(q.get(k)==params[k] for k in ("min_rent","max_rent","max_move_in","furnishing","sort_by","amenity")) for q in SEARCH_CALLS)
            page.get_by_role("button",name="Office",exact=True).click()
            page.wait_for_url(lambda url: "bhk_type=Office" in url and "max_rent=15000" in url)
            width_check(page)
        run(f"{width} filters and search",filters)
        def menu():
            # Keep this check independent if filters failed with a modal remaining open.
            if page.locator("dialog[open]").count():page.keyboard.press("Escape")
            if width<1280:
                toggle=page.get_by_role("button",name="Open menu")
                toggle.click()
                expect(page.get_by_role("navigation",name="Main navigation")).to_be_visible()
                width_check(page)
                page.keyboard.press("Escape")
                expect(toggle).to_have_attribute("aria-expanded","false")
                toggle.click()
            page.get_by_role("button",name="తెలుగు",exact=True).click()
            expect(page.locator("html")).to_have_attribute("lang","te")
            width_check(page)
            page.get_by_role("button",name="EN",exact=True).click()
            page.get_by_role("navigation",name="Main navigation").locator('a[href="/dashboard"]').click()
            page.wait_for_url(BASE+"/dashboard")
            if width<1280:
                expect(page.get_by_role("button",name="Open menu")).to_have_attribute("aria-expanded","false")
            width_check(page)
        run(f"{width} navigation and Telugu",menu)
        run(f"{width} neighborhood",lambda:visit("/rentals/rayachoti/sn-colony",TITLE))
        def details():
            visit("/properties/responsive-house",TITLE,"property")
            expect(page.get_by_text("Door number 21",exact=False)).to_have_count(0)
            expect(page.get_by_text("Estimated initial rent + deposit",exact=True)).to_be_visible()
            expect(page.get_by_test_id("owner-move-in-estimate")).to_have_text("₹37,500")
            link=page.locator('#owner-contact a[href^="/login?next="]')
            expect(link).to_have_count(1)
            assert parse_qs(urlsplit(link.get_attribute("href")).query)["next"] == ["/properties/responsive-house#owner-contact"]
            save_link=page.get_by_role("link",name="Save",exact=True)
            expect(save_link).to_have_count(1)
            assert parse_qs(urlsplit(save_link.get_attribute("href")).query)["next"] == ["/properties/responsive-house"]
            if width<1024:
                page.get_by_role("link",name="Contact owner",exact=True).click()
                expect(page.locator("#owner-contact")).to_be_in_viewport()
        run(f"{width} property/contact",details)
        run(f"{width} legal page",lambda:visit("/privacy-policy","Privacy Policy"))
        def landlord():
            sign_in(page,"landlord")
            tools=page.get_by_role("navigation",name="Owner tools")
            properties=tools.get_by_role("button",name="My properties",exact=True)
            properties.click()
            expect(properties).to_have_attribute("aria-pressed","true")
            expect(page.locator("#my-listings").get_by_text(TITLE,exact=True)).to_be_visible()
            width_check(page)
            if width in (390,1440):page.screenshot(path=str(SCREENS/f"dashboard-{width}.png"),full_page=True)
            tools.get_by_role("button",name="Add property",exact=True).click()
            form=page.locator("#post-property")
            expect(form).to_be_visible()
            cont=form.get_by_role("button",name="Continue",exact=True)
            cont.click()
            expect(form.get_by_label("Property title")).to_be_visible()
            form.get_by_label("Property title").fill("Local preview only")
            form.get_by_label("Rental type").select_option("2BHK")
            cont.click()
            form.get_by_label("Locality",exact=True).select_option("S.N. Colony")
            form.get_by_label("Private full address").fill("Fixture address, Rayachoti")
            cont.click()
            form.get_by_label("Monthly rent",exact=True).fill("8000")
            form.get_by_label("Security deposit").fill("16000")
            form.get_by_label("Tenant preference").select_option("Any")
            form.get_by_label("Furnishing",exact=True).select_option("Unfurnished")
            cont.click()
            cont.click()
            cont.click()
            expect(form.get_by_text("Local preview only",exact=True)).to_be_visible()
            expect(form.get_by_text("Step 6 / 6",exact=True)).to_be_visible()
            width_check(page)
            # No publish or payment request: only verify the preview and back navigation.
            form.get_by_role("button",name="Back",exact=True).click()
            expect(form.get_by_text("Step 5 / 6",exact=True)).to_be_visible()
            properties.click()
            expect(page.locator("#my-listings").get_by_text(TITLE,exact=True)).to_be_visible()
            page.locator("#my-listings").get_by_role("button",name="Edit Details & Images",exact=True).first.click()
            dialog_check(page,"Edit Property Details & Media","Save Changes")
        run(f"{width} landlord dashboard and edit dialog",landlord)
        ctx.close()
        ctx=browser.new_context(viewport={"width":width,"height":height},has_touch=width<768)
        ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:", "data:")) else r.abort())
        page=ctx.new_page();page.set_default_timeout(10000)
        def admin():
            sign_in(page,"admin")
            page.get_by_text(LONG_EMAIL,exact=False).first.wait_for()
            width_check(page)
            if width in (390,1440):page.screenshot(path=str(SCREENS/f"admin-{width}.png"),full_page=True)
            page.get_by_role("button",name="Add Field Assistant / User").click()
            dialog_check(page,"Add New Platform User","Create Account")
            page.get_by_role("button",name="Edit",exact=True).first.click()
            dialog_check(page,"Edit User Account","Save Changes")
        run(f"{width} admin dashboard and user dialogs",admin)
        run(f"{width} admin verification queue",lambda:visit("/admin/verifications",TITLE))
        run(f"{width} grievances",lambda:visit("/admin/grievances","Grievance administration"))
        ctx.close()
        ctx=browser.new_context(viewport={"width":width,"height":height})
        page=ctx.new_page();page.set_default_timeout(10000)
        def field():
            sign_in(page,"field_agent");page.get_by_text(TITLE,exact=True).wait_for();width_check(page)
        run(f"{width} field agent queue",field)
        ctx.close()
    for width,height in [(360,800),(430,932),(1024,768),(1280,800),(1920,1080),(844,390)]:
        ctx=browser.new_context(viewport={"width":width,"height":height},has_touch=width<768)
        ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:", "data:")) else r.abort())
        page=ctx.new_page()
        def additional_viewport():
            page.goto(BASE,wait_until="domcontentloaded")
            page.get_by_text(TITLE,exact=True).wait_for()
            width_check(page)
            page.get_by_role("button",name="Filters",exact=True).click()
            expect(page.get_by_role("dialog",name="Advanced filters")).to_be_visible()
            width_check(page)
            page.keyboard.press("Escape")
            expect(page.get_by_role("button",name="Filters",exact=True)).to_be_focused()
            page.screenshot(path=str(SCREENS/f"home-{width}x{height}.png"),full_page=True,animations="disabled")
        run(f"{width}x{height} additional viewport",additional_viewport)
        ctx.close()
    browser.close()
faulthandler.cancel_dump_traceback_later()
print(f"RESPONSIVE RESULTS {passed} passed, {failed} failed",flush=True)
raise SystemExit(bool(failed))
