from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    def _loader_params_res_company(self):
        params = super()._loader_params_res_company()
        fields = params["search_params"].setdefault("fields", [])
        for field_name in ("street", "street2", "city", "zip"):
            if field_name not in fields:
                fields.append(field_name)
        return params

    def _get_pos_ui_pos_config(self, params):
        config = super()._get_pos_ui_pos_config(params)
        quotation_device = self.config_id.community_iot_quotation_device_id
        config.update(
            {
                "community_iot_quotation_enabled": self.config_id.community_iot_quotation_enabled,
                "community_iot_quotation_box_id": self.config_id.community_iot_quotation_box_id.id or False,
                "community_iot_quotation_device_id": quotation_device.id or False,
                "community_iot_quotation_copies": self.config_id.community_iot_quotation_copies,
            }
        )
        return config
