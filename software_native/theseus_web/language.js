// This screen is written in Spanish. In English each text is said as it reaches the page, and the side is the one of the other screens.
import { OPERATIONS } from "./english-operations.js";
import { PARTS, WHOLE } from "./english.js";
import { frame } from "/workbench/frame.js";

const shell = frame({ current: "/theseus/", words: { es: {}, en: {} }, onLang: () => location.reload() });
const flat = (text) => text.replace(/\s+/g, " ").trim();
// Longest first, so that a short piece does not cut a longer one. " de " only joins two numbers: 497 de 497 bytes.
const pieces = Object.keys(PARTS).filter((piece) => piece !== " de ").sort((a, b) => b.length - a.length);

export function english(text) {
  const said = flat(text);
  if (!/\p{L}{2}/u.test(said)) return text;
  const whole = WHOLE[said] || OPERATIONS[said];
  if (whole) return text.replace(text.trim(), () => whole);
  let out = text.replace(/(\d) de (\d)/g, "$1 of $2");
  for (const piece of pieces) if (out.includes(piece)) out = out.replace(piece, () => PARTS[piece]);
  return out;
}

const WRITTEN = ["placeholder", "aria-label", "title"];
const theirs = (node) => node.parentElement?.closest("pre, code, textarea, script, style, .hoard-copilot, [translate=no]");
function say(node) {
  if (node.nodeType === Node.TEXT_NODE) {
    if (theirs(node)) return;
    const now = english(node.nodeValue);
    if (now !== node.nodeValue) node.nodeValue = now;
    return;
  }
  if (node.nodeType !== Node.ELEMENT_NODE) return;
  for (const one of [node, ...node.querySelectorAll("[placeholder], [aria-label], [title]")]) for (const name of WRITTEN) {
    const value = one.getAttribute(name), now = value && english(value);
    if (now && now !== value) one.setAttribute(name, now);
  }
  const walk = document.createTreeWalker(node, NodeFilter.SHOW_TEXT), texts = [];
  while (walk.nextNode()) texts.push(walk.currentNode);
  texts.forEach(say);
}

if (shell.lang === "en") {
  document.title = "Reverse engineering";
  say(document.body);
  new MutationObserver((changes) => {
    for (const change of changes) {
      if (change.type === "childList") change.addedNodes.forEach(say);
      else say(change.target);
    }
  }).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: WRITTEN });
}
