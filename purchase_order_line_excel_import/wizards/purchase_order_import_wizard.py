import base64
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from io import BytesIO

from markupsafe import Markup, escape

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_round


class PurchaseOrderImportWizard(models.TransientModel):
    _name = "purchase.order.import.wizard"
    _description = "Import purchase order lines from Excel"

    purchase_order_id = fields.Many2one(
        "purchase.order",
        string="Pedido de compra",
        required=True,
        readonly=True,
    )
    excel_file = fields.Binary(string="Archivo Excel", required=True)
    filename = fields.Char(string="Nombre del archivo")
    state = fields.Selection(
        [("upload", "Cargar"), ("done", "Resultado")],
        default="upload",
        required=True,
        readonly=True,
    )
    total_lines = fields.Integer(string="Líneas leídas", readonly=True)
    found_count = fields.Integer(string="Productos encontrados", readonly=True)
    not_found_count = fields.Integer(string="Productos no encontrados", readonly=True)
    not_found_barcodes = fields.Text(string="Códigos de barras no encontrados", readonly=True)
    result_message = fields.Html(string="Resultado", readonly=True, sanitize=False)

    def action_import(self):
        self.ensure_one()
        order = self.purchase_order_id
        if order.state in ("done", "cancel"):
            raise UserError(_("Solo se pueden importar líneas en pedidos editables."))

        rows_by_barcode, total_lines = self._read_excel_rows()
        products_by_barcode, not_found = self._find_products(rows_by_barcode)

        quantities_by_product_id = defaultdict(Decimal)
        for barcode, quantity in rows_by_barcode.items():
            product = products_by_barcode.get(barcode)
            if product:
                quantities_by_product_id[product.id] += quantity

        found_count = len(quantities_by_product_id)
        not_found_count = len(not_found)
        import_applied = not bool(not_found)
        if import_applied:
            self._apply_lines(order, quantities_by_product_id)

        self.write({
            "state": "done",
            "total_lines": total_lines,
            "found_count": found_count,
            "not_found_count": not_found_count,
            "not_found_barcodes": "\n".join(not_found),
            "result_message": self._build_result_message(
                total_lines=total_lines,
                found_count=found_count,
                not_found=not_found,
                import_applied=import_applied,
            ),
        })

        return {
            "name": _("Resultado de importación"),
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def _read_excel_rows(self):
        if not self.excel_file:
            raise UserError(_("Selecciona un archivo Excel para importar."))
        if self.filename and not self.filename.lower().endswith(".xlsx"):
            raise UserError(_("El archivo debe tener formato .xlsx."))

        try:
            from openpyxl import load_workbook
        except ImportError as error:
            raise UserError(_(
                "No se puede leer el archivo Excel porque falta la librería openpyxl "
                "en el contenedor de Odoo. Instala openpyxl y vuelve a intentar."
            )) from error

        try:
            workbook = load_workbook(
                filename=BytesIO(base64.b64decode(self.excel_file)),
                read_only=True,
                data_only=True,
            )
        except Exception as error:
            raise UserError(_("No se pudo leer el archivo Excel. Verifica que sea un .xlsx válido.")) from error

        sheet = workbook.active
        header_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), None)
        if not header_row:
            raise UserError(_("El archivo Excel está vacío."))

        headers = {self._normalize_header(value): index for index, value in enumerate(header_row)}
        missing_columns = [column for column in ("barcode", "quantity") if column not in headers]
        if missing_columns:
            raise UserError(_(
                "El archivo debe contener las columnas obligatorias: barcode y quantity."
            ))

        rows_by_barcode = defaultdict(Decimal)
        total_lines = 0
        errors = []

        for row_number, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            if self._is_empty_row(row):
                continue

            total_lines += 1
            barcode = self._cell_to_text(row[headers["barcode"]] if headers["barcode"] < len(row) else None)
            quantity_value = row[headers["quantity"]] if headers["quantity"] < len(row) else None

            if not barcode:
                errors.append(_("Fila %(row)s: el código de barras está vacío.", row=row_number))
                continue

            quantity = self._parse_quantity(quantity_value, row_number)
            if quantity is None:
                errors.append(_("Fila %(row)s: quantity debe ser un número mayor que cero.", row=row_number))
                continue

            rows_by_barcode[barcode] += quantity

        if errors:
            raise UserError("\n".join(errors))
        if not total_lines:
            raise UserError(_("El archivo no contiene líneas para importar."))

        return rows_by_barcode, total_lines

    def _find_products(self, rows_by_barcode):
        Product = self.env["product.product"]
        requested_barcodes = set(rows_by_barcode)
        products_by_barcode = self._get_products_by_barcode(requested_barcodes)

        duplicated_barcodes = sorted(
            barcode
            for barcode, products in products_by_barcode.items()
            if len(products) > 1
        )

        if duplicated_barcodes:
            duplicates = "\n".join(sorted(duplicated_barcodes))
            raise UserError(_(
                "Hay códigos de barras repetidos en Odoo. Corrige estos productos antes de importar:\n%(barcodes)s",
                barcodes=duplicates,
            ))

        products_by_barcode = {
            barcode: products
            for barcode, products in products_by_barcode.items()
            if products
        }
        products = Product.browse([product.id for product in products_by_barcode.values()])
        not_purchase_ok = products.filtered(lambda product: not product.purchase_ok)
        if not_purchase_ok:
            not_purchase_ok_ids = set(not_purchase_ok.ids)
            barcodes = "\n".join(sorted(
                barcode
                for barcode, product in products_by_barcode.items()
                if product.id in not_purchase_ok_ids
            ))
            raise UserError(_(
                "Estos productos existen, pero no están habilitados para compras:\n%(barcodes)s",
                barcodes=barcodes,
            ))

        not_found = sorted(requested_barcodes - set(products_by_barcode))
        return products_by_barcode, not_found

    def _get_products_by_barcode(self, requested_barcodes):
        Product = self.env["product.product"]
        products_by_barcode = {
            barcode: Product.browse()
            for barcode in requested_barcodes
        }

        products = Product.search([("barcode", "in", list(requested_barcodes))])
        for product in products:
            products_by_barcode[product.barcode] |= product

        if "product.barcode.multi" in self.env.registry.models:
            additional_barcodes = self.env["product.barcode.multi"].search([
                ("name", "in", list(requested_barcodes)),
            ])
            for barcode in additional_barcodes:
                products_by_barcode[barcode.name] |= barcode.product_id

        return products_by_barcode

    def _apply_lines(self, order, quantities_by_product_id):
        PurchaseOrderLine = self.env["purchase.order.line"]
        operations = []
        errors = []

        for product_id, quantity in quantities_by_product_id.items():
            product = self.env["product.product"].browse(product_id)
            existing_line = order.order_line.filtered(
                lambda line, current_product_id=product_id: (
                    not line.display_type and line.product_id.id == current_product_id
                )
            )[:1]
            if existing_line:
                quantity_to_add = self._convert_import_quantity_for_line(
                    existing_line,
                    product,
                    float(quantity),
                    errors,
                )
                operations.append(("write", existing_line, quantity_to_add))
                continue

            operations.append(("create", product, float(quantity)))

        if errors:
            raise UserError("\n".join(errors))

        for operation, record, quantity in operations:
            if operation == "write":
                record.write({
                    "product_qty": record.product_qty + quantity,
                })
                continue

            PurchaseOrderLine.create({
                "order_id": order.id,
                "product_id": record.id,
                "product_qty": quantity,
            })

    def _convert_import_quantity_for_line(self, line, product, quantity, errors):
        import_uom = self._get_import_uom_for_line(line, product)
        line_uom = line.product_uom or import_uom
        if not import_uom or not line_uom:
            return quantity

        if import_uom.category_id != line_uom.category_id:
            errors.append(_(
                "No se puede sumar %(product)s porque la UdM importada (%(import_uom)s) "
                "no pertenece a la misma categoría que la UdM de la línea (%(line_uom)s).",
                product=product.display_name,
                import_uom=import_uom.display_name,
                line_uom=line_uom.display_name,
            ))
            return quantity

        converted_qty = import_uom._compute_quantity(quantity, line_uom, round=False)
        precision = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        return float_round(converted_qty, precision_digits=precision)

    def _get_import_uom_for_line(self, line, product):
        if hasattr(line, "_select_vendor_supplierinfo") and hasattr(line, "_get_supplier_purchase_uom"):
            seller = line._select_vendor_supplierinfo(quantity=None)
            supplier_uom = line._get_supplier_purchase_uom(seller)
            if supplier_uom:
                return supplier_uom

        if "vendor_purchase_uom_id" in line._fields and line.vendor_purchase_uom_id:
            return line.vendor_purchase_uom_id

        return product.uom_po_id or product.uom_id

    @staticmethod
    def _normalize_header(value):
        return str(value or "").strip().lower()

    @staticmethod
    def _is_empty_row(row):
        return not row or all(value in (None, "") for value in row)

    @staticmethod
    def _cell_to_text(value):
        if value is None:
            return ""
        if isinstance(value, int):
            return str(value).strip()
        if isinstance(value, float):
            if value.is_integer():
                return str(int(value)).strip()
            return ("%f" % value).rstrip("0").rstrip(".").strip()
        return str(value).strip()

    @staticmethod
    def _parse_quantity(value, row_number):
        del row_number
        if value is None or value == "":
            return None
        if isinstance(value, str):
            value = value.strip().replace(",", ".")
        try:
            quantity = Decimal(str(value))
        except (InvalidOperation, ValueError):
            return None
        if quantity <= 0:
            return None
        return quantity

    def _build_result_message(self, total_lines, found_count, not_found, import_applied):
        status_class = "alert-success" if import_applied else "alert-warning"
        status_title = _("Importación completada") if import_applied else _("Importación detenida")
        status_text = _("Todas las líneas del archivo fueron importadas correctamente.")
        if not import_applied:
            status_text = _(
                "No se importó ninguna línea para evitar duplicados. Da de alta los productos pendientes "
                "y vuelve a importar el mismo archivo."
            )
        items = [
            Markup("<div class=\"o_purchase_excel_import_summary\">"),
            Markup("<div class=\"alert %s mb-0\" role=\"alert\">") % status_class,
            Markup("<strong>%s</strong>") % escape(status_title),
            Markup("<div>%s</div>") % escape(status_text),
            Markup("</div>"),
            Markup("<div class=\"o_purchase_excel_import_stats\">"),
            self._build_stat_card(_("Líneas leídas"), total_lines),
            self._build_stat_card(_("Productos encontrados"), found_count),
            self._build_stat_card(_("Productos no encontrados"), len(not_found)),
            Markup("</div>"),
        ]
        if not_found:
            items.append(Markup("<div class=\"o_purchase_excel_import_missing\">"))
            items.append(Markup("<strong>%s</strong>") % escape(_(
                "No se encontraron productos para estos códigos de barras:"
            )))
            items.append(Markup("<ul class=\"o_purchase_excel_import_codes\">"))
            for barcode in not_found:
                items.append(Markup("<li><code>%s</code></li>") % escape(barcode))
            items.append(Markup("</ul>"))
            items.append(Markup("<p class=\"mb-0 mt-3\">%s</p>") % escape(_(
                "Da de alta esos productos manualmente y vuelve a importar el archivo."
            )))
            items.append(Markup("</div>"))
        items.append(Markup("</div>"))
        return Markup("").join(items)

    def _build_stat_card(self, label, value):
        return Markup(
            "<div class=\"o_purchase_excel_import_stat\">"
            "<span class=\"o_purchase_excel_import_stat_value\">%s</span>"
            "<span class=\"o_purchase_excel_import_stat_label\">%s</span>"
            "</div>"
        ) % (value, escape(label))
