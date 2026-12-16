import { useSyncExternalStore } from "react";

/** Follow a CSS media query. */
export function useMedia(query) {
  return useSyncExternalStore((changed) => {
    const media = window.matchMedia(query);
    media.addEventListener("change", changed);
    return () => media.removeEventListener("change", changed);
  }, () => window.matchMedia(query).matches);
}
