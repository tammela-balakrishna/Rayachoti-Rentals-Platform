"""Consolidated product checks; no requests to real payment, auth, map or AI services."""
import os,threading
from pathlib import Path
from urllib.parse import urlsplit
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
from tenant_workspace_ui import WorkspaceMock
from alerts_discovery_ui import login
from saved_comparison_ui import BASE,width_check
SCREEN=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-product"));SCREEN.mkdir(parents=True,exist_ok=True)
OWNER="22222222-2222-4222-8222-222222222222"
class Mock(WorkspaceMock):
 def do_GET(self):
  if urlsplit(self.path).path=="/api/v1/payments/me/history":
   row=dict(id="payment-1",property_id="property-1",user_id=OWNER,razorpay_order_id="mock-order-1",razorpay_payment_id="mock-payment-1",amount=29900,currency="INR",plan_purchased="Boost",plan_duration_days=30,status="Completed",created_at="2026-12-20T12:00:00Z",paid_at="2026-12-20T12:02:00Z")
   self.reply(200,[row,{**row,"id":"payment-2","razorpay_order_id":"mock-order-2","status":"Pending","paid_at":None},{**row,"id":"other","user_id":"not-owner","razorpay_order_id":"private-record"}]);return
  super().do_GET()
 def do_POST(self):
  if urlsplit(self.path).path in ("/api/v1/payments/create-order","/api/v1/payments/verify","/api/v1/properties"):
   raise AssertionError("New tests never publish listings or initiate payments")
  super().do_POST()

def check_calculator(page,width):
 page.goto(BASE+"/affordability")
 page.get_by_label("Monthly housing budget",exact=False).fill("10000")
 page.get_by_label("Monthly rent",exact=False).fill("8000")
 page.get_by_label("Security deposit",exact=False).fill("16000")
 page.get_by_label("Estimated electricity",exact=False).fill("500")
 page.get_by_label("Estimated water",exact=False).fill("200")
 page.get_by_label("Estimated maintenance",exact=False).fill("300")
 page.get_by_label("One-time moving expense",exact=False).fill("1500")
 expect(page.get_by_test_id("monthly-estimate")).to_have_text("₹9,000")
 expect(page.get_by_test_id("initial-estimate")).to_have_text("₹26,500")
 expect(page.get_by_role("link",name="Browse rentals within budget")).to_have_attribute("href","/?max_rent=9000")
 width_check(page)
 page.screenshot(path=str(SCREEN/f"affordability-{width}.png"),full_page=True)

def check_owner(page,width):
 login(page,"/dashboard","landlord")
 page.get_by_role("navigation",name="Owner tools").get_by_role("button",name="Add property",exact=True).click()
 page.get_by_label("Property title",exact=True).fill("Reload-safe rental")
 page.get_by_label("Rental type",exact=True).select_option("2BHK")
 page.get_by_role("button",name="Continue",exact=True).click()
 page.get_by_label("Locality",exact=True).select_option("Masapeta")
 page.get_by_label("Private full address",exact=True).fill("PRIVATE-ADDRESS-TEST")
 assert "PRIVATE-ADDRESS-TEST" not in page.evaluate("JSON.stringify(sessionStorage)")
 page.get_by_label("Private full address",exact=True).fill("")
 page.reload()
 page.get_by_role("button",name="Resume unfinished property",exact=True).click()
 expect(page.get_by_label("Private full address",exact=True)).to_be_visible()
 expect(page.get_by_label("Property title",exact=True)).to_have_value("Reload-safe rental")
 expect(page.get_by_label("Private full address",exact=True)).to_have_value("")
 expect(page.get_by_text("Draft restored.",exact=False)).to_be_visible()
 page.goto(BASE+"/dashboard/payments")
 expect(page.get_by_text("mock-order-1",exact=True)).to_be_visible()
 expect(page.get_by_text("private-record",exact=True)).to_have_count(0)
 expect(page.locator("article").get_by_text("Pending verification",exact=True)).to_be_visible()
 page.get_by_label("Payment status",exact=True).select_option("Completed")
 expect(page.get_by_text("mock-order-2",exact=True)).to_have_count(0)
 with page.expect_download() as info:page.get_by_role("button",name="Download payment record").click()
 assert info.value.suggested_filename.endswith(".txt")
 width_check(page)
 page.screenshot(path=str(SCREEN/f"payment-history-{width}.png"),full_page=True)

if __name__=="__main__":
 for port in (54321,8000):
  srv=ThreadingHTTPServer(("127.0.0.1",port),Mock);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  exe=os.getenv("CHROMIUM_EXECUTABLE")
  browser=p.chromium.launch(**({"executable_path":exe} if exe else {}),headless=True,args=["--no-sandbox"])
  passed=0
  for width,height in [(320,640),(390,844),(768,1024),(1440,900)]:
   for test in (check_calculator,check_owner):
    ctx=browser.new_context(viewport={"width":width,"height":height},service_workers="block",accept_downloads=True)
    ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:","data:","blob:")) else r.abort())
    try:test(ctx.new_page(),width);passed+=1;print("PASS",test.__name__,width,flush=True)
    finally:ctx.close()
  ctx=browser.new_context(service_workers="block")
  manifest=ctx.request.get(BASE+"/manifest.webmanifest");assert manifest.ok
  data=manifest.json();assert data["display"]=="standalone"
  for icon in data["icons"]:assert ctx.request.get(BASE+icon["src"]).ok
  robots=ctx.request.get(BASE+"/robots.txt");assert robots.ok and "Disallow: /dashboard" in robots.text()
  offline=ctx.request.get(BASE+"/offline.html");assert offline.ok and "You're offline" in offline.text()
  sitemap=ctx.request.get(BASE+"/sitemap.xml");assert sitemap.ok and "/rentals/rayachoti/masapeta" in sitemap.text() and "/dashboard" not in sitemap.text()
  passed+=1;ctx.close();browser.close()
 print(f"PRODUCT IMPROVEMENTS UI RESULTS {passed} passed 0 failed",flush=True)

