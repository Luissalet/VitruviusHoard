const roles = {
  "--vt-primary": ["Principal", "Primary"],
  "--vt-on-primary": ["Texto sobre el principal", "Text on primary"],
  "--vt-bg": ["Fondo", "Background"],
  "--vt-panel": ["Panel", "Panel"],
  "--vt-fg": ["Texto", "Text"],
  "--vt-muted": ["Texto secundario", "Muted text"],
  "--vt-line": ["Línea", "Line"],
  "--vt-soft": ["Fondo suave", "Soft background"],
};

export function colorName(name, es) {
  return roles[name]?.[es ? 0 : 1] || name.replace(/^--/, "").replace(/[-_]+/g, " ");
}

export function originalSwatches(tokens) {
  const colors = tokens?.colors || Object.keys(roles).map(name => tokens?.[name]);
  return Array.isArray(colors) ? [...new Set(colors.filter(c => /^#[0-9a-f]{6}$/i.test(c)))].slice(0, 6) : [];
}
