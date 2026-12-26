# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class ResCompany(models.Model):
    _inherit = "res.company"

    inventory_default_type = fields.Selection(
        [("initial", "Inicial"), ("cyclic", "Cíclico")],
        string="Tipo de conteo predeterminado", required=True, default="initial",
        groups="stock.group_stock_user",
    )
    inventory_default_stock_location_id = fields.Many2one(
        "stock.location", string="Ubicación predeterminada de inventario físico",
        ondelete="restrict", groups="stock.group_stock_user",
    )
    inventory_cyclic_pin_hash = fields.Char(copy=False, groups="base.group_system")
    inventory_cyclic_pin_enabled = fields.Boolean(default=True, groups="stock.group_stock_user")
    inventory_initial_pin_enabled = fields.Boolean(default=False, groups="stock.group_stock_user")
    inventory_initial_pin_hash = fields.Char(copy=False, groups="base.group_system")

    def _check_inventory_cyclic_pin(self, pin):
        return self._check_inventory_authorization_pin("cyclic", pin)

    def _check_inventory_authorization_pin(self, inventory_type, pin):
        self.ensure_one()
        company = self.sudo()
        if not company["inventory_%s_pin_enabled" % inventory_type]:
            return
        label = _("cíclico") if inventory_type == "cyclic" else _("inicial")
        hash_field = "inventory_%s_pin_hash" % inventory_type
        encoded = company[hash_field]
        if not encoded:
            raise AccessError(_("Configura el PIN de autorización de inventario %s en Ajustes de conteo.", label))
        if not pin:
            raise AccessError(_("Captura el PIN de autorización para inventario %s.", label))
        context = self.env["res.users"]._crypt_context()
        valid, replacement = context.verify_and_update(str(pin), encoded)
        if not valid:
            raise AccessError(_("El PIN de autorización de inventario %s no es válido.", label))
        if replacement:
            company[hash_field] = replacement


