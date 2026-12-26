from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_round


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    price_type = fields.Selection(
        [("original", "Tarifa"), ("manual", "Manual"), ("automatic", "Automático")],
        string="Origen del precio POS",
        copy=False,
    )

    def _export_for_ui(self, orderline):
        values = super()._export_for_ui(orderline)
        values["price_type"] = orderline.price_type
        return values


class PosOrder(models.Model):
    _inherit = "pos.order"

    minimum_candidate_id = fields.Many2one(
        "product.pricelist", string="Tarifa solicitada antes del mínimo", copy=False
    )

    @api.model
    def _order_fields(self, ui_order):
        values = super()._order_fields(ui_order)
        values["minimum_candidate_id"] = ui_order.get("minimum_candidate_id") or False
        return values

    def _export_for_ui(self, order):
        values = super()._export_for_ui(order)
        values["minimum_candidate_id"] = order.minimum_candidate_id.id
        return values

    @api.model
    def _process_order(self, order, draft, existing_order):
        self.check_pos_minimum_prices(order["data"])
        return super()._process_order(order, draft, existing_order)

    @api.model
    def check_pos_minimum_prices(self, data):
        """Validate the same basket before quotation, draft synchronization and payment."""
        session = self.env["pos.session"].browse(data.get("pos_session_id")).exists()
        if not session:
            raise ValidationError(_("No se encontró la sesión del punto de venta."))
        session.check_access_rights("read")
        session.check_access_rule("read")
        config = session.config_id
        base = config.pricelist_id
        if not config.use_pricelist or not base:
            return True
        partner = self.env["res.partner"].browse(data.get("partner_id"))
        requested_id = data.get("minimum_candidate_id")
        candidate = self.env["product.pricelist"].browse(requested_id)
        if not candidate and partner:
            candidate = partner.with_company(session.company_id).property_product_pricelist
        effective = self.env["product.pricelist"].browse(data.get("pricelist_id"))
        if not candidate or candidate not in config.available_pricelist_ids:
            candidate = effective
        if not candidate.minimum_rule_active and not effective.minimum_rule_active:
            return True

        currency = config.currency_id
        precision = self.env["decimal.precision"].precision_get("Product Price")
        subtotal = 0.0
        automatic = []
        lines = [entry[2] for entry in data.get("lines", []) if entry[2].get("qty", 0) > 0]
        if not lines:
            return True
        products = self.env["product.product"].browse([line["product_id"] for line in lines])
        for line, product in zip(lines, products.with_company(session.company_id)):
            if line.get("refunded_orderline_id") or line.get("pos_refund_voucher_discount"):
                continue
            qty = line["qty"]
            unit = line["price_unit"]
            if (line.get("price_type") in ("manual", "automatic") or line.get("sale_order_line_id")
                    or line.get("combo_parent_id") or line.get("combo_line_ids")
                    or line.get("price_extra") or product.tracking != "none"):
                subtotal += currency.round(unit * qty * (1 - line.get("discount", 0) / 100))
                continue
            pieces = product.x_package_quantity if line.get("is_package_line") and "x_package_quantity" in product else 1
            public = base._get_product_price(product, qty * pieces) * pieces
            subtotal += currency.round(public) * qty
            automatic.append((product, qty, pieces, unit, public))

        expected = candidate if candidate.is_minimum_amount_satisfied(subtotal) else base
        if expected != effective:
            raise ValidationError(_("La tarifa debe ser %s. Actualiza el pedido antes de continuar.", expected.display_name))
        mismatches = []
        for product, qty, pieces, unit, public in automatic:
            price = public if expected == base else expected._get_product_price(product, qty * pieces) * pieces
            price = float_round(price, precision_digits=precision)
            if currency.compare_amounts(price, unit):
                mismatches.append(_("%(name)s · recibido %(received).2f · esperado %(price).2f",
                                    name=product.display_name, received=unit, price=price))
        if mismatches:
            raise ValidationError(_("Hay precios distintos de la tarifa. Revisa estos productos.") +
                                  "\n" + "\n".join(mismatches))
        return True
