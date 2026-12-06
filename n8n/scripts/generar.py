# Genera los JSON de flujos/ a partir de definiciones legibles. Uso: python scripts/generar.py
import json, uuid, pathlib

AGENDA = "https://agenda-29o.pages.dev"
SALIDA = pathlib.Path(__file__).resolve().parent.parent / "flujos"

def uid(semilla):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "flujos-n8n/" + semilla))

def nodo(flujo, nombre, tipo, version, x, y, parametros, **extra):
    n = {"parameters": parametros, "id": uid(flujo + "/" + nombre), "name": nombre, "type": tipo,
         "typeVersion": version, "position": [x, y]}
    n.update(extra)
    return n

def nota(flujo, nombre, x, y, texto, ancho=420, alto=300, color=7):
    return nodo(flujo, nombre, "n8n-nodes-base.stickyNote", 1, x, y,
                {"content": texto, "height": alto, "width": ancho, "color": color})

def condicion(izq, der, op="equals", tipo="string", id_="c1"):
    return {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
            "conditions": [{"id": uid(id_), "leftValue": izq, "rightValue": der,
                            "operator": {"type": tipo, "operation": op}}], "combinator": "and"}, "options": {}}

def conectar(*pares, tipo="main"):
    """pares: (origen, destino) o (origen, destino, salida)"""
    c = {}
    for p in pares:
        o, d = p[0], p[1]
        salida = p[2] if len(p) > 2 else 0
        lista = c.setdefault(o, {}).setdefault(tipo, [])
        while len(lista) <= salida:
            lista.append([])
        lista[salida].append({"node": d, "type": tipo, "index": 0})
    return c

def unir(*cs):
    r = {}
    for c in cs:
        for o, tipos in c.items():
            for t, salidas in tipos.items():
                dest = r.setdefault(o, {}).setdefault(t, [])
                for i, s in enumerate(salidas):
                    while len(dest) <= i:
                        dest.append([])
                    dest[i].extend(s)
    return r

