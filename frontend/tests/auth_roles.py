"""Local-only role navigation with mock Supabase and FastAPI servers."""
import threading, json, time, base64, os
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from playwright.sync_api import sync_playwright, expect
def enc(value):return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")
def decode(token):return json.loads(base64.urlsafe_b64decode(token.split(".")[1]+"==="))
ADMIN_ROLES = {"admin", "legacyadmin"}
activated = set()
oauth_login = "oauthnewtenant"
oauth_profiles = {}

def public_profile(identity_role, app_role):
    return {"id":"22222222-2222-4222-8222-222222222222","name":"Test User","email":identity_role+"@example.com","phone":"+919876543210","role":app_role,"is_phone_verified":False,"preferred_lang":"en","created_at":"2026-12-17T00:00:00Z"}

def identity(role):
    return {"id":"11111111-1111-4111-8111-111111111111","aud":"authenticated","role":"authenticated","email":role+"@example.com","created_at":"2026-12-17T00:00:00Z","email_confirmed_at":"2026-12-17T00:00:00Z","app_metadata":{"provider":"email","providers":["email"]},"user_metadata":({"name":"Existing User","phone":"9876543210","legal_accepted":True,"legal_version":"2026-12-17.1","requested_role":"tenant"} if role=="legacy" else {}),"identities":[],"factors":([{"id":"33333333-3333-4333-8333-333333333333","factor_type":"totp","status":"verified","friendly_name":"Mock authenticator"}] if role in ADMIN_ROLES else [])}
def session(role,mfa=False):
    u=identity(role);claims={"sub":u["id"],"aud":"authenticated","role":"authenticated","iss":"http://127.0.0.1:54321/auth/v1","email":u["email"],"iat":int(time.time()),"exp":int(time.time())+3600,"aal":"aal2" if mfa else "aal1","amr":[{"method":"password","timestamp":int(time.time())}]+([{"method":"totp","timestamp":int(time.time())}] if mfa else []),"session_id":"11111111-1111-4111-8111-111111111111"}
    if role.startswith("oauth"):
        u["app_metadata"]={"provider":"google","providers":["google"]}
        u["user_metadata"]={"full_name":"Google Test User"}
        claims["amr"]=[{"method":"oauth","timestamp":int(time.time())}]
    return {"access_token":enc({"alg":"HS256","typ":"JWT"})+"."+enc(claims)+".dGVzdA","refresh_token":"fake-refresh-token","token_type":"bearer","expires_in":3600,"expires_at":int(time.time())+3600,"user":u}
