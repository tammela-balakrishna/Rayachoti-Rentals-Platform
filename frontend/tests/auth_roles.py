"""Local-only role navigation with mock Supabase and FastAPI servers."""
import threading, json, time, base64, os
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from playwright.sync_api import sync_playwright
def enc(value):return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")
def decode(token):return json.loads(base64.urlsafe_b64decode(token.split(".")[1]+"==="))
def identity(role):
    return {"id":"11111111-1111-4111-8111-111111111111","aud":"authenticated","role":"authenticated","email":role+"@example.com","created_at":"2026-12-17T00:00:00Z","email_confirmed_at":"2026-12-17T00:00:00Z","app_metadata":{"provider":"email","providers":["email"]},"user_metadata":({"name":"Existing User","phone":"9876543210","legal_accepted":True,"legal_version":"2026-12-17.1","requested_role":"tenant"} if role=="legacy" else {}),"identities":[]}
def session(role):
    u=identity(role);claims={"sub":u["id"],"aud":"authenticated","role":"authenticated","iss":"http://127.0.0.1:54321/auth/v1","email":u["email"],"iat":int(time.time()),"exp":int(time.time())+3600,"aal":"aal1","amr":[{"method":"password","timestamp":int(time.time())}],"session_id":"11111111-1111-4111-8111-111111111111"}
    return {"access_token":enc({"alg":"HS256","typ":"JWT"})+"."+enc(claims)+".dGVzdA","refresh_token":"fake-refresh-token","token_type":"bearer","expires_in":3600,"expires_at":int(time.time())+3600,"user":u}
class Mock(BaseHTTPRequestHandler):
 def reply(self,status,data):
    self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Access-Control-Allow-Origin","*");self.send_header("Access-Control-Allow-Headers","*");self.send_header("Access-Control-Allow-Methods","GET, POST, OPTIONS");self.end_headers();self.wfile.write(json.dumps(data).encode())
 def log_message(self,*a):pass
 def do_OPTIONS(self):self.reply(204,{})
 def do_POST(self):
    raw=self.rfile.read(int(self.headers.get("Content-Length",0)));body=json.loads(raw or "{}")
    if self.path.startswith("/auth/v1/token"):
      self.reply(200,session(body.get("email","tenant@example.com").split("@")[0]));return
    if self.path.startswith("/api/v1/auth/supabase/onboard"):
      self.reply(409,{"detail":"Account conflict. Use existing account linking."});return
    self.reply(200,{})
 def do_GET(self):
    role="tenant"
    try:role=decode(self.headers["Authorization"].split()[1])["email"].split("@")[0]
    except:pass
    if self.path.startswith("/auth/v1/user"):self.reply(200,identity(role))
    elif self.path.startswith("/api/v1/auth/me"):
      if role=="admin":self.reply(403,{"detail":"Administrator MFA required."})
      elif role=="legacy":self.reply(403,{"detail":"Application account linking required."})
      else:self.reply(200,{"id":"22222222-2222-4222-8222-222222222222","name":"Test User","email":role+"@example.com","phone":"+919876543210","role":role,"is_phone_verified":False,"preferred_lang":"en","created_at":"2026-12-17T00:00:00Z"})
    elif "/legal/version" in self.path:self.reply(200,{"version":"2026-12-17.1"})
    elif "/legal/consent" in self.path:self.reply(200,{"accepted":True,"version":"2026-12-17.1"})
    elif "/properties" in self.path:self.reply(200,{"items":[],"total":0,"page":1,"page_size":12,"total_pages":0})
    else:self.reply(200,[])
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
    browser.close()
    print("ROLE RESULTS",5-fail,"passed",fail,"failed",flush=True)

    raise SystemExit(bool(fail))
