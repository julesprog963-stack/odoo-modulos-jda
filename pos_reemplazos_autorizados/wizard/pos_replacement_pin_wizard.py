from odoo import _, fields, models
from odoo.exceptions import ValidationError


class PosReplacementPinWizard(models.TransientModel):
    _name = "pos.replacement.pin.wizard"
    _description = "Cambiar PIN de reemplazos POS"

    pin_id = fields.Many2one("pos.replacement.pin", required=True, readonly=True)
    new_pin = fields.Char(required=True, string="PIN nuevo")
    confirm_pin = fields.Char(required=True, string="Confirmar PIN")

    def action_set_pin(self):
        self.ensure_one()
        if self.new_pin != self.confirm_pin:
            raise ValidationError(_("La confirmación no coincide con el PIN nuevo."))
        self.pin_id.set_pin(self.new_pin)
        return {"type": "ir.actions.act_window_close"}
