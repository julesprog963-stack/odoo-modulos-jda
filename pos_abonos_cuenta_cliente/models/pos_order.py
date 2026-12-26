# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class PosOrder(models.Model):
    _inherit = "pos.order"

    customer_account_payment_account_id = fields.Many2one(
        "pos.customer.account",
        string="Saldo de cuenta de cliente abonado",
        readonly=True,
        copy=False,
        check_company=True,
    )

    @api.model
    def _order_fields(self, ui_order):
        vals = super()._order_fields(ui_order)
        account_id = ui_order.get("customer_account_payment_account_id") or False
        if isinstance(account_id, (list, tuple)):
            account_id = account_id[0] if account_id else False
        vals["customer_account_payment_account_id"] = account_id
        return vals

    def _export_for_ui(self, order):
        """Conserva el vínculo al saldo cuando una orden borrador pasa a caja central."""
        result = super()._export_for_ui(order)
        result["customer_account_payment_account_id"] = order.customer_account_payment_account_id.id
        return result

    @api.model
    def _process_order(self, order, draft, existing_order):
        pos_order_id = super()._process_order(order, draft, existing_order)
        if not draft:
            self.browse(pos_order_id)._process_customer_account()
        return pos_order_id

    def _get_customer_account_payment_lines(self):
        self.ensure_one()
        return self.payment_ids.filtered(
            lambda payment: payment.payment_method_id.is_customer_account_method and payment.amount != 0
        )

    def _get_customer_account_service_amount(self):
        """Obtiene el importe del servicio de abono, incluso en tickets mixtos."""
        self.ensure_one()
        product_template = self.env.ref(
            "pos_abonos_cuenta_cliente.product_template_customer_account_payment",
            raise_if_not_found=False,
        )
        product = product_template.product_variant_id if product_template else self.env["product.product"]
        service_lines = self.lines.filtered(lambda line: line.product_id == product)
        if len(service_lines) != 1:
            raise UserError(_("El ticket de abono debe contener un solo servicio de abono a cuenta de cliente."))
        service_line = service_lines
        if self.currency_id.compare_amounts(service_line.qty, 1.0) != 0:
            raise UserError(_("El servicio de abono a cuenta de cliente debe tener cantidad uno."))
        amount = service_line.price_subtotal_incl
        if self.currency_id.compare_amounts(amount, 0.0) <= 0:
            raise UserError(_("El importe del servicio de abono a cuenta de cliente debe ser mayor que cero."))
        return amount

    def _require_customer_account_signature(self):
        """A charge on account is valid only with the customer's consent."""
        self.ensure_one()
        if not self.pos_customer_signature:
            raise UserError(
                _("La cuenta de cliente requiere la firma de conformidad antes de validar.")
            )

    def _process_customer_account(self):
        self.ensure_one()
        account_method_payments = self._get_customer_account_payment_lines()
        linked_account = self.customer_account_payment_account_id.exists()

        if account_method_payments:
            if linked_account:
                raise UserError(_("Un ticket de abono no puede usar el método de pago de cuenta de cliente."))
            if not self.config_id.is_customer_account_cashier:
                raise UserError(_("Los abonos a cuenta de cliente no están habilitados en este Punto de Venta."))
            if not self.partner_id:
                raise UserError(_("Selecciona un cliente antes de usar el método de pago de cuenta de cliente."))
            if self.amount_total <= 0:
                raise UserError(_("Los cargos a cuenta de cliente solo son válidos para ventas con importe positivo."))
            self._require_customer_account_signature()
            amount = sum(account_method_payments.mapped("amount"))
            if self.currency_id.compare_amounts(amount, 0.0) <= 0:
                raise UserError(_("El importe a cuenta de cliente debe ser mayor que cero."))
            self.env["pos.customer.account"].create_from_pos_order(self, amount)
            return

        if linked_account:
            self._register_customer_account_payment(linked_account)

    def _get_customer_account_cash_rounding_credit(self, account_amount, payment_lines):
        """Allow only the rounding difference accepted by core for a pure abono."""
        self.ensure_one()
        if not self.config_id.cash_rounding or len(self.lines) != 1:
            return 0.0
        if not payment_lines or any(
            not payment.payment_method_id.is_cash_count for payment in self.payment_ids
        ):
            return 0.0
        if self.currency_id.compare_amounts(self.amount_total, account_amount) != 0:
            return 0.0

        rounded_amount = self._get_rounded_amount(account_amount)
        rounding_difference = account_amount - rounded_amount
        if self.currency_id.compare_amounts(rounding_difference, 0.0) <= 0:
            return 0.0
        net_paid = sum(
            self.payment_ids.filtered(
                lambda payment: not payment.payment_method_id.is_customer_account_method
            ).mapped("amount")
        )
        if (
            self.currency_id.compare_amounts(net_paid, rounded_amount) != 0
            or not self._is_pos_order_paid()
        ):
            return 0.0

        shortfall = account_amount - sum(payment_lines.mapped("amount"))
        if (
            self.currency_id.compare_amounts(shortfall, 0.0) > 0
            and self.currency_id.compare_amounts(shortfall, rounding_difference) <= 0
        ):
            return shortfall
        return 0.0

    def _register_customer_account_payment(self, account):
        self.ensure_one()
        account = account.sudo().exists()
        if not account:
            raise UserError(_("El saldo de cuenta de cliente seleccionado ya no existe."))
        account.flush_recordset()
        self.env.cr.execute("SELECT id FROM pos_customer_account WHERE id = %s FOR UPDATE", [account.id])
        account.invalidate_recordset()
        if not self.config_id.is_customer_account_cashier:
            raise UserError(_("Los abonos a cuenta de cliente no están habilitados en este Punto de Venta."))
        if account.company_id != self.company_id or account.partner_id != self.partner_id:
            raise UserError(_("El cliente del abono debe coincidir con el saldo de cuenta de cliente seleccionado."))
        if self.env["pos.customer.account.payment"].sudo().search_count([("pos_order_id", "=", self.id)]):
            return
        if account.state != "open":
            raise UserError(_("Este saldo de cuenta de cliente ya fue liquidado."))

        account_amount = self._get_customer_account_service_amount()
        if self.currency_id.compare_amounts(account_amount, account.remaining_amount) > 0:
            raise UserError(_("El abono no puede ser mayor que el saldo pendiente de la cuenta de cliente."))

        payment_lines = self.payment_ids.filtered(
            lambda payment: payment.amount > 0
            and not payment.is_change
            and not payment.payment_method_id.is_customer_account_method
        )
        paid_amount = sum(payment_lines.mapped("amount"))
        if self.currency_id.compare_amounts(paid_amount, 0.0) <= 0:
            raise UserError(_("Registra un método de pago con importe positivo para el abono a cuenta de cliente."))
        rounding_credit = 0.0
        if self.currency_id.compare_amounts(paid_amount, account_amount) < 0:
            rounding_credit = self._get_customer_account_cash_rounding_credit(
                account_amount, payment_lines
            )
            if not rounding_credit:
                raise UserError(_("El pago del ticket no cubre el importe del abono a cuenta de cliente."))

        amount_to_apply = account_amount
        values = []
        rounding_payment = payment_lines.filtered(
            lambda payment: payment.payment_method_id.is_cash_count
        ).sorted("id")[-1:]
        for payment in payment_lines.sorted("id"):
            available_amount = payment.amount
            if payment == rounding_payment:
                # Core posts the configured cash-rounding difference at session
                # closing. Preserve the exact account credit and payment rows.
                available_amount += rounding_credit
            applied_amount = min(available_amount, amount_to_apply)
            if self.currency_id.compare_amounts(applied_amount, 0.0) <= 0:
                continue
            values.append(
                {
                    "account_id": account.id,
                    "pos_order_id": self.id,
                    "pos_payment_id": payment.id,
                    "amount": applied_amount,
                }
            )
            amount_to_apply -= applied_amount
            if self.currency_id.compare_amounts(amount_to_apply, 0.0) <= 0:
                break

        if self.currency_id.compare_amounts(amount_to_apply, 0.0) > 0:
            raise UserError(_("No fue posible aplicar por completo el importe del abono a cuenta de cliente."))
        self.env["pos.customer.account.payment"].sudo().create(
            values
        )


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    is_customer_account_payment_line = fields.Boolean(
        string="Renglón técnico de abono a cuenta de cliente",
        compute="_compute_is_customer_account_payment_line",
        store=True,
        index=True,
    )

    @api.depends("product_id")
    def _compute_is_customer_account_payment_line(self):
        product_template = self.env.ref(
            "pos_abonos_cuenta_cliente.product_template_customer_account_payment",
            raise_if_not_found=False,
        )
        product = product_template.product_variant_id if product_template else self.env["product.product"]
        for line in self:
            line.is_customer_account_payment_line = line.product_id == product
