// «Family links»: the family's shared script, served by the design module at /design/api/family/uri-links.js, turns
// every hoard://app/type/id written in a text into a compact link «app · title» that opens the exact place in the app
// that owns it (resolved and opened through this module's /design/api/family/open, which relays to the hub). Loaded
// once, on demand: without the route (an older server) the text stays as it is.
export const LINKS_SCRIPT = "/design/api/family/uri-links.js";
export const LINKS_ENDPOINT = "/design/api/family/open";
const scripts = new Map();

export function loadFamilyLinks(script = LINKS_SCRIPT) {
  if (typeof window === "undefined") return Promise.resolve(null);
  if (!scripts.has(script)) {
    const loading = import(/* @vite-ignore */ script)
      .then((mod) => (mod && typeof mod.enhance === "function" ? mod : null))
      .catch(() => { scripts.delete(script); return null; });
    scripts.set(script, loading);
  }
  return scripts.get(script);
}

/** Link the hoard:// addresses under `element` (and whatever is added to it later). */
export function enhanceFamilyLinks(element, lang, endpoint = LINKS_ENDPOINT) {
  if (!element) return;
  const script = endpoint === LINKS_ENDPOINT ? LINKS_SCRIPT : new URL("uri-links.js", new URL(endpoint, location.origin)).pathname;
  loadFamilyLinks(script).then((links) => {
    if (!links || !element.isConnected) return;
    try { links.enhance(element, { endpoint, lang: lang === "en" ? "en" : "es" }); } catch { /* text stays */ }
  });
}
