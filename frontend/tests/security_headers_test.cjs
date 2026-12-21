const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path"), ts = require("typescript");
const root = path.join(__dirname, "..");
const config = fs.readFileSync(path.join(root, "next.config.ts"), "utf8");
const source = fs.readFileSync(path.join(root, "src/lib/security-headers.ts"), "utf8");
const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
const mod = { exports: {} }; new Function("module", "exports", code)(mod, mod.exports);
const { buildRentalCspReportOnly: build } = mod.exports;
assert.match(config, /Content-Security-Policy-Report-Only/);
assert.match(config, /key:\s*["']Content-Security-Policy["']/);
assert.match(config, /X-Frame-Options/);
const policy = build("https://example.lambda-url.ap-south-1.on.aws/api", "https://example.supabase.co/auth/v1");
const directives = Object.fromEntries(policy.split("; ").map(value => {
  const [name, ...sources] = value.split(" "); return [name, sources];
}));
assert.deepEqual(directives["frame-ancestors"], ["'none'"]);
assert.deepEqual(directives["object-src"], ["'none'"]);
assert.deepEqual(directives["default-src"], ["'self'"]);
assert.ok(directives["script-src"].includes("https://checkout.razorpay.com"));
assert.ok(directives["script-src"].every(value => !value.includes("*") && value !== "'unsafe-eval'"));
for (const url of ["https://example.lambda-url.ap-south-1.on.aws", "https://example.supabase.co", "wss://example.supabase.co"]) {
  assert.ok(directives["connect-src"].includes(url), url);
}
assert.ok(build("http://localhost:8000", "http://127.0.0.1:54321").includes("ws://127.0.0.1:54321"));
for (const invalid of ["javascript:alert(1)", "http://evil.test", "https://evil.test; script-src *", "https://user:pass@evil.test", "https://*.evil.test"]) {
  assert.ok(!build(invalid, invalid).includes("evil.test"));
}
assert.equal(mod.exports.enforcedRentalCsp(undefined), "base-uri 'self'; object-src 'none'; frame-ancestors 'none'");
assert.equal(mod.exports.enforcedRentalCsp("full", policy), policy);
assert.equal(mod.exports.enforcedRentalCsp("unexpected"), mod.exports.RENTAL_CSP_BASELINE);
console.log("Security header configuration checks passed");
