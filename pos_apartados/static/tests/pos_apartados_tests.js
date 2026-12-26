/** @odoo-module **/

import {
    getApartadoTicketCustomerName,
    getApartadoTicketNote,
    isValidCustomerPhone,
    normalizeCustomerPhone,
} from "@pos_apartados/js/pos_apartados_utils";

QUnit.module("POS Apartados", () => {
    QUnit.test("normaliza y exige un telefono de diez digitos", (assert) => {
        assert.strictEqual(normalizeCustomerPhone("33 1234-5678"), "3312345678");
        assert.ok(isValidCustomerPhone("33 1234-5678"));
        assert.notOk(isValidCustomerPhone("331234567"));
        assert.notOk(isValidCustomerPhone("33123456789"));
    });

    QUnit.test("incluye al cliente en la nota impresa de un abono", (assert) => {
        assert.strictEqual(
            getApartadoTicketNote({
                name: "APA-0001",
                customer_name: "Mariana Lopez",
                lines: [{ qty: 2, product_name: "Cadena" }],
            }),
            "Abono apartado APA-0001\n2 x Cadena"
        );
    });

    QUnit.test("obtiene el cliente del payload o de tickets anteriores", (assert) => {
        assert.strictEqual(
            getApartadoTicketCustomerName({ customer_name: "Mariana Lopez" }),
            "Mariana Lopez"
        );
        assert.strictEqual(
            getApartadoTicketCustomerName(null, ["Abono apartado APA-0001\nCliente: Marco Ruiz"], true),
            "Marco Ruiz"
        );
        assert.strictEqual(
            getApartadoTicketCustomerName(null, ["Anticipo de encargo\nCliente: Julio"]),
            ""
        );
    });
});
