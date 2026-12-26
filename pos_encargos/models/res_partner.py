from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    _inherit = "res.partner"

    pos_encargo_multi_location = fields.Boolean(
        string="Múltiples ubicaciones para encargos",
        help="Solicita una ubicación al crear encargos y órdenes de compra para este proveedor.",
    )
    pos_encargo_location_ids = fields.One2many(
        "pos.encargo.supplier.location", "supplier_id", string="Ubicaciones de encargos"
    )


class PosEncargoSupplierLocation(models.Model):
    _name = "pos.encargo.supplier.location"
    _description = "Ubicación de proveedor para encargos"
    _order = "sequence, name, id"

    supplier_id = fields.Many2one("res.partner", required=True, ondelete="cascade", index=True)
    name = fields.Char(string="Ubicación", required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("supplier_location_name_unique", "UNIQUE(supplier_id, name)",
         "Esta ubicación ya existe para el proveedor."),
    ]

    @api.constrains("supplier_id")
    def _check_multiple_location_supplier(self):
        for location in self:
            if not location.supplier_id.pos_encargo_multi_location:
                raise ValidationError(_(
                    "Active 'Múltiples ubicaciones para encargos' antes de agregar ubicaciones a %s."
                ) % location.supplier_id.display_name)
