"""Isolated browser QA for the new rental assistant, including explicit refinements."""
import json
import os
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from saved_comparison_ui import DiscoveryMock, BASE, PROPS, width_check
from alerts_discovery_ui import login

SCREEN=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-rag"))
SCREEN.mkdir(parents=True,exist_ok=True)
requests=[]


class Mock(DiscoveryMock):
    def do_POST(self):
        if urlsplit(self.path).path!="/api/v1/assistant/chat":
            return super().do_POST()
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        requests.append(body)
        prev=body.get("previous_filters",{})
        result={"source":"retrieval","kind":"search","answer":"Here are matching rentals from the current database.",
          "filters":{"neighborhood":"masapeta","bhk_type":"2BHK","max_rent":8000},"total":1,"sources":[],
          "listings":[{"id":PROPS[0]["id"],"slug":PROPS[0]["slug"],"title":"Mock 2BHK in Masapeta","rent_amount":5000,
                        "security_deposit":10000,"neighborhood":"Masapeta","bhk_type":"2BHK","furnishing":"Unfurnished","is_verified":True,"available_from":None}]}
        if "under 4000" in body["message"]:
            assert prev["bhk_type"]=="2BHK" and prev["neighborhood"]=="masapeta"
            result.update(total=0,listings=[],filters={**prev,"max_rent":4000},answer="No matching rentals.")
        if "visit" in body["message"]:
            result.update(kind="help",total=0,listings=[],filters={},answer="Choose a slot and request confirmation.",
                sources=[{"label":"Arrange a property visit","path":"/visits"}])
        self.reply(200,result)


def flow(page,width):
    page.goto(BASE+"/assistant")
    expect(page.get_by_role("heading",name="Sign in to use the rental assistant")).to_be_visible()
    login(page,"/assistant","tenant")
    expect(page.get_by_role("heading",name="Rental assistant",exact=True)).to_be_visible()
    page.get_by_role("button",name="2BHK in Masapeta under ₹8,000").click()
    page.get_by_role("button",name="Send",exact=True).click()
    expect(page.get_by_role("heading",name="Mock 2BHK in Masapeta")).to_be_visible()
    expect(page.get_by_role("link",name="View rental",exact=True)).to_have_attribute("href","/properties/"+PROPS[0]["slug"])
    expect(page.get_by_role("link",name="Browse matching rentals",exact=True)).to_have_attribute("href","/?neighborhood=masapeta&bhk_type=2BHK&max_rent=8000#listings-grid")
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"assistant-{width}.png"),full_page=True)
    page.get_by_label("Ask about rentals").fill("under 4000")
    page.get_by_role("button",name="Send",exact=True).click()
    expect(page.get_by_text("No matching rentals.",exact=True)).to_be_visible()
    expect(page.get_by_role("link",name="Set an alert")).to_be_visible()
    page.get_by_role("button",name="New chat").click()
    expect(page.get_by_role("heading",name="Mock 2BHK in Masapeta")).to_have_count(0)
    page.get_by_role("button",name="How do I book a visit?").click()
    page.get_by_role("button",name="Send",exact=True).click()
    expect(page.get_by_role("link",name="Arrange a property visit")).to_have_attribute("href","/visits")
    assert "previous_filters" not in requests[-1]
    width_check(page)
    page.evaluate("localStorage.setItem('rr_lang','te')")
    page.reload()
    expect(page.get_by_role("heading",name="రాయచోటి రెంటల్స్‌ను అడగండి")).to_be_visible()
    page.get_by_label("అద్దెల గురించి అడగండి").fill("మాసాపేటలో 2BHK 8000 లోపు")
    page.get_by_role("button",name="పంపండి",exact=True).click()
    expect(page.get_by_role("heading",name="Mock 2BHK in Masapeta")).to_be_visible()
    assert requests[-1]["language"]=="te"
    width_check(page)


def window_check(page, panel):
    # Resizing emits visualViewport events asynchronously; wait for React to fit the panel.
    page.wait_for_function("""() => {
        const e=document.getElementById('floating-rental-chat');
        if(!e || e.hidden) return false;
        const r=e.getBoundingClientRect();
        return r.x>=-1 && r.y>=-1 && r.right<=innerWidth+1 && r.bottom<=innerHeight+1;
    }""")
    bounds=panel.bounding_box()
    viewport=page.viewport_size
    assert bounds and bounds["x"]>=0 and bounds["y"]>=0
    assert bounds["x"]+bounds["width"]<=viewport["width"]+1
    assert bounds["y"]+bounds["height"]<=viewport["height"]+1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert panel.evaluate("(e)=>e.scrollWidth<=e.clientWidth+2"),"chat horizontal overflow"


