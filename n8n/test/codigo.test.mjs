// Ejecuta el JavaScript de los nodos Code con entradas de ejemplo, fuera de n8n.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const flujo = archivo => JSON.parse(readFileSync(new URL(`../flujos/${archivo}`, import.meta.url), 'utf8'));
const codigo = (archivo, nodo) => flujo(archivo).nodes.find(n => n.name === nodo).parameters.jsCode;

function correr(js, entrada, previos = {}) {
  const $input = {first: () => ({json: entrada})};
  const $now = {setZone: () => ({toFormat: () => '2026-12-06 10:00'})};
  const $ = nombre => ({first: () => ({json: previos[nombre]}), item: {json: previos[nombre]}});
  return new Function('$input', '$now', '$', js)($input, $now, $)[0].json;
}

const SRI = '05-estado-comprobante-sri.json';
const CLAVE = '0112202601092908301200110010010000001231234567810';  // de prueba, con dígito verificador correcto

test('SRI: acepta una clave de acceso bien formada y elige el ambiente', () => {
  const r = correr(codigo(SRI, 'Revisar la clave'), {query: {clave: CLAVE}});
  assert.equal(r.valida, true);
  assert.equal(r.ambiente, 'pruebas');
  assert.equal(r.ruc, '0929083012001');
  assert.equal(r.numero, '001-001-000000123');
  assert.match(r.url, /^https:\/\/celcer\.sri\.gob\.ec\//);
});

test('SRI: rechaza un dígito verificador equivocado o un largo distinto', () => {
  const mala = CLAVE.slice(0, 48) + '5';
  assert.match(correr(codigo(SRI, 'Revisar la clave'), {query: {clave: mala}}).error, /verificador/);
  assert.match(correr(codigo(SRI, 'Revisar la clave'), {query: {clave: '123'}}).error, /49/);
});

test('SRI: resume la respuesta del web service', () => {
  const respuesta = {'soap:Envelope': {'soap:Body': {'ns2:autorizacionComprobanteResponse': {RespuestaAutorizacionComprobante: {
    claveAccesoConsultada: CLAVE, numeroComprobantes: '1',
    autorizaciones: {autorizacion: {estado: 'AUTORIZADO', fechaAutorizacion: '2026-12-01T10:00:00-05:00', mensajes: ''}}}}}}};
  const previo = {clave: CLAVE, ambiente: 'pruebas', ruc: '0929083012001', numero: '001-001-000000123'};
  const r = correr(codigo(SRI, 'Resumir'), respuesta, {'Revisar la clave': previo});
  assert.equal(r.estado, 'AUTORIZADO');
  assert.equal(r.numero, '001-001-000000123');

  const vacia = {'soap:Envelope': {'soap:Body': {'ns2:autorizacionComprobanteResponse': {RespuestaAutorizacionComprobante: {numeroComprobantes: '0', autorizaciones: ''}}}}};
  assert.equal(correr(codigo(SRI, 'Resumir'), vacia, {'Revisar la clave': previo}).estado, 'NO ENCONTRADO');
});

const CONTACTO = '03-formulario-de-contacto.json';

test('Contacto: limpia y valida el formulario', () => {
  const ok = correr(codigo(CONTACTO, 'Validar'), {body: {nombre: ' Ana Pérez ', correo: 'ANA@CORREO.COM', mensaje: 'Quiero una página web'}});
  assert.equal(ok.valido, true);
  assert.equal(ok.nombre, 'Ana Pérez');
  assert.equal(ok.correo, 'ana@correo.com');

  const conCelular = correr(codigo(CONTACTO, 'Validar'), {body: {nombre: 'Luis', telefono: '099 123 4567', mensaje: 'Hola, info'}});
  assert.equal(conCelular.valido, true);

  const mal = correr(codigo(CONTACTO, 'Validar'), {body: {nombre: 'A', mensaje: ''}});
  assert.deepEqual(mal.errores, ['nombre', 'correo o celular', 'mensaje']);
});

test('Todos los flujos pasan la revisión de estructura', async () => {
  const {execFileSync} = await import('node:child_process');
  const salida = execFileSync(process.execPath, [new URL('../scripts/revisar.mjs', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')], {encoding: 'utf8'});
  assert.match(salida, /Todo bien/);
});
