"""Isolated UI tests. Never point BASE_URL at production.
Run using Python + playwright with a local preview and dummy Supabase env.
"""
import json
import base64
import time
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE=os.getenv("RR_TEST_BASE","http://127.0.0.1:3098")
assert BASE.startswith("http://127.0.0.1:"), "Local preview only"
SCREEN=Path(os.getenv("RR_SCREEN_DIR","/tmp/rr-auth-screens"));SCREEN.mkdir(parents=True,exist_ok=True)
ROUTES=["login","signup","verify-email","migrate-account","forgot-password","reset-password","auth/callback","complete-profile","account/security"]
passed=failed=0
def check(name,fn):
    global passed,failed
    try:fn();passed+=1;print("PASS",name,flush=True)
    except Exception as e:failed+=1;print("FAIL",name,str(e)[:400],flush=True)

with sync_playwright() as p:
    executable=os.getenv("CHROMIUM_EXECUTABLE")
    browser=p.chromium.launch(**({"executable_path":executable} if executable else {}),headless=True,args=["--no-sandbox"])
    for width,height in [(1440,900),(768,1024),(390,844),(320,640)]:
        context=browser.new_context(viewport={"width":width,"height":height})
        page=context.new_page()
        for route in ROUTES:
            def render():
                response=page.goto(BASE+"/"+route,wait_until="networkidle",timeout=45000)
                assert response.status==200
                assert page.locator("h1").count()==1
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if route in ("login","signup"):
                    mark=page.locator('section img[src="/brand/rayachoti-rentals-mark.svg"]')
                    expect(mark).to_be_visible()
                    assert mark.evaluate("(el)=>el.decode().then(()=>el.naturalWidth > 0)")
                if route in ("login","signup") and width in (1440,390):
                    page.screenshot(path=str(SCREEN/f"{route}-{width}.png"),full_page=True,animations="disabled")
            check(f"{width}px /{route}",render)
        context.close()
    context=browser.new_context(viewport={"width":390,"height":844})
    page=context.new_page()
    def visit(path): page.goto(BASE+path,wait_until="networkidle")
    def methods():
        visit("/login")
        assert page.locator("input[type=password]").count()==1
        assert page.get_by_role("button",name="Email OTP",exact=True).count()==0
        assert page.get_by_role("button",name="Send email code").count()==0
        assert page.get_by_role("button",name="Continue with Google").count()==1
        assert page.get_by_role("button",name="Sign in",exact=True).count()==1
        assert page.get_by_text("Demo",exact=False).count()==0
        field=page.locator("input[type=password]");field.fill("test-password")
        page.get_by_role("button",name="Show password").click()
        assert page.get_by_label("Password",exact=True).input_value()=="test-password"
    check("one active login method and password visibility",methods)
    def navigation(start,label,end):
        visit(start);page.get_by_role("link",name=label,exact=True).click();page.wait_for_url("**"+end)
    check("login -> signup",lambda:navigation("/login","Create account","/signup"))
    check("login -> recovery",lambda:navigation("/login","Forgot password?","/forgot-password"))
    def migration_is_separate():
        visit("/login")
        expect(page.locator('a[href="/migrate-account"]')).to_have_count(0)
        visit("/forgot-password")
        expect(page.locator('a[href="/migrate-account"]')).to_have_count(0)
        visit("/migrate-account")
        expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
        assert page.url.endswith("/login")
    check("removed migration screen redirects to login",migration_is_separate)
    check("reset invalid link -> new request",lambda:navigation("/reset-password","Request a new link","/forgot-password"))
    def locale():
        visit("/login");page.get_by_role("button",name="తెలుగు").click();assert page.locator("h1").inner_text()=="మళ్లీ స్వాగతం";page.get_by_role("button",name="EN",exact=True).click()
    check("English/Telugu switch",locale)
    # Mock only the local dummy Auth host and app API. No real emails or users.
    user={"id":"11111111-1111-4111-8111-111111111111","aud":"authenticated","role":"authenticated","email":"review@example.com","created_at":"2026-12-17T00:00:00Z","app_metadata":{"provider":"email"},"user_metadata":{"name":"Review User","phone":"9876543210","requested_role":"tenant"},"identities":[]}
    def mock(route):
        headers={"access-control-allow-origin":"*","access-control-allow-methods":"POST, GET, OPTIONS","access-control-allow-headers":"*"}
        url=route.request.url
        if route.request.method=="OPTIONS": route.fulfill(status=204,headers=headers);return
        data={"version":"2026-12-17.1"} if "/legal/version" in url else user if "/signup" in url else {}
        route.fulfill(status=200,headers=headers,content_type="application/json",body=json.dumps(data))
    context.route("http://127.0.0.1:54321/auth/v1/**",mock)
    context.route("http://127.0.0.1:8000/api/v1/**",mock)
    def signup():
        visit("/signup");page.get_by_label("Full name").fill("Review User");page.get_by_label("Mobile number").fill("9876543210");page.get_by_label("Email address").fill("review@example.com");page.get_by_label("Password (at least 8 characters)").fill("test-password-123");page.get_by_role("checkbox").check();page.get_by_role("button",name="Create account").click();page.wait_for_url("**/verify-email");expect(page.get_by_text("review@example.com",exact=True)).to_be_visible();expect(page.get_by_role("button",name="Resend in",exact=False)).to_be_disabled();expect(page.get_by_label("Verification code")).to_be_visible()
    check("mock signup -> separate OTP screen and resend cooldown",signup)
    def otp_length():
        field=page.get_by_label("Verification code")
        button=page.get_by_role("button",name="Verify email")
        expect(field).to_have_attribute("maxlength","8")
        field.fill("123456")
        expect(button).to_be_disabled()
        field.fill("01234567")
        expect(field).to_have_value("01234567")
        expect(button).to_be_enabled()
        # Mock successful signup verification, then require password login.
        def enc(value): return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")
        now=int(time.time())
        claims={"sub":user["id"],"aud":"authenticated","role":"authenticated","email":user["email"],"iat":now,"exp":now+3600,"aal":"aal1","amr":[{"method":"otp","timestamp":now}]}
        verified_session={"access_token":enc({"alg":"HS256","typ":"JWT"})+"."+enc(claims)+".dGVzdA","refresh_token":"mock-only-refresh","token_type":"bearer","expires_in":3600,"expires_at":now+3600,"user":user}
        def verify_mock(route):
            headers={"access-control-allow-origin":"*","access-control-allow-methods":"POST, OPTIONS","access-control-allow-headers":"*"}
            if route.request.method=="OPTIONS": route.fulfill(status=204,headers=headers);return
            route.fulfill(status=200,headers=headers,content_type="application/json",body=json.dumps(verified_session))
        context.route("http://127.0.0.1:54321/auth/v1/verify",verify_mock)
        with page.expect_request(lambda req: "/auth/v1/verify" in req.url and req.method=="POST") as sent:
            button.click()
        assert sent.value.post_data_json["token"]=="01234567"
        page.wait_for_url("**/login?verified=1")
        expect(page.get_by_label("Email address")).to_have_value("review@example.com")
        expect(page.get_by_text("Email verified. Sign in with your password.")).to_be_visible()
        context.unroute("http://127.0.0.1:54321/auth/v1/verify",verify_mock)
    check("eight-digit signup verification returns to password login",otp_length)
    def forgot():
        visit("/forgot-password");page.get_by_label("Email address").fill("review@example.com");page.get_by_role("button",name="Send reset link").click();page.get_by_role("status").filter(has_text="password reset link").wait_for()
    check("mock recovery -> generic confirmation",forgot)
    browser.close()
print(f"TOTAL {passed} passed, {failed} failed")
raise SystemExit(bool(failed))
