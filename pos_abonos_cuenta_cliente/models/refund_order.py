from odoo import _, api, fields, models
from odoo.exceptions import UserError
from .refund_credit import ORIGIN_TOKEN


class PosOrder(models.Model):
    _inherit = "pos.order"
    customer_refund_credit_origin = fields.Boolean(readonly=True, copy=False, string="Devolución convertida en saldo a favor")
    customer_refund_credit_id = fields.Many2one("pos.customer.refund.credit", readonly=True, copy=False, check_company=True, string="Remanente de devolución")

    @api.model
    def _order_fields(self, ui_order):
        values = super()._order_fields(ui_order)
        values["customer_refund_credit_id"] = ui_order.get("customer_refund_credit_id") or False
        if self.env.context.get("_customer_credit_origin") is ORIGIN_TOKEN:
            values["customer_refund_credit_origin"] = True
        return values

    def _export_for_ui(self, order):
        result = super()._export_for_ui(order)
        result["customer_refund_credit_id"] = order.customer_refund_credit_id.id
        return result

    @api.model
    def _process_order(self, order, draft, existing_order):
        data = order.get("data", {})
        if self.env["pos.customer.refund.credit"].sudo().search_count([("source_order_id.pos_reference", "=", data.get("name"))]):
            raise UserError(_("Esta devolución ya fue confirmada. Recupera su saldo a favor; no vuelvas a cobrarla."))
        credit_id = data.get("customer_refund_credit_id")
        if credit_id:
            session = self.env["pos.customer.refund.credit"]._scope(data["pos_session_id"])
            credit = self.env["pos.customer.refund.credit"].sudo().browse(credit_id).exists()
            if not credit:
                raise UserError(_("No se encontró el saldo a favor."))
            credit._check_scope(session)
            credit._lock()
            if credit.payout_order_id:
                raise UserError(_("El remanente de esta devolución ya fue entregado."))
        return super()._process_order(order, draft, existing_order)

    def _process_customer_account(self):
        self.ensure_one()
        if self.customer_refund_credit_origin:
            if self.env.context.get("_customer_credit_origin") is not ORIGIN_TOKEN:
                raise UserError(_("Confirma la devolución desde su pantalla de aplicación a deuda."))
            return
        if self.customer_refund_credit_id:
            self._validate_refund_payout()
            self.customer_refund_credit_id.sudo().payout_order_id = self
            return
        return super()._process_customer_account()

    def _validate_refund_payout(self):
        """Valida el remanente tanto para efectivo como para vales."""
        self.ensure_one()
        credit = self.customer_refund_credit_id.sudo()
        if not credit:
            raise UserError(_("El ticket no tiene un saldo a favor de origen."))
        credit._lock()
        remaining = credit.amount - sum(credit.payment_ids.mapped("amount"))
        product = self.env.ref("pos_abonos_cuenta_cliente.product_template_customer_account_payment").product_variant_id
        if (credit.payout_order_id and credit.payout_order_id != self
                or credit.partner_id != self.partner_id or credit.company_id != self.company_id
                or credit.currency_id != self.currency_id or not self.config_id.is_customer_account_cashier
                or self.to_invoice or self.customer_account_payment_account_id
                or remaining <= 0 or self.currency_id.compare_amounts(-self.amount_total, remaining)
                or len(self.lines) != 1 or self.lines.product_id != product
                or self.lines.qty != -1 or self.lines.discount or self.lines.tax_ids
                or self.currency_id.compare_amounts(self.lines.price_unit, remaining)
                or self.lines.refunded_orderline_id
                or self.state not in ("paid", "done", "invoiced")):
            raise UserError(_("Devuelve exactamente el remanente disponible, sin modificar el servicio, cliente ni importe."))
        if (not self.payment_ids or any(p.amount > 0 or p.payment_method_id.type == "pay_later" for p in self.payment_ids)
                or self.currency_id.compare_amounts(sum(self.payment_ids.mapped("amount")), -remaining)):
            raise UserError(_("Selecciona cómo entregar el remanente. No se puede volver a cargar a cuenta de cliente."))
        return True

    def _is_refund_voucher_origin(self):
        self.ensure_one()
        if self.customer_refund_credit_id:
            return self._validate_refund_payout()
        return super()._is_refund_voucher_origin()
