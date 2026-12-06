// Revisa que cada flujo se pueda importar en n8n y que no lleve datos privados.
// Uso: node scripts/revisar.mjs
import {readdirSync, readFileSync} from 'node:fs';
import {join} from 'node:path';

const carpeta = new URL('../flujos/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const PRIVADO = [/sk-[A-Za-z0-9]{20,}/, /EAA[A-Za-z0-9]{30,}/, /Bearer [A-Za-z0-9._-]{30,}/, /@(?!ejemplo\.com)[a-z0-9-]+\.(com|ec|net)\b/i, /\b09\d{8}\b/];
let fallas = 0;
const falla = (archivo, msg) => { fallas++; console.log(`  ✗ ${archivo}: ${msg}`); };

for (const archivo of readdirSync(carpeta).filter(f => f.endsWith('.json')).sort()) {
  const texto = readFileSync(join(carpeta, archivo), 'utf8');
  let f;
  try { f = JSON.parse(texto); } catch (e) { falla(archivo, 'JSON inválido: ' + e.message); continue; }

  if (!f.name || !Array.isArray(f.nodes) || typeof f.connections !== 'object') falla(archivo, 'faltan name, nodes o connections');
  const nombres = new Set(), ids = new Set();
  for (const n of f.nodes) {
    if (nombres.has(n.name)) falla(archivo, `nombre repetido: ${n.name}`);
    if (ids.has(n.id)) falla(archivo, `id repetido: ${n.id}`);
    nombres.add(n.name); ids.add(n.id);
    if (!n.type || !n.typeVersion || !Array.isArray(n.position)) falla(archivo, `nodo incompleto: ${n.name}`);
    if (n.credentials) falla(archivo, `${n.name} trae credenciales; se configuran al importar`);
    if (/webhook|Trigger$/i.test(n.type) && /webhook|whatsAppTrigger|formTrigger/.test(n.type) && !n.webhookId) falla(archivo, `${n.name} sin webhookId`);
    if (n.type === 'n8n-nodes-base.code') {
      try { new Function('$input', '$now', '$', `return (async () => { ${n.parameters.jsCode} })`); }
      catch (e) { falla(archivo, `código con error en ${n.name}: ${e.message}`); }
    }
  }

  const conectados = new Set();
  for (const [origen, tipos] of Object.entries(f.connections)) {
    if (!nombres.has(origen)) falla(archivo, `conexión desde un nodo que no existe: ${origen}`);
    conectados.add(origen);
    for (const salidas of Object.values(tipos)) for (const s of salidas) for (const c of s) {
      if (!nombres.has(c.node)) falla(archivo, `conexión hacia un nodo que no existe: ${c.node}`);
      conectados.add(c.node);
    }
  }
  for (const n of f.nodes) if (n.type !== 'n8n-nodes-base.stickyNote' && !conectados.has(n.name)) falla(archivo, `nodo suelto: ${n.name}`);

  for (const p of PRIVADO) if (p.test(texto)) falla(archivo, `posible dato privado (${p})`);
  console.log(`${fallas ? '·' : '✓'} ${archivo} · ${f.nodes.length} nodos`);
}
if (fallas) { console.log(`\n${fallas} problema(s)`); process.exit(1); }
console.log('\nTodo bien.');
