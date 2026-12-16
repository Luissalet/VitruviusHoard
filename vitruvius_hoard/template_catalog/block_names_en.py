"""The names of the library blocks in English. A name is a family and, after each « · », what sets the block apart
(`block_names`), so translating its parts covers every combination. A part that is not here keeps its Spanish name."""

import re

FAMILIES = {
    "Secciones de portada": "Hero sections", "Funciones destacadas": "Feature grids", "Tarjetas de producto": "Product cards",
    "Testimonios": "Testimonials", "Llamadas a la acción": "Calls to action", "Precios": "Pricing", "Planes y precios": "Plans and pricing",
    "Equipo": "Team", "Estadísticas": "Stats", "Pie": "Footer", "Preguntas frecuentes": "FAQ", "Colecciones de productos": "Product collections",
    "Tarjetas de artículos": "Article cards", "Alta con contraseña": "Sign-up with password", "Código de inventario con máscara": "Masked stock code",
    "Tabla": "Table", "Tarjetas": "Cards", "Cabecera": "Header", "Barra inferior de navegación por vistas": "Bottom bar for views",
    "Panel inferior modal para elegir turno": "Modal bottom sheet to pick a shift", "Tabla de horarios con pie": "Timetable with footer",
    "Mapa esquemático con capas": "Schematic map with layers", "Selección de un fragmento de audio": "Audio clip selection",
    "Muestra gráfica que se puede ampliar": "Zoomable sample", "Carrusel automático con pausa": "Automatic carousel with pause",
    "Bandeja inferior": "Bottom tray", "Cronologías": "Timelines", "Listas de detalles": "Detail lists", "Avisos": "Alerts", "Botones": "Buttons",
    "Estados vacíos": "Empty states", "Multimedia": "Media", "Campos": "Fields", "Carga de archivos": "File upload", "Menú lateral": "Side menu",
    "Menú vertical": "Vertical menu", "Pestañas": "Tabs", "Secuencias de pasos": "Steps", "Selectores": "Selects", "Anuncios": "Announcements",
    "Menús desplegables": "Dropdown menus", "Notificaciones": "Notifications", "Paginación": "Pagination", "Ruta de navegación": "Breadcrumbs",
    "Acordeones": "Accordions", "Ventanas modales": "Modals", "Cabeceras de página": "Page headings", "Estructura de aplicación": "App shell",
    "Filtros": "Filters", "Aumento sincronizado de dos vistas": "Two views zoomed together", "Selector de cantidades por pasos": "Quantity stepper",
    "Selector de color con opacidad": "Colour picker with opacity", "Tabla con grupos de filas plegables": "Table with collapsible row groups",
    "Autocompletar piezas con el teclado": "Keyboard autocomplete", "Cita editorial con fuente desplegable": "Pull quote with expandable source",
    "Galería de materiales con fichas": "Material gallery with cards", "Selector de semana numerada": "Numbered week picker",
    "Cronología de incidencias": "Incident timeline", "Campo de importe con unidad": "Amount field with unit",
    "Fichas de producto ordenables por precio": "Product cards sortable by price", "Medidor de consumo": "Usage meter",
    "Gráfica de unidades y porcentajes": "Units and percentages chart", "Tarjetas de cursos con horario": "Course cards with timetable",
    "Progreso de revisión": "Review progress", "Artículo con nota lateral": "Article with side note", "Preguntas frecuentes desplegables": "Expandable FAQ",
    "Inicio de sesión": "Sign-in", "Validación de archivos por tipo y tamaño": "File check by type and size",
    "Migas de pan con sección actual": "Breadcrumb with current section", "Agenda de turnos por día": "Day shift planner",
    "Comparador visual antes y después": "Before and after comparison", "Confirmar una acción": "Confirm an action",
    "Etiquetas de filtro que se pueden quitar": "Removable filter tags", "Menú de acciones con clic derecho": "Right-click action menu",
    "Deslizador con marcas de densidad": "Slider with density marks", "Resumen enlazado de errores de formulario": "Linked form error summary",
    "Guía de un trámite": "Step-by-step guide", "Botones segmentados para filtrar estados": "Segmented status filter", "Recuperación de acceso": "Account recovery",
    "Campo resaltado con ayuda": "Highlighted field with help", "Paginación con tamaño de página ajustable": "Pagination with page size",
    "Planificador de hora y duración": "Time and duration planner", "Diálogo con contenido desplazable": "Dialog with scrolling content",
    "Panel lateral de inspección con scroll": "Scrolling inspection side panel", "Deslizador de intensidad con valor visible": "Intensity slider with value",
    "Resultados vacíos que se pueden recuperar": "Recoverable empty results", "Ayuda contextual junto a un campo": "Contextual help beside a field",
    "Índice que sigue el desplazamiento del panel": "Contents that follow the scroll", "Resultados con paginación": "Paginated results",
    "Validación de código": "Code check", "Selector de grupos con búsqueda": "Group picker with search", "Navegación lateral": "Side navigation",
    "Diálogo modal": "Modal dialog", "Aviso editorial que se puede cerrar": "Dismissible editorial notice",
    "Comparación de líneas sin espacios de borde": "Line comparison without edge spaces", "Campo para añadir y quitar etiquetas": "Tag field",
    "Interruptores de avisos": "Notification switches", "Lista de filtros con recuento": "Filter list with counts",
    "Ficha con apartados de valores plegables": "Card with collapsible values", "Lista de tareas con estado por fila": "Task list with row status",
    "Campo de correo con validación": "Email field with validation", "Menú de acciones": "Action menu", "Formulario en diálogo": "Form in a dialog",
    "Aviso inferior con acción Deshacer": "Bottom notice with Undo", "Paneles apilados con altura ajustable": "Resizable stacked panels",
    "Indicador de pasos de solicitud": "Application step indicator", "Lista de documentos con filtro": "Document list with filter",
    "Edición en línea con guardar y cancelar": "Inline editing with save and cancel", "Selector de doble lista con filtro": "Dual list picker with filter",
    "Campo de código": "Code field", "Tabla de material de préstamo": "Equipment loan table", "Panel lateral": "Side panel",
    "Botón flotante con atajos de edición": "Floating button with editing shortcuts", "Adjuntar documentos y ver los nombres": "Attach documents and see their names",
    "Ejemplo de código para copiar": "Copyable code sample", "Formulario por pasos": "Multi-step form", "Registro de operaciones": "Activity log",
    "Avisos temporales": "Toasts", "Teclado de caracteres especiales": "Special character keyboard", "Campo con contador de caracteres": "Field with character count",
    "Intervalo y presupuesto": "Range and budget", "Tabla con filtros": "Table with filters", "Teclado numérico con borrado": "Number pad with delete",
    "Campo con control para mostrar la contraseña": "Password field with show control", "Tabla ordenable": "Sortable table",
    "Bandeja con acciones al deslizar": "Inbox with swipe actions", "Campo con lista de validación": "Field with validation checklist",
    "Tabla paginada": "Paginated table", "Métricas de producción": "Production metrics", "Editor de notas con atajos locales": "Note editor with shortcuts",
    "Resumen antes de solicitar": "Summary before applying", "Ficha horizontal": "Horizontal card",
    "Resumen de respuestas que se pueden cambiar": "Editable answer summary", "Cola de preparación reordenable": "Reorderable queue",
    "Resumen semanal": "Weekly summary", "Fecha en campos de día, mes y año": "Date in day, month and year fields",
    "Cuenta atrás para una revisión": "Review countdown", "Pista de campo al pasar o enfocar": "Field hint on hover or focus",
    "Conversor de tamaño de archivos": "File size converter", "Tarjetas de selección exclusiva": "Single-choice cards",
    "Valoración con medios puntos": "Half-point rating", "Cantidad con botones de incremento": "Quantity with step buttons",
    "Vista previa de una imagen local": "Local image preview", "Avatares": "Avatars", "Barras de progreso": "Progress bars", "Cuadrículas": "Grids",
    "Galería de marcas": "Logo cloud", "Indicadores de carga": "Loaders", "Etiquetas": "Badges", "Interruptores": "Switches", "Separadores": "Dividers",
    "Bloques de código": "Code blocks", "Casillas": "Checkboxes", "Grupos de botones": "Button groups", "Selección exclusiva": "Radio groups",
}
TRAITS = {
    "con icono": "with icon", "sin icono": "no icon", "centrado": "centred", "con sombra": "with shadow", "fondo oscuro": "dark background",
    "bordes redondeados": "rounded", "esquinas rectas": "square corners", "en vertical": "vertical", "en horizontal": "horizontal", "con contorno": "outlined",
    "sin contorno": "no outline", "a rayas": "striped", "con imagen": "with image", "estilo neobrutalista": "neobrutalist",
    "estilo neumórfico": "neumorphic", "tamaño grande": "large", "tamaño compacto": "compact", "con avatar": "with avatar",
    "relleno de color": "filled", "espaciado amplio": "loose", "espaciado ajustado": "tight", "sin efecto al pasar": "no hover effect",
    "con efecto al pasar": "with hover effect", "con lista de opciones": "with options list", "subrayado": "underlined", "con separadores": "with dividers",
    "fijo al desplazar": "sticky", "borde grueso": "thick border", "sin anillo de foco": "no focus ring", "con anillo de foco": "with focus ring",
    "con botón": "with button", "animado": "animated", "columna lateral a la derecha": "sidebar on the right",
    "columna lateral a la izquierda": "sidebar on the left", "con degradado": "with gradient", "sin degradado": "no gradient",
    "título a la izquierda": "title on the left", "título centrado": "centred title", "piezas unidas": "joined", "sin texto": "no text",
    "con texto": "with text", "escalonado": "staggered", "celda ancha delante": "wide cell first", "celda ancha detrás": "wide cell last",
    "etiqueta flotante": "floating label", "desplegable": "expandable", "en azul": "blue", "en rojo": "red", "en verde": "green", "en índigo": "indigo",
}
_COUNTED = ((r"hasta (\d+) columnas", r"up to \1 columns"), (r"celdas de (\d+) de ancho", r"cells \1 wide"), (r"(\d+) elementos", r"\1 items"),
            (r"(\d+) bloques", r"\1 blocks"), (r"(\d+) botones", r"\1 buttons"), (r"(\d+) imágenes", r"\1 images"))


def in_english(name: str) -> str:
    family, *traits = name.split(" · ")
    if family not in FAMILIES:
        return name
    for index, trait in enumerate(traits):
        traits[index] = TRAITS.get(trait) or next(
            (re.sub(pattern, words, trait) for pattern, words in _COUNTED if re.fullmatch(pattern, trait)), trait)
    return " · ".join([FAMILIES[family], *traits])
