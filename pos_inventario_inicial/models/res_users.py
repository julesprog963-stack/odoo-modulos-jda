# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResUsers(models.Model):
    _inherit = "res.users"

    inventory_count_pin = fields.Char(
        string="PIN para inventario",
        copy=False,
        groups="base.group_system",
        help="PIN individual usado para abrir sesiones de inventario. Se guarda cifrado.",
    )
    inventory_count_pin_hash = fields.Char(copy=False, groups="base.group_system")

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(vals) for vals in vals_list]
        pins = [vals.get("inventory_count_pin") for vals in vals_list if vals.get("inventory_count_pin")]
        if len(pins) != len(set(pins)):
            raise ValidationError(_("Cada usuario debe tener un PIN de inventario diferente."))
        for vals in vals_list:
            self._hash_inventory_pin_values(vals, excluded_ids=[])
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        if vals.get("inventory_count_pin") and len(self) > 1:
            raise ValidationError(_("Asigna un PIN de inventario distinto a cada usuario."))
        self._hash_inventory_pin_values(vals, excluded_ids=self.ids)
        return super().write(vals)

    def _hash_inventory_pin_values(self, vals, excluded_ids=None):
        if "inventory_count_pin" not in vals:
            return
        pin = vals.pop("inventory_count_pin")
        if pin:
            # A real row update serializes PIN changes even under Odoo's
            # REPEATABLE READ isolation (a concurrent writer is retried).
            self.env.cr.execute("UPDATE res_users SET write_date = write_date WHERE id = 1")
            users = self.sudo().with_context(active_test=False).search([
                ("id", "not in", excluded_ids or []),
                ("inventory_count_pin_hash", "!=", False),
            ])
            if any(self._crypt_context().verify(pin, user.inventory_count_pin_hash) for user in users):
                raise ValidationError(_("Ese PIN de inventario ya está asignado. Elige otro."))
        vals["inventory_count_pin"] = False
        vals["inventory_count_pin_hash"] = self._crypt_context().hash(pin) if pin else False

    @api.model
    def verify_inventory_count_pin(self, pin):
        """Return the active user whose encrypted inventory PIN matches."""
        if not pin:
            return self.browse()
        matches = self.sudo().browse()
        replacements = []
        for user in self.sudo().search([("active", "=", True), ("inventory_count_pin_hash", "!=", False)]):
            valid, replacement = user._crypt_context().verify_and_update(pin, user.inventory_count_pin_hash)
            if valid:
                matches |= user
                if replacement:
                    replacements.append((user, replacement))
        if len(matches) > 1:
            raise ValidationError(_("El PIN está compartido por varios usuarios. Solicita al administrador que asigne PIN distintos."))
        for user, replacement in replacements:
            user.inventory_count_pin_hash = replacement
        return matches
