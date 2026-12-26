from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_community_iot_quotation_enabled = fields.Boolean(
        related="pos_config_id.community_iot_quotation_enabled",
        readonly=False,
    )
    pos_community_iot_quotation_box_id = fields.Many2one(
        related="pos_config_id.community_iot_quotation_box_id",
        readonly=False,
    )
    pos_community_iot_quotation_device_id = fields.Many2one(
        related="pos_config_id.community_iot_quotation_device_id",
        readonly=False,
    )
    pos_community_iot_quotation_copies = fields.Integer(
        related="pos_config_id.community_iot_quotation_copies",
        readonly=False,
    )
