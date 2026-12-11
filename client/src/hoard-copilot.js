// Hooks the shared Faustus copilot launcher into this app: it merges context() into every turn and calls
// onTurnEnd() when an agent turn finishes. Domain knowledge only; the server supplies the panel module.
import { api } from "./api.js";
import { CONTEXT_REQUEST, REFRESH_EVENT, buildContext } from "./copilot-core.js";
import { captureViewFields } from "./copilot-view.js";

const ask = (detail) => window.dispatchEvent(new CustomEvent(CONTEXT_REQUEST, { detail }));

window.hoardCopilot = {
  async context() {
    try {
      const formValues = captureViewFields(window.document);
      const ctx = await buildContext({ api, ask });
      ctx.view = { ...(ctx.view || {}), form_values: formValues };
      // Keep the changed form fields alongside the other current workspace values.
      if (ctx.editor) {
        ctx.view = { ...(ctx.view || {}), editor: ctx.editor };
        delete ctx.editor;
      }
      return ctx;
    } catch {
      return {};
    }
  },
  // The agent may have changed renders, design systems, diagrams, references, sources or motion compositions:
  // let the mounted views reload in place.
  onTurnEnd() {
    window.dispatchEvent(new Event(REFRESH_EVENT));
  },
};

// Declare the shared launcher in the built page so the mounted module can
// serve its HTML unchanged. The relay is optional when copilot is disabled.
const launcher = document.documentElement.dataset.copilotLauncher;
if (launcher) import(/* @vite-ignore */ launcher).catch(() => {});
