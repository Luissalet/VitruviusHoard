// What the kinds, the questions and the checks of a diagram are called on screen. The server speaks English.
const TYPES = {
  flowchart: ["Flujo", "Flowchart", "Pasos y decisiones en orden. Hasta unos 25 nodos; divide los más grandes."],
  architecture: ["Arquitectura", "Architecture", "Componentes por zona (cliente, servidor, datos) y las llamadas entre ellos."],
  state: ["Estados", "States", "Estados y los sucesos que llevan de uno a otro."],
  er: ["Entidades", "Entities", "Entidades con sus columnas clave y sus relaciones."],
  swimlane: ["Calles", "Swimlanes", "Un proceso en el que cada paso es de alguien; las calles son grupos."],
  sequence: ["Secuencia", "Sequence", "Mensajes entre participantes, de arriba abajo."],
  timeline: ["Cronología", "Timeline", "Sucesos con fecha en un solo eje."],
  gantt: ["Calendario", "Gantt", "Tareas como barras en el tiempo, agrupadas si quieres."],
  isometric: ["Objeto isométrico", "Isometric object", "Una idea explicada como un objeto que funciona, dibujado como figura técnica."],
};
const QUESTIONS = {
  process: "Cómo se hace algo, paso a paso y con decisiones", structure: "Qué partes tiene un sistema y cómo se conectan", interaction: "Quién habla con quién y en qué orden",
  lifecycle: "En qué estados puede estar algo y qué lo mueve", data: "Qué entidades hay y cómo se relacionan", responsibility: "Quién hace cada paso", chronology: "Qué pasó y cuándo",
  schedule: "Qué se hace, cuándo y durante cuánto", mechanism: "Cómo funciona, como un objeto que podrías construir",
};
const CHECKS = {
  contrast_light: ["Contraste en claro", "Contrast in light"], contrast_dark: ["Contraste en oscuro", "Contrast in dark"], bars_visible: ["Todas las barras se ven", "Every bar can be seen"],
  inside_canvas: ["Todo cabe en la hoja", "Everything fits on the sheet"], no_overlap: ["Las cajas no se pisan", "Boxes do not overlap"], edges_clear_of_boxes: ["Ninguna línea cruza una caja ajena", "No line crosses another box"],
  labels_fit: ["Los textos caben en su caja", "Labels fit their box"], groups_hold_only_members: ["Cada grupo encierra solo lo suyo", "Each group holds only its own"], edge_labels_clear: ["Los rótulos de las líneas quedan libres", "Line labels stay clear"],
  edge_off_lane_borders: ["Ninguna línea va por el borde de una calle", "No line runs along a lane border"], one_lit: ["Una sola pieza iluminada", "One part is lit"], no_interpenetration: ["Las piezas no se atraviesan", "Parts do not run into each other"],
  depth_order: ["Lo de delante tapa lo de detrás", "What is in front hides what is behind"], label_size: ["Los rótulos se leen", "Labels are large enough"], label_fits: ["Cada rótulo cabe en su cara", "Each label fits its face"],
  label_contrast_light: ["Contraste de los rótulos en claro", "Label contrast in light"], label_contrast_dark: ["Contraste de los rótulos en oscuro", "Label contrast in dark"], frame_text_fit: ["El texto del marco cabe", "The text of the frame fits"],
  line_ends: ["Las líneas acaban donde deben", "Lines end where they should"],
};
const at = (lang) => (lang === "en" ? 1 : 0);
export const typeName = (type, lang) => TYPES[type]?.[at(lang)] || type;
export const typeUse = (type, use, lang) => (lang === "en" ? use : TYPES[type]?.[2] || use);
export const question = (pattern, text, lang) => (lang === "en" ? text : QUESTIONS[pattern] || text);
export const checkName = (check, lang) => CHECKS[check.id]?.[at(lang)] || check.detail || check.id;
