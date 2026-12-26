/** @odoo-module **/

import {
    canAutoCaptureOriginCashier,
    getOriginCashierName,
    isOriginCashierChangeLocked,
    normalizeOriginCashierId,
} from "@pos_origin_cashier/js/origin_cashier_utils";

QUnit.module("POS Origin Cashier locking", () => {
    QUnit.test("a synchronized draft keeps the sender", (assert) => {
        assert.ok(
            isOriginCashierChangeLocked({ server_id: 42, origin_cashier_id: 7, state: "draft", finalized: false })
        );
        assert.ok(
            isOriginCashierChangeLocked({ backendId: 42, origin_cashier_id: 7, state: undefined, finalized: false })
        );
    });

    QUnit.test("an unsent order can record its sender", (assert) => {
        assert.notOk(isOriginCashierChangeLocked({ state: "draft", finalized: false }));
        assert.notOk(isOriginCashierChangeLocked({ server_id: 42, state: "draft", finalized: false }));
    });

    QUnit.test("closed and finalized orders remain locked", (assert) => {
        for (const state of ["paid", "done", "invoiced", "cancel"]) {
            assert.ok(isOriginCashierChangeLocked({ state }), `${state} must be locked`);
        }
        assert.ok(isOriginCashierChangeLocked({ state: "draft", finalized: true }));
    });

    QUnit.test("normalizes many2one payloads without losing the employee id", (assert) => {
        assert.strictEqual(normalizeOriginCashierId([42, "Ana"]), 42);
        assert.strictEqual(normalizeOriginCashierId("42"), 42);
        assert.strictEqual(normalizeOriginCashierId(false), null);
        assert.strictEqual(normalizeOriginCashierId("invalid"), null);
    });

    QUnit.test("uses the persisted name when the employee is not loaded in the POS", (assert) => {
        assert.strictEqual(
            getOriginCashierName({}, 42, "Ana Vendedora"),
            "Ana Vendedora"
        );
        assert.strictEqual(
            getOriginCashierName({ 42: { name: "Ana Actualizada" } }, 42, "Ana Vendedora"),
            "Ana Actualizada"
        );
        assert.strictEqual(getOriginCashierName({}, 42), null);
    });

    QUnit.test("never prints an employee id as the cashier name", (assert) => {
        assert.strictEqual(getOriginCashierName({}, 42, 42), null);
        assert.strictEqual(getOriginCashierName({}, 42, "42"), null);
        assert.strictEqual(getOriginCashierName({ 42: { name: "Ana" } }, 42, "42"), "Ana");
        assert.strictEqual(getOriginCashierName(new Map([[42, { name: "Ana" }]]), 42), "Ana");
        assert.strictEqual(getOriginCashierName({}, 42, [42, "Ana"]), "Ana");
    });

    QUnit.test("does not auto-assign an existing order to the current cashier", (assert) => {
        assert.ok(canAutoCaptureOriginCashier({}));
        assert.notOk(canAutoCaptureOriginCashier({ server_id: 10 }));
        assert.notOk(canAutoCaptureOriginCashier({ backendId: 10 }));
        assert.notOk(canAutoCaptureOriginCashier({ local_saved_order_id: 10 }));
    });
});
