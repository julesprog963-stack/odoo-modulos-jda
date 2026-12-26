from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_download_quotation_pdf(self):
        self.ensure_one()
        return self.env.ref("sale.action_report_saleorder").report_action(self)
