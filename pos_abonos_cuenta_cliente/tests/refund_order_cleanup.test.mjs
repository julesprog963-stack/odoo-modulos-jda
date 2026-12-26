import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const source = readFileSync(new URL("../static/src/js/refund_order_cleanup.js", import.meta.url), "utf8");
const { clearObsoleteRefundOrders } = await import(`data:text/javascript;base64,${Buffer.from(source).toString("base64")}`);

function order(creditId, total, finalized = false) {
    return { customer_refund_credit_id: creditId, finalized,
        get_total_with_tax: () => total, get_partner: () => ({ id: 55 }) };
}
function store(orders, selected = orders[0]) {
    const pos = {
        orders: [...orders], selected, removed: [], ordersToUpdateSet: new Set(orders),
        get_order: () => pos.selected, get_order_list: () => pos.orders,
        removeOrder: (target, server = true) => {
            pos.removed.push({ target, server });
            pos.orders = pos.orders.filter(o => o !== target);
        },
        add_new_order: () => {
            const fresh = order(false, 0);
            fresh.set_partner = partner => { fresh.partner = partner; };
            pos.orders.push(fresh);
            pos.selected = fresh;
            return fresh;
        },
    };
    return pos;
}

test("75.45 liquidado y 283.64 aplicado: retira remanente gastado y conserva otra venta", () => {
    const remainder = order(18, -283.64);
    const sale = order(false, 100);
    const pos = store([remainder, sale]);
    assert.equal(clearObsoleteRefundOrders(pos, { id: 18, remaining_amount: 0 }), true);
    assert.deepEqual(pos.removed, [{ target: remainder, server: true }]);
    assert.ok(pos.orders.includes(sale));
    assert.equal(pos.selected.get_total_with_tax(), 0);
    assert.equal(pos.selected.partner.id, 55);
    assert.equal(pos.ordersToUpdateSet.has(remainder), false);
});

test("aplicación parcial invalida todos los borradores antiguos del mismo saldo", () => {
    const stale = order(18, -283.64), another = order(18, -283.64);
    const pos = store([stale, another]);
    clearObsoleteRefundOrders(pos, { id: 18, remaining_amount: 183.64 });
    assert.equal(pos.removed.length, 2);
    assert.equal(pos.orders.length, 1);
});

test("conserva un remanente vigente y no altera otro saldo", () => {
    const current = order(18, -50), other = order(19, -25);
    const pos = store([current, other]);
    assert.equal(clearObsoleteRefundOrders(pos, { id: 18, remaining_amount: 50 }), false);
    assert.equal(pos.removed.length, 0);
});

test("recuperación repetida no crea carritos extra ni toca tickets finalizados", () => {
    const stale = order(18, -283.64), finalized = order(18, -283.64, true);
    const pos = store([stale, finalized]);
    clearObsoleteRefundOrders(pos, { id: 18, remaining_amount: 0 });
    clearObsoleteRefundOrders(pos, { id: 18, remaining_amount: 0 });
    assert.equal(pos.removed.length, 1);
    assert.equal(pos.orders.length, 2);
    assert.ok(pos.orders.includes(finalized));
});

test("retira borrador de fondo sin cambiar la venta seleccionada", () => {
    const sale = order(false, 400), stale = order(18, -283.64);
    const pos = store([sale, stale], sale);
    clearObsoleteRefundOrders(pos, { id: 18, remaining_amount: 0 });
    assert.equal(pos.selected, sale);
    assert.deepEqual(pos.orders, [sale]);
});
