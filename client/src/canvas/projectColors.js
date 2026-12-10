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

const palette = {
  accent: ["Acento", "Accent"], amber: ["Ámbar", "Amber"], blue: ["Azul", "Blue"],
  brand: ["Marca", "Brand"], danger: ["Alerta", "Danger"], green: ["Verde", "Green"],
  ink: ["Tinta", "Ink"], neutral: ["Neutro", "Neutral"], orange: ["Naranja", "Orange"],
  paper: ["Papel", "Paper"], pink: ["Rosa", "Pink"], primary: ["Principal", "Primary"],
  purple: ["Violeta", "Purple"], red: ["Rojo", "Red"], secondary: ["Secundario", "Secondary"],
  surface: ["Superficie", "Surface"], teal: ["Verde azulado", "Teal"], yellow: ["Amarillo", "Yellow"],
};

export function colorName(name, es) {
  const language = es ? 0 : 1;
  if (Object.hasOwn(roles, name)) return roles[name][language];
  const parts = name.replace(/^--/, "").split(/[-_]+/);
  if (["bs", "vt", "color"].includes(parts[0]) && parts.length > 1) parts.shift();
  const base = parts.shift();
  const label = Object.hasOwn(palette, base) ? palette[base][language] : base.charAt(0).toUpperCase() + base.slice(1);
  const suffix = parts.join(" ");
  if (!suffix || suffix === "base") return label;
  if (/^\d{2,3}$/.test(suffix)) {
    const tone = Number(suffix);
    if (tone < 200) return es ? label + " claro" : "Light " + label.toLowerCase();
    if (tone > 600) return es ? label + " oscuro" : "Dark " + label.toLowerCase();
  }
  return label + " " + suffix;
}

export function originalSwatches(tokens) {
  const colors = tokens?.colors || Object.keys(roles).map(name => tokens?.[name]);
  return Array.isArray(colors) ? [...new Set(colors.filter(c => /^#[0-9a-f]{6}$/i.test(c)))].slice(0, 6) : [];
}
