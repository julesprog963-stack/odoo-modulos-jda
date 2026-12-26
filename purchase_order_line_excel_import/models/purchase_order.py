from odoo import _, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    def action_open_line_excel_import_wizard(self):
        self.ensure_one()
        return {
            "name": _("Importar líneas desde Excel"),
            "type": "ir.actions.act_window",
            "res_model": "purchase.order.import.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_purchase_order_id": self.id,
            },
        }
