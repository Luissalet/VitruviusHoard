import React, { useEffect, useRef } from "react";
import { LINKS_ENDPOINT, loadFamilyLinks } from "../familyLinks.js";

const SCRIPT = "/design/api/family/related.js";
let loading;

export const relatedEndpoint = (projectId) => "/design/api/app-projects/" + encodeURIComponent(projectId) + "/related";

export default function FamilyRelated({ uri, title, endpoint, lang, revision, inactive = false }) {
  const panel = useRef(null);
  useEffect(() => {
    const element = panel.current;
    if (!element) return;
    if (!window.customElements.get("hoard-related")) {
      loading ||= import(/* @vite-ignore */ SCRIPT).catch(() => { loading = null; });
    }
    const open = async (event) => {
      const link = event.composedPath().find((node) => node instanceof HTMLAnchorElement && node.dataset.uri);
      if (!link || (event.type === "auxclick" && event.button !== 1)) return;
      event.preventDefault();
      event.stopPropagation();
      link.setAttribute("data-hoard-uri", link.dataset.uri);
      if (link.dataset.locator) link.setAttribute("data-hoard-locator", link.dataset.locator);
      const links = await loadFamilyLinks();
      if (!links || !link.isConnected) return;
      const handle = links.enhance(element, { endpoint: LINKS_ENDPOINT, lang, describe: false });
      await handle.open(link, { tab: event.ctrlKey || event.metaKey || event.button === 1 });
    };
    element.addEventListener("click", open, true);
    element.addEventListener("auxclick", open, true);
    return () => {
      element.removeEventListener("click", open, true);
      element.removeEventListener("auxclick", open, true);
    };
  }, [lang, uri, title, revision, inactive]);

  if (!uri || !title || inactive) return null;
  return (
    <div className="min-w-0 pb-[72px]" data-testid="family-related">
      <hoard-related key={revision} ref={panel} uri={uri} item-title={title} endpoint={endpoint} lang={lang} limit="6" />
    </div>
  );
}