class Mock(BaseHTTPRequestHandler):
 def reply(self,status,data):
    self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Access-Control-Allow-Origin","*");self.send_header("Access-Control-Allow-Headers","*");self.send_header("Access-Control-Allow-Methods","GET, POST, OPTIONS");self.end_headers();self.wfile.write(json.dumps(data).encode())
 def log_message(self,*a):pass
 def do_OPTIONS(self):self.reply(204,{})
 def token_claims(self):
    try:return decode(self.headers["Authorization"].split()[1])
    except:return {}
 def do_POST(self):
    raw=self.rfile.read(int(self.headers.get("Content-Length",0)));body=json.loads(raw or "{}")
    if self.path.startswith("/auth/v1/token"):
      if "grant_type=pkce" in self.path:
        self.reply(200,session(body["auth_code"]));return
      self.reply(200,session(body.get("email","tenant@example.com").split("@")[0]));return
    claims=self.token_claims();role=claims.get("email","tenant@example.com").split("@")[0]
    if "/factors/" in self.path and self.path.endswith("/challenge"):
      self.reply(200,{"id":"mock-challenge","type":"totp","expires_at":int(time.time())+60});return
    if "/factors/" in self.path and self.path.endswith("/verify"):
      self.reply(200,session(role,True));return
    if self.path.startswith("/api/v1/auth/supabase/link"):
      if role=="legacyadmin" and claims.get("aal")=="aal2" and body=={"password":"old-mock-password"}:
        activated.add(role);self.reply(200,{"role":"admin"});return
      self.reply(403,{"detail":"Activation denied"});return
    if self.path.startswith("/api/v1/auth/supabase/onboard"):
      if role.startswith("oauthnew") and body.get("role") in ("tenant","landlord") and body.get("legal_accepted"):
        oauth_profiles[role]=body["role"]
        self.reply(201,public_profile(role,body["role"]));return
      self.reply(409,{"detail":"Account conflict. Use existing account linking."});return
    self.reply(200,{})
 def do_GET(self):
    role="tenant"
    try:role=decode(self.headers["Authorization"].split()[1])["email"].split("@")[0]
    except:pass
    if self.path.startswith("/auth/v1/authorize"):
      self.send_response(302);self.send_header("Location","http://127.0.0.1:3098/auth/callback?code="+oauth_login);self.end_headers();return
    if self.path.startswith("/auth/v1/user"):
      u=identity(role)
      if role.startswith("oauth"):
        u["app_metadata"]={"provider":"google","providers":["google"]}
        u["user_metadata"]={"full_name":"Google Test User"}
      self.reply(200,u)
    elif self.path.startswith("/api/v1/auth/me"):
      if role=="legacyadmin" and role not in activated:self.reply(403,{"detail":"Administrator account activation required."})
      elif role in ADMIN_ROLES and self.token_claims().get("aal")!="aal2":self.reply(403,{"detail":"Administrator MFA required."})
      elif role in ADMIN_ROLES:self.reply(200,{"id":"22222222-2222-4222-8222-222222222222","name":"Mock Administrator","email":role+"@example.com","phone":None,"role":"admin","is_phone_verified":False,"preferred_lang":"en","created_at":"2026-12-17T00:00:00Z"})
      elif role=="legacy" or (role.startswith("oauthnew") and role not in oauth_profiles):self.reply(403,{"detail":"Application account linking required."})
      elif role=="oauthowner":self.reply(200,public_profile(role,"landlord"))
      elif role in oauth_profiles:self.reply(200,public_profile(role,oauth_profiles[role]))
      else:self.reply(200,{"id":"22222222-2222-4222-8222-222222222222","name":"Test User","email":role+"@example.com","phone":"+919876543210","role":role,"is_phone_verified":False,"preferred_lang":"en","created_at":"2026-12-17T00:00:00Z"})
    elif "/legal/version" in self.path:self.reply(200,{"version":"2026-12-17.1"})
    elif "/legal/consent" in self.path:self.reply(200,{"accepted":True,"version":"2026-12-17.1"})
    elif "/admin/overview" in self.path:self.reply(200,{"total_users":1,"tenants_count":0,"landlords_count":0,"field_agents_count":0,"admins_count":1,"total_properties":0,"verified_properties":0,"pending_verifications":0})
    elif "/admin/users" in self.path:self.reply(200,[{"id":"22222222-2222-4222-8222-222222222222","name":"Mock Administrator","email":"admin@example.com","phone":None,"role":"admin","is_phone_verified":False,"preferred_lang":"en","created_at":"2026-12-17T00:00:00Z","property_count":0,"inquiry_count":0,"assigned_verification_count":0}])
    elif "/properties" in self.path:self.reply(200,{"items":[],"total":0,"page":1,"page_size":12,"total_pages":0})
    else:self.reply(200,[])
