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


if __name__=="__main__":
    for port in (54321,8000):
        srv=ThreadingHTTPServer(("127.0.0.1",port),Mock)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
    passed=failed=0
    with sync_playwright() as p:
        exe=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":exe} if exe else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
            ctx=browser.new_context(viewport={"width":width,"height":height})
            ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:","data:")) else route.abort())
            page=ctx.new_page();page.set_default_timeout(12000)
            try:
                flow(page,width);passed+=1;print(f"PASS RAG assistant {width}",flush=True)
            except Exception as e:
                failed+=1;print(f"FAIL RAG assistant {width}: {e}",flush=True)
                page.screenshot(path=str(SCREEN/f"assistant-failed-{width}.png"),full_page=True)
            finally:ctx.close()
        browser.close()
    print(f"RAG UI RESULTS {passed} passed {failed} failed",flush=True)
    raise SystemExit(bool(failed))
