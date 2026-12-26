from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_amount


class ProductPricelist(models.Model):
    _inherit = "product.pricelist"

    minimum_rule_active = fields.Boolean(
        string="Activar compra minima",
        help="En POS, esta lista solo se aplica si el pedido alcanza la compra minima configurada.",
    )
    minimum_rule_amount = fields.Monetary(
        string="Compra minima requerida",
        currency_field="currency_id",
        default=0.0,
    )
    minimum_rule_message = fields.Char(
        string="Mensaje informativo",
        default="Esta lista requiere una compra minima de %(amount)s",
        translate=True,
    )

    @api.constrains("minimum_rule_active", "minimum_rule_amount")
    def _check_minimum_rule_amount(self):
        for pricelist in self:
            if pricelist.minimum_rule_amount < 0:
                raise ValidationError(_("La compra minima no puede ser negativa."))
            if pricelist.minimum_rule_active and pricelist.minimum_rule_amount <= 0:
                raise ValidationError(_("La compra minima debe ser mayor que cero."))

    def is_minimum_amount_satisfied(self, base_subtotal):
        self.ensure_one()
        if not self.minimum_rule_active:
            return True
        return self.currency_id.compare_amounts(base_subtotal, self.minimum_rule_amount) >= 0

    def get_minimum_rule_status(self, base_subtotal):
        self.ensure_one()
        allowed = self.is_minimum_amount_satisfied(base_subtotal)
        missing_amount = 0.0 if allowed else max(self.minimum_rule_amount - base_subtotal, 0.0)
        return {
            "active": bool(self.minimum_rule_active),
            "allowed": allowed,
            "minimum_amount": self.minimum_rule_amount,
            "base_subtotal": base_subtotal,
            "missing_amount": missing_amount,
            "message": self._get_minimum_rule_message(),
        }

    def _get_minimum_rule_message(self):
        self.ensure_one()
        amount = format_amount(self.env, self.minimum_rule_amount, self.currency_id)
        template = self.minimum_rule_message or _("Esta lista requiere una compra minima de %(amount)s")
        return template % {"amount": amount}