def guardar(archivo, nombre, nodos, conexiones, etiquetas):
    flujo = {"name": nombre, "nodes": nodos, "connections": conexiones, "active": False,
             "settings": {"executionOrder": "v1", "timezone": "America/Guayaquil"},
             "pinData": {}, "meta": {"templateCredsSetupCompleted": False},
             "tags": [{"name": e} for e in etiquetas]}
    (SALIDA / archivo).write_text(json.dumps(flujo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("ok", archivo, len(nodos), "nodos")

# ---------------------------------------------------------------- 1. Agendamiento por WhatsApp con IA
F = "agendamiento"
SISTEMA = """Eres la recepcionista virtual de un consultorio. Respondes por WhatsApp en español, con mensajes cortos y amables.

Tu trabajo es agendar citas:
1. Pregunta qué servicio necesita si no lo dijo. Usa la herramienta servicios para conocer los servicios, precios y duración.
2. Pregunta qué día prefiere y consulta horarios_libres con el id del servicio y la fecha en formato AAAA-MM-DD. Hoy es {{ $now.setZone('America/Guayaquil').toFormat('cccc d LLLL yyyy') }}.
3. Ofrece como máximo 4 horarios. Cuando la persona elija uno, pide su nombre completo.
4. Reserva con reservar_cita. El teléfono es {{ $('Mensaje de WhatsApp').item.json.contacts[0].wa_id }}.
5. Confirma con el día, la hora y el código de la cita, y explica que con ese código puede cancelar.

Nunca inventes horarios: ofrece solo los que devuelve horarios_libres. Si una herramienta devuelve un error, explícalo con palabras simples y ofrece otra opción."""

nodos = [
    nota(F, "Nota", -460, -140, "## Agendamiento por WhatsApp con IA\n\nUn agente conversa con el paciente, consulta los horarios libres y deja la cita reservada en **Agenda**.\n\n**Configura:** credencial de WhatsApp Business (trigger y envío), OpenAI y PostgreSQL para la memoria. Cambia la URL de las herramientas si usas tu propia Agenda.\n\nCada número de WhatsApp tiene su propia conversación en la memoria.", 400, 360, 4),
    nodo(F, "Mensaje de WhatsApp", "n8n-nodes-base.whatsAppTrigger", 1, 0, 0, {"updates": ["messages"]}, webhookId=uid(F + "/hook")),
    nodo(F, "Solo mensajes", "n8n-nodes-base.filter", 2.2, 160, 0, condicion("={{ ($json.messages || []).length > 0 }}", True, op="true", tipo="boolean", id_=F + "/m")),
    nodo(F, "¿Es texto?", "n8n-nodes-base.if", 2.2, 320, 0, condicion("={{ $json.messages[0].type }}", "text", id_=F + "/c")),
    nodo(F, "Recepcionista", "@n8n/n8n-nodes-langchain.agent", 1.7, 520, -20,
         {"promptType": "define", "text": "={{ $json.messages[0].text.body }}", "options": {"systemMessage": "=" + SISTEMA}}),
    nodo(F, "Modelo", "@n8n/n8n-nodes-langchain.lmChatOpenAi", 1.2, 340, 220,
         {"model": {"__rl": True, "value": "gpt-4o-mini", "mode": "list", "cachedResultName": "gpt-4o-mini"}, "options": {"temperature": 0.3}}),
    nodo(F, "Memoria", "@n8n/n8n-nodes-langchain.memoryPostgresChat", 1.3, 480, 220,
         {"sessionIdType": "customKey", "sessionKey": "={{ $('Mensaje de WhatsApp').item.json.contacts[0].wa_id }}", "tableName": "chat_historial", "contextWindowLength": 12}),
    nodo(F, "servicios", "n8n-nodes-base.httpRequestTool", 4.2, 620, 220,
         {"toolDescription": "Lista los servicios del consultorio con su id, precio y duración en minutos.", "url": AGENDA + "/api/info", "options": {}}),
    nodo(F, "horarios_libres", "n8n-nodes-base.httpRequestTool", 4.2, 760, 220,
         {"toolDescription": "Devuelve los horarios libres (HH:MM) para un servicio en una fecha.",
          "url": "=" + AGENDA + "/api/horarios", "sendQuery": True,
          "queryParameters": {"parameters": [
              {"name": "servicio", "value": "={{ $fromAI('servicio', 'id numérico del servicio', 'number') }}"},
              {"name": "fecha", "value": "={{ $fromAI('fecha', 'fecha en formato AAAA-MM-DD', 'string') }}"}]},
          "options": {}}),
    nodo(F, "reservar_cita", "n8n-nodes-base.httpRequestTool", 4.2, 900, 220,
         {"toolDescription": "Reserva la cita. Devuelve el código de la cita o un error si el horario ya no está libre.",
          "method": "POST", "url": AGENDA + "/api/citas", "sendBody": True, "specifyBody": "json",
          "jsonBody": "={\n  \"servicio\": {{ $fromAI('servicio', 'id numérico del servicio', 'number') }},\n  \"fecha\": \"{{ $fromAI('fecha', 'AAAA-MM-DD', 'string') }}\",\n  \"hora\": \"{{ $fromAI('hora', 'HH:MM, uno de los horarios libres', 'string') }}\",\n  \"nombre\": \"{{ $fromAI('nombre', 'nombre completo del paciente', 'string') }}\",\n  \"telefono\": \"+{{ $('Mensaje de WhatsApp').item.json.contacts[0].wa_id }}\",\n  \"notas\": \"Agendada por WhatsApp\"\n}",
          "options": {}}),
    nodo(F, "Responder", "n8n-nodes-base.whatsApp", 1, 860, -20,
         {"operation": "send", "phoneNumberId": "TU_PHONE_NUMBER_ID",
          "recipientPhoneNumber": "={{ $('Mensaje de WhatsApp').item.json.contacts[0].wa_id }}", "textBody": "={{ $json.output }}", "additionalFields": {}}),
    nodo(F, "Pedir texto", "n8n-nodes-base.whatsApp", 1, 520, -200,
         {"operation": "send", "phoneNumberId": "TU_PHONE_NUMBER_ID",
          "recipientPhoneNumber": "={{ $json.contacts[0].wa_id }}", "textBody": "Por ahora solo leo mensajes de texto. ¿Me escribes qué necesitas?", "additionalFields": {}}),
]
con = unir(
    conectar(("Mensaje de WhatsApp", "Solo mensajes"), ("Solo mensajes", "¿Es texto?"), ("¿Es texto?", "Recepcionista", 0), ("¿Es texto?", "Pedir texto", 1), ("Recepcionista", "Responder")),
    conectar(("Modelo", "Recepcionista"), tipo="ai_languageModel"),
    conectar(("Memoria", "Recepcionista"), tipo="ai_memory"),
    conectar(("servicios", "Recepcionista"), ("horarios_libres", "Recepcionista"), ("reservar_cita", "Recepcionista"), tipo="ai_tool"),
)
guardar("01-agendamiento-whatsapp-ia.json", "Agendamiento por WhatsApp con IA", nodos, con, ["whatsapp", "ia", "citas"])

# ---------------------------------------------------------------- 2. Recordatorios de citas
F = "recordatorios"
nodos = [
    nota(F, "Nota", -480, -160, "## Recordatorios de citas\n\nTodos los días a las 18:00 busca las citas confirmadas de mañana en **Agenda** y le escribe a cada paciente por WhatsApp.\n\n**Configura:** la clave del panel en *Datos* (mejor en una credencial) y la credencial de WhatsApp.\n\nFuera de la ventana de 24 horas, WhatsApp exige una plantilla aprobada: cambia el envío a *Send Template* con tu plantilla.", 400, 340, 4),
    nodo(F, "Todos los días 18:00", "n8n-nodes-base.scheduleTrigger", 1.2, 0, 0,
         {"rule": {"interval": [{"field": "cronExpression", "expression": "0 18 * * *"}]}}),
    nodo(F, "Datos", "n8n-nodes-base.set", 3.4, 200, 0,
         {"assignments": {"assignments": [
             {"id": uid(F + "/a1"), "name": "agenda", "value": AGENDA, "type": "string"},
             {"id": uid(F + "/a2"), "name": "clave", "value": "demo2026", "type": "string"},
             {"id": uid(F + "/a3"), "name": "manana", "value": "={{ $now.setZone('America/Guayaquil').plus({days: 1}).toISODate() }}", "type": "string"}]},
          "options": {}}),
    nodo(F, "Iniciar sesión", "n8n-nodes-base.httpRequest", 4.2, 400, 0,
         {"method": "POST", "url": "={{ $json.agenda }}/api/admin/login", "sendBody": True, "specifyBody": "json",
          "jsonBody": "={{ JSON.stringify({ clave: $json.clave }) }}", "options": {}}),
    nodo(F, "Citas de mañana", "n8n-nodes-base.httpRequest", 4.2, 600, 0,
         {"url": "={{ $('Datos').item.json.agenda }}/api/admin/agenda",
          "sendQuery": True, "queryParameters": {"parameters": [
              {"name": "desde", "value": "={{ $('Datos').item.json.manana }}"},
              {"name": "hasta", "value": "={{ $('Datos').item.json.manana }}"}]},
          "sendHeaders": True, "headerParameters": {"parameters": [{"name": "authorization", "value": "=Bearer {{ $json.token }}"}]},
          "options": {}}),
    nodo(F, "Una por cita", "n8n-nodes-base.splitOut", 1, 800, 0, {"fieldToSplitOut": "citas", "options": {}}),
    nodo(F, "Solo confirmadas", "n8n-nodes-base.filter", 2.2, 1000, 0, condicion("={{ $json.estado }}", "confirmada", id_=F + "/f")),
    nodo(F, "Escribir al paciente", "n8n-nodes-base.whatsApp", 1, 1200, 0,
         {"operation": "send", "phoneNumberId": "TU_PHONE_NUMBER_ID", "recipientPhoneNumber": "={{ $json.whatsapp }}",
          "textBody": "=Hola {{ $json.nombre.split(' ')[0] }}, te recordamos tu cita de {{ $json.servicio }} mañana a las {{ $json.inicio }}. Si no puedes asistir, puedes cancelarla con tu código {{ $json.codigo }} o responder este mensaje.",
          "additionalFields": {}}),
]
con = conectar(("Todos los días 18:00", "Datos"), ("Datos", "Iniciar sesión"), ("Iniciar sesión", "Citas de mañana"),
               ("Citas de mañana", "Una por cita"), ("Una por cita", "Solo confirmadas"), ("Solo confirmadas", "Escribir al paciente"))
guardar("02-recordatorios-de-citas.json", "Recordatorios de citas por WhatsApp", nodos, con, ["whatsapp", "citas", "programado"])

# ---------------------------------------------------------------- 3. Formulario de contacto a hoja de cálculo
F = "contacto"
VALIDAR = """// Limpia y valida lo que llega del formulario de la página web
const d = $input.first().json.body ?? {};
const nombre = String(d.nombre ?? '').trim();
const correo = String(d.correo ?? '').trim().toLowerCase();
const telefono = String(d.telefono ?? '').replace(/[\\s-]/g, '');
const mensaje = String(d.mensaje ?? '').trim().slice(0, 2000);

const errores = [];
if (nombre.length < 3) errores.push('nombre');
if (!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]{2,}$/.test(correo) && !/^(\\+593|0)9\\d{8}$/.test(telefono)) errores.push('correo o celular');
if (mensaje.length < 5) errores.push('mensaje');

return [{ json: {
  valido: errores.length === 0, errores,
  fecha: $now.setZone('America/Guayaquil').toFormat('yyyy-LL-dd HH:mm'),
  nombre, correo, telefono, mensaje,
  origen: String(d.origen ?? 'web')
} }];"""
nodos = [
    nota(F, "Nota", -480, -180, "## Formulario de contacto\n\nRecibe el formulario de una página web, valida los datos, guarda el contacto en Google Sheets y avisa por correo.\n\n**Desde la página:** `POST` con JSON `{nombre, correo, telefono, mensaje}` a la URL del webhook.\n\n**Configura:** Google Sheets (hoja con columnas fecha, nombre, correo, telefono, mensaje, origen) y Gmail.", 400, 330, 4),
    nodo(F, "Formulario web", "n8n-nodes-base.webhook", 2, 0, 0,
         {"httpMethod": "POST", "path": "contacto", "responseMode": "responseNode", "options": {"allowedOrigins": "*"}}, webhookId=uid(F + "/hook")),
    nodo(F, "Validar", "n8n-nodes-base.code", 2, 200, 0, {"jsCode": VALIDAR}),
    nodo(F, "¿Datos completos?", "n8n-nodes-base.if", 2.2, 400, 0, condicion("={{ $json.valido }}", True, op="true", tipo="boolean", id_=F + "/c")),
    nodo(F, "Guardar en la hoja", "n8n-nodes-base.googleSheets", 4.5, 620, -100,
         {"operation": "append", "documentId": {"__rl": True, "value": "", "mode": "url"},
          "sheetName": {"__rl": True, "value": "Contactos", "mode": "name"},
          "columns": {"mappingMode": "defineBelow", "value": {
              "fecha": "={{ $json.fecha }}", "nombre": "={{ $json.nombre }}", "correo": "={{ $json.correo }}",
              "telefono": "={{ $json.telefono }}", "mensaje": "={{ $json.mensaje }}", "origen": "={{ $json.origen }}"},
              "matchingColumns": [], "schema": []},
          "options": {}}),
    nodo(F, "Avisarme por correo", "n8n-nodes-base.gmail", 2.1, 840, -100,
         {"sendTo": "tu-correo@ejemplo.com", "subject": "=Nuevo contacto: {{ $('Validar').item.json.nombre }}", "emailType": "text",
          "message": "={{ $('Validar').item.json.nombre }} escribió desde {{ $('Validar').item.json.origen }}:\n\n{{ $('Validar').item.json.mensaje }}\n\nCorreo: {{ $('Validar').item.json.correo || '-' }}\nCelular: {{ $('Validar').item.json.telefono || '-' }}",
          "options": {"appendAttribution": False}}),
    nodo(F, "Gracias", "n8n-nodes-base.respondToWebhook", 1.1, 1060, -100,
         {"respondWith": "json", "responseBody": "={{ { ok: true, mensaje: 'Gracias, te escribo pronto.' } }}", "options": {}}),
    nodo(F, "Faltan datos", "n8n-nodes-base.respondToWebhook", 1.1, 620, 120,
         {"respondWith": "json", "responseBody": "={{ { ok: false, faltan: $json.errores } }}", "options": {"responseCode": 422}}),
]
con = conectar(("Formulario web", "Validar"), ("Validar", "¿Datos completos?"), ("¿Datos completos?", "Guardar en la hoja", 0),
               ("¿Datos completos?", "Faltan datos", 1), ("Guardar en la hoja", "Avisarme por correo"), ("Avisarme por correo", "Gracias"))
guardar("03-formulario-de-contacto.json", "Formulario de contacto a Google Sheets", nodos, con, ["web", "leads"])

# ---------------------------------------------------------------- 4. Ficha de un negocio a partir de su página
F = "ficha"
nodos = [
    nota(F, "Nota", -480, -180, "## Ficha de un negocio desde su página web\n\nPegas la URL de un negocio y el flujo lee su página, extrae los datos con IA (servicios, horario, teléfono, dirección) y los guarda en PostgreSQL. Sirve para cargar la información que un chatbot necesita para responder.\n\n**Configura:** OpenAI y PostgreSQL (tabla `negocios`).", 400, 320, 4),
    nodo(F, "URL del negocio", "n8n-nodes-base.formTrigger", 2.2, 0, 0,
         {"formTitle": "Cargar un negocio", "formDescription": "Pega la dirección de la página web del negocio.",
          "formFields": {"values": [{"fieldLabel": "URL", "placeholder": "https://", "requiredField": True}]}, "options": {}},
         webhookId=uid(F + "/hook")),
    nodo(F, "Descargar la página", "n8n-nodes-base.httpRequest", 4.2, 200, 0,
         {"url": "={{ $json.URL }}", "options": {"response": {"response": {"responseFormat": "text"}}, "timeout": 15000}}),
    nodo(F, "Leer el contenido", "n8n-nodes-base.html", 1.2, 400, 0,
         {"operation": "extractHtmlContent", "dataPropertyName": "data", "extractionValues": {"values": [
             {"key": "titulo", "cssSelector": "title"},
             {"key": "descripcion", "cssSelector": "meta[name=description]", "returnValue": "attribute", "attribute": "content"},
             {"key": "texto", "cssSelector": "body", "skipSelectors": "script, style, noscript, svg"}]},
          "options": {"trimValues": True, "cleanUpText": True}}),
    nodo(F, "Extraer datos", "@n8n/n8n-nodes-langchain.informationExtractor", 1, 620, 0,
         {"text": "=Título: {{ $json.titulo }}\nDescripción: {{ $json.descripcion }}\n\n{{ $json.texto.slice(0, 12000) }}",
          "schemaType": "manual",
          "inputSchema": json.dumps({"type": "object", "properties": {
              "nombre": {"type": "string"}, "rubro": {"type": "string"}, "resumen": {"type": "string", "description": "dos frases"},
              "servicios": {"type": "array", "items": {"type": "string"}}, "horario": {"type": "string"},
              "telefono": {"type": "string"}, "whatsapp": {"type": "string"}, "direccion": {"type": "string"}, "ciudad": {"type": "string"}},
              "required": ["nombre", "resumen"]}, ensure_ascii=False, indent=2),
          "options": {"systemPromptTemplate": "Extrae solo datos que aparezcan en el texto. Si un dato no está, déjalo vacío. No inventes."}}),
    nodo(F, "Modelo", "@n8n/n8n-nodes-langchain.lmChatOpenAi", 1.2, 620, 220,
         {"model": {"__rl": True, "value": "gpt-4o-mini", "mode": "list", "cachedResultName": "gpt-4o-mini"}, "options": {"temperature": 0}}),
    nodo(F, "Preparar fila", "n8n-nodes-base.set", 3.4, 860, 0,
         {"assignments": {"assignments": [
             {"id": uid(F + "/s1"), "name": "url", "value": "={{ $('URL del negocio').item.json.URL }}", "type": "string"},
             {"id": uid(F + "/s2"), "name": "nombre", "value": "={{ $json.output.nombre }}", "type": "string"},
             {"id": uid(F + "/s3"), "name": "rubro", "value": "={{ $json.output.rubro }}", "type": "string"},
             {"id": uid(F + "/s4"), "name": "resumen", "value": "={{ $json.output.resumen }}", "type": "string"},
             {"id": uid(F + "/s5"), "name": "servicios", "value": "={{ ($json.output.servicios || []).join(', ') }}", "type": "string"},
             {"id": uid(F + "/s6"), "name": "horario", "value": "={{ $json.output.horario }}", "type": "string"},
             {"id": uid(F + "/s7"), "name": "telefono", "value": "={{ $json.output.whatsapp || $json.output.telefono }}", "type": "string"},
             {"id": uid(F + "/s8"), "name": "direccion", "value": "={{ [$json.output.direccion, $json.output.ciudad].filter(Boolean).join(', ') }}", "type": "string"}]},
          "options": {}}),
    nodo(F, "Guardar negocio", "n8n-nodes-base.postgres", 2.5, 1080, 0,
         {"operation": "upsert", "schema": {"__rl": True, "value": "public", "mode": "list"},
          "table": {"__rl": True, "value": "negocios", "mode": "name"},
          "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": ["url"], "schema": []}, "options": {}}),
]
con = unir(conectar(("URL del negocio", "Descargar la página"), ("Descargar la página", "Leer el contenido"), ("Leer el contenido", "Extraer datos"),
                    ("Extraer datos", "Preparar fila"), ("Preparar fila", "Guardar negocio")),
           conectar(("Modelo", "Extraer datos"), tipo="ai_languageModel"))
guardar("04-ficha-de-negocio-desde-su-web.json", "Ficha de un negocio desde su página web", nodos, con, ["ia", "scraping"])

# ---------------------------------------------------------------- 5. Estado de un comprobante en el SRI
F = "sri"
REVISAR = """// Revisa la clave de acceso (49 dígitos, módulo 11) antes de consultar al SRI
const clave = String($input.first().json.query?.clave ?? $input.first().json.body?.clave ?? '').replace(/\\D/g, '');
if (clave.length !== 49) return [{ json: { valida: false, error: 'La clave de acceso tiene 49 dígitos', clave } }];

let suma = 0, peso = 2;
for (let i = 47; i >= 0; i--) { suma += Number(clave[i]) * peso; peso = peso === 7 ? 2 : peso + 1; }
let digito = 11 - (suma % 11);
if (digito === 11) digito = 0;
if (digito === 10) digito = 1;
if (digito !== Number(clave[48])) return [{ json: { valida: false, error: 'El dígito verificador no coincide', clave } }];

const pruebas = clave[23] === '1';
return [{ json: {
  valida: true, clave,
  ambiente: pruebas ? 'pruebas' : 'producción',
  url: `https://${pruebas ? 'celcer' : 'cel'}.sri.gob.ec/comprobantes-electronicos-ws/AutorizacionComprobantesOffline`,
  ruc: clave.slice(10, 23),
  numero: `${clave.slice(24, 27)}-${clave.slice(27, 30)}-${clave.slice(30, 39)}`
} }];"""
RESUMIR = """// Busca la autorización dentro de la respuesta SOAP, sin depender de los prefijos de los namespaces
const buscar = (o, clave) => {
  if (!o || typeof o !== 'object') return undefined;
  for (const [k, v] of Object.entries(o)) {
    if (k.split(':').pop() === clave) return v;
    const r = buscar(v, clave);
    if (r !== undefined) return r;
  }
};
const r = $input.first().json;
let aut = buscar(r, 'autorizacion');
if (Array.isArray(aut)) aut = aut[0];
const previo = $('Revisar la clave').first().json;
if (!aut) return [{ json: { clave: previo.clave, estado: 'NO ENCONTRADO', mensaje: 'El SRI no tiene registrado este comprobante' } }];
const mensajes = [].concat(buscar(aut, 'mensaje') ?? []).map(m => m.mensaje ?? m).filter(m => typeof m === 'string');
return [{ json: {
  clave: previo.clave, ambiente: previo.ambiente, ruc: previo.ruc, numero: previo.numero,
  estado: aut.estado, fechaAutorizacion: aut.fechaAutorizacion ?? null, mensajes
} }];"""
SOBRE = """=<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:ec="http://ec.gob.sri.ws.autorizacion">
  <soapenv:Header/>
  <soapenv:Body>
    <ec:autorizacionComprobante>
      <claveAccesoComprobante>{{ $json.clave }}</claveAccesoComprobante>
    </ec:autorizacionComprobante>
  </soapenv:Body>
</soapenv:Envelope>"""
nodos = [
    nota(F, "Nota", -480, -200, "## Estado de un comprobante en el SRI\n\nRecibe una clave de acceso, revisa su dígito verificador y consulta al web service público del SRI si el comprobante está **AUTORIZADO**. Elige solo el ambiente (pruebas o producción) según la clave.\n\n`GET /webhook/sri?clave=...`\n\nNo necesita credenciales. Útil para validar facturas de proveedores antes de registrarlas.", 400, 330, 4),
    nodo(F, "Consulta", "n8n-nodes-base.webhook", 2, 0, 0,
         {"path": "sri", "responseMode": "responseNode", "options": {}}, webhookId=uid(F + "/hook")),
    nodo(F, "Revisar la clave", "n8n-nodes-base.code", 2, 200, 0, {"jsCode": REVISAR}),
    nodo(F, "¿Clave válida?", "n8n-nodes-base.if", 2.2, 400, 0, condicion("={{ $json.valida }}", True, op="true", tipo="boolean", id_=F + "/c")),
    nodo(F, "Preguntar al SRI", "n8n-nodes-base.httpRequest", 4.2, 620, -100,
         {"method": "POST", "url": "={{ $json.url }}", "sendHeaders": True,
          "headerParameters": {"parameters": [{"name": "SOAPAction", "value": "\"\""}]},
          "sendBody": True, "contentType": "raw", "rawContentType": "text/xml; charset=utf-8", "body": SOBRE,
          "options": {"response": {"response": {"responseFormat": "text"}}, "timeout": 20000}}),
    nodo(F, "Leer XML", "n8n-nodes-base.xml", 1, 820, -100, {"options": {"explicitArray": False, "ignoreAttrs": True}}),
    nodo(F, "Resumir", "n8n-nodes-base.code", 2, 1020, -100, {"jsCode": RESUMIR}),
    nodo(F, "Responder estado", "n8n-nodes-base.respondToWebhook", 1.1, 1220, -100, {"respondWith": "json", "responseBody": "={{ $json }}", "options": {}}),
    nodo(F, "Clave con error", "n8n-nodes-base.respondToWebhook", 1.1, 620, 120,
         {"respondWith": "json", "responseBody": "={{ { estado: 'CLAVE INVÁLIDA', error: $json.error } }}", "options": {"responseCode": 400}}),
]
con = conectar(("Consulta", "Revisar la clave"), ("Revisar la clave", "¿Clave válida?"), ("¿Clave válida?", "Preguntar al SRI", 0),
               ("¿Clave válida?", "Clave con error", 1), ("Preguntar al SRI", "Leer XML"), ("Leer XML", "Resumir"), ("Resumir", "Responder estado"))
guardar("05-estado-comprobante-sri.json", "Estado de un comprobante en el SRI", nodos, con, ["sri", "facturacion"])
