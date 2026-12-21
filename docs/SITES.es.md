# Webs de varias páginas

Una web se hace en el Lienzo, sobre las páginas de verdad. [English](SITES.md) · [Guía del Lienzo](CANVAS-GUIDE.es.md)

## Páginas

El botón con el nombre de la página abierta enseña las demás y añade una nueva. **Páginas** las pone todas a la vez en pequeño:

- Un clic elige una página y se ven los hilos que salen de ella. Doble clic o Intro la abre.
- Arrastra una página para cambiar el orden. Con el teclado, Alt + flecha.
- En «…» están el nombre, la dirección, la descripción para buscadores, duplicar, el menú y quitar. Al cambiar la dirección se corrigen los enlaces que llevaban a ella.
- Si el menú nombra páginas que no existen, **Crear** las hace todas de una vez.
- Debajo de cada página sale lo que le falta: enlaces sin destino o que ninguna página enlace con ella.

Una página nueva toma la cabecera y el pie de la portada, que desde ese momento son piezas enlazadas, y se pone en el menú.

**Navegar** (N) recorre la web como un visitante.

## Enlaces

Elige un botón, un texto, una imagen o una tarjeta y arrastra el eslabón de su barra. Al salir de la página aparecen las demás abajo: suelta sobre la que quieras, o sobre **Página nueva** para crearla y enlazarla. También en **Diseño → Enlace**, que admite además una dirección web, un correo o una sección (`#horario`).

Un `button` enlazado pasa a ser un enlace de verdad con el mismo aspecto.

## Piezas enlazadas

**Hacer pieza enlazada**, en Diseño o con el botón derecho, convierte una cabecera, un pie o una tarjeta en un diseño común. Busca en todas las páginas los elementos hechos igual y los enlaza también; lo que ponía distinto en cada uno se conserva.

- Cambia cualquier copia, con cualquier herramienta, y cambian todas.
- **Solo aquí** hace que esta copia se quede con su texto o su foto, o con su aspecto. **En todas** se lo devuelve al diseño.
- **Cada copia con su texto y su foto** es lo normal en una tarjeta: solo se comparte el aspecto.
- El panel dice en qué páginas está y cuáles tienen algo suyo. En el cajón, **Enlazadas** las reúne, marca las copias en la página y pone las que falten.
- **Desenlazar** suelta una copia y **Volver a enlazar** la une otra vez, con su texto si encaja.

## Contenido

**Contenido** guarda productos, entradas o personas en una tabla. Se trae de un CSV o un XLSX, de unas celdas copiadas de una hoja o de otra app, como un conjunto de datos de Nightingale. Se edita ahí mismo; las fotos se sueltan sobre su celda.

- **Llenar la tarjeta elegida** repite la tarjeta que tengas seleccionada, una por ficha, y pone cada campo en su sitio. Sin tarjeta elegida hace una lista nueva.
- **Una página por ficha** crea una para cada una, todas con el mismo diseño. Las tarjetas llevan a ella.
- En la página, una lista se ordena, se filtra o se limita desde **Diseño**. Lo que escribas en una tarjeta cambia su ficha en todas partes. Borrar una tarjeta la quita de esa lista, no de la tabla; duplicarla añade una ficha.
- **Actualizar** vuelve a leer la tabla de origen. Las fichas se reconocen por su título y lo que añadiste en campos propios se conserva.

## En el proyecto

Todo es código del proyecto, con su historial: `pages/`, los diseños en `pieces/`, las tablas en `content/` y `site.json` con el orden y los nombres. Cada copia está escrita entera en su página, así que la web no necesita nada para funcionar.

| | HTTP, en `/design/api/app-projects/{id}/site` | MCP |
| --- | --- | --- |
| Leer la web | `GET` | `app_site` |
| Páginas | `POST /pages` | `app_site_page` |
| Enlaces | `POST /link` | `app_site_link` |
| Piezas enlazadas | `POST /pieces` | `app_site_piece` |
| Contenido | `POST /content`, `GET /content/{tabla}` | `app_site_content` |
