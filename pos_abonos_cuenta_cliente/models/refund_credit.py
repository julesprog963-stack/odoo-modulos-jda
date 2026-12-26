"""Crédito respaldado por una devolución real; aplicaciones sin efectivo."""
import copy
import math

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

ORIGIN_TOKEN = object()  # No es reproducible mediante un contexto JSON-RPC.


def _is_finite_number(value):
    """Evita que datos JSON malformados lleguen a cálculos monetarios."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class RefundCredit(models.Model):
    _name = "pos.customer.refund.credit"
    _description = "Saldo a favor por devolución"
    _rec_name = "source_order_id"
    _order = "id desc"

    source_order_id = fields.Many2one("pos.order", required=True, ondelete="restrict", string="Devolución de origen")
    partner_id = fields.Many2one(related="source_order_id.partner_id", store=True, string="Cliente")
    company_id = fields.Many2one(related="source_order_id.company_id", store=True)
    currency_id = fields.Many2one(related="source_order_id.currency_id", store=True)
    amount = fields.Monetary(required=True, readonly=True, string="Saldo original")
    payment_ids = fields.One2many("pos.customer.account.payment", "refund_credit_id", string="Aplicaciones a deuda")
    payout_order_id = fields.Many2one("pos.order", readonly=True, ondelete="restrict", string="Ticket de entrega del remanente")
    remaining_amount = fields.Monetary(compute="_compute_remaining", store=True, string="Disponible")
    _sql_constraints = [("source_unique", "unique(source_order_id)", "Esta devolución ya tiene un saldo a favor.")]

    @api.depends("amount", "payment_ids.amount", "payout_order_id")
    def _compute_remaining(self):
        for credit in self:
            credit.remaining_amount = 0 if credit.payout_order_id else credit.amount - sum(credit.payment_ids.mapped("amount"))

    @api.model
    def _scope(self, session_id):
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError(_("Se requieren permisos de Punto de Venta."))
        return self.env["pos.customer.account"]._get_pos_session_scope(session_id)

    def _check_scope(self, session):
        self.ensure_one()
        if self.company_id != session.company_id or self.currency_id != session.currency_id:
            raise AccessError(_("El saldo a favor no pertenece a esta compañía o moneda."))

    def _lock(self):
        self.ensure_one()
        self.flush_recordset()
        self.env.cr.execute("SELECT id FROM pos_customer_refund_credit WHERE id=%s FOR UPDATE", [self.id])
        self.invalidate_recordset()

    @api.model
    def get_customer_balances(self, session_id, partner_id):
        session = self._scope(session_id)
        domain = [("partner_id", "=", partner_id), ("company_id", "=", session.company_id.id),
                  ("currency_id", "=", session.currency_id.id)]
        accounts = self.env["pos.customer.account"].sudo().search(domain + [("state", "=", "open")])
        credits = self.sudo().search(domain + [("remaining_amount", ">", 0)])
        return {"accounts": [a._export_for_pos() for a in accounts], "credits": [c._export() for c in credits]}

    def _export(self):
        self.ensure_one()
        return {"id": self.id, "partner_id": self.partner_id.id, "partner_name": self.partner_id.display_name,
                "reference": self.source_order_id.pos_reference, "amount": self.amount,
                "remaining_amount": self.remaining_amount,
                "receipts": [p._refund_receipt() for p in self.payment_ids.sorted("id")]}

    @api.model
    def get_details(self, session_id, credit_id):
        session = self._scope(session_id)
        credit = self.sudo().browse(credit_id).exists()
        if not credit:
            raise UserError(_("No se encontró el saldo a favor."))
        credit._check_scope(session)
        return {"credit": credit._export(), **self.get_customer_balances(session_id, credit.partner_id.id)}

    @api.model
    def recover_attempt(self, session_id, request_key, partner_id):
        session = self._scope(session_id)
        payment = self.env["pos.customer.account.payment"].sudo().search([
            ("refund_request_key", "=", request_key), ("partner_id", "=", partner_id),
            ("company_id", "=", session.company_id.id)], limit=1)
        if not payment:
            return False
        payment.refund_credit_id._check_scope(session)
        return {**self.get_details(session_id, payment.refund_credit_id.id), "receipt": payment._refund_receipt()}

    @api.model
    def _refund_line_values(self, ui_order):
        """Acepta únicamente comandos ``create`` que provienen del POS.

        Los comandos ORM distintos de ``(0, 0, values)`` no representan una
        devolución nueva. En particular, ``(5, 0, values)`` borra renglones al
        crear la orden y antes permitía generar un saldo sin mercancía.
        """
        commands = ui_order.get("lines") or []
        if not isinstance(commands, list) or not commands:
            raise UserError(_("Solo se puede aplicar una devolución vinculada al ticket original."))
        values = []
        for command in commands:
            if (not isinstance(command, (list, tuple)) or len(command) != 3
                    or not isinstance(command[0], int) or isinstance(command[0], bool) or command[0] != 0
                    or not isinstance(command[1], int) or isinstance(command[1], bool) or command[1] != 0
                    or not isinstance(command[2], dict)):
                raise UserError(_("La devolución contiene un formato de renglón no válido."))
            values.append(copy.deepcopy(command[2]))
        return values

    @api.model
    def _prepare_origin(self, session, ui_order):
        """Valida cantidades e importes contra el ticket vendido, no contra el navegador."""
        if not isinstance(ui_order, dict):
            raise UserError(_("La devolución contiene un formato no válido."))
        data = copy.deepcopy(ui_order)
        if data.get("pos_session_id") != session.id or not data.get("partner_id"):
            raise UserError(_("Selecciona un cliente y utiliza la sesión actual."))
        if data.get("to_invoice") or data.get("customer_account_payment_account_id"):
            raise UserError(_("Este flujo requiere una devolución de mercancía sin factura nueva ni servicio de abono."))
        if data.get("statement_ids"):
            raise UserError(_("Retira los métodos de pago antes de aplicar la devolución a una deuda."))
        lines = self._refund_line_values(data)
        if any(not isinstance(vals.get("refunded_orderline_id"), int)
               or isinstance(vals.get("refunded_orderline_id"), bool)
               or vals["refunded_orderline_id"] <= 0 for vals in lines):
            raise UserError(_("Solo se puede aplicar una devolución vinculada al ticket original."))
        ids = [vals["refunded_orderline_id"] for vals in lines]
        if len(ids) != len(set(ids)):
            raise UserError(_("La devolución contiene renglones de origen repetidos."))
        self.env.cr.execute("SELECT id FROM pos_order_line WHERE id IN %s ORDER BY id FOR UPDATE", [tuple(ids)])
        originals = self.env["pos.order.line"].browse(ids).exists()
        originals.check_access_rights("read")
        originals.check_access_rule("read")
        originals.invalidate_recordset()
        total = 0
        for vals in lines:
            original = originals.filtered(lambda line: line.id == vals["refunded_orderline_id"])
            qty = vals.get("qty", 0)
            # POS sincroniza la devolución en curso como borrador antes de
            # confirmar esta RPC. `refunded_qty` incluye ese borrador, por lo
            # que solo deben contarse devoluciones ya confirmadas.
            confirmed_refunded_qty = -sum(
                original.refund_orderline_ids.filtered(
                    lambda refund_line: refund_line.order_id.state in ("paid", "done", "invoiced")
                ).mapped("qty")
            )
            if (not original or not _is_finite_number(qty) or qty >= 0 or original.qty <= 0
                    or original.is_customer_account_payment_line
                    or original.order_id.state not in ("paid", "done", "invoiced")
                    or original.order_id.partner_id.id != data["partner_id"]
                    or original.order_id.company_id != session.company_id
                    or original.order_id.currency_id != session.currency_id
                    or -qty > original.qty - confirmed_refunded_qty + 0.00001
                    or vals.get("product_id") != original.product_id.id):
                raise UserError(_("Revisa el cliente y las cantidades disponibles para devolver en el ticket original."))
            expected = session.currency_id.round(original.price_subtotal_incl * qty / original.qty)
            subtotal = session.currency_id.round(original.price_subtotal * qty / original.qty)
            for actual, value in [(vals.get("price_subtotal_incl", 0), expected),
                                  (vals.get("price_subtotal", 0), subtotal),
                                  (vals.get("price_unit", 0), original.price_unit),
                                  (vals.get("discount", 0), original.discount)]:
                if not _is_finite_number(actual) or session.currency_id.compare_amounts(actual, value):
                    raise UserError(_("El importe de devolución debe coincidir con el precio del ticket original."))
            total += expected
        if (not _is_finite_number(data.get("amount_total", 0)) or total >= 0
                or session.currency_id.compare_amounts(total, data["amount_total"])):
            raise UserError(_("El total de la devolución no coincide con sus renglones."))
        methods = session.config_id.payment_method_ids.filtered(lambda m: m.is_customer_account_method and m.type == "pay_later")
        if len(methods) != 1:
            raise UserError(_("Configura un único método Cuenta de cliente, sin diario, en este Punto de Venta."))
        data.update(amount_paid=total, amount_return=0, to_invoice=False,
                    pos_refund_voucher_issue_requested=False, pos_refund_voucher_id=False,
                    customer_refund_credit_id=False,
                    # Reconstruir los comandos evita que un opcode recibido por
                    # JSON-RPC altere el resultado después de la validación.
                    lines=[[0, 0, vals] for vals in lines],
                    statement_ids=[[0, 0, {"amount": total, "payment_method_id": methods.id,
                                            "name": fields.Datetime.to_string(fields.Datetime.now())}]])
        return data

    @api.model
    def _check_created_refund(self, session, order, data):
        """Confirma que la devolución confirmada conserva los renglones validados."""
        expected_lines = self._refund_line_values(data)
        persisted = order.lines
        if len(persisted) != len(expected_lines) or not persisted or any(not line.refunded_orderline_id for line in persisted):
            raise UserError(_("No se pudo confirmar una devolución de mercancía válida; no se aplicó ningún abono."))
        for vals in expected_lines:
            line = persisted.filtered(lambda item: item.refunded_orderline_id.id == vals["refunded_orderline_id"])
            if (len(line) != 1 or line.product_id.id != vals["product_id"]
                    or session.currency_id.compare_amounts(line.qty, vals["qty"])
                    or session.currency_id.compare_amounts(line.price_unit, vals["price_unit"])
                    or session.currency_id.compare_amounts(line.discount, vals["discount"])
                    or session.currency_id.compare_amounts(line.price_subtotal, vals["price_subtotal"])
                    or session.currency_id.compare_amounts(line.price_subtotal_incl, vals["price_subtotal_incl"])):
                raise UserError(_("No se pudo confirmar una devolución de mercancía válida; no se aplicó ningún abono."))
        if session.currency_id.compare_amounts(order.amount_total, data["amount_total"]):
            raise UserError(_("No se pudo confirmar una devolución de mercancía válida; no se aplicó ningún abono."))

    @api.model
    def apply_to_account(self, session_id, credit_id, ui_order, account_id, amount, request_key):
        session = self._scope(session_id)
        if not isinstance(request_key, str) or not 16 <= len(request_key) <= 100:
            raise UserError(_("Identificador de operación inválido."))
        if not _is_finite_number(amount):
            raise UserError(_("Importe inválido."))
        amount = session.currency_id.round(amount)
        if amount <= 0:
            raise UserError(_("El abono debe ser mayor que cero."))
        if credit_id:
            credit = self.sudo().browse(credit_id).exists()
            if not credit:
                raise UserError(_("No se encontró el saldo a favor."))
        else:
            reference = (ui_order or {}).get("name")
            if not reference:
                raise UserError(_("Falta la referencia de la devolución."))
            self.env.cr.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ["refund-credit:%s:%s" % (session.company_id.id, reference)])
            credit = self.sudo().search([("source_order_id.pos_reference", "=", reference), ("company_id", "=", session.company_id.id)], limit=1)
            if credit and (credit.partner_id.id != ui_order.get("partner_id") or credit.source_order_id.session_id != session):
                raise AccessError(_("La devolución no corresponde al cliente o sesión."))
            if not credit:
                data = self._prepare_origin(session, ui_order)
                orders = self.env["pos.order"].with_context(_customer_credit_origin=ORIGIN_TOKEN).create_from_ui([{"data": data}], draft=False)
                order = self.env["pos.order"].browse(orders[0]["id"]) if orders else self.env["pos.order"]
                if not order or order.state not in ("paid", "done", "invoiced") or not order.customer_refund_credit_origin:
                    raise UserError(_("No se pudo confirmar la devolución; no se aplicó ningún abono."))
                self._check_created_refund(session, order, data)
                credit = self.sudo().create({"source_order_id": order.id, "amount": -order.amount_total})
        credit._check_scope(session)
        credit._lock()
        previous = self.env["pos.customer.account.payment"].sudo().search([("refund_request_key", "=", request_key)], limit=1)
        if previous:
            if previous.refund_credit_id != credit or previous.account_id.id != account_id or session.currency_id.compare_amounts(previous.amount, amount):
                raise UserError(_("La operación ya existe con otros datos."))
            return {**self.get_details(session_id, credit.id), "receipt": previous._refund_receipt()}
        account = self.env["pos.customer.account"].sudo().browse(account_id).exists()
        if not account or account.partner_id != credit.partner_id or account.company_id != credit.company_id or account.currency_id != credit.currency_id:
            raise AccessError(_("La deuda debe pertenecer al mismo cliente, compañía y moneda."))
        account.flush_recordset()
        self.env.cr.execute("SELECT id FROM pos_customer_account WHERE id=%s FOR UPDATE", [account.id])
        account.invalidate_recordset()
        if credit.payout_order_id or credit.currency_id.compare_amounts(amount, credit.remaining_amount) > 0 or credit.currency_id.compare_amounts(amount, account.remaining_amount) > 0:
            raise UserError(_("El importe supera el saldo disponible o la deuda pendiente. Actualiza la consulta."))
        payment = self.env["pos.customer.account.payment"].sudo().create({
            "account_id": account.id, "pos_order_id": credit.source_order_id.id,
            "refund_credit_id": credit.id, "refund_request_key": request_key, "amount": amount,
            "refund_date": fields.Datetime.now(), "refund_debt_remaining": account.remaining_amount - amount,
            "refund_credit_remaining": credit.remaining_amount - amount,
        })
        return {**self.get_details(session_id, credit.id), "receipt": payment._refund_receipt()}


class AccountPayment(models.Model):
    _inherit = "pos.customer.account.payment"

    pos_payment_id = fields.Many2one(required=False)
    refund_credit_id = fields.Many2one("pos.customer.refund.credit", readonly=True, ondelete="restrict", index=True, string="Saldo a favor de origen")
    refund_request_key = fields.Char(readonly=True, copy=False)
    refund_date = fields.Datetime(readonly=True)
    refund_debt_remaining = fields.Monetary(readonly=True)
    refund_credit_remaining = fields.Monetary(readonly=True)
    payment_date = fields.Datetime(related=False, compute="_compute_payment_date", store=True, string="Fecha de pago")
    method_label = fields.Char(compute="_compute_method_label", string="Forma de abono")
    _sql_constraints = [
        ("refund_request_unique", "unique(refund_request_key)", "Esta aplicación ya fue registrada."),
        ("manual_reference_unique", "unique(manual_reference)", "Este abono externo o de nómina ya fue registrado."),
        (
            "payment_origin",
            "CHECK ("
            "(pos_payment_id IS NOT NULL AND refund_credit_id IS NULL AND manual_reference IS NULL) OR "
            "(pos_payment_id IS NULL AND refund_credit_id IS NOT NULL AND refund_request_key IS NOT NULL AND manual_reference IS NULL) OR "
            "(pos_payment_id IS NULL AND refund_credit_id IS NULL AND NULLIF(BTRIM(manual_reference), '') IS NOT NULL)"
            ")",
            "Cada abono requiere un pago POS, una aplicación de devolución o un abono externo/nómina.",
        ),
    ]

    @api.constrains("amount", "account_id")
    def _check_payment_amount(self):
        for payment in self:
            currency = payment.account_id.currency_id or payment.currency_id or self.env.company.currency_id
            rounding = currency.rounding or 0.01
            if currency.compare_amounts(payment.amount, 0.0) <= 0:
                raise ValidationError(_("El importe del abono debe ser mayor que cero."))
            if payment.account_id:
                total_paid = sum(payment.account_id.payment_ids.mapped("amount"))
                if total_paid > payment.account_id.charge_amount + rounding:
                    raise ValidationError(
                        _("El total de abonos no puede exceder el importe cargado a la cuenta.")
                    )

    @api.depends("pos_payment_id.payment_date", "refund_date", "manual_date")
    def _compute_payment_date(self):
        for payment in self:
            if payment.refund_credit_id:
                payment.payment_date = payment.refund_date
            elif payment.manual_reference:
                payment.payment_date = payment.manual_date
            else:
                payment.payment_date = payment.pos_payment_id.payment_date

    @api.depends("refund_credit_id", "manual_method_label", "manual_reference", "payment_method_id.name")
    def _compute_method_label(self):
        for payment in self:
            if payment.refund_credit_id:
                payment.method_label = _("Saldo a favor por devolución")
            elif payment.manual_reference:
                payment.method_label = payment.manual_method_label or _("Descuento en nómina")
            else:
                payment.method_label = payment.payment_method_id.name

    def _refund_receipt(self):
        self.ensure_one()
        debt_ref = self.account_id.reference or (
            (self.account_id.source_order_id.pos_reference or self.account_id.source_order_id.name)
            if self.account_id.source_order_id
            else ""
        )
        return {"folio": "DEV-ABONO-%s" % self.id, "customer": self.partner_id.display_name,
                "company": self.company_id.name, "date": fields.Datetime.to_string(self.payment_date),
                "origin": self.pos_order_id.pos_reference if self.pos_order_id else (self.manual_reference or ""),
                "debt": debt_ref,
                "amount": self.amount, "debt_remaining": self.refund_debt_remaining,
                "credit_remaining": self.refund_credit_remaining}
