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