if __name__ == "__main__":
    for port in (54321,8000):
        server=ThreadingHTTPServer(("127.0.0.1",port),Mock);threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        executable=os.getenv("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(**({"executable_path":executable} if executable else {}),headless=True,args=["--no-sandbox"])
        fail=0
        for role,target in [("tenant","/"),("landlord","/dashboard"),("field_agent","/admin/verifications"),("admin","/account/security")]:
          ctx=browser.new_context();page=ctx.new_page()
          try:
            page.goto("http://127.0.0.1:3098/login");page.get_by_label("Email address").fill(role+"@example.com");page.get_by_label("Password",exact=True).fill("mock-only-password");page.get_by_role("button",name="Sign in",exact=True).click();page.wait_for_url("http://127.0.0.1:3098"+target,timeout=15000);print("PASS mocked role redirect",role,target,flush=True)
          except Exception as err:print("FAIL",role,str(err)[:400],flush=True);fail+=1
          ctx.close()
        for suffix,target in [("?next=%2Fproperties%2Fresponsive-house%23owner-contact","/properties/responsive-house#owner-contact"),("?next=https%3A%2F%2Fevil.example","/")]:
          ctx=browser.new_context();page=ctx.new_page()
          try:
            page.goto("http://127.0.0.1:3098/login"+suffix)
            page.get_by_label("Email address").fill("tenant@example.com")
            page.get_by_label("Password",exact=True).fill("mock-only-password")
            page.get_by_role("button",name="Sign in",exact=True).click()
            page.wait_for_url("http://127.0.0.1:3098"+target,timeout=15000)
            print("PASS safe property return",target,flush=True)
          except Exception as err:print("FAIL safe property return",str(err)[:400],flush=True);fail+=1
          ctx.close()
        ctx=browser.new_context();page=ctx.new_page()
        try:
          page.goto("http://127.0.0.1:3098/login");page.get_by_label("Email address").fill("legacy@example.com");page.get_by_label("Password",exact=True).fill("mock-only-password");page.get_by_role("button",name="Sign in",exact=True).click()
          page.wait_for_url("**/login?account=existing",timeout=15000)
          page.get_by_text("An account already exists with these details.",exact=False).wait_for()
          assert page.get_by_role("link",name="Contact support").count()==1
          assert page.get_by_text("Previous mobile account password",exact=False).count()==0
          print("PASS legacy conflict returns to login without linking form",flush=True)
        except Exception as err:print("FAIL legacy conflict",str(err)[:400],flush=True);fail+=1
        ctx.close()
        for role,width in [("legacyadmin",390),("admin",1440)]:
          ctx=browser.new_context(viewport={"width":width,"height":900});page=ctx.new_page()
          try:
            page.goto("http://127.0.0.1:3098/login")
            page.get_by_label("Email address").fill(role+"@example.com")
            page.get_by_label("Password",exact=True).fill("mock-only-password")
            page.get_by_role("button",name="Sign in",exact=True).click()
            page.wait_for_url("**/account/security",timeout=15000)
            assert page.locator('input[type="tel"]').count()==0
            page.get_by_role("button",name="Set up or verify authenticator").click()
            page.get_by_label("Authenticator code").fill("123456")
            page.get_by_role("button",name="Verify code").click()
            if role=="legacyadmin":
              page.get_by_label("Previous account password").fill("old-mock-password")
              assert page.locator('input[type="tel"]').count()==0
              assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
              with page.expect_request(lambda req: "/supabase/link" in req.url and req.method=="POST") as sent:
                page.get_by_role("button",name="Activate account").click()
              assert sent.value.post_data_json=={"password":"old-mock-password"}
            page.wait_for_url("http://127.0.0.1:3098/admin",timeout=15000)
            page.get_by_role("heading",name="Admin Users & Operations Dashboard").wait_for()
            page.get_by_text("Mock Administrator",exact=False).first.wait_for()
            assert page.locator('input[type="tel"]').count()==0
            print("PASS phone-free admin MFA/activation",role,width,flush=True)
          except Exception as err:
            print("FAIL phone-free admin",role,str(err)[:500],flush=True);fail+=1
          ctx.close()
        for account, chosen_role, width in [("oauthnewtenant","tenant",390),("oauthnewowner","landlord",1440),("oauthowner","landlord",390)]:
          oauth_login = account
          ctx=browser.new_context(viewport={"width":width,"height":900})
          ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:","data:")) else r.abort())
          page=ctx.new_page()
          try:
            page.goto("http://127.0.0.1:3098/login")
            page.get_by_role("button",name="Continue with Google").click()
            if account.startswith("oauthnew"):
              page.wait_for_url("**/auth/callback",timeout=15000)
              dropdown=page.get_by_label("Account type")
              expect(dropdown).to_be_enabled()
              assert dropdown.locator("option").evaluate_all("(options) => options.map(o => o.value)")==["tenant","landlord"]
              dropdown.select_option(chosen_role)
              page.get_by_label("Mobile number").fill("9876543210")
              checkbox=page.get_by_role("checkbox")
              expect(checkbox).not_to_be_checked()
              checkbox.check()
              assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
              with page.expect_request(lambda req: "/supabase/onboard" in req.url and req.method=="POST") as sent:
                page.get_by_role("button",name="Complete profile").click()
              assert sent.value.post_data_json["role"]==chosen_role
              assert sent.value.post_data_json["legal_accepted"] is True
            target="/" if chosen_role=="tenant" else "/dashboard"
            page.wait_for_url("http://127.0.0.1:3098"+target,timeout=15000)
            assert oauth_profiles.get(account, "landlord")==chosen_role
            print("PASS mocked Google OAuth",account,chosen_role,width,flush=True)
          except Exception as err:print("FAIL Google OAuth",account,str(err)[:1500],flush=True);fail+=1
          ctx.close()
        browser.close()
        print("ROLE RESULTS",12-fail,"passed",fail,"failed",flush=True)

        raise SystemExit(bool(fail))
