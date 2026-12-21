/* Only public web app configuration is supplied in the registration URL.
   The Firebase SDK handles background notifications and HTTPS click links. */
const params = new URL(self.location.href).searchParams;
const config = {};
for (const key of ["apiKey", "projectId", "messagingSenderId", "appId"]) {
  config[key] = params.get(key);
}
if (Object.values(config).every(Boolean)) {
  importScripts("https://www.gstatic.com/firebasejs/11.10.0/firebase-app-compat.js");
  importScripts("https://www.gstatic.com/firebasejs/11.10.0/firebase-messaging-compat.js");
  firebase.initializeApp(config);
  firebase.messaging();
}

// Only a static informational document is cached. API, authentication,
// payment, property, and private dashboard responses are never cached.
const OFFLINE_CACHE = "rr-offline-v1";
self.addEventListener("install", event => {
  event.waitUntil(caches.open(OFFLINE_CACHE).then(cache => cache.add(new Request("/offline.html",{cache:"reload",credentials:"omit"}))).catch(()=>{}));
});
self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith("rr-offline-") && key !== OFFLINE_CACHE).map(key => caches.delete(key)))));
});
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || event.request.mode !== "navigate" || url.origin !== self.location.origin) return;
  if (!(url.pathname === "/" || url.pathname === "/affordability" || url.pathname.startsWith("/properties/") || url.pathname.startsWith("/rentals/rayachoti/"))) return;
  event.respondWith(fetch(event.request).catch(async () => (await (await caches.open(OFFLINE_CACHE)).match("/offline.html",{ignoreVary:true})) || Response.error()));
});
