# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_is_zero


class PosCustomerAccount(models.Model):
    _name = "pos.customer.account"
    _description = "Saldo de cuenta de cliente del POS"
    _rec_name = "reference"
    _order = "date_order desc, id desc"

    _sql_constraints = [
        (
            "source_order_unique",
            "unique(source_order_id)",
            "Una orden del POS solo puede crear un saldo de cuenta de cliente.",
        ),
    ]

    account_type = fields.Selection(
        [("pos", "Piezas / Venta POS"), ("loan", "Préstamo")],
        string="Tipo de saldo",
        required=True,
        default="pos",
        index=True,
    )
    reference = fields.Char(
        string="Referencia",
        compute="_compute_reference",
        store=True,
        index=True,
        readonly=True,
    )
    concept = fields.Char(
        string="Concepto / Motivo",
        help="Ej. Préstamo personal, herramienta, adelanto o detalle de la cuenta.",
    )
    notes = fields.Text(string="Observaciones")
    partner_id = fields.Many2one("res.partner", string="Cliente / Empleado", required=True, index=True, ondelete="restrict")
    source_order_id = fields.Many2one("pos.order", string="Ticket de origen", required=False, index=True, ondelete="restrict")
    date_order = fields.Datetime(
        string="Fecha de origen",
        compute="_compute_source_metadata",
        store=True,
        readonly=False,
        precompute=True,
        default=fields.Datetime.now,
    )
    pos_config_id = fields.Many2one(related="source_order_id.config_id", string="Punto de Venta", store=True, readonly=True)
    company_id = fields.Many2one(
        "res.company",
        string="Compañía",
        compute="_compute_source_metadata",
        store=True,
        readonly=False,
        precompute=True,
        required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Moneda",
        compute="_compute_source_metadata",
        store=True,
        readonly=False,
        precompute=True,
        required=True,
        default=lambda self: self.env.company.currency_id,
    )
    charge_amount = fields.Monetary(string="Importe cargado a cuenta", required=True)
    agreed_installment_amount = fields.Monetary(
        string="Abono acordado",
        default=0.0,
        help="Importe que se propone por defecto al registrar un abono en POS o al descontar en nómina. Puede modificarse en cada abono.",
    )
    payment_ids = fields.One2many("pos.customer.account.payment", "account_id", string="Abonos")
    paid_amount = fields.Monetary(string="Abonado", compute="_compute_amounts", store=True)
    remaining_amount = fields.Monetary(string="Pendiente", compute="_compute_amounts", store=True)
    state = fields.Selection(
        [("open", "Pendiente"), ("paid", "Liquidado")],
        string="Estado",
        compute="_compute_amounts",
        store=True,
    )

    @api.depends("source_order_id.date_order", "source_order_id.company_id", "source_order_id.currency_id")
    def _compute_source_metadata(self):
        for account in self:
            if account.source_order_id:
                account.date_order = account.source_order_id.date_order
                account.company_id = account.source_order_id.company_id
                account.currency_id = account.source_order_id.currency_id
            else:
                if not account.company_id:
                    account.company_id = self.env.company
                if not account.currency_id:
                    account.currency_id = account.company_id.currency_id or self.env.company.currency_id
                if not account.date_order:
                    account.date_order = fields.Datetime.now()

    @api.depends("account_type", "source_order_id.pos_reference", "source_order_id.name")
    def _compute_reference(self):
        for account in self:
            if account.source_order_id:
                account.reference = account.source_order_id.pos_reference or account.source_order_id.name
            elif account.id:
                account.reference = f"PREST-{account.id:05d}"
            else:
                account.reference = _("PREST-NUEVO")

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        loans = records.filtered(lambda r: not r.source_order_id and (not r.reference or r.reference == _("PREST-NUEVO")))
        if loans:
            loans._compute_reference()
        return records

    _IMMUTABLE_FIELDS_AFTER_PAYMENT = ("partner_id", "account_type", "company_id", "currency_id")

    @api.constrains("account_type", "source_order_id", "charge_amount", "agreed_installment_amount")
    def _check_account_values(self):
        for account in self:
            if account.account_type == "pos" and not account.source_order_id:
                raise ValidationError(_("Los saldos de venta POS requieren un ticket de origen."))
            if account.account_type == "loan" and account.source_order_id:
                raise ValidationError(_("Los préstamos no pueden tener un ticket de origen del POS."))
            if account.charge_amount <= 0:
                raise ValidationError(_("El importe cargado a cuenta debe ser mayor que cero."))
            if account.agreed_installment_amount < 0:
                raise ValidationError(_("El abono acordado no puede ser negativo."))

    def write(self, vals):
        protected_fields = [f for f in self._IMMUTABLE_FIELDS_AFTER_PAYMENT if f in vals]
        check_charge = "charge_amount" in vals
        if protected_fields or check_charge:
            for account in self:
                has_payments = bool(account.payment_ids) or account.paid_amount > 0
                if has_payments or account.state != "open":
                    for fname in protected_fields:
                        current = account[fname]
                        current_val = current.id if hasattr(current, "id") else current
                        if vals[fname] != current_val:
                            raise UserError(
                                _(
                                    "No se puede modificar '%s' en un saldo con abonos registrados o liquidado.",
                                    account._fields[fname].string,
                                )
                            )
                if check_charge:
                    currency = account.currency_id or self.env.company.currency_id
                    if currency.compare_amounts(vals["charge_amount"], account.paid_amount) < 0:
                        raise UserError(
                            _("El importe cargado a cuenta no puede ser menor que el importe ya abonado.")
                        )
        return super().write(vals)

    def _compute_display_name(self):
        for account in self:
            ref = account.reference or (
                (account.source_order_id.pos_reference or account.source_order_id.name)
                if account.source_order_id
                else f"PREST-{account.id or 0:05d}"
            )
            if account.concept:
                account.display_name = f"{ref} · {account.concept}"
            else:
                account.display_name = ref

    @api.depends("charge_amount", "payment_ids.amount")
    def _compute_amounts(self):
        for account in self:
            paid = sum(account.payment_ids.mapped("amount"))
            remaining = max(account.charge_amount - paid, 0.0)
            account.paid_amount = paid
            account.remaining_amount = remaining
            account.state = "paid" if float_is_zero(remaining, precision_rounding=account.currency_id.rounding or 0.01) else "open"

    @api.model
    def _get_pos_session_scope(self, session_id):
        session = self.env["pos.session"].browse(session_id).exists()
        if not session:
            raise AccessError(_("La sesión del Punto de Venta no está disponible."))
        session.check_access_rights("read")
        session.check_access_rule("read")
        if session.state != "opened":
            raise UserError(_("Abre una sesión del Punto de Venta antes de consultar los abonos pendientes."))
        if not session.config_id.is_customer_account_cashier:
            raise AccessError(_("Los abonos a cuenta de cliente no están habilitados en este Punto de Venta."))
        return session

    @api.model
    def _get_pos_account_domain(self, company_id, search_term="", include_paid=False):
        domain = [("company_id", "=", company_id)]
        if not include_paid:
            domain.append(("state", "=", "open"))
        search_term = (search_term or "").strip()
        if search_term:
            domain += [
                "|",
                "|",
                "|",
                "|",
                ("partner_id.name", "ilike", search_term),
                ("partner_id.phone", "ilike", search_term),
                ("source_order_id.pos_reference", "ilike", search_term),
                ("reference", "ilike", search_term),
                ("concept", "ilike", search_term),
            ]
        return domain

    @api.model
    def get_pending_accounts(self, session_id, search_term="", limit=100, include_paid=False):
        """Devuelve los saldos activos e incluye el historial liquidado cuando se solicita."""
        session = self._get_pos_session_scope(session_id)
        try:
            limit = int(limit or 100)
        except (TypeError, ValueError):
            limit = 100
        limit = max(1, min(limit, 200))
        domain = self._get_pos_account_domain(
            session.company_id.id,
            search_term=search_term,
            include_paid=include_paid,
        )
        accounts = self.sudo().search(domain, limit=limit)
        return [account._export_for_pos() for account in accounts]

    @api.model
    def get_account_details(self, session_id, account_id):
        session = self._get_pos_session_scope(session_id)
        account = self.sudo().browse(account_id).exists()
        if not account or account.company_id != session.company_id:
            raise AccessError(_("El saldo de cuenta de cliente no está disponible en este Punto de Venta."))
        data = account._export_for_pos()
        source_order = account.source_order_id
        # La imagen no se envía en el listado de saldos: sólo al consultar el
        # detalle que el cajero abrió. Así el historial sigue siendo ligero.
        data.update(
            {
                "signature": source_order.pos_customer_signature if source_order else False,
                "signature_name": source_order.pos_customer_signature_name if source_order else "",
                "signature_date": fields.Datetime.to_string(source_order.pos_customer_signature_date)
                if source_order and source_order.pos_customer_signature_date
                else "",
            }
        )
        data["payments"] = account._get_initial_payment_entries() + [
            {
                "id": payment.id,
                "amount": payment.amount,
                "date": fields.Datetime.to_string(payment.payment_date) if payment.payment_date else "",
                "reference": payment.reference_label or "",
                "payment_method": payment.method_label,
                "is_initial_payment": False,
            }
            for payment in account.payment_ids
        ]
        data["payments"].sort(key=lambda payment: (payment["date"] or "", str(payment["id"])))
        return data

    @api.model
    def get_payment_product_id(self, session_id):
        self._get_pos_session_scope(session_id)
        product_template = self.env.ref(
            "pos_abonos_cuenta_cliente.product_template_customer_account_payment",
            raise_if_not_found=False,
        )
        if not product_template or not product_template.product_variant_id:
            raise UserError(_("El producto técnico para registrar abonos a cuenta de cliente no está configurado."))
        return product_template.product_variant_id.id

    def _get_suggested_payment_amount(self):
        self.ensure_one()
        remaining = max(self.remaining_amount or 0.0, 0.0)
        if self.agreed_installment_amount and self.agreed_installment_amount > 0:
            return min(self.agreed_installment_amount, remaining)
        return remaining

    def _export_for_pos(self):
        self.ensure_one()
        initial_payments = self._get_source_initial_payments()
        source_order = self.source_order_id
        reference = (
            (source_order.pos_reference or source_order.name)
            if source_order
            else (self.reference or f"PREST-{self.id or 0:05d}")
        )
        return {
            "id": self.id,
            "account_type": self.account_type,
            "concept": self.concept or "",
            "partner_id": self.partner_id.id,
            "partner_name": self.partner_id.display_name,
            "partner_phone": self.partner_id.phone or self.partner_id.mobile or "",
            "reference": reference,
            "date_order": fields.Datetime.to_string(self.date_order) if self.date_order else "",
            "sale_total": source_order.amount_total if source_order else self.charge_amount,
            "initial_paid_amount": sum(initial_payments.mapped("amount")),
            "charge_amount": self.charge_amount,
            "agreed_installment_amount": self.agreed_installment_amount or 0.0,
            "suggested_payment_amount": self._get_suggested_payment_amount(),
            "paid_amount": self.paid_amount,
            "remaining_amount": self.remaining_amount,
            "currency_id": self.currency_id.id,
            "state": self.state,
        }

    def _get_source_initial_payments(self):
        """Pagos del ticket original que no forman parte del saldo a cuenta."""
        self.ensure_one()
        if not self.source_order_id:
            return self.env["pos.payment"]
        return self.source_order_id.payment_ids.filtered(
            lambda payment: payment.amount > 0
            and not payment.is_change
            and not payment.payment_method_id.is_customer_account_method
        )

    def _get_initial_payment_entries(self):
        """Exporta los pagos iniciales para que el historial sea auditable."""
        self.ensure_one()
        if not self.source_order_id:
            return []
        return [
            {
                "id": "source-payment-%s" % payment.id,
                "amount": payment.amount,
                "date": fields.Datetime.to_string(payment.payment_date),
                "reference": self.source_order_id.pos_reference or self.source_order_id.name,
                "payment_method": payment.payment_method_id.name,
                "is_initial_payment": True,
            }
            for payment in self._get_source_initial_payments()
        ]

    @api.model
    def create_from_pos_order(self, pos_order, amount):
        """Crea el saldo una sola vez después de validar la orden de origen del POS."""
        existing = self.sudo().search([("source_order_id", "=", pos_order.id)], limit=1)
        if existing:
            return existing
        if not pos_order.partner_id:
            raise UserError(_("Se requiere un cliente para cargar un importe a cuenta."))
        if pos_order.currency_id.compare_amounts(amount, 0.0) <= 0:
            raise UserError(_("El importe a cuenta de cliente debe ser mayor que cero."))
        return self.sudo().create(
            {
                "partner_id": pos_order.partner_id.id,
                "source_order_id": pos_order.id,
                "charge_amount": amount,
            }
        )


