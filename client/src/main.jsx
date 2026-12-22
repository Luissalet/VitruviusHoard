import "./hoard-theme.css"; // first: every sheet of this app is written over it
import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "./index.css";
import "./hoard-copilot.js";
import "./gestures.js";

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);

// PWA: register the service worker so the app can be installed on the phone
// home screen. Only over HTTPS (or localhost) and never breaks the app.
if (
  "serviceWorker" in navigator &&
  (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")
) {
  try {
    window.addEventListener("load", () => {
      // The worker lives under the app base (/design/ when fused with the other modules).
      navigator.serviceWorker.register(import.meta.env.BASE_URL + "sw.js").catch(() => {});
    });
  } catch {
    // PWA install is optional; never block the app on it.
  }
}
