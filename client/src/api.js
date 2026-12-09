// Thin fetch wrapper: JSON in/out, `{ error }` bodies become exceptions.
async function request(method, path, { params, body } = {}) {
  const url = new URL(path.startsWith("/api/") ? "/design" + path : path, window.location.origin);
  for (const [key, value] of Object.entries(params || {})) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, value);
  }
  const response = await fetch(url, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { error: text };
  }
  if (!response.ok) throw Object.assign(
    new Error((data && (data.error || (typeof data.detail === "string" && data.detail))) || `Error ${response.status}`),
    { status: response.status, code: data?.code, issues: data?.issues },
  );
  if (data?.download_url?.startsWith('/api/')) data.download_url='/design'+data.download_url;
  if (path.startsWith('/design/api/diagrams') && data?.files) data.files=Object.fromEntries(Object.entries(data.files).map(([k,v])=>[k,typeof v==='string'&&v.startsWith('/api/')?'/design'+v:v]));
  return data;
}

export const api = {
  health: () => request("GET", "/design/api/health"),
  siteAudit: (body) => request("POST", "/design/api/site-audit", { body }),
  siteAuditReports: (params) => request("GET", "/design/api/site-audit/reports", { params }),
  siteAuditReport: (id) => request("GET", `/design/api/site-audit/reports/${id}`),
  markAudit: (body) => request("POST", "/design/api/marks/audit", { body }),
  markSheet: (body) => request("POST", "/design/api/marks/sheet", { body }),
  marks: (params) => request("GET", "/design/api/marks", { params }),
  mark: (id) => request("GET", `/design/api/marks/${id}`),
  studies: () => request("GET", "/design/api/design-alternatives"),
  study: (id) => request("GET", `/design/api/design-alternatives/${encodeURIComponent(id)}`),
  studyAnalyze: (id, body) => request("POST", `/design/api/design-alternatives/${encodeURIComponent(id)}/analyze`, { body }),
  instruments: () => request("GET", "/design/api/instruments"),
  instrumentExplain: (id, body) => request("POST", `/design/api/instruments/${encodeURIComponent(id)}/explain`, { body }),
  instrumentCheck: (id, body) => request("POST", `/design/api/instruments/${encodeURIComponent(id)}/check`, { body }),
  protocolExamples: () => request("GET", "/design/api/protocols/examples"),
  protocolExample: (id) => request("GET", `/design/api/protocols/examples/${id}`),
  protocolCheck: (body) => request("POST", "/design/api/protocols/check", { body }),
  protocolReplay: (body) => request("POST", "/design/api/protocols/replay", { body }),
  protocolTest: async (body) => {
    const r = await fetch(new URL("/design/api/protocols/test.py", window.location.origin), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.error || `Error ${r.status}`); }
    return r.blob();
  },
  memorySearch: (query) => request("GET", "/api/family/memory", { params: { query } }),
  status: () => request("GET", "/design/api/status"),
  parityList: (limit) => request("GET", "/design/api/parity", { params: { limit } }),
  parity: (id) => request("GET", `/design/api/parity/${encodeURIComponent(id)}`),
  parityCreate: (body) => request("POST", "/design/api/parity", { body }),
  parityDelete: (id) => request("DELETE", `/design/api/parity/${encodeURIComponent(id)}`),
  remakeList: (limit) => request("GET", "/design/api/remake", { params: { limit } }),
  remake: (id) => request("GET", `/design/api/remake/${encodeURIComponent(id)}`),
  remakeStart: (body) => request("POST", "/design/api/remake", { body }),
  remakeContinue: (id, body) => request("POST", `/design/api/remake/${encodeURIComponent(id)}/continue`, { body: { id, ...body } }),
  remakeStop: (id) => request("POST", `/design/api/remake/${encodeURIComponent(id)}/stop`),
  remakeDelete: (id) => request("DELETE", `/design/api/remake/${encodeURIComponent(id)}`),
  remakeCode: (id, path) => request("GET", `/design/api/remake/${encodeURIComponent(id)}/code`, { params: { path } }),
  remakeFidelity: (id, round) => request("GET", `/design/api/remake/${encodeURIComponent(id)}/fidelity`, { params: { round } }),
  benchmarkCatalog: () => request("GET", "/api/benchmarks/catalog"),
  benchmarkList: () => request("GET", "/api/benchmarks/runs"),
  benchmarkGet: (id) => request("GET", `/api/benchmarks/runs/${encodeURIComponent(id)}`),
  benchmarkStart: (body) => request("POST", "/api/benchmarks/runs", { body }),
  benchmarkStop: (id) => request("POST", `/api/benchmarks/runs/${encodeURIComponent(id)}/stop`),
  benchmarkResume: (id) => request("POST", `/api/benchmarks/runs/${encodeURIComponent(id)}/resume`),
  benchmarkCompare: (before, after) => request("POST", "/api/benchmarks/compare", { body: { before, after } }),

  librarySearch: (params) => request("GET", "/design/api/library/search", { params }),
  libraryItem: (kind, id) => request("GET", "/design/api/library/item", { params: { kind, id } }),
  openUri: (uri, locator) => request("GET", "/design/api/open", { params: { uri, locator } }),
  embeddings: () => request("GET", "/design/api/library/embeddings"),
  embeddingsBuild: () => request("POST", "/design/api/library/embeddings", { body: {} }),
  libraryBrief: (body) => request("POST", "/design/api/library/brief", { body }),
  libraryRules: (params) => request("GET", "/design/api/library/rules", { params }),

  catalogStyles: (limit) => request("GET", "/design/api/catalog/styles", { params: { limit } }),
  catalogPalettes: (limit) => request("GET", "/design/api/catalog/palettes", { params: { limit } }),
  catalogFonts: (limit) => request("GET", "/design/api/catalog/fonts", { params: { limit } }),

  sources: () => request("GET", "/design/api/sources"),
  sourceAdd: (body) => request("POST", "/design/api/sources", { body }),
  sourceIngest: (id) => request("POST", `/design/api/sources/${encodeURIComponent(id)}/ingest`),

  renders: (limit) => request("GET", "/design/api/renders", { params: { limit } }),
  renderCreate: (body) => request("POST", "/design/api/renders", { body }),
  render: (id) => request("GET", `/design/api/renders/${encodeURIComponent(id)}`),
  renderFileUrl: (id, name) => `/design/api/renders/${encodeURIComponent(id)}/files/${name}`,
  renderCritique: (id, body) => request("POST", `/design/api/renders/${encodeURIComponent(id)}/critique`, { body }),
  lint: (body) => request("POST", "/design/api/lint", { body }),
  assay: (body) => request("POST", "/design/api/page-check", { body }),
  rules: (params) => request("GET", "/design/api/rules", { params }),
  rule: (id) => request("GET", `/design/api/rules/${id}`),
  themes: (params) => request("GET", "/design/api/themes", { params }),
  themesMemory: (limit) => request("GET", "/design/api/themes/memory", { params: { limit } }),
  themesDeal: (body) => request("POST", "/design/api/themes/deal", { body }),
  themesCheck: (body) => request("POST", "/design/api/themes/check", { body }),
  keptList: (limit) => request("GET", "/design/api/kept", { params: { limit } }),
  renderCompare: (body) => request("POST", "/design/api/renders/compare", { body }),
  slopAudit: (body) => request("POST", "/design/api/slop-audit", { body }),
  slopAuditGet: (renderId, lang) => request("GET", `/design/api/slop-audit/${encodeURIComponent(renderId)}`, { params: { lang } }),
  directionBrief: (body) => request("POST", "/design/api/direction-brief", { body }),
  presets: (params) => request("GET", "/design/api/presets", { params }),
  presetGet: (name) => request("GET", `/design/api/presets/${encodeURIComponent(name)}`),
  presetsPick: (body) => request("POST", "/design/api/presets/pick", { body }),
  presetApply: (body) => request("POST", "/design/api/presets/apply", { body }),
  registryItemUrl: (name) => `/design/api/design/registry/${encodeURIComponent(name)}.json`,
  figmaImport: (body) => request("POST", "/design/api/figma/import", { body }),
  figmaImports: (limit) => request("GET", "/design/api/figma/imports", { params: { limit } }),
  figmaFileUrl: (id, name) => `/design/api/figma/imports/${encodeURIComponent(id)}/${name}`,

  tokensList: (limit) => request("GET", "/design/api/tokens", { params: { limit } }),
  tokensCreate: (body) => request("POST", "/design/api/tokens", { body }),
  tokensGet: (id) => request("GET", `/design/api/tokens/${encodeURIComponent(id)}`),
  tokensDelete: (id) => request("DELETE", `/design/api/tokens/${encodeURIComponent(id)}`),
  tokensExportUrl: (id, format) => `/design/api/tokens/${encodeURIComponent(id)}/export?format=${format}`,
  tokensExport: (id, format) => request("GET", `/design/api/tokens/${encodeURIComponent(id)}/export`, { params: { format } }),
  tokensPreview: (id, body) => request("POST", `/design/api/tokens/${encodeURIComponent(id)}/preview`, { body }),
  tokensPlaygroundUrl: (id, dark) => `/design/api/tokens/${encodeURIComponent(id)}/playground?dark=${dark ? "true" : "false"}`,

  diagramTypes: (params) => request("GET", "/design/api/diagrams/types", { params }),
  diagrams: (limit) => request("GET", "/design/api/diagrams", { params: { limit } }),
  diagram: (id) => request("GET", `/design/api/diagrams/${encodeURIComponent(id)}`),
  diagramRender: (body) => request("POST", "/design/api/diagrams", { body }),
  diagramDelete: (id) => request("DELETE", `/design/api/diagrams/${encodeURIComponent(id)}`),
  diagramSvgUrl: (id, mode) => `/design/api/diagrams/${encodeURIComponent(id)}/${mode}.svg`,
  diagramBrands: () => request("GET", "/design/api/diagrams/brands"),
  diagramBrandOnboard: (body) => request("POST", "/design/api/diagrams/brands", { body }),
  diagramDocuments: () => request("GET", "/design/api/diagrams/documents"),
  diagramStyles: () => request("GET", "/design/api/diagrams/styles"),
  diagramStyleSave: (body) => request("POST", "/design/api/diagrams/styles", { body }),
  diagramStyleRemove: (id, base_revision) => request("POST", "/design/api/diagrams/styles/remove", { body: { id, base_revision } }),
  diagramDocument: (id, revision) => request("GET", `/design/api/diagrams/documents/${encodeURIComponent(id)}`, { params: { revision } }),
  diagramDocumentSave: (body) => request("POST", "/design/api/diagrams/documents", { body }),
  diagramDocumentUndo: (id, revision) => request("POST", `/design/api/diagrams/documents/${encodeURIComponent(id)}/undo`, { body: { id, revision } }),
  diagramDocumentHistory: (id) => request("GET", `/design/api/diagrams/documents/${encodeURIComponent(id)}/history`),
  diagramDocumentCompare: (id, before_revision) => request("GET", `/design/api/diagrams/documents/${encodeURIComponent(id)}/compare`, { params: { before_revision } }),
  diagramDocumentPreview: (content, state_id = '') => request("POST", "/design/api/diagrams/documents/preview", { body: { content, state_id: state_id || null } }),
  diagramDocumentImport: (source, format = "auto") => request("POST", "/design/api/diagrams/documents/import", { body: { source, format } }),
  diagramDocumentExport: (id, format, revision, mode = "light", pageId = "") => `/design/api/diagrams/documents/${encodeURIComponent(id)}/export.${format}?revision=${revision}&mode=${mode}${pageId ? `&page_id=${encodeURIComponent(pageId)}` : ''}`,
  diagramDocumentSource: (id, revision) => `/design/api/diagrams/documents/${encodeURIComponent(id)}/source.json?revision=${revision}`,
  diagramDocumentViewer: (id, revision) => `/design/api/diagrams/documents/${encodeURIComponent(id)}/viewer?revision=${revision}`,

  appTemplates: () => request("GET", "/design/api/app-projects/templates"),
  appProjects: (archived = false) => request("GET", "/design/api/app-projects", { params: { archived: archived || undefined } }),
  appProject: (id, revision) => request("GET", `/design/api/app-projects/${encodeURIComponent(id)}`, { params: { revision } }),
  appProjectCompare: (id, params) => request("GET", `/design/api/app-projects/${encodeURIComponent(id)}/compare`, { params }),
  appProjectVariant: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/variants`, { body }),
  publishProjectMemory: (id) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/publish`),
  appProjectCreate: (body, uiLang) => request("POST", "/design/api/app-projects", { body, params: { ui_lang: uiLang } }),
  appProjectArchive: (id, body) => request("POST", "/design/api/app-projects/" + encodeURIComponent(id) + "/archive", { body }),
  appProjectDelete: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/delete`, { body }),
  appProjectUpdate: (id, body, uiLang) => request("PUT", `/design/api/app-projects/${encodeURIComponent(id)}`, { body, params: { ui_lang: uiLang } }),
  appProjectUndoChange: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/undo-change`, { body }),
  appProjectUndo: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/undo`, { body }),
  appProjectPreview: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/preview`, { body }),
  appProjectExport: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/export`, { body }),
  appProjectCritiqueLoop: (id, lang) => request("GET", `/design/api/app-projects/${encodeURIComponent(id)}/critique-loop`, { params: { lang } }),
  appProjectCritiqueRound: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/critique-loop/round`, { body }),
  appProjectCritiqueUndo: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/critique-loop/undo`, { body }),
  appProjectRender: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/render`, { body }),
  appProjectSelection: (id) => request("GET", `/design/api/app-projects/${encodeURIComponent(id)}/selection`),
  appProjectComments: (id, status = "all") => request("GET", `/design/api/app-projects/${encodeURIComponent(id)}/comments`, { params: { status } }),
  appProjectCommentAdd: (id, body) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/comments`, { body }),
  appProjectCommentAnchors: (id, body) => request("PUT", `/design/api/app-projects/${encodeURIComponent(id)}/comments/anchors`, { body }),
  appProjectCommentStep: (id, commentId, step, body = {}) => request("POST", `/design/api/app-projects/${encodeURIComponent(id)}/comments/${encodeURIComponent(commentId)}/${step}`, { body }),
  referenceCollections: () => request("GET", "/design/api/reference-collections"),
  referenceImportCollection: (body) => request("POST", "/design/api/reference-collections/import", { body }),
  designPatterns: () => request("GET", "/design/api/design-patterns"),
  designPattern: (body) => request("POST", "/design/api/design-patterns/generate", { body }),
  galleries: (params) => request("GET", "/design/api/galleries", { params }),
  galleriesIngest: (body) => request("POST", "/design/api/galleries/ingest", { body }),
  references: (params) => request("GET", "/design/api/references", { params }),
  referenceAdd: (body) => request("POST", "/design/api/references", { body }),
  reference: (id) => request("GET", `/design/api/references/${encodeURIComponent(id)}`),
  referenceDelete: (id) => request("DELETE", `/design/api/references/${encodeURIComponent(id)}`),
  referenceFileUrl: (id, name) => `/design/api/references/${encodeURIComponent(id)}/files/${name}`,

  motions: () => request("GET", "/design/api/motions"),
  motion: (id) => request("GET", `/design/api/motions/${encodeURIComponent(id)}`),

  settings: () => request("GET", "/design/api/settings"),
  settingsUpdate: (body) => request("PUT", "/design/api/settings", { body }),
};