class PosCustomerAccountPayment(models.Model):
    _name = "pos.customer.account.payment"
    _description = "Abono a cuenta de cliente desde POS"
    _order = "payment_date desc, id desc"

    _sql_constraints = [
        (
            "pos_payment_unique",
            "unique(pos_payment_id)",
            "Un pago del POS solo puede aplicarse a un saldo de cuenta de cliente.",
        ),
    ]

    account_id = fields.Many2one("pos.customer.account", string="Saldo de cuenta de cliente", required=True, index=True, ondelete="restrict")
    pos_order_id = fields.Many2one("pos.order", string="Ticket de abono del POS", required=False, index=True, ondelete="restrict")
    pos_payment_id = fields.Many2one("pos.payment", string="Pago del POS", required=True, index=True, ondelete="restrict")
    manual_reference = fields.Char(string="Referencia de abono externo", readonly=True, copy=False)
    manual_date = fields.Datetime(string="Fecha de abono externo", readonly=True)
    manual_method_label = fields.Char(string="Forma de abono externo", readonly=True)
    reference_label = fields.Char(string="Referencia", compute="_compute_reference_label", store=False)
    partner_id = fields.Many2one(related="account_id.partner_id", string="Cliente", store=True, readonly=True)
    company_id = fields.Many2one(related="account_id.company_id", string="Compañía", store=True, readonly=True)
    currency_id = fields.Many2one(related="account_id.currency_id", string="Moneda", store=True, readonly=True)
    payment_method_id = fields.Many2one(related="pos_payment_id.payment_method_id", string="Método de pago", store=True, readonly=True)
    payment_date = fields.Datetime(related="pos_payment_id.payment_date", string="Fecha de pago", store=True, readonly=True)
    amount = fields.Monetary(string="Importe aplicado", required=True, readonly=True)

    @api.depends("pos_order_id.pos_reference", "pos_order_id.name", "manual_reference")
    def _compute_reference_label(self):
        for payment in self:
            if payment.pos_order_id:
                payment.reference_label = payment.pos_order_id.pos_reference or payment.pos_order_id.name
            else:
                payment.reference_label = payment.manual_reference or ""
