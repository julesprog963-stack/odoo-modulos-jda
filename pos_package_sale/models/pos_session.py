from collections import defaultdict

from odoo import _, models
from odoo.tools import float_compare


class PosSession(models.Model):
    _inherit = "pos.session"

    @staticmethod
    def _pos_package_float(value):
        try:
            return float(value or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _loader_params_product_product(self):
        result = super()._loader_params_product_product()
        fields_to_add = [
            "x_allow_package_sale",
            "x_package_quantity",
            "x_use_package_price",
            "x_package_price",
            "pos_package_location_id",
            "pos_package_conversion_mode",
            "pos_package_show_on_receipt",
        ]
        search_fields = result["search_params"]["fields"]
        for field_name in fields_to_add:
            if field_name not in search_fields:
                search_fields.append(field_name)
        return result

    def check_pos_package_stock(self, lines):
        """Validate current stock by source location before entering payment.

        This is intentionally a server-side check because the POS does not load
        reliable per-location stock for all internal package source locations.
        """
        self.ensure_one()
        picking_type = self.config_id.picking_type_id
        normal_location = (
            self.config_id.pos_stock_warning_location_id
            or (picking_type.default_location_src_id if picking_type else False)
        )
        if not normal_location:
            return {"ok": True}

        required_qty = defaultdict(float)
        line_names = {}
        Product = self.env["product.product"].sudo()
        Location = self.env["stock.location"].sudo()

        for line in lines or []:
            if not isinstance(line, dict):
                continue
            qty = self._pos_package_float(line.get("qty"))
            if qty <= 0.0:
                continue
            try:
                product_id = int(line.get("product_id") or 0)
            except (TypeError, ValueError):
                continue
            product = Product.browse(product_id).exists()
            if not product or product.type != "product":
                continue
            if line.get("is_package_line"):
                # The source is derived server-side. Apart from preventing a POS
                # client from probing arbitrary locations, this mirrors the
                # location that will be enforced when the order line is saved.
                location = product.pos_package_location_id
            else:
                location = normal_location
            if not location:
                continue

            stock_qty = abs(
                self._pos_package_float(line.get("stock_qty"))
                if line.get("is_package_line")
                else qty
            )
            if not stock_qty:
                continue
            key = (product.id, location.id)
            required_qty[key] += stock_qty
            line_names[key] = {
                "product": line.get("product_name") or product.display_name,
                "location": location.display_name,
                "rounding": product.uom_id.rounding,
            }

        Quant = self.env["stock.quant"].sudo()
        for (product_id, location_id), needed in required_qty.items():
            product = Product.browse(product_id)
            location = Location.browse(location_id)
            available = Quant._get_available_quantity(product, location)
            data = line_names[(product_id, location_id)]
            if float_compare(available, needed, precision_rounding=data["rounding"]) < 0:
                return {
                    "ok": False,
                    "message": _(
                        "No hay suficiente stock en %(location)s para vender %(product)s.\nDisponible: %(available)s piezas.\nNecesario: %(needed)s piezas.",
                        location=data["location"],
                        product=data["product"],
                        available=available,
                        needed=needed,
                    ),
                }
        return {"ok": True}
