const fs = require('fs');
const vm = require('vm');
const assert = require('assert/strict');
let source = fs.readFileSync(require('path').join(__dirname, '../static/src/js/inventory_client_action.js'), 'utf8');
source = source.replace(/^import .*;$/mg, '').replace('export class ', 'class ');
source += '\nglobalThis.InventoryAction = InitialInventoryClientAction;';
const template = fs.readFileSync(require('path').join(__dirname, '../static/src/xml/inventory_client_action.xml'), 'utf8');
const stored = new Map();
const context = { Dialog: class {}, WarehouseMap: class {}, Component: class {}, registry: { category: () => ({ add() {} }) }, window: { location: { search: '?db=test' } }, localStorage: { getItem: k => stored.get(k) || null, setItem: (k,v) => stored.set(k,v), removeItem: k => stored.delete(k) }, crypto: require('crypto').webcrypto, Date, Math, Number, Boolean, JSON, Intl, setTimeout };
vm.createContext(context); vm.runInContext(source, context);
function action() {
 const a = new context.InventoryAction();
 a.state = { session: { id: 55, state: 'active', current_task: { id: 8 }, token: 'test' }, selectedProduct: { id: 1 }, bodega: '10', mostrador: '0', products: [], lines: [], correctionMode: '', pendingCapture: false };
 a.notification = { add() {} }; a.refreshSession = async () => {}; a.focusSearch = () => {};
 return a;
}
(async () => {
 for (const choice of ['keep', 'relocate', false]) {
  const popup = action();
  popup.state.selectedProduct = false;
  popup.dialog = { add(component, props, options) { if (choice) props.choose(choice); options.onClose(); } };
  await popup.selectProduct({ id: 2, name: 'Filtro', location_names: ['A1'], expected_here: false });
  assert.equal(popup.state.locationDialogOpen, false);
  if (choice) {
   assert.equal(popup.state.selectedProduct.id, 2);
   assert.equal(popup.state.locationDecision, choice);
  } else assert.equal(popup.state.selectedProduct, false);
 }
 const habitual = action();
 habitual.dialog = { add() { throw new Error('No debe abrir popup en ubicación habitual'); } };
 await habitual.selectProduct({ id: 2, name: 'Filtro', location_names: ['B2'], expected_here: true });
 assert.equal(habitual.state.selectedProduct.id, 2);
 console.log('PASS: popup conservar, reubicar, cancelar y ubicación habitual sin popup');

 assert.doesNotMatch(source, /physicalCode|physicalLocationId|startPhysicalLocations/);
 assert.doesNotMatch(template, /Código rápido|Primera ubicación física|recorrido general/i);
 assert.match(template, /Ruta de inventariado/);
 assert.match(template, /selectedRoute\.stops\.join/);

 const a = action(); const sent = [];
 a.orm = { call: async (...args) => { sent.push(JSON.stringify(args[2][2])); throw new Error('response lost'); } };
 await a.capture(); assert.ok(a.state.pendingCapture); const key = a.state.pendingCapture.request_key;
 a.state.bodega = '999';
 await a.capture(); assert.equal(sent[0], sent[1]); assert.equal(a.state.pendingCapture.request_key, key);
 const b = action(); b.restorePendingCapture(); assert.equal(b.state.pendingCapture.request_key, key);
 b.orm = { call: async (...args) => { assert.equal(JSON.stringify(args[2][2]), sent[0]); return { product_id: 1, state: 'applied' }; } };
 await b.capture(); assert.equal(b.state.pendingCapture, false); assert.equal(stored.size, 0);
 const c = action();
 c.state.lines = Array.from({ length: 300 }, (_, index) => ({ product_id: index + 2, state: 'applied' }));
 c.state.selectedProduct.inventory_count_state = 'applied';
 assert.equal(c.requiresCorrection, true);
 assert.match(template, /t-if="requiresCorrection"[^\n]*Recontar el total[^\n]*Sumar un hallazgo/);
 assert.equal(c.canCapture, false);
 c.state.correctionMode = 'replace';
 assert.equal(c.canCapture, true);
 const d = action(); d.orm = { call: async () => { const e = new Error('invalid'); e.data = { name: 'odoo.exceptions.ValidationError' }; throw e; } };
 await d.capture(); assert.equal(d.state.pendingCapture, false); assert.equal(stored.size, 0);

 const startAction = (routeId) => {
  const instance = new context.InventoryAction();
  instance.state = {
   loading: false, saving: false, error: '', pin: '7391', cyclicPin: '', initialPin: '',
   inventoryType: 'initial', stockLocationId: '10', routeId: routeId || '',
   routes: routeId ? [{ id: 12, stock_location_id: 10, name: 'Ruta QA', stops: ['A1'] }] : [],
   session: false, query: '', lines: [], products: [],
  };
  instance.notification = { add() {} };
  instance.restorePendingCapture = () => {};
  instance.refreshWorkspace = async () => {};
  instance.focusSearch = () => {};
  instance.orm = { calls: [], call: async (...args) => {
   instance.orm.calls.push(args);
   return { id: 77, token: 'test-token', state: 'active' };
  } };
  return instance;
 };
 const noRoute = startAction('');
 await noRoute.startSession(false);
 assert.equal(noRoute.orm.calls.length, 0);
 assert.match(noRoute.state.error, /Selecciona una ruta/);
 const plannedRoute = startAction('12');
 await plannedRoute.startSession(false);
 assert.equal(plannedRoute.orm.calls.length, 1);
 assert.equal(plannedRoute.orm.calls[0][1], 'start_from_inventory');
 assert.equal(plannedRoute.orm.calls[0][2][7], 12);
 console.log('PASS: lost response, identical retry payload, reload recovery, successful cleanup, correction choice, route-required start, planned route RPC, no manual/general start options');
})().catch(e => { console.error(e); process.exit(1); });
