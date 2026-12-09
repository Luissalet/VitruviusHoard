import React, { useEffect } from "react";

// «Related across the family»: the family's shared <hoard-related> element, served by the design module at
// /design/api/family/related.js. The element only names the project on screen; the server builds the question from
// the project's name and description (never its files) and fixes the scope. Loaded once, on demand: without the
// route (an older server) the element stays an empty tag.
const SCRIPT = "/design/api/family/related.js";
let loading = null;

export function loadRelatedElement() {
  if (typeof window === "undefined" || !window.customElements || window.customElements.get("hoard-related")) return;
  if (!loading) loading = import(/* @vite-ignore */ SCRIPT).catch(() => { loading = null; });
}

export const relatedEndpoint = (projectId) => `/design/api/app-projects/${encodeURIComponent(projectId)}/related`;

/** What the other apps know about one design project. The element does not follow attribute changes while it is
 * off the page and keeps no list per item, so the key remounts it whenever the project changes. */
export default function FamilyRelated({ projectId, lang, limit = 6 }) {
  useEffect(loadRelatedElement, []);
  if (!projectId) return null;
  return (
    <div className="min-w-0" data-testid="project-related">
      <hoard-related
        key={projectId}
        uri={`hoard://vitruvius/project/${projectId}`}
        endpoint={relatedEndpoint(projectId)}
        lang={lang}
        limit={String(limit)}
      />
    </div>
  );
}
