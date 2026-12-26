import base64
import io

from odoo import _, models
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_amount

try:
    from PIL import Image
except Exception:
    Image = None

try:
    import pypdfium2 as pdfium
except Exception:
    pdfium = None


class PosConfig(models.Model):
    _inherit = "pos.config"

    def _pos_quotation_render_iot_pages(self, quotation_data):
        self.ensure_one()
        if pdfium is None or Image is None:
            raise ValidationError(
                _("Faltan pypdfium2 o Pillow para preparar la cotizacion IoT.")
            )

        currency = self.currency_id

        def format_currency(value):
            return format_amount(self.env, float(value or 0), currency)

        html = self.env["ir.qweb"]._render(
            "pos_quotation_receipt.report_pos_quotation_document",
            {
                "data": quotation_data,
                "format_currency": format_currency,
            },
        )
        if isinstance(html, bytes):
            html = html.decode("utf-8")
        else:
            html = str(html)

        report = self.env.ref("pos_quotation_receipt.action_report_pos_quotation_iot")
        pdf_content = report._run_wkhtmltopdf([html], report_ref=report)
        return self._pos_quotation_rasterize_pdf(pdf_content)

    def _pos_quotation_rasterize_pdf(self, pdf_content):
        self.ensure_one()
        document = pdfium.PdfDocument(pdf_content)
        rendered_pages = []
        render_dpi = 192
        scale = render_dpi / 72.0
        try:
            page_count = len(document)
            if page_count < 1:
                raise ValidationError(_("La cotizacion generada no contiene paginas."))
            if page_count > 50:
                raise ValidationError(_("La cotizacion excede el limite de 50 paginas."))

            for page_index in range(page_count):
                page = document[page_index]
                bitmap = None
                try:
                    bitmap = page.render(scale=scale)
                    image = bitmap.to_pil().convert("RGB")
                    buffer = io.BytesIO()
                    image.save(buffer, format="PNG", optimize=True)
                    rendered_pages.append(
                        {
                            "page_number": page_index + 1,
                            "page_count": page_count,
                            "image_base64": base64.b64encode(buffer.getvalue()).decode(),
                            "image_mime": "image/png",
                            "image_extension": "png",
                            "render_dpi": render_dpi,
                        }
                    )
                finally:
                    if bitmap is not None and hasattr(bitmap, "close"):
                        bitmap.close()
                    if hasattr(page, "close"):
                        page.close()
        finally:
            if hasattr(document, "close"):
                document.close()

        return rendered_pages
