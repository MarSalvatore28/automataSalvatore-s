# automata

Automatización y backend: plantillas de flujos de n8n y una API de carrito de compras.

| Carpeta | Qué hay |
|---|---|
| [`n8n/`](n8n) | Plantillas de n8n listas para importar: agendamiento por WhatsApp con IA, recordatorios de citas, formulario de contacto, ficha de un negocio desde su web y consulta de comprobantes en el SRI. Con revisión automática en GitHub Actions. |
| raíz | API de carrito de compras en Node.js, Express y MySQL, con documentación en Swagger. |

## Flujos de n8n

[![Revisión de flujos](https://github.com/MarSalvatore28/automataSalvatore-s/actions/workflows/n8n.yml/badge.svg)](https://github.com/MarSalvatore28/automataSalvatore-s/actions/workflows/n8n.yml)

| Flujo | Qué hace |
|---|---|
| [Agendamiento por WhatsApp con IA](n8n/flujos/01-agendamiento-whatsapp-ia.json) | Un agente conversa con el paciente, consulta horarios libres y reserva en [Agenda](https://github.com/MarSalvatore28/agenda) |
| [Recordatorios de citas](n8n/flujos/02-recordatorios-de-citas.json) | Cada día a las 18:00 escribe por WhatsApp a quienes tienen cita mañana |
| [Formulario de contacto](n8n/flujos/03-formulario-de-contacto.json) | Valida el formulario de una web, lo guarda en Google Sheets y avisa por correo |
| [Ficha de un negocio](n8n/flujos/04-ficha-de-negocio-desde-su-web.json) | Lee la web de un negocio y extrae con IA servicios, horario y contacto |
| [Comprobante en el SRI](n8n/flujos/05-estado-comprobante-sri.json) | Valida una clave de acceso y consulta si el comprobante está autorizado |

Cómo importarlos y cómo se revisan: [n8n/README.md](n8n/README.md).

## API de carrito de compras

```bash
npm install
cp .env.example .env   # completa los datos de tu base MySQL
node server.js
```
