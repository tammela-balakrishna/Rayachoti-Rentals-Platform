"""Isolated browser tests for downloadable boards, locality map and audit history."""
import json, os, threading, re, struct
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from alerts_discovery_ui import Mock, login
from saved_comparison_ui import BASE, PROPS, width_check

SCREEN=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-polish"))
SCREEN.mkdir(parents=True,exist_ok=True)
PID=PROPS[0]["id"]
URL="https://rcthomerentals.balatech.tech/p/"+PID
# Real, static QR code fixture for the example public URL (includes quiet zone).
QR=[[c=="1" for c in row] for row in Path(__file__).with_name("qr_fixture.txt").read_text().splitlines()]
def area(slug,demand,position):
    return dict(slug=slug,demand=demand,open=demand,supply=1,rent_min=5000,rent_max=5000,rent_median=5000,search_requests=None,map_position=position)
SNAP=dict(period_days=30,**{"from":"2026-11-20"},through="2026-12-20",sample_size=12,sample_truncated=False,
          privacy_minimum=3,open_without_offer=5,localities=[area("masapeta",10,dict(lat=14.05,lon=78.75,source="public_listing_grid")),area("sn-colony",None,None)],types=[],budget_bands=[],categories=[],weekly=[])
class PolishMock(Mock):
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/api/v1/market/properties/"+PID+"/qr":
            self.reply(200,dict(url=URL,title="Local rental",matrix=QR,scans_30d=3,days=[]))
        elif path=="/api/v1/intelligence/passport/"+PID+"/manage":
            self.reply(200,dict(property_id=PID,facts={},verified_fields=[],rent_amount=5000,security_deposit=10000,furnishing="Semi-Furnished"))
        elif path=="/api/v1/intelligence/demand":
            self.reply(200,SNAP)
        elif path=="/api/v1/intelligence/locality-position/sn-colony":
            self.reply(200,dict(position=dict(lat=14.06,lon=78.76,source="geoapify"),source="geoapify"))
        elif path=="/api/v1/market/reports":
            self.reply(200,dict(items=[dict(id=PID,status="under_review",neighborhood_slug="masapeta",landmark="Near local park",bhk_type="2BHK",assigned_agent_id=None,owner_consented=False,can_consent=False,owner_nominated=False,can_attach=False,property_id=None,follow_up_at=None,note=None,abuse_count=0)],has_more=False))
        elif path=="/api/v1/market/reports/"+PID+"/audit":
            self.reply(200,[dict(action="submitted",created_at="2026-12-20T04:30:00Z")])
        else:super().do_GET()

def download(page,label,path):
    with page.expect_download() as info:page.get_by_role("button",name=label,exact=True).click()
    info.value.save_as(path)
    return Path(path).read_bytes()

def audit_flow(page):
    login(page,"/reports","field_agent")
    page.get_by_role("button",name="View report history").click()
    history=page.get_by_role("list",name="Report history")
    expect(history).to_contain_text("Submitted")
    expect(history).to_contain_text("IST")
    width_check(page)

def flow(page,width):
    login(page,"/property-tools/"+PID,"landlord")
    page.get_by_role("button",name="Generate QR").click()
    expect(page.get_by_alt_text("A4 To-Let board preview")).to_be_visible()
    page.get_by_label("Board language").select_option("en")
    width_check(page)
    with TemporaryDirectory() as td:
        pdf=download(page,"Download A4 PDF",td+"/board.pdf")
        assert pdf.startswith(b"%PDF-1.4") and b"/MediaBox [0 0 595.28 841.89]" in pdf
        xref=int(re.search(rb"startxref\n(\d+)",pdf).group(1))
        assert pdf[xref:xref+4]==b"xref"
        entries=pdf[xref:].splitlines()[3:8]
        for i,entry in enumerate(entries,1):
            offset=int(entry.split()[0]);assert pdf[offset:].startswith(f"{i} 0 obj".encode())
        png=download(page,"Board PNG",td+"/board.png")
        assert png.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",png[16:24])==(2480,3508)
        page.get_by_label("Board language").select_option("both")
        svg=download(page,"Board SVG",td+"/board.svg")
        assert b'width="210mm"' in svg and b'height="297mm"' in svg and "అద్దెకు".encode() in svg and PID.encode() in svg
        if width==1440:
            (SCREEN/"example-a4-board.pdf").write_bytes(pdf)
            (SCREEN/"example-a4-board.png").write_bytes(png)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"qr-board-{width}.png"),full_page=True)
    page.goto(BASE+"/market-intelligence")
    expect(page.get_by_role("heading",name="Locality demand map")).to_be_visible()
    page.get_by_role("button",name="Masapeta",exact=True).click()
    expect(page.get_by_text("Recorded requirements: 10",exact=True)).to_be_visible()
    page.get_by_label("Locate additional locality").select_option("sn-colony")
    page.get_by_role("button",name="Locate on map").click()
    expect(page.get_by_text("Recorded requirements: Suppressed",exact=True)).to_be_visible()
    width_check(page)
    if width in (390,1440):page.screenshot(path=str(SCREEN/f"demand-map-{width}.png"),full_page=True)

if __name__=="__main__":
    for port in (54321,8000):
        server=ThreadingHTTPServer(("127.0.0.1",port),PolishMock);threading.Thread(target=server.serve_forever,daemon=True).start()
    passed=failed=0
    with sync_playwright() as p:
        exe=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":exe} if exe else {}),headless=True,args=["--no-sandbox"])
        for width,height in [(320,640),(390,844),(768,1024),(1024,768),(1440,900)]:
            ctx=browser.new_context(viewport={"width":width,"height":height},accept_downloads=True)
            ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:","data:")) else route.abort())
            page=ctx.new_page();page.set_default_timeout(30000)
            try:
                flow(page,width);passed+=1;print("PASS signature polish",width,flush=True)
            except Exception as e:failed+=1;print("FAIL signature polish",width,str(e)[:1800],flush=True)
            finally:ctx.close()
        ctx=browser.new_context(viewport={"width":390,"height":844})
        ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(("http://127.0.0.1:","data:")) else route.abort())
        try:
            audit_flow(ctx.new_page());passed+=1;print("PASS staff audit history",flush=True)
        except Exception as e:failed+=1;print("FAIL staff audit history",str(e)[:1800],flush=True)
        finally:ctx.close()
        browser.close()
    print("SIGNATURE POLISH UI RESULTS",passed,"passed",failed,"failed",flush=True)
    raise SystemExit(bool(failed))
