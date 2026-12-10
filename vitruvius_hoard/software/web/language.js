const preferenceKeys = ["vitruvius-lang", "vitruvius.software.lang"];

export function initialLanguage(preferredKey = preferenceKeys[0]) {
  try {
    for (const key of [preferredKey, ...preferenceKeys.filter((item) => item !== preferredKey)]) {
      const language = localStorage.getItem(key);
      if (language === "es" || language === "en") return language;
    }
  } catch {
    // Embedded pages may not have access to local storage.
  }
  for (const locale of [...(navigator.languages || []), navigator.language]) {
    const language = locale?.toLowerCase().split(/[-_]/)[0];
    if (language === "es" || language === "en") return language;
  }
  return "es";
}

export function storeLanguage(language) {
  try {
    for (const key of preferenceKeys) localStorage.setItem(key, language);
  } catch {
    // The active page still uses the explicit choice for this visit.
  }
}
