# -*- coding: utf-8 -*-

import logging
import secrets
import string
from datetime import timedelta
from urllib.parse import quote

from psycopg2 import IntegrityError

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


_logger = logging.getLogger(__name__)


class PosRefundVoucher(models.Model):
    _name = "pos.refund.voucher"
    _description = "POS Refund Voucher"
    _order = "issue_date desc, id desc"
    _check_company_auto = True

    name = fields.Char(string="Reference", required=True, copy=False, readonly=True, default="/")
    code = fields.Char(
        string="Code",
        required=True,
        copy=False,
        readonly=True,
        index=True,
        groups="point_of_sale.group_pos_manager",
    )
    amount = fields.Monetary(string="Amount", required=True, readonly=True)
    amount_used = fields.Monetary(string="Importe canjeado", default=0.0, readonly=True, copy=False)
    available_amount = fields.Monetary(string="Saldo disponible", compute="_compute_available_amount")
    redemption_order_ids = fields.One2many("pos.order", "redeemed_refund_voucher_id", string="Canjes")
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        required=True,
        readonly=True,
        default=lambda self: self.env.company.currency_id,
    )
    issue_date = fields.Datetime(string="Issue date", required=True, readonly=True)
    expiration_date = fields.Date(string="Expiration date", required=True, readonly=True)
    state = fields.Selection(
        [
            ("active", "Active"),
            ("redeemed", "Redeemed"),
            ("expired", "Expired"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        required=True,
        default="active",
        readonly=True,
        index=True,
    )
    origin_pos_order_id = fields.Many2one(
        "pos.order",
        string="Origin POS order",
        required=True,
        readonly=True,
        copy=False,
        check_company=True,
    )
    redeemed_pos_order_id = fields.Many2one(
        "pos.order",
        string="Redemption POS order",
        readonly=True,
        copy=False,
        check_company=True,
    )
    issued_by_id = fields.Many2one(
        "res.users",
        string="Issued by",
        required=True,
        readonly=True,
        default=lambda self: self.env.user,
    )
    redeemed_by_id = fields.Many2one("res.users", string="Redeemed by", readonly=True)
    redeemed_date = fields.Datetime(string="Redemption date", readonly=True)
    cancelled_by_id = fields.Many2one("res.users", string="Cancelled by", readonly=True)
    cancelled_date = fields.Datetime(string="Cancellation date", readonly=True)
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        readonly=True,
        default=lambda self: self.env.company,
        index=True,
    )
    is_expired_effective = fields.Boolean(
        string="Effectively expired",
        compute="_compute_is_expired_effective",
        search="_search_is_expired_effective",
    )

    _sql_constraints = [
        ("name_unique", "unique(name)", "The voucher reference must be unique."),
        ("code_unique", "unique(code)", "The voucher code must be unique."),
        (
            "origin_pos_order_unique",
            "unique(origin_pos_order_id)",
            "A POS refund order can only issue one voucher.",
        ),
        (
            "redeemed_pos_order_unique",
            "unique(redeemed_pos_order_id)",
            "A POS order can only redeem one voucher.",
        ),
        ("amount_positive", "check(amount > 0)", "The voucher amount must be positive."),
    ]

    @api.depends("amount", "amount_used", "state", "expiration_date", "currency_id")
    def _compute_available_amount(self):
        for voucher in self:
            voucher.available_amount = (
                voucher.currency_id.round(voucher.amount - voucher.amount_used)
                if voucher.state == "active" and not voucher.is_expired_effective
                else 0.0
            )

    @api.depends("state", "expiration_date")
    def _compute_is_expired_effective(self):
        today = fields.Date.context_today(self)
        for voucher in self:
            voucher.is_expired_effective = (
                voucher.state == "expired"
                or (voucher.state == "active" and voucher.expiration_date < today)
            )

    def _search_is_expired_effective(self, operator, value):
        if operator not in ("=", "!="):
            raise UserError(_("Unsupported operator for effective expiration."))
        today = fields.Date.context_today(self)
        expired_domain = [
            "|",
            ("state", "=", "expired"),
            "&",
            ("state", "=", "active"),
            ("expiration_date", "<", today),
        ]
        if (operator == "=" and value) or (operator == "!=" and not value):
            return expired_domain
        return ["!", *expired_domain]

    @api.constrains("expiration_date", "issue_date")
    def _check_expiration_date(self):
        for voucher in self:
            issue_date = fields.Date.to_date(voucher.issue_date)
            if voucher.expiration_date < issue_date:
                raise ValidationError(_("The expiration date cannot be earlier than the issue date."))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get("pos_refund_voucher_internal_create") and not self.env.is_superuser():
            raise AccessError(_("Refund vouchers can only be created from a validated POS refund."))
        return super().create(vals_list)

    def write(self, vals):
        protected_fields = {
            "name",
            "code",
            "amount",
            "amount_used",
            "currency_id",
            "issue_date",
            "expiration_date",
            "origin_pos_order_id",
            "redeemed_pos_order_id",
            "redeemed_by_id",
            "redeemed_date",
            "cancelled_by_id",
            "cancelled_date",
            "company_id",
        }
        if protected_fields.intersection(vals) and not self.env.context.get("pos_refund_voucher_internal_write"):
            raise UserError(_("Voucher traceability fields cannot be edited manually."))
        if "state" in vals and not self.env.context.get("pos_refund_voucher_internal_write"):
            raise UserError(_("Use the voucher actions to change its status."))
        return super().write(vals)

    @api.model
    def _get_default_validity_days(self):
        value = self.env["ir.config_parameter"].sudo().get_param(
            "pos_vales_de_devolucion.validity_days", "30"
        )
        try:
            days = int(value)
        except (TypeError, ValueError):
            days = 30
        return max(days, 1)

    @api.model
    def _get_redeem_discount_product(self):
        product_id = self.env["ir.config_parameter"].sudo().get_param(
            "pos_vales_de_devolucion.discount_product_id"
        )
        product = self.env["product.product"]
        if product_id:
            try:
                product = product.sudo().browse(int(product_id)).exists()
            except (TypeError, ValueError):
                product = self.env["product.product"]
        return product

    @api.model
    def _get_redeem_discount_product_error(self, product):
        if not product:
            return _("Configure a discount product to redeem vouchers.")
        if not product.sale_ok:
            return _("The voucher discount product must be saleable.")
        if not product.available_in_pos:
            return _("The voucher discount product must be available in POS.")
        return False

    @api.model
    def get_redeem_discount_product_id(self):
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError(_("Only Point of Sale users can redeem vouchers from POS."))
        product = self._get_redeem_discount_product()
        error = self._get_redeem_discount_product_error(product)
        if error:
            raise UserError(error)
        return product.id

    @api.model
    def _generate_unique_token(self, field_name, alphabet, size, prefix=""):
        for _attempt in range(100):
            token = prefix + "".join(secrets.choice(alphabet) for _i in range(size))
            if not self.sudo().search_count([(field_name, "=", token)]):
                return token
        raise UserError(_("A unique voucher credential could not be generated."))

    @api.model
    def _next_folio(self):
        return self.env["ir.sequence"].next_by_code("pos.refund.voucher") or "/"

    @api.model
    def _has_negative_line(self, pos_order):
        return bool(
            pos_order.lines.filtered(
                lambda line: (
                    line.qty < 0
                    or line.price_unit < 0
                    or line.price_subtotal < 0
                    or line.price_subtotal_incl < 0
                )
            )
        )

    @api.model
    def _advisory_xact_lock(self, namespace, key):
        self.env.cr.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            ["%s:%s" % (namespace, key or "")],
        )

    @api.model
    def _find_existing_for_origin_order(self, pos_order):
        pos_order.ensure_one()
        domain = [("company_id", "=", pos_order.company_id.id)]
        if pos_order.pos_reference:
            domain += [
                "|",
                ("origin_pos_order_id", "=", pos_order.id),
                ("origin_pos_order_id.pos_reference", "=", pos_order.pos_reference),
            ]
        else:
            domain.append(("origin_pos_order_id", "=", pos_order.id))
        return self.sudo().search(domain, order="id", limit=1)

    @api.model
    def _prepare_from_refund_order_vals(self, pos_order):
        now = fields.Datetime.now()
        expiration_date = fields.Date.to_date(now) + timedelta(days=self._get_default_validity_days())
        alphabet = string.ascii_uppercase + string.digits
        return {
            "name": self._next_folio(),
            "code": self._generate_unique_token("code", alphabet, 12, prefix="RV-"),
            "amount": abs(pos_order.amount_total),
            "currency_id": pos_order.currency_id.id,
            "issue_date": now,
            "expiration_date": expiration_date,
            "state": "active",
            "origin_pos_order_id": pos_order.id,
            "issued_by_id": self.env.uid,
            "company_id": pos_order.company_id.id,
        }

    @api.model
    def create_from_refund_order(self, pos_order):
        pos_order.ensure_one()
        amount = abs(pos_order.amount_total)
        if (
            pos_order.currency_id.compare_amounts(amount, 0.0) <= 0
            or pos_order.amount_total >= 0
            or not self._has_negative_line(pos_order)
        ):
            raise UserError(
                _(
                    "A voucher can only be issued from a POS order with a negative "
                    "total and at least one negative line."
                )
            )

        if pos_order.issued_refund_voucher_id:
            return pos_order.issued_refund_voucher_id

        lock_key = "%s:%s" % (pos_order.company_id.id, pos_order.pos_reference or pos_order.id)
        self._advisory_xact_lock("pos_refund_voucher_issue", lock_key)
        self.env.cr.execute("SELECT id FROM pos_order WHERE id = %s FOR UPDATE", [pos_order.id])
        pos_order.invalidate_recordset(["issued_refund_voucher_id"])

        voucher = pos_order.issued_refund_voucher_id or self._find_existing_for_origin_order(pos_order)
        if voucher:
            if not pos_order.issued_refund_voucher_id:
                pos_order.sudo().write({"issued_refund_voucher_id": voucher.id})
            return voucher

        Voucher = self.with_context(pos_refund_voucher_internal_create=True).sudo()
        for attempt in range(5):
            vals = self._prepare_from_refund_order_vals(pos_order)
            try:
                with self.env.cr.savepoint():
                    return Voucher.create(vals)
            except IntegrityError:
                _logger.warning(
                    "Retrying voucher creation for POS order %s after a unique constraint collision",
                    pos_order.pos_reference,
                )
                voucher = self._find_existing_for_origin_order(pos_order)
                if voucher:
                    pos_order.sudo().write({"issued_refund_voucher_id": voucher.id})
                    return voucher
                if attempt == 4:
                    raise UserError(_("A unique refund voucher could not be created. Please try again."))

        raise UserError(_("A unique refund voucher could not be created. Please try again."))

    def _lock_for_update(self):
        self.ensure_one()
        self.env.cr.execute("SELECT id FROM pos_refund_voucher WHERE id = %s FOR UPDATE", [self.id])
        self.invalidate_recordset(["state", "amount_used", "redeemed_pos_order_id", "redeemed_by_id", "redeemed_date", "available_amount"])

    def _refresh_expired_state(self):
        today = fields.Date.context_today(self)
        expired = self.filtered(lambda voucher: voucher.state == "active" and voucher.expiration_date < today)
        if expired:
            expired.with_context(pos_refund_voucher_internal_write=True).sudo().write({"state": "expired"})
        return self

    def _validation_error_message(self):
        self.ensure_one()
        if self.state == "redeemed":
            return _("Voucher already redeemed")
        if self.state == "expired" or self.is_expired_effective:
            return _("Voucher expired")
        if self.state == "cancelled":
            return _("Voucher cancelled")
        if self.state != "active":
            return _("Voucher unavailable")
        return False

    def _validate_for_order_amount(self, order_total, currency):
        self.ensure_one()
        self._refresh_expired_state()
        message = self._validation_error_message()
        if message:
            return message
        if self.currency_id != currency:
            return _("The voucher currency does not match the order")
        if currency.compare_amounts(order_total, 0.0) <= 0:
            return _("Vouchers can only be redeemed on sales with a positive total.")
        if currency.is_zero(self.available_amount):
            return _("Voucher already redeemed")
        return False

    @api.model
    def _find_by_identifier(self, identifier, company_id=False):
        # Voucher codes are generated in uppercase. Normalize scanner input here
        # as well as in the POS client so every RPC caller behaves consistently.
        identifier = (identifier or "").strip().upper()
        if not identifier:
            return self.browse()
        domain = [("code", "=ilike", identifier)]
        if company_id:
            domain = ["&", ("company_id", "=", company_id), *domain]
        return self.sudo().search(domain, limit=1)

    @api.model
    def validate_from_pos(self, identifier, order_total, currency_id=False, company_id=False):
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError(_("Only Point of Sale users can validate vouchers from POS."))
        company = self.env["res.company"].browse(company_id).exists() if company_id else self.env.company
        if not company or company not in self.env.companies:
            raise AccessError(_("You do not have access to the requested company."))
        currency = self.env["res.currency"].browse(currency_id).exists() or self.env.company.currency_id
        voucher = self._find_by_identifier(identifier, company_id=company.id)
        if not voucher:
            return {"valid": False, "message": _("Voucher not found")}
        message = voucher._validate_for_order_amount(order_total, currency)
        if message:
            return {"valid": False, "message": message}
        return {
            "valid": True,
            "voucher": dict(
                voucher._export_for_pos(),
                applicable_amount=currency.round(min(order_total, voucher.available_amount)),
            ),
        }

    def _redeem_from_pos_order(self, pos_order, sale_total, discount_amount):
        self.ensure_one()
        if self.company_id != pos_order.company_id:
            raise UserError(_("The voucher and order must belong to the same company."))
        self._lock_for_update()
        pos_order.invalidate_recordset(["redeemed_refund_voucher_id"])
        if pos_order.redeemed_refund_voucher_id == self:
            return
        if pos_order.redeemed_refund_voucher_id:
            raise UserError(_("This order already has another redeemed voucher."))
        currency = pos_order.currency_id
        message = self._validate_for_order_amount(sale_total, currency)
        if message:
            raise UserError(message)
        expected = currency.round(min(sale_total, self.available_amount))
        if currency.compare_amounts(discount_amount, expected):
            raise UserError(_("El importe del vale cambió. Quite el vale y vuelva a aplicarlo."))
        used = currency.round(self.amount_used + expected)
        self.with_context(pos_refund_voucher_internal_write=True).sudo().write({
            "amount_used": used,
            "state": "redeemed" if currency.compare_amounts(used, self.amount) >= 0 else "active",
            "redeemed_pos_order_id": pos_order.id,
            "redeemed_by_id": self.env.uid,
            "redeemed_date": fields.Datetime.now(),
        })
        pos_order.write({"redeemed_refund_voucher_id": self.id})

    def action_cancel(self):
        if not self.env.user.has_group("point_of_sale.group_pos_manager"):
            raise AccessError(_("Only Point of Sale managers can cancel vouchers."))
        for voucher in self:
            voucher._refresh_expired_state()
            if voucher.state == "redeemed":
                raise UserError(_("Redeemed vouchers cannot be cancelled."))
            if voucher.state == "cancelled":
                continue
            voucher.with_context(pos_refund_voucher_internal_write=True).write(
                {
                    "state": "cancelled",
                    "cancelled_by_id": self.env.uid,
                    "cancelled_date": fields.Datetime.now(),
                }
            )
        return True

    def _export_for_pos(self):
        self.ensure_one()
        return {
            "id": self.id,
            "name": self.name,
            "code": self.code,
            "amount": self.amount,
            "available_amount": self.available_amount,
            "currency_id": self.currency_id.id,
            "expiration_date": fields.Date.to_string(self.expiration_date),
            "state": self.state,
        }

    def _export_for_pos_receipt(self):
        self.ensure_one()
        data = self._export_for_pos()
        data.update(
            {
                "issue_date": fields.Datetime.to_string(self.issue_date),
                "company_name": self.company_id.name,
                "barcode_url": "/report/barcode/?barcode_type=Code128&value=%s&width=360&height=80&humanreadable=1&quiet=0"
                % quote(self.code),
            }
        )
        return data