class PosInventorySettings(models.TransientModel):
    _name = "pos.inventory.settings"
    _description = "Ajustes de inventario físico"

    company_id = fields.Many2one("res.company", required=True, readonly=True, default=lambda self: self.env.company)
    default_inventory_type = fields.Selection(
        [("initial", "Inicial"), ("cyclic", "Cíclico")],
        string="Tipo de conteo predeterminado", required=True, default="initial",
        help="Se selecciona al abrir Capturar conteo. Puede cambiarse antes de iniciar; no modifica sesiones existentes ni la autorización por PIN.",
    )
    default_stock_location_id = fields.Many2one(
        "stock.location", string="Ubicación interna predeterminada",
        domain="[('usage', '=', 'internal'), ('active', '=', True), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
        help="Se selecciona automáticamente al abrir Capturar conteo. Puede cambiarse antes de iniciar una ruta.",
    )
    hide_standard_inventory_menu = fields.Boolean(
        string="Ocultar el inventario físico estándar de Odoo",
        help="Oculta Operaciones → Ajustes → Inventario físico para todos los usuarios y compañías de esta base. Capturar conteo y la aplicación de ajustes siguen disponibles.",
    )
    cyclic_pin = fields.Char(string="Nuevo PIN de autorización cíclica", copy=False)
    cyclic_pin_pending_hash = fields.Char(copy=False, groups="stock.group_stock_manager")
    cyclic_pin_configured = fields.Boolean(string="PIN cíclico configurado", readonly=True)
    clear_cyclic_pin = fields.Boolean(string="Eliminar el PIN cíclico actual")
    cyclic_pin_enabled = fields.Boolean(string="Exigir PIN adicional para inventario cíclico", default=True)
    initial_pin_enabled = fields.Boolean(string="Exigir PIN adicional para inventario inicial")
    initial_pin = fields.Char(string="Nuevo PIN de autorización inicial", copy=False)
    initial_pin_pending_hash = fields.Char(copy=False, groups="stock.group_stock_manager")
    initial_pin_configured = fields.Boolean(string="PIN inicial configurado", readonly=True)
    clear_initial_pin = fields.Boolean(string="Eliminar el PIN inicial actual")

    @api.model_create_multi
    def create(self, vals_list):
        prepared = [self._encode_new_pin(dict(values)) for values in vals_list]
        return super().create(prepared)

    def write(self, values):
        return super().write(self._encode_new_pin(dict(values)))

    def _encode_new_pin(self, values):
        for inventory_type in ("cyclic", "initial"):
            pin_field = "%s_pin" % inventory_type
            if pin_field not in values:
                continue
            pin = values.pop(pin_field)
            values[pin_field] = False
            if pin:
                if not isinstance(pin, str) or not pin.isascii() or not pin.isdigit() or not 4 <= len(pin) <= 12:
                    raise ValidationError(_("El PIN debe contener entre 4 y 12 dígitos."))
                values["%s_pending_hash" % pin_field] = self.env["res.users"]._crypt_context().hash(pin)
            else:
                values["%s_pending_hash" % pin_field] = False
        return values

    @api.model
    def default_get(self, field_names):
        values = super().default_get(field_names)
        self._check_settings_access()
        company = self.env.company.sudo()
        if "hide_standard_inventory_menu" in field_names:
            values["hide_standard_inventory_menu"] = self.env["ir.config_parameter"].sudo().get_param(
                "pos_inventario_inicial.hide_standard_inventory_menu", "0"
            ) == "1"
        if "default_inventory_type" in field_names:
            values["default_inventory_type"] = company.inventory_default_type
        if "default_stock_location_id" in field_names:
            values["default_stock_location_id"] = company.inventory_default_stock_location_id.id
        for inventory_type in ("cyclic", "initial"):
            configured = "%s_pin_configured" % inventory_type
            enabled = "%s_pin_enabled" % inventory_type
            if configured in field_names:
                values[configured] = bool(company["inventory_%s_pin_hash" % inventory_type])
            if enabled in field_names:
                values[enabled] = company["inventory_%s_pin_enabled" % inventory_type]
        return values

    def _check_settings_access(self):
        if not self.env.user.has_group("stock.group_stock_manager"):
            raise AccessError(_("Sólo un responsable de Inventario puede modificar los ajustes de conteo."))

    def action_save(self):
        self.ensure_one()
        self._check_settings_access()
        if self.company_id != self.env.company:
            raise AccessError(_("Los ajustes deben pertenecer a la compañía activa."))
        location = self.default_stock_location_id
        if location and (not location.active or location.usage != "internal" or
                         (location.company_id and location.company_id != self.company_id)):
            raise ValidationError(_("Selecciona una ubicación interna activa de la compañía."))
        values = {
            "inventory_default_stock_location_id": location.id or False,
            "inventory_default_type": self.default_inventory_type,
        }
        company = self.company_id.sudo()
        revoked_types = []
        for inventory_type in ("cyclic", "initial"):
            pending = self["%s_pin_pending_hash" % inventory_type]
            clear = self["clear_%s_pin" % inventory_type]
            if pending and clear:
                raise ValidationError(_("Elige establecer un PIN nuevo o eliminar el actual."))
            enabled_field = "inventory_%s_pin_enabled" % inventory_type
            values[enabled_field] = self["%s_pin_enabled" % inventory_type]
            hash_field = "inventory_%s_pin_hash" % inventory_type
            if pending:
                values[hash_field] = pending
            elif clear:
                values[hash_field] = False
            if hash_field in values or values[enabled_field] != company[enabled_field]:
                revoked_types.append(inventory_type)
        company.write(values)
        for inventory_type in revoked_types:
            self.env["pos.initial.inventory.session"].sudo().search([
                ("company_id", "=", company.id), ("inventory_type", "=", inventory_type),
                ("state", "in", ["active", "paused", "incomplete"]),
            ]).write({"%s_pin_authorized" % inventory_type: False})
        self.write({"cyclic_pin": False, "clear_cyclic_pin": False,
                    "initial_pin": False, "clear_initial_pin": False})
        parameters = self.env["ir.config_parameter"].sudo()
        key = "pos_inventario_inicial.hide_standard_inventory_menu"
        was_hidden = parameters.get_param(key, "0") == "1"
        if was_hidden != self.hide_standard_inventory_menu:
            parameters.set_param(key, "1" if self.hide_standard_inventory_menu else "0")
            return {"type": "ir.actions.client", "tag": "reload"}
        return {"type": "ir.actions.act_window_close"}
