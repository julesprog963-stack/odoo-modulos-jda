import base64
import hashlib
import hmac
import secrets

from odoo import _, api, fields, models
from odoo.exceptions import AccessDenied, AccessError, UserError, ValidationError


class PosReplacementPin(models.Model):
    _name = "pos.replacement.pin"
    _description = "PIN de autorización de reemplazos POS"
    _rec_name = "user_id"
    _order = "company_id, user_id"

    user_id = fields.Many2one("res.users", required=True, ondelete="restrict", string="Administrador")
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)
    pin_hash = fields.Char(required=True, copy=False, readonly=True)
    last_changed_at = fields.Datetime(readonly=True)

    _sql_constraints = [
        ("pos_replacement_pin_user_company_uniq", "unique(user_id, company_id)", "Cada administrador solo puede tener un PIN activo por compañía."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        """Keep the stored verifier non-empty before the manager sets the real PIN.

        The generated value is random and never disclosed, so a new record cannot
        authorize an operation until its PIN is explicitly configured.
        """
        for vals in vals_list:
            if not vals.get("pin_hash"):
                temporary_pin = "".join(secrets.choice("0123456789") for _index in range(8))
                vals["pin_hash"] = self._hash_pin(temporary_pin)
        return super().create(vals_list)

    @api.constrains("user_id")
    def _check_manager(self):
        for record in self:
            if not record.user_id.has_group("point_of_sale.group_pos_manager"):
                raise ValidationError(_("El PIN solo puede asignarse a un administrador de Punto de Venta."))

    @staticmethod
    def _validate_pin(pin):
        pin = str(pin or "").strip()
        if not pin.isdigit() or not 4 <= len(pin) <= 8:
            raise ValidationError(_("El PIN debe contener entre 4 y 8 dígitos."))
        return pin

    @classmethod
    def _hash_pin(cls, pin):
        pin = cls._validate_pin(pin)
        salt = secrets.token_bytes(16)
        digest = hashlib.scrypt(pin.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
        return "%s$%s" % (base64.b64encode(salt).decode(), base64.b64encode(digest).decode())

    def set_pin(self, pin):
        self.ensure_one()
        self.write({"pin_hash": self._hash_pin(pin), "last_changed_at": fields.Datetime.now()})

    def _matches(self, pin):
        self.ensure_one()
        try:
            salt_b64, expected_b64 = (self.pin_hash or "").split("$", 1)
            salt = base64.b64decode(salt_b64.encode())
            expected = base64.b64decode(expected_b64.encode())
            actual = hashlib.scrypt(str(pin or "").strip().encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
        except (ValueError, TypeError):
            return False
        return hmac.compare_digest(actual, expected)

    @api.model
    def pos_authorizers(self, config_id):
        self._check_pos_user(config_id)
        records = self.sudo().search([
            ("company_id", "=", self.env.company.id),
            ("active", "=", True),
            ("user_id.active", "=", True),
        ])
        return [{"id": pin.user_id.id, "name": pin.user_id.name} for pin in records]

    @api.model
    def pos_verify_reveal_password(self, password, config_id):
        """Allow only a real Odoo system administrator to reveal typed PIN digits."""
        self._check_pos_user(config_id)
        password = str(password or "")
        if not password:
            raise UserError(_("Capture la contraseña del administrador."))
        administrators = self.env["res.users"].sudo().search([("active", "=", True)])
        for administrator in administrators:
            if not administrator.has_group("base.group_system"):
                continue
            try:
                administrator.with_user(administrator)._check_credentials(
                    password, {"interactive": True}
                )
                return True
            except AccessDenied:
                continue
        raise UserError(_("La contraseña del administrador no es válida."))

    @api.model
    def _check_pos_user(self, config_id):
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError(_("Solo el personal de Punto de Venta puede registrar reemplazos."))
        config = self.env["pos.config"].browse(int(config_id or 0)).exists()
        if not config or config.company_id != self.env.company:
            raise AccessError(_("La configuración del Punto de Venta no es válida."))
        return config


class PosReplacementAuthorization(models.Model):
    _name = "pos.replacement.authorization"
    _description = "Autorización de reemplazo POS"
    _rec_name = "name"
    _order = "authorization_date desc, id desc"

    name = fields.Char(default=lambda self: _("Nuevo"), readonly=True, copy=False, index=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, readonly=True)
    pos_config_id = fields.Many2one("pos.config", required=True, readonly=True)
    cashier_user_id = fields.Many2one("res.users", required=True, readonly=True, string="Cajero")
    authorizer_user_id = fields.Many2one("res.users", required=True, readonly=True, string="Autorizó")
    replacement_product_id = fields.Many2one("product.product", required=True, readonly=True, string="Producto de reemplazo")
    quantity = fields.Float(required=True, readonly=True, digits="Product Unit of Measure")
    customer_name = fields.Char(readonly=True, string="Cliente")
    reason = fields.Text(readonly=True, string="Motivo")
    operation_uid = fields.Char(required=True, readonly=True, index=True, copy=False)
    authorization_date = fields.Datetime(default=fields.Datetime.now, readonly=True)
    confirmation_date = fields.Datetime(readonly=True)
    replacement_pos_order_id = fields.Many2one("pos.order", readonly=True, copy=False, string="Ticket POS")
    state = fields.Selection([("pending", "Pendiente de cobro"), ("confirmed", "Confirmado"), ("cancelled", "Cancelado")], default="pending", required=True, readonly=True, index=True)

    _sql_constraints = [
        ("pos_replacement_operation_uid_uniq", "unique(operation_uid)", "La operación de reemplazo ya fue autorizada."),
    ]

    _PENDING_TIMEOUT_MINUTES = 30

    @api.constrains("quantity")
    def _check_quantity(self):
        if any(record.quantity <= 0 for record in self):
            raise ValidationError(_("La cantidad del reemplazo debe ser mayor que cero."))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("Nuevo")) == _("Nuevo"):
                vals["name"] = self.env["ir.sequence"].next_by_code("pos.replacement.authorization") or _("Nuevo")
        return super().create(vals_list)

    @api.model
    def _cancel_expired_pending(self):
        cutoff = fields.Datetime.subtract(
            fields.Datetime.now(), minutes=self._PENDING_TIMEOUT_MINUTES
        )
        expired = self.sudo().search([
            ("state", "=", "pending"),
            ("authorization_date", "<", cutoff),
        ])
        if expired:
            expired.write({"state": "cancelled"})
        return len(expired)

    @api.model
    def _cron_cancel_expired_pending(self):
        """Release replacement authorizations abandoned before payment."""
        return self._cancel_expired_pending()

    @api.model
    def pos_prepare_authorization(self, payload):
        payload = payload or {}
        config = self.env["pos.replacement.pin"]._check_pos_user(payload.get("config_id"))
        self._cancel_expired_pending()
        operation_uid = str(payload.get("operation_uid") or "").strip()
        if not operation_uid or len(operation_uid) > 128:
            raise UserError(_("La operación de reemplazo no es válida."))
        existing = self.sudo().search([("operation_uid", "=", operation_uid)], limit=1)
        if existing:
            if existing.cashier_user_id != self.env.user or existing.state != "pending":
                raise UserError(_("Esta operación de reemplazo ya fue utilizada."))
            return existing._pos_authorization_data()

        def product(value, label):
            result = self.env["product.product"].browse(int(value or 0)).exists()
            if not result or not result.sale_ok or not result.available_in_pos:
                raise UserError(_("%s no está disponible en Punto de Venta.") % label)
            return result

        replacement = product(payload.get("replacement_product_id"), _("El producto de reemplazo"))
        try:
            quantity = float(payload.get("quantity") or 0)
        except (TypeError, ValueError):
            quantity = 0
        if quantity <= 0:
            raise UserError(_("Indique una cantidad mayor que cero."))
        pin = str(payload.get("pin") or "").strip()
        pin_records = self.env["pos.replacement.pin"].sudo().search([
            ("company_id", "=", config.company_id.id), ("active", "=", True), ("user_id.active", "=", True),
        ], order="id")
        pin_record = pin_records.filtered(lambda record: record._matches(pin))[:1]
        if not pin_record:
            raise UserError(_("El PIN de autorización no es válido."))
        authorization = self.sudo().create({
            "company_id": config.company_id.id,
            "pos_config_id": config.id,
            "cashier_user_id": self.env.user.id,
            "authorizer_user_id": pin_record.user_id.id,
            "replacement_product_id": replacement.id,
            "quantity": quantity,
            "customer_name": str(payload.get("customer_name") or "").strip() or False,
            "reason": str(payload.get("reason") or "").strip() or False,
            "operation_uid": operation_uid,
        })
        return authorization._pos_authorization_data()

    @api.model
    def pos_cancel_authorization(self, authorization_id, config_id):
        """Cancel a pending authorization when its POS order is abandoned."""
        config = self.env["pos.replacement.pin"]._check_pos_user(config_id)
        try:
            authorization_id = int(authorization_id or 0)
        except (TypeError, ValueError):
            authorization_id = 0
        authorization = self.sudo().browse(authorization_id).exists()
        if (
            not authorization
            or authorization.company_id != config.company_id
            or authorization.pos_config_id != config
            or authorization.cashier_user_id != self.env.user
        ):
            raise AccessError(_("La autorización de reemplazo no pertenece a esta operación."))
        if authorization.state == "pending":
            authorization.write({"state": "cancelled"})
        return True

    def _pos_authorization_data(self):
        self.ensure_one()
        return {"id": self.id, "name": self.name, "authorizer_name": self.authorizer_user_id.name, "quantity": self.quantity}

    def confirm_from_pos_order(self, pos_order, payload):
        self.ensure_one()
        if self.state == "confirmed" and self.replacement_pos_order_id == pos_order:
            return True
        self.env.cr.execute("SELECT id FROM pos_replacement_authorization WHERE id = %s FOR UPDATE", [self.id])
        self.invalidate_recordset()
        cutoff = fields.Datetime.subtract(
            fields.Datetime.now(), minutes=self._PENDING_TIMEOUT_MINUTES
        )
        if self.state == "pending" and self.authorization_date < cutoff:
            self.write({"state": "cancelled"})
            raise UserError(_("La autorización de reemplazo venció. Genere una nueva autorización."))
        if self.state != "pending" or self.replacement_pos_order_id:
            raise UserError(_("La autorización de reemplazo ya fue utilizada."))
        if str(payload.get("operation_uid") or "") != self.operation_uid:
            raise UserError(_("La autorización no corresponde con esta orden."))
        replacement_lines = pos_order.lines.filtered(lambda line: line.product_id == self.replacement_product_id and line.qty > 0)
        if len(replacement_lines) != 1 or abs(replacement_lines.qty - self.quantity) > self.replacement_product_id.uom_id.rounding / 2:
            raise UserError(_("El ticket debe contener exactamente la cantidad autorizada del producto de reemplazo."))
        line = replacement_lines[0]
        if abs(line.price_unit) > 0.00001 or abs(line.price_subtotal_incl) > 0.00001:
            raise UserError(_("El producto de reemplazo debe entregarse con precio $0.00."))
        self.write({"state": "confirmed", "replacement_pos_order_id": pos_order.id, "confirmation_date": fields.Datetime.now()})
        return True
