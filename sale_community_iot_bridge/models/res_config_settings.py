from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sale_community_iot_enabled = fields.Boolean(
        related="company_id.sale_community_iot_enabled",
        readonly=False,
    )
    sale_community_iot_box_id = fields.Many2one(
        related="company_id.sale_community_iot_box_id",
        readonly=False,
    )
    sale_community_iot_quotation_device_id = fields.Many2one(
        related="company_id.sale_community_iot_quotation_device_id",
        readonly=False,
    )
    sale_community_iot_quotation_copies = fields.Integer(
        related="company_id.sale_community_iot_quotation_copies",
        readonly=False,
    )

    @api.onchange("sale_community_iot_box_id")
    def _onchange_sale_community_iot_box_id(self):
        for settings in self:
            if (
                settings.sale_community_iot_quotation_device_id
                and settings.sale_community_iot_quotation_device_id.box_id
                != settings.sale_community_iot_box_id
            ):
                settings.sale_community_iot_quotation_device_id = False

    @api.onchange("sale_community_iot_quotation_device_id")
    def _onchange_sale_community_iot_quotation_device_id(self):
        for settings in self:
            device = settings.sale_community_iot_quotation_device_id
            if device and device.box_id:
                settings.sale_community_iot_box_id = device.box_id

    def set_values(self):
        res = super().set_values()
        for settings in self:
            device = settings.company_id.sale_community_iot_quotation_device_id
            if device and device.box_id:
                settings.company_id.sale_community_iot_box_id = device.box_id
            settings.company_id._sale_community_iot_validate_settings_configuration()
        return res
