# Voice assistant for app forms

Call `app_project_add_voice_assistant` once for an existing application page. Supply the project ID, current source revision, HTML source path and a JSON Schema object. `form_selector` is a CSS selector that matches one rendered form and defaults to `form`. Property names match the form controls’ `name` values.

```json
{
  "id": "<project id>",
  "expected_revision": "<current revision>",
  "page": "pages/index.html",
  "form_selector": "#booking",
  "schema": {
    "type": "object",
    "properties": {
      "room": {"type": "string", "title": "Sala", "enum": ["terraza", "patio"]},
      "seats": {"type": "integer", "title": "Plazas", "minimum": 1}
    },
    "required": ["room", "seats"]
  }
}
```

Use field titles and optional `aliases` in the page’s language to give Boltagon words to listen for. For a select or radio group, supply enum values that match the controls’ values. The tool saves a regular source revision and returns an `app_project_undo` call. Repeating the same installation leaves the revision as it is.

Open the project through `app_project_preview` and use **Speak** or type in the panel. Vitruvius takes the current values from the form each turn. It applies validated, cited values through the controls’ usual input and change events. The panel asks about missing or unclear fields. A correction such as “no, mejor cincuenta” can revise the most recently changed field. Set `allow_submit` to enable native form submission after a separate “I confirm” or “sí, confirmo” turn and successful form validation. The project owns submission and its result.

Opening an owned preview with an assistant starts voice service discovery in the background. New previews reuse routes already discovered by the running Vitruvius process. A voice request can wait for discovery within its time budget. If discovery failed while opening the preview, the first request can try again immediately. The same behaviour applies to assistants already saved in projects, with no change to their files.

In Canvas and Applications, the embedded preview can request microphone access for the origin serving the project. The panel explains when it is checking the service, waiting for microphone permission, transcribing or processing an instruction. **Cancel request** returns the panel to **Speak**. If access is denied, allow the microphone in the browser’s site permissions and choose **Speak** again. You can type while permission is pending or denied.

When the voice service has already confirmed an adaptive transcript, ending a transfer turn reuses it. If speech resumes or the proposal is incomplete or unavailable, closing the turn transcribes the whole recording.

The reply reads back the values cited and validated by dictation that are still in the form, including a value the person repeats. It keeps the project’s option labels, uses the page’s language for dates and says a field title once when the option begins with it. Boltagon synthesizes the complete reply, including the values, as requested by the turn.

The panel keeps the whole written reply visible and streams the same reply from Boltagon’s configured Qwen voice. **Turn processing** shows the service, elapsed time and any fallback for the steps used in each turn. The first-audio figure measures from the browser’s detected end of speech to the scheduled first audio at the output device. It is also available locally in the `voice-assistant:latency` event as `detail.firstAudioMs`. It includes the pause used to recognise the end of the turn. The trace stays in the current page session.

The owned preview resolves Boltagon through the family configuration. Set `BOLTAGON_URL` on the Vitruvius process to use an explicit loopback Boltagon for transcription, dictation and synthesis. Existing `CYRANO_URL` settings are accepted during the transition. The Qwen voice profile and text preparation live in the voice service. If synthesis is unavailable, the full reply stays in writing. If dictation is unavailable, the original form can still be filled manually. Exported projects retain the form and panel source. Their voice and dictation calls need Vitruvius’s preview relay.

## Uso en castellano

El panel indica si está comprobando el servicio de voz, esperando permiso del micrófono, transcribiendo o procesando una instrucción. **Cancelar solicitud** vuelve a **Hablar**. Si el navegador deniega el acceso, puedes habilitarlo en los permisos del sitio y volver a pulsar **Hablar**. También puedes escribir mientras esperas o si el permiso está denegado.

La herramienta añade el panel al formulario que coincida con `form_selector`. Usa los nombres `name` de sus campos como claves del esquema y sus títulos o alias para indicar cómo se nombran en voz alta. Abre la vista previa, pulsa **Hablar** o escribe la instrucción. En Lienzo y Aplicaciones, la vista previa puede solicitar el micrófono para el origen del proyecto. Si el navegador pide permiso, concédelo para hablar. Puedes dar varios datos juntos, contestar a una pregunta por el campo que falta y corregir un valor. **Procesamiento por turno** muestra quién transcribe, entiende, ejecuta y habla, así como los tiempos y las reservas. El español y el inglés siguen el idioma de la página.

## Model-assisted form extraction

Local rules recognise explicit person names and authorised time choices. The assistant asks which time to use when a period or several named times match a choice field. A rejected choice is excluded from the alternatives. If it is already selected, the assistant clears that field and leaves the other values as they are. Rejecting a name already in the form clears it and asks for a name. “No, not that one” clears the last field changed. The panel remembers rejected choices for the current form and asks for another value when they run out. Editing that field manually or resetting the form starts a new set of choices. Replies such as “nobody” are left out of person fields. Spoken headcounts and group introductions can fill matching fields. A spoken date with no year is matched against available date choices and dated labels, using the form's own year. A confirmation is handled in the panel and submits only a reviewed draft. Vitruvius prepares the configured model connection when the generated form's preview opens. If local rules leave work for the remote services, the dictation rules and a brief request to the family model run in parallel, with up to three seconds for the model. The request uses a compact schema and reads the stream until a complete JSON object is available. It returns that object immediately and drains the short stream tail to reuse the connection. An explicitly configured model origin is tried before looking up the family placement. Partial results are combined, preserving fields already validated by the rules. The turn trace shows separate timings for rules and model. Existing project copies can pick up this change with `app_project_refresh_voice_assistant` and its undo receipt.

Las reglas locales reconocen nombres explícitos y horas permitidas por el formulario. Si una franja amplia encaja con varias horas, el asistente pide elegir. Las opciones rechazadas se retiran de las alternativas. Si la opción ya estaba seleccionada, el asistente vacía ese campo y conserva los demás. Rechazar el nombre escrito lo borra y vuelve a pedirlo. «No, esa no» vacía el último campo cambiado. El panel recuerda las opciones descartadas en ese formulario y pide otro valor cuando se agotan. Editar ese campo a mano o restablecer el formulario permite elegir de nuevo entre todas sus opciones. Respuestas como «nadie» dejan el nombre sin rellenar. Las cifras dichas en voz alta y las presentaciones de un grupo pueden rellenar los campos correspondientes. Una fecha sin año se coteja con las fechas y etiquetas disponibles para usar el año del formulario. «Sí, confirmo» se procesa en el panel y solo envía un borrador revisado. Vitruvius prepara la conexión del modelo al abrir la vista previa. Si las reglas dejan campos obligatorios pendientes, el modelo dispone de hasta tres segundos para proponer valores y conserva los ya validados. Envía un esquema compacto y lee la respuesta por partes hasta completar un objeto JSON. Devuelve el objeto en cuanto está listo y termina de leer el flujo en segundo plano para reutilizar la conexión. Si hay un origen configurado explícitamente, lo prueba antes de consultar la ubicación publicada por el Hub. Si se agota el plazo, el asistente lo indica y pregunta por los datos que faltan.
