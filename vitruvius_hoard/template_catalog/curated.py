"""Small source-specific adaptations for curated layouts."""

import re


def adapt(collection_id, path, source):
    if (collection_id, path) != ("bootstrap", "dashboard/index.html"):
        return source

    # Keep upstream's chart and table, with a coherent dataset and room for both on mobile.
    main = re.search(r"<main\b[^>]*>.*?</main>", source, re.I | re.S)
    if main is None:
        raise ValueError("No se encontró el panel registrado.")
    body = re.sub(r"<main\b[^>]*>", '<main class="container py-4">', main[0], count=1)
    body = re.sub(r'<div class="btn-toolbar\b.*?(?=\s*</div>\s*<canvas)', "", body, flags=re.S)
    body = body.replace('<h1 class="h2">Dashboard</h1>', '<h1>Operaciones semanales</h1>')
    body = body.replace('<canvas', '<canvas role="img" aria-label="Actividad de siete días en órdenes tramitadas"', 1)
    body = body.replace("<h2>Section title</h2>", "<h2>Órdenes por almacén</h2>")
    cells = ("Referencia", "Almacén", "Producto", "Unidades", "Estado")
    heading = "<thead><tr>" + "".join(f'<th scope="col">{cell}</th>' for cell in cells) + "</tr></thead>"
    body = re.sub(r"<thead>.*?</thead>", heading, body, flags=re.S)
    samples = [
        ("RS-112", "Norte", "Embalajes", "28", "Preparado"),
        ("RS-119", "Sur", "Bastidores", "9", "En tránsito"),
        ("RS-126", "Este", "Soportes", "16", "Preparado"),
        ("RS-131", "Norte", "Fijaciones", "46", "Recibido"),
    ]
    table = "".join("<tr>" + "".join(f"<td>{value}</td>" for value in row) + "</tr>" for row in samples)
    body = re.sub(r"<tbody>.*?</tbody>", "<tbody>" + table + "</tbody>", body, flags=re.S)
    return (
        '<!doctype html><html lang="es"><head><link rel="stylesheet" href="../assets/dist/css/bootstrap.min.css">'
        '<style>.table{font-variant-numeric:tabular-nums}body{color:#172126;background:#f1f5f2}'
        'main{padding-inline:clamp(16px,4vw,48px)!important}canvas{max-height:24rem}'
        '.table>thead th{background:#e5eee9;color:#172126}</style></head><body>'
        + body
        + '<script src="https://cdn.jsdelivr.net/npm/chart.js@4.3.2/dist/chart.umd.js"></script>'
          '<script src="dashboard.js"></script></body></html>'
    )
