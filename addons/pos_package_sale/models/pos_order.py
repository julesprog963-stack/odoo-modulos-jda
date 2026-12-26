from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    is_package_line = fields.Boolean(string="Línea de paquete", copy=True)
    package_qty = fields.Float(string="Paquetes", copy=True)
    pieces_per_package = fields.Float(string="Piezas por paquete", copy=True)
    stock_qty = fields.Float(string="Cantidad real stock", copy=True)
    package_source_location_id = fields.Many2one(
        "stock.location",
        string="Origen paquete",
        copy=True,
    )
    package_display_name = fields.Char(string="Descripción paquete", copy=True)

    @api.model
    def _format_package_display_name(self, package_qty, pieces_per_package):
        unit = _("paquete") if abs(package_qty) == 1 else _("paquetes")
        return _(
            "%(qty)s %(unit)s x%(pieces)s piezas",
            qty=package_qty,
            unit=unit,
            pieces=pieces_per_package,
        )

    @api.model
    def _normalize_package_line_vals(self, vals):
        vals = dict(vals)
        is_package_line = vals.get("is_package_line")
        if not is_package_line:
            if "qty" in vals and "stock_qty" not in vals:
                vals["stock_qty"] = vals["qty"]
            return vals

        product = self.env["product.product"].browse(vals.get("product_id")).exists()
        if not product:
            raise ValidationError(_("No se pudo validar la línea de paquete porque no tiene producto."))

        refunded_line = self.browse(vals.get("refunded_orderline_id")).exists()
        is_package_refund = bool(refunded_line and refunded_line.is_package_line)
        if is_package_refund and refunded_line.product_id != product:
            raise ValidationError(_("La devolución de paquete no corresponde al producto original."))

        if not is_package_refund and (
            not product.x_allow_package_sale or product.x_package_quantity <= 1
        ):
            raise ValidationError(
                _("El producto %(product)s no tiene venta por paquete configurada.", product=product.display_name)
            )
        source_location = (
            refunded_line.package_source_location_id
            if is_package_refund
            else product.pos_package_location_id
        )
        if not source_location or source_location.usage != "internal":
            raise ValidationError(
                _(
                    "El producto %(product)s no tiene una ubicación interna válida para venta por paquete.",
                    product=product.display_name,
                )
            )

        pieces = float(
            refunded_line.pieces_per_package
            if is_package_refund
            else product.x_package_quantity
        )
        if pieces <= 0.0:
            raise ValidationError(_("La línea original no tiene una cantidad de piezas por paquete válida."))
        package_qty = float(vals.get("package_qty") or 0.0)
        qty = float(vals.get("qty") or 0.0)
        if not package_qty and qty:
            package_qty = qty
        stock_qty = package_qty * pieces
        vals.update(
            {
                "package_qty": package_qty,
                "pieces_per_package": pieces,
                "stock_qty": stock_qty,
                "qty": package_qty,
                "package_source_location_id": source_location.id,
                "package_display_name": vals.get("package_display_name")
                or (refunded_line.package_display_name if is_package_refund else False)
                or self._format_package_display_name(package_qty, pieces),
            }
        )
        if (
            not is_package_refund
            and product.x_use_package_price
            and product.x_package_price > 0.0
        ):
            vals.update(
                {
                    "price_unit": product.x_package_price,
                    "discount": 0.0,
                }
            )
        return vals

    @api.model
    def _order_line_fields(self, line, session_id=None):
        line = super()._order_line_fields(line, session_id=session_id)
        if line:
            line[2] = self._normalize_package_line_vals(line[2])
        return line

    @api.model_create_multi
    def create(self, vals_list):
        normalized_vals = [self._normalize_package_line_vals(vals) for vals in vals_list]
        return super().create(normalized_vals)

    def _prepare_refund_data(self, refund_order, PosOrderLineLot):
        vals = super()._prepare_refund_data(refund_order, PosOrderLineLot)
        if self.is_package_line:
            pieces = self.pieces_per_package or self.product_id.x_package_quantity or 0.0
            package_qty = vals["qty"] if pieces else -self.package_qty
            vals.update(
                {
                    "is_package_line": self.is_package_line,
                    "package_qty": package_qty,
                    "pieces_per_package": pieces,
                    "stock_qty": package_qty * pieces,
                    "package_source_location_id": self.package_source_location_id.id,
                    "package_display_name": self.package_display_name,
                }
            )
        return vals

    def _export_for_ui(self, orderline):
        vals = super()._export_for_ui(orderline)
        vals.update(
            {
                "is_package_line": orderline.is_package_line,
                "package_qty": orderline.package_qty,
                "pieces_per_package": orderline.pieces_per_package,
                "stock_qty": orderline.stock_qty,
                "package_source_location_id": orderline.package_source_location_id.id,
                "package_display_name": orderline.package_display_name,
            }
        )
        return vals


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _pos_package_real_qty(self, pos_line):
        self.ensure_one()
        qty = pos_line.stock_qty if pos_line.is_package_line and pos_line.stock_qty else pos_line.qty
        return self._convert_qty(self, qty, "p2s")

    def _pos_package_stock_delta(self):
        self.ensure_one()
        package_lines = self.pos_order_line_ids.filtered(
            lambda line: line.is_package_line and line.product_id.type != "service"
        )
        return sum(
            self._pos_package_real_qty(line) - self._convert_qty(self, line.qty, "p2s")
            for line in package_lines
        )

    def _pos_package_qty_to_ship_later(self):
        self.ensure_one()
        return sum(
            self._pos_package_real_qty(pos_line)
            for pos_line in self.pos_order_line_ids
            if self.product_id.type != "service"
        )

    @api.depends(
        "pos_order_line_ids.qty",
        "pos_order_line_ids.stock_qty",
        "pos_order_line_ids.is_package_line",
        "pos_order_line_ids.order_id.picking_ids",
        "pos_order_line_ids.order_id.picking_ids.state",
    )
    def _compute_qty_delivered(self):
        super()._compute_qty_delivered()
        for sale_line in self:
            if all(picking.state == "done" for picking in sale_line.pos_order_line_ids.order_id.picking_ids):
                sale_line.qty_delivered += sale_line._pos_package_stock_delta()

    @api.depends(
        "pos_order_line_ids.qty",
        "pos_order_line_ids.stock_qty",
        "pos_order_line_ids.is_package_line",
    )
    def _compute_qty_invoiced(self):
        super()._compute_qty_invoiced()
        for sale_line in self:
            sale_line.qty_invoiced += sale_line._pos_package_stock_delta()
