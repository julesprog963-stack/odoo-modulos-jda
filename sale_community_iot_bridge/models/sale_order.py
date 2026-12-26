from odoo import _, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_sale_community_iot_print_quotation_pdf(self):
        self.ensure_one()
        report = self.env.ref("sale.action_report_saleorder")
        result = self.company_id.action_sale_community_iot_print_report(
            report_name=report.report_name,
            active_ids=self.ids,
            action_context=self._sale_community_iot_report_context(),
        )
        return self._sale_community_iot_notification_action(result)

    def _sale_community_iot_report_context(self):
        self.ensure_one()
        context = dict(self.env.context)
        context.update(
            {
                "active_model": self._name,
                "active_id": self.id,
                "active_ids": self.ids,
            }
        )
        return context

    def _sale_community_iot_notification_action(self, result):
        message = result.get("message") or _("No se pudo procesar la impresion con Community IoT.")
        success = bool(result.get("success"))
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": result.get("title") or _("Community IoT"),
                "message": message,
                "type": result.get("level") or ("success" if success else "warning"),
                "sticky": not success,
            },
        }
