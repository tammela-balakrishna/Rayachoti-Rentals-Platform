const assert = require("node:assert/strict"), fs = require("node:fs"), ts = require("typescript"), path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "../src/lib/rental-images.ts"), "utf8");
const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
const mod = { exports: {} }; new Function("module", "exports", code)(mod, mod.exports);
const { rentalImageUrl, rentalImageSrcSet } = mod.exports;
const url = "https://res.cloudinary.com/demo/image/upload/v123/properties/photo.jpg";
assert.equal(rentalImageUrl(url, 480), "https://res.cloudinary.com/demo/image/upload/c_limit,w_480,f_auto,q_auto/v123/properties/photo.jpg");
assert.equal(rentalImageSrcSet(url, [480, 960]), rentalImageUrl(url, 480) + " 480w, " + rentalImageUrl(url, 960) + " 960w");
for (const fallback of [
  "/uploads/photo.jpg", "https://other.example/image/upload/v123/photo.jpg",
  "https://res.cloudinary.com.evil.test/demo/image/upload/v123/photo.jpg",
  "https://res.cloudinary.com/demo/image/upload/s--signature--/v123/photo.jpg",
  "https://res.cloudinary.com/demo/image/upload/w_300/v123/photo.jpg",
  url + "?token=example", "https://res.cloudinary.com/demo/video/upload/v123/photo.jpg",
]) {
  assert.equal(rentalImageUrl(fallback, 480), fallback);
  assert.equal(rentalImageSrcSet(fallback, [480, 960]), undefined);
}
console.log("Rental image URL policy: 9 passed");
