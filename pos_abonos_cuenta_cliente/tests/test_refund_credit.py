import copy
from uuid import uuid4

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, tagged, new_test_user

TEST_SIGNATURE = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4"
    "z8DwHwAFgAI/ScL9+QAAAABJRU5ErkJggg=="
)


@tagged("post_install", "-at_install")
class TestRefundCredit(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        original_config = cls.env["pos.config"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.cash = original_config.payment_method_ids.filtered(lambda m: m.type == "cash")[:1]
        journal = cls.cash.journal_id.copy({"name": "QA Caja devoluciones", "code": "QARD"})
        cls.cash = cls.cash.copy({"name": "QA Efectivo devoluciones", "journal_id": journal.id})
        cls.credit_method = original_config.payment_method_ids.filtered(lambda m: m.is_customer_account_method and m.type == "pay_later")[:1]
        if not cls.credit_method:
            cls.credit_method = cls.env["pos.payment.method"].create({"name": "QA Cuenta de cliente", "is_customer_account_method": True, "split_transactions": True})
        cls.voucher_method = cls.env["pos.payment.method"].search([
            ("company_id", "=", cls.env.company.id), ("is_pos_refund_voucher_method", "=", True)], limit=1)
        cls.config = original_config.copy({"name": "QA Devoluciones aisladas", "cash_control": False,
            "is_customer_account_cashier": True, "payment_method_ids": [(6, 0, (cls.cash | cls.credit_method | cls.voucher_method).ids)]})
        cls.session = cls.env["pos.session"].create({"config_id": cls.config.id, "user_id": cls.env.uid})
        if cls.session.state != "opened":
            cls.session.set_cashbox_pos(0, "Apertura QA transaccional")
        cls.partner = cls.env["res.partner"].create({"name": "QA Joaquín devoluciones"})
        cls.product = cls.env["product.product"].create({"name": "QA Mercancía devolución", "type": "consu", "list_price": 200, "taxes_id": [(5, 0, 0)]})
        cls.model = cls.env["pos.customer.refund.credit"]

    def _order(self, amount, suffix, method=None, technical=False):
        product = self.env.ref("pos_abonos_cuenta_cliente.product_template_customer_account_payment").product_variant_id if technical else self.product
        order = self.env["pos.order"].create({
            "session_id": self.session.id, "partner_id": self.partner.id,
            "pos_reference": "Orden 99999-999-" + suffix, "pricelist_id": self.config.pricelist_id.id,
            "amount_tax": 0, "amount_total": amount, "amount_paid": amount, "amount_return": 0,
            "pos_customer_signature": TEST_SIGNATURE,
            "lines": [(0, 0, {"name": product.name, "product_id": product.id,
                "qty": 1 if amount > 0 else -1, "price_unit": abs(amount), "price_subtotal": amount,
                "price_subtotal_incl": amount, "tax_ids": [(5, 0, 0)]})],
        })
        self.env["pos.payment"].create({"pos_order_id": order.id, "payment_method_id": (method or self.cash).id,
                                       "amount": amount, "payment_date": fields.Datetime.now()})
        order.action_pos_order_paid()
        return order

    def _scenario(self):
        sold = self._order(200, "00001")
        debt100 = self._order(100, "00002", self.credit_method)
        debt50 = self._order(50, "00003", self.credit_method)
        debt100._process_customer_account()
        debt50._process_customer_account()
        accounts = self.env["pos.customer.account"].search([("source_order_id", "in", (debt100 | debt50).ids)], order="id")
        data = sold._export_for_ui(sold)
        data.update(name="Orden 99999-999-00004", uid="99999-999-00004", id=False, server_id=False,
                    amount_total=-200, amount_tax=0, amount_paid=0, amount_return=0, statement_ids=[], sequence_number=900004)
        for row in data["lines"]:
            row[2].update(qty=-1, price_subtotal=-200, price_subtotal_incl=-200, refunded_orderline_id=sold.lines.id)
            row[2].pop("id", None)
        return data, accounts

    def _apply(self, data, account, amount, credit_id=False, key=None):
        return self.model.apply_to_account(self.session.id, credit_id, data, account.id, amount, key or str(uuid4()))

    def test_200_settles_100_and_50_and_cash_payout_is_only_50(self):
        data, accounts = self._scenario()
        key = str(uuid4())
        first = self._apply(data, accounts[0], 100, key=key)
        self.assertEqual(first["credit"]["remaining_amount"], 100)
        self.assertEqual(accounts[0].state, "paid")
        retry = self._apply(data, accounts[0], 100, key=key)
        self.assertEqual(retry["receipt"]["folio"], first["receipt"]["folio"])
        second = self._apply(False, accounts[1], 50, first["credit"]["id"])
        self.assertEqual(second["credit"]["remaining_amount"], 50)
        self.assertEqual(second["accounts"], [])
        credit = self.model.browse(first["credit"]["id"])
        self.assertEqual(len(credit.payment_ids), 2)
        self.assertFalse(credit.payment_ids.pos_payment_id, "Aplicar devolución no debe generar entradas de caja")
        self.assertEqual(credit.source_order_id.payment_ids.payment_method_id, self.credit_method)
        self.assertEqual(credit.source_order_id.payment_ids.amount, -200)
        payout = self._order(-50, "00005", technical=True)
        payout.customer_refund_credit_id = credit
        payout._process_customer_account()
        self.assertEqual(credit.remaining_amount, 0)
        self.assertEqual(payout.payment_ids.amount, -50)
        prepared = self.session._prepare_line(payout.lines)
        self.assertEqual(prepared["income_account_id"], self.partner.commercial_partner_id.property_account_receivable_id.id)
        self.assertTrue(payout.lines.is_customer_account_payment_line)
        accounts[0].source_order_id.write(
            {
                "pos_customer_signature_name": "QA Firma cliente",
                "pos_customer_signature_date": fields.Datetime.now(),
            }
        )
        details = self.env["pos.customer.account"].get_account_details(self.session.id, accounts[0].id)
        self.assertEqual(details["payments"][-1]["payment_method"], "Saldo a favor por devolución")
        self.assertTrue(details["signature"])
        self.assertEqual(details["signature_name"], "QA Firma cliente")
        self.assertTrue(details["signature_date"])

    def test_excess_or_wrong_customer_rolls_back_entire_refund(self):
        data, accounts = self._scenario()
        with self.assertRaises(UserError), self.cr.savepoint():
            self._apply(data, accounts[0], 101)
        self.assertFalse(self.model.search([("partner_id", "=", self.partner.id)]))
        self.assertEqual(accounts[0].remaining_amount, 100)
        other = self.env["res.partner"].create({"name": "QA Otro cliente"})
        modified = copy.deepcopy(data)
        modified["partner_id"] = other.id
        with self.assertRaises(UserError), self.cr.savepoint():
            self._apply(modified, accounts[0], 100)

    def test_rejects_changed_prices_and_fake_refunds(self):
        data, accounts = self._scenario()
        for field, value in [("price_unit", 300), ("refunded_orderline_id", False), ("qty", -2)]:
            bad = copy.deepcopy(data)
            bad["lines"][0][2][field] = value
            with self.assertRaises(UserError), self.cr.savepoint():
                self._apply(bad, accounts[0], 100)

    def test_rejects_non_create_orm_commands_without_creating_credit(self):
        """Una línea validada nunca puede cambiar de semántica al persistirse."""
        data, accounts = self._scenario()
        for opcode in (False, 1, 2, 3, 4, 5, 6):
            bad = copy.deepcopy(data)
            bad["lines"][0][0] = opcode
            with self.assertRaises(UserError), self.cr.savepoint():
                self._apply(bad, accounts[0], 100)
            self.assertFalse(self.model.search([("partner_id", "=", self.partner.id)]))
            self.assertEqual(accounts[0].remaining_amount, 100)

    def test_rejects_malformed_refund_line_command(self):
        data, accounts = self._scenario()
        data["lines"] = [[0, 0, "not-a-dictionary"]]
        with self.assertRaises(UserError), self.cr.savepoint():
            self._apply(data, accounts[0], 100)
        self.assertFalse(self.model.search([("partner_id", "=", self.partner.id)]))

    def test_synced_refund_draft_does_not_block_its_own_application(self):
        """POS syncs the refund draft before applying it to a pending debt."""
        data, accounts = self._scenario()
        self.env["pos.order"].create_from_ui([{"data": copy.deepcopy(data)}], draft=True)

        result = self._apply(data, accounts[0], 100)

        credit = self.model.browse(result["credit"]["id"])
        original = self.env["pos.order.line"].browse(data["lines"][0][2]["refunded_orderline_id"])
        self.assertEqual(credit.source_order_id.state, "paid")
        self.assertEqual(credit.source_order_id.lines.refunded_orderline_id.id, data["lines"][0][2]["refunded_orderline_id"])
        self.assertEqual(credit.source_order_id.lines.qty, -1)
        self.assertEqual(original.refunded_qty, 1, "La línea original debe quedar agotada para otro reembolso.")

    def test_confirmed_refund_creates_inventory_return_in_real_time(self):
        """A confirmed merchandise return restores stock when the session is real time."""
        self.product.type = "product"
        self.session.update_stock_at_closing = False
        data, accounts = self._scenario()

        result = self._apply(data, accounts[0], 100)

        refund = self.model.browse(result["credit"]["id"]).source_order_id
        self.assertTrue(refund.picking_ids)
        self.assertEqual(refund.picking_ids.move_ids.product_id, self.product)
        self.assertEqual(refund.picking_ids.move_ids.product_uom_qty, 1)

    def test_fully_applied_credit_cannot_be_paid_out(self):
        data, accounts = self._scenario()
        result = self._apply(data, accounts[0], 100)
        credit = self.model.browse(result["credit"]["id"])
        accounts[1].charge_amount = 100
        self._apply(False, accounts[1], 100, credit.id)
        self.assertEqual(credit.remaining_amount, 0)
        payout = self._order(-1, "00006", technical=True)
        payout.customer_refund_credit_id = credit
        with self.assertRaises(UserError), self.cr.savepoint():
            payout._process_customer_account()

    def test_recovery_after_response_loss_and_request_tampering(self):
        data, accounts = self._scenario()
        key = str(uuid4())
        first = self._apply(data, accounts[0], 100, key=key)
        recovery = self.model.recover_attempt(self.session.id, key, self.partner.id)
        self.assertEqual(recovery["receipt"], first["receipt"])
        with self.assertRaises(UserError), self.cr.savepoint():
            self._apply(False, accounts[1], 50, first["credit"]["id"], key=key)

    def test_non_pos_user_cannot_apply_or_read_credit(self):
        user = new_test_user(self.env(context={**self.env.context, "no_reset_password": True}), login="qa_refund_no_pos", groups="base.group_user")
        with self.assertRaises(AccessError):
            self.model.with_user(user).get_customer_balances(self.session.id, self.partner.id)

    def test_payout_to_customer_account_rejected(self):
        data, accounts = self._scenario()
        first = self._apply(data, accounts[0], 100)
        payout = self._order(-100, "00007", self.credit_method, technical=True)
        payout.customer_refund_credit_id = first["credit"]["id"]
        with self.assertRaises(UserError), self.cr.savepoint():
            payout._process_customer_account()

    def test_voucher_remainder_uses_integrated_module_through_create_from_ui(self):
        self.assertFalse(self.env["ir.module.module"].search_count([
            ("name", "=", "pos_abonos_vales"), ("state", "=", "installed")]),
            "La integración debe funcionar sin el módulo puente")
        data, accounts = self._scenario()
        result = self._apply(data, accounts[0], 100)
        credit_id = result["credit"]["id"]
        self._apply(False, accounts[1], 50, credit_id)
        voucher_method = self.voucher_method
        self.assertTrue(voucher_method, "Se requiere el método de vales de la instalación local")
        # Usar el exportador real con un borrador sin persistir otro pago.
        technical = self.env.ref("pos_abonos_cuenta_cliente.product_template_customer_account_payment").product_variant_id
        ui = copy.deepcopy(data)
        ui.update(name="Orden 99999-999-00008", uid="99999-999-00008", amount_total=-50,
                  amount_paid=-50, customer_refund_credit_id=credit_id,
                  pos_refund_voucher_issue_requested=True,
                  statement_ids=[[0, 0, {"amount": -50, "payment_method_id": voucher_method.id,
                                         "name": fields.Datetime.to_string(fields.Datetime.now())}]])
        ui["lines"][0][2].update(product_id=technical.id, qty=-1, price_unit=50,
            price_subtotal=-50, price_subtotal_incl=-50, refunded_orderline_id=False, tax_ids=[[6, 0, []]])
        response = self.env["pos.order"].create_from_ui([{"data": ui}], draft=False)
        order = self.env["pos.order"].browse(response[0]["id"])
        self.assertEqual(order.issued_refund_voucher_id.amount, 50)
        self.assertEqual(order.customer_refund_credit_id.remaining_amount, 0)
        self.assertEqual(order.customer_refund_credit_id.payout_order_id, order)
        self.assertEqual(len(order.customer_refund_credit_id.payment_ids), 2)
        self.assertTrue(response[0].get("pos_refund_voucher"))
        self.assertFalse(order.lines.refunded_orderline_id, "El remanente no devuelve mercancía por segunda vez")
        self.env["pos.order"].create_from_ui([{"data": ui}], draft=False)
        self.assertEqual(self.env["pos.refund.voucher"].search_count([("origin_pos_order_id", "=", order.id)]), 1)
