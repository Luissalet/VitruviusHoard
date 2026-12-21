import { request } from "../api.js";

const at = (id, path = "") => `/design/api/app-projects/${encodeURIComponent(id)}/site${path}`;

async function upload(url, fields) {
  const body = new FormData();
  for (const [name, value] of Object.entries(fields)) if (value !== undefined && value !== null) body.append(name, value);
  const response = await fetch(new URL(url, window.location.origin), { method: "POST", body });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || (typeof data.detail === "string" ? data.detail : "") || `Error ${response.status}`);
  return data;
}

export const siteApi = {
  read: (id) => request("GET", at(id)),
  change: (id, kind, body) => request("POST", at(id, "/" + kind), { body }),
  records: (id, collection, params) => request("GET", at(id, "/content/" + encodeURIComponent(collection)), { params }),
  tables: (id, params) => request("GET", at(id, "/tables"), { params }),
  readTable: (id, file, sheet, lang) => upload(at(id, "/table"), { file, sheet, lang }),
  keepPicture: (id, file, lang) => upload(at(id, "/media"), { file, lang }),
  /** A picture of the project outside its preview: tables and lists show it from here. */
  picture: (id, src) => src?.startsWith("/assets/media/") ? at(id, "/media/" + encodeURIComponent(src.slice(14))) : src,
  output: (id) => request("GET", at(id, "/output")),
  write: (id, body) => request("POST", at(id, "/output"), { body }),
  deliver: (id, body) => request("POST", at(id, "/deliver"), { body }),
};
