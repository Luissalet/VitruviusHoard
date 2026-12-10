import assert from "node:assert/strict";
import { test } from "node:test";
import { initialLanguage, storeLanguage } from "../../vitruvius_hoard/software/web/language.js";

test("the workbench and canvas use the first supported language until a person chooses another", () => {
  const saved = new Map();
  const storage = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  const browser = Object.getOwnPropertyDescriptor(globalThis, "navigator");
  try {
    Object.defineProperty(globalThis, "localStorage", { configurable: true, value: {
      getItem: (key) => saved.get(key), setItem: (key, value) => saved.set(key, value),
    } });
    Object.defineProperty(globalThis, "navigator", { configurable: true, value: {
      language: "fr-FR", languages: ["fr-FR", "es-MX", "en-GB"],
    } });
    assert.equal(initialLanguage(), "es");
    saved.set("vitruvius.software.lang", "en");
    assert.equal(initialLanguage(), "en");
    storeLanguage("es");
    assert.equal(initialLanguage("vitruvius.software.lang"), "es");
    assert.equal(saved.get("vitruvius-lang"), "es");
  } finally {
    if (browser) Object.defineProperty(globalThis, "navigator", browser);
    else delete globalThis.navigator;
    if (storage) Object.defineProperty(globalThis, "localStorage", storage);
    else delete globalThis.localStorage;
  }
});
