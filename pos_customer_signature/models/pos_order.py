from odoo import fields, models


class PosOrder(models.Model):
    _inherit = "pos.order"

    pos_customer_signature = fields.Image(
        string="Firma de conformidad",
        readonly=True,
        copy=False,
        max_width=1024,
        max_height=512,
    )
    pos_customer_signature_date = fields.Datetime(
        string="Fecha de firma",
        readonly=True,
        copy=False,
    )
    pos_customer_signature_name = fields.Char(
        string="Nombre de firmante",
        readonly=True,
        copy=False,
    )

    def _order_fields(self, ui_order):
        vals = super()._order_fields(ui_order)
        if "pos_customer_signature" in ui_order:
            vals["pos_customer_signature"] = ui_order.get("pos_customer_signature") or False
        if "pos_customer_signature_date" in ui_order:
            vals["pos_customer_signature_date"] = ui_order.get("pos_customer_signature_date") or False
        if "pos_customer_signature_name" in ui_order:
            vals["pos_customer_signature_name"] = ui_order.get("pos_customer_signature_name") or False
        return vals

    def _prepare_invoice_vals(self):
        vals = super()._prepare_invoice_vals()
        if self.pos_customer_signature:
            vals.update(
                {
                    "pos_customer_signature": self.pos_customer_signature,
                    "pos_customer_signature_date": self.pos_customer_signature_date,
                    "pos_customer_signature_name": self.pos_customer_signature_name,
                }
            )
        return vals

    def _export_for_ui(self, order):
        data = super()._export_for_ui(order)
        data.update(
            {
                "pos_customer_signature": order.pos_customer_signature or False,
                "pos_customer_signature_date": order.pos_customer_signature_date or False,
                "pos_customer_signature_name": order.pos_customer_signature_name or False,
            }
        )
        return data
