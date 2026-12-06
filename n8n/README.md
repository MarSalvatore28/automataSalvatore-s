# Flujos de n8n

[![Revisión de flujos](https://github.com/MarSalvatore28/automataSalvatore-s/actions/workflows/n8n.yml/badge.svg)](https://github.com/MarSalvatore28/automataSalvatore-s/actions/workflows/n8n.yml)

Plantillas de automatización listas para importar en [n8n](https://n8n.io): agendamiento por WhatsApp con IA, recordatorios, captura de contactos, carga de datos de un negocio y consulta de comprobantes en el SRI.

Los dos primeros flujos funcionan con la API de [Agenda](https://github.com/MarSalvatore28/agenda), mi sistema de reservas, y apuntan a su [demo](https://agenda-29o.pages.dev).

## Flujos

| # | Flujo | Qué hace | Necesita |
|---|---|---|---|
| 1 | [Agendamiento por WhatsApp con IA](flujos/01-agendamiento-whatsapp-ia.json) | Un agente conversa con el paciente, consulta horarios libres y reserva la cita. Recuerda cada conversación por número. | WhatsApp Business, OpenAI, PostgreSQL |
| 2 | [Recordatorios de citas](flujos/02-recordatorios-de-citas.json) | Cada día a las 18:00 escribe a los pacientes con cita mañana. | WhatsApp Business |
| 3 | [Formulario de contacto](flujos/03-formulario-de-contacto.json) | Recibe el formulario de una web, valida, guarda en Google Sheets y avisa por correo. | Google Sheets, Gmail |
| 4 | [Ficha de un negocio desde su web](flujos/04-ficha-de-negocio-desde-su-web.json) | Lee la página de un negocio y extrae con IA servicios, horario, teléfono y dirección. | OpenAI, PostgreSQL |
| 5 | [Estado de un comprobante en el SRI](flujos/05-estado-comprobante-sri.json) | Valida una clave de acceso y consulta al SRI si el comprobante está autorizado. | Nada |

### 1 · Agendamiento por WhatsApp con IA

```
WhatsApp ─▶ ¿mensaje? ─▶ ¿texto? ─▶ Recepcionista (agente) ─▶ Responder
                                       │
                         modelo · memoria · servicios · horarios_libres · reservar_cita
```

El agente solo ofrece horarios que devuelve la API, así no inventa disponibilidad. Si dos personas piden el mismo horario, Agenda acepta solo una reserva y el agente ofrece otro.

### 5 · Estado de un comprobante en el SRI

```
GET /webhook/sri?clave=… ─▶ revisar dígito (módulo 11) ─▶ SOAP al SRI ─▶ leer XML ─▶ { estado, fechaAutorizacion }
```

El ambiente (pruebas o producción) sale del dígito 24 de la clave. Sirve para revisar las facturas de proveedores antes de registrarlas.

## Cómo importar

1. En n8n: **Workflows → Import from File** y elige el JSON.
2. Abre los nodos marcados en rojo y elige tus credenciales.
3. En los flujos de WhatsApp, cambia `TU_PHONE_NUMBER_ID` por el id de tu número.
4. Prueba con **Test workflow** antes de activarlo.

Los archivos no traen credenciales, tokens, teléfonos ni datos de clientes.

## Revisión automática

```bash
cd n8n
npm test
```

- `scripts/revisar.mjs` comprueba que cada flujo sea importable: nombres e ids únicos, conexiones hacia nodos que existen, ningún nodo suelto, código JavaScript que compila y ningún dato privado (tokens, correos, celulares).
- `test/codigo.test.mjs` ejecuta el código de los nodos Code fuera de n8n: el dígito verificador de la clave de acceso, la lectura de la respuesta del SRI y la validación del formulario.

Los JSON se generan con `python n8n/scripts/generar.py`, así los cambios se revisan como código y no como un archivo exportado.

## Licencia

Los flujos de esta carpeta son MIT © Marlo Valle.