def floating_flow(page,width):
    page.goto(BASE)
    launcher=page.get_by_role("button",name="Open rental chat")
    panel=page.get_by_role("complementary",name="Rayachoti rental chat")
    expect(launcher).to_be_visible()
    expect(panel).to_be_hidden()
    launcher.click()
    expect(panel.get_by_role("link",name="Sign in")).to_have_attribute("href","/login?next=%2Fassistant")
    expect(panel.get_by_label("Ask about rentals")).to_have_count(0)
    window_check(page,panel)
    panel.get_by_role("button",name="Minimize chat").click()
    expect(launcher).to_be_focused()
    login(page,"/discover","tenant")
    expect(launcher).to_be_visible()
    # The conversation and its effects should not mount until the first open.
    expect(page.locator("#floating-rental-chat textarea")).to_have_count(0)
    launcher.click()
    expect(panel.get_by_role("heading",name="Rental assistant")).to_be_visible()
    window_check(page,panel)
    basic=panel.bounding_box()
    panel.get_by_role("button",name="Expand chat").click()
    expect(panel.get_by_role("button",name="Restore chat size")).to_be_visible()
    assert panel.bounding_box()["height"]>basic["height"]
    window_check(page,panel)
    if width==390:page.screenshot(path=str(SCREEN/"floating-assistant-expanded-390.png"))
    panel.get_by_role("button",name="Restore chat size").click()
    assert abs(panel.bounding_box()["height"]-basic["height"])<2
    grip=panel.get_by_role("button",name="Resize chat with arrow keys")
    grip.focus()
    grip.press("ArrowUp")
    assert panel.bounding_box()["height"]>basic["height"]
    before=panel.bounding_box()
    if width>=768:
        handle=grip.bounding_box()
        x,y=handle["x"]+handle["width"]/2,handle["y"]+handle["height"]/2
        page.mouse.move(x,y);page.mouse.down();page.mouse.move(x-75,y-35,steps=5);page.mouse.up()
        assert panel.bounding_box()["width"]>before["width"]
        assert panel.bounding_box()["height"]>before["height"]
    else:
        # Exercise real Chromium touch events on the same pointer-resize handle.
        handle=grip.bounding_box()
        x,y=handle["x"]+handle["width"]/2,handle["y"]+handle["height"]/2
        session=page.context.new_cdp_session(page)
        session.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y}]})
        session.send("Input.dispatchTouchEvent",{"type":"touchMove","touchPoints":[{"x":x,"y":y-30}]})
        session.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
        session.detach()
        assert panel.bounding_box()["height"]>before["height"]
    window_check(page,panel)
    panel.get_by_role("button",name="2BHK in Masapeta under ₹8,000").click()
    panel.get_by_role("button",name="Send",exact=True).click()
    expect(panel.get_by_role("heading",name="Mock 2BHK in Masapeta")).to_be_visible()
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"floating-assistant-{width}.png"))
    panel.get_by_label("Ask about rentals").fill("under 4000")
    panel.get_by_role("button",name="Minimize chat").click()
    expect(panel).to_be_hidden()
    expect(launcher).to_be_focused()
    # Client navigation must preserve the draft and existing conversation.
    if width<1280:page.get_by_role("button",name="Open menu").click()
    else:page.get_by_role("button",name="More",exact=True).click()
    page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Compare",exact=True).click()
    page.wait_for_url(BASE+"/compare")
    launcher.click()
    expect(panel.get_by_label("Ask about rentals")).to_have_value("under 4000")
    expect(panel.get_by_role("heading",name="Mock 2BHK in Masapeta")).to_be_visible()
    panel.get_by_role("button",name="Send",exact=True).click()
    expect(panel.get_by_text("No matching rentals.",exact=True)).to_be_visible()
    assert requests[-1]["previous_filters"]["bhk_type"]=="2BHK"
    # Test screen/keyboard height changes without losing the input.
    original=page.viewport_size
    page.set_viewport_size({"width":width,"height":360})
    window_check(page,panel)
    composer=panel.get_by_label("Ask about rentals")
    expect(composer).to_be_visible()
    page.wait_for_function("""() => {
        const field=document.querySelector('#floating-rental-chat textarea');
        if (!field) return false;
        const r=field.getBoundingClientRect();
        return r.y>=0 && r.bottom<=innerHeight;
    }""")
    page.set_viewport_size(original)
    panel.get_by_role("button",name="Minimize chat").press("Escape")
    expect(panel).to_be_hidden()
    expect(launcher).to_be_focused()
    if width<1280:page.get_by_role("button",name="Open menu").click()
    page.get_by_role("button",name="తెలుగు",exact=True).click()
    if width<1280:page.get_by_role("button",name="Close menu").click()
    page.get_by_role("button",name="అద్దె చాట్ తెరవండి").click()
    expect(panel).to_be_hidden()  # accessible name changed with language
    telugu=page.get_by_role("complementary",name="రాయచోటి అద్దె చాట్")
    expect(telugu.get_by_label("అద్దెల గురించి అడగండి")).to_be_visible()
    window_check(page,telugu)
    telugu.get_by_role("button",name="చాట్ చిన్నది చేయండి").click()
    if width<1280:page.get_by_role("button",name="Open menu").click()
    else:page.get_by_role("button",name="మరిన్ని",exact=True).click()
    page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="అసిస్టెంట్",exact=True).click()
    page.wait_for_url(BASE+"/assistant")
    expect(page.get_by_role("button",name="అద్దె చాట్ తెరవండి")).to_have_count(0)
    expect(page.get_by_role("heading",name="అద్దె సహాయకుడు",exact=True)).to_have_count(1)


if __name__=="__main__":
    for port in (54321,8000):
        srv=ThreadingHTTPServer(("127.0.0.1",port),Mock)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
    passed=failed=0
    with sync_playwright() as p:
        exe=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":exe} if exe else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
            for name,test in [("RAG assistant",flow),("Floating chat",floating_flow)]:
                requests.clear()
                ctx=browser.new_context(viewport={"width":width,"height":height},has_touch=width<640)
                ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:","data:")) else route.abort())
                page=ctx.new_page();page.set_default_timeout(12000)
                try:
                    test(page,width);passed+=1;print(f"PASS {name} {width}",flush=True)
                except Exception as e:
                    failed+=1;print(f"FAIL {name} {width}: {e}",flush=True)
                    import traceback;traceback.print_exc()
                    page.screenshot(path=str(SCREEN/f"{name.replace(' ','-')}-failed-{width}.png"),full_page=True)
                finally:ctx.close()
        browser.close()
    print(f"RAG UI RESULTS {passed} passed {failed} failed",flush=True)
    raise SystemExit(bool(failed))
