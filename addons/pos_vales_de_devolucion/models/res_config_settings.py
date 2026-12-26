# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_refund_voucher_validity_days = fields.Integer(
        string="Voucher validity days",
        config_parameter="pos_vales_de_devolucion.validity_days",
        default=30,
    )
    pos_refund_voucher_discount_product_id = fields.Many2one(
        "product.product",
        string="Voucher discount product",
        config_parameter="pos_vales_de_devolucion.discount_product_id",
        domain="[('available_in_pos', '=', True), ('sale_ok', '=', True)]",
        help="Technical POS product used as a negative line when redeeming a refund voucher.",
    )

    @api.constrains("pos_refund_voucher_validity_days")
    def _check_pos_refund_voucher_validity_days(self):
        for settings in self:
            if settings.pos_refund_voucher_validity_days <= 0:
                raise ValidationError(_("Voucher validity days must be greater than zero."))

    @api.constrains("pos_refund_voucher_discount_product_id")
    def _check_pos_refund_voucher_discount_product_id(self):
        for settings in self:
            product = settings.pos_refund_voucher_discount_product_id
            if not product:
                continue
            if not product.sale_ok:
                raise ValidationError(_("The voucher discount product must be saleable."))
            if not product.available_in_pos:
                raise ValidationError(_("The voucher discount product must be available in POS."))
