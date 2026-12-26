import base64
import io
import json
import logging
from pathlib import Path

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.safe_eval import safe_eval, time

try:
    from PIL import Image
except Exception:
    Image = None

try:
    import pypdfium2 as pdfium
except Exception:
    pdfium = None


_logger = logging.getLogger(__name__)


class ResCompany(models.Model):
    _inherit = "res.company"

    sale_community_iot_enabled = fields.Boolean(
        string="Impresion directa Community IoT",
        help="Envia cotizaciones directo a una impresora estandar registrada en Community IoT.",
    )
    sale_community_iot_box_id = fields.Many2one(
        "community_iot_box.iot_box",
        string="IoT Box de ventas",
    )
    sale_community_iot_quotation_device_id = fields.Many2one(
        "community_iot_box.iot_device",
        string="Impresora de cotizaciones",
    )
    sale_community_iot_quotation_copies = fields.Integer(
        string="Copias de cotizacion",
        default=1,
    )

    def _sale_community_iot_validate_settings_configuration(self):
        self.ensure_one()
        if not self.sale_community_iot_enabled:
            return
        if not self.sale_community_iot_box_id:
            raise ValidationError("Debe seleccionar una IoT Box para impresion directa de ventas.")
        if self.sale_community_iot_quotation_copies < 1:
            raise ValidationError("Las copias de cotizacion deben ser al menos 1.")

        device = self.sale_community_iot_quotation_device_id
        if not device:
            return
        if device.box_id != self.sale_community_iot_box_id:
            raise ValidationError("La impresora configurada debe pertenecer a la IoT Box seleccionada.")
        if device.type != "standard_printer":
            raise ValidationError("La impresion directa de PDF requiere una impresora de tipo Standard Printer.")

    def action_sale_community_iot_print_report(
        self,
        report_name,
        active_ids=None,
        action_context=None,
    ):
        self.ensure_one()
        active_ids = [int(res_id) for res_id in (active_ids or []) if res_id]
        report = self.env["ir.actions.report"]._get_report_from_name(report_name)
        if not report:
            return self._sale_community_iot_result(
                success=False,
                message=_("No se encontro el reporte solicitado para Community IoT."),
            )
        if report.report_type != "qweb-pdf":
            return self._sale_community_iot_result(
                success=False,
                message=_("Solo se soportan reportes PDF para impresion directa."),
            )
        if not active_ids:
            return self._sale_community_iot_result(
                success=False,
                message=_("No se encontraron registros para imprimir."),
            )

        if not self.sale_community_iot_enabled:
            return self._sale_community_iot_result(
                success=False,
                message=_("La impresion directa Community IoT no esta habilitada en Ventas."),
            )

        route_label = "cotizacion"
        device = self.sale_community_iot_quotation_device_id
        copies = int(self.sale_community_iot_quotation_copies or 1)
        validation_error = self._sale_community_iot_validate_route(device, route_label)
        if validation_error:
            return self._sale_community_iot_result(success=False, message=validation_error)

        pdf_content = self._sale_community_iot_render_report_pdf(
            report,
            active_ids,
            action_context=action_context,
        )
        filename = self._sale_community_iot_build_filename(report, active_ids)
        try:
            page_images = self._sale_community_iot_render_report_images(pdf_content)
            jobs = self._sale_community_iot_create_jobs(
                report=report,
                active_ids=active_ids,
                device=device,
                copies=copies,
                filename=filename,
                page_images=page_images,
            )
        except ValidationError as error:
            return self._sale_community_iot_result(
                success=False,
                message=error.args[0],
            )
        except Exception as error:
            _logger.exception("Community IoT quotation rasterization failed")
            return self._sale_community_iot_result(
                success=False,
                message=_("No se pudo preparar el documento para impresion directa: %s", error),
            )

        page_count = len(page_images)
        total_prints = len(jobs)
        return self._sale_community_iot_result(
            success=True,
            message=self._sale_community_iot_success_message(
                route_label=route_label,
                printer_name=device.name or device.cups_printer_name or device.device_key,
                copies=copies,
                page_count=page_count,
                total_prints=total_prints,
            ),
            job_ids=jobs.ids,
            level="success",
        )

    def _sale_community_iot_validate_route(self, device, route_label):
        self.ensure_one()
        if not self.sale_community_iot_box_id:
            return _("No hay una IoT Box configurada para impresion directa de ventas.")
        if not device:
            return _("No hay impresora configurada para %s.", route_label)
        if device.box_id != self.sale_community_iot_box_id:
            return _("La impresora configurada para %s no pertenece a la IoT Box seleccionada.", route_label)
        if not device.active:
            return _("La impresora configurada para %s esta inactiva.", route_label)
        if device.type != "standard_printer":
            return _("La impresora configurada para %s debe ser Standard Printer.", route_label)
        if not device.cups_printer_name:
            return _("La impresora configurada para %s no tiene CUPS Printer Name.", route_label)
        if not device.box_id.active:
            return _("La IoT Box configurada para %s esta inactiva.", route_label)
        if device.box_id.state != "online":
            return _("La IoT Box configurada para %s no esta online.", route_label)
        if pdfium is None:
            return _(
                "Falta la libreria Python pypdfium2 en el servidor de Odoo. "
                "Instalala para rasterizar reportes hacia Community IoT."
            )
        if Image is None:
            return _(
                "Falta la libreria Python Pillow en el servidor de Odoo. "
                "Instalala para rasterizar reportes hacia Community IoT."
            )
        return False

    def _sale_community_iot_render_report_pdf(self, report, active_ids, action_context=None):
        self.ensure_one()
        render_context = dict(self.env.context)
        render_context.update(action_context or {})
        pdf_content = report.with_context(render_context)._render_qweb_pdf(
            report.report_name,
            active_ids,
        )[0]
        return pdf_content

    def _sale_community_iot_render_report_images(self, pdf_content):
        self.ensure_one()
        if pdfium is None:
            raise ValidationError(
                _(
                    "No se puede rasterizar el reporte porque falta pypdfium2 "
                    "en el servidor de Odoo."
                )
            )
        if Image is None:
            raise ValidationError(
                _(
                    "No se puede rasterizar el reporte porque falta Pillow "
                    "en el servidor de Odoo."
                )
            )

        document = pdfium.PdfDocument(pdf_content)
        rendered_pages = []
        render_dpi = 144
        scale = render_dpi / 72.0
        try:
            page_count = len(document)
            if page_count < 1:
                raise ValidationError(_("El PDF generado no contiene paginas para imprimir."))

            for page_index in range(page_count):
                page = document[page_index]
                bitmap = None
                try:
                    bitmap = page.render(scale=scale)
                    image = bitmap.to_pil().convert("RGB")
                    image_bytes, image_mime, image_extension = self._sale_community_iot_encode_image(image)
                    rendered_pages.append(
                        {
                            "page_number": page_index + 1,
                            "page_count": page_count,
                            "image_base64": base64.b64encode(image_bytes).decode(),
                            "image_mime": image_mime,
                            "image_extension": image_extension,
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

        if not rendered_pages:
            raise ValidationError(_("No se pudieron rasterizar paginas del reporte para Community IoT."))
        return rendered_pages

    def _sale_community_iot_encode_image(self, image):
        self.ensure_one()
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", optimize=True)
        return buffer.getvalue(), "image/png", "png"

    def _sale_community_iot_build_filename(self, report, active_ids):
        self.ensure_one()
        if len(active_ids) == 1:
            record = self.env[report.model].browse(active_ids[0])
            if report.print_report_name:
                try:
                    evaluated_name = safe_eval(
                        report.print_report_name,
                        {"object": record, "time": time},
                    )
                    if evaluated_name:
                        return f"{evaluated_name}.pdf"
                except Exception:
                    pass
        return f"{report.name or report.report_name}.pdf"

    def _sale_community_iot_create_jobs(
        self,
        report,
        active_ids,
        device,
        copies,
        filename,
        page_images,
    ):
        self.ensure_one()
        payload_base = device._build_common_device_payload()
        payload_base.update(
            {
                "backend": "standard",
                "document_format": "image",
                "prefer_image_payload": True,
                "source": "sale_community_iot_bridge",
                "report_name": report.report_name,
                "report_display_name": report.name,
                "print_key": "quotation",
                "active_model": report.model,
                "active_ids": active_ids,
            }
        )
        job_vals_list = []
        label = report.name or report.report_name
        origin_id = active_ids[0] if len(active_ids) == 1 else False
        copies = max(1, int(copies or 1))
        page_count = len(page_images)
        for copy_index in range(copies):
            copy_suffix = f" ({copy_index + 1}/{copies})" if copies > 1 else ""
            for page in page_images:
                page_number = page["page_number"]
                page_suffix = f" - Pagina {page_number}/{page_count}" if page_count > 1 else ""
                image_filename = self._sale_community_iot_build_page_image_filename(
                    filename,
                    page_number,
                    page_count,
                    page["image_extension"],
                )
                payload = dict(payload_base)
                payload.update(
                    {
                        "image_base64": page["image_base64"],
                        "image_mime": page["image_mime"],
                        "image_filename": image_filename,
                        "page_number": page_number,
                        "page_count": page_count,
                        "render_dpi": page["render_dpi"],
                    }
                )
                job_vals_list.append(
                    {
                        "name": f"{label}{page_suffix}{copy_suffix}",
                        "box_id": device.box_id.id,
                        "device_id": device.id,
                        "device_key": device.device_key,
                        "job_type": "ticket_print",
                        "state": "pending",
                        "payload": json.dumps(payload),
                        "origin_model": report.model,
                        "origin_id": origin_id,
                    }
                )
        return self.env["community_iot_box.iot_job"].sudo().create(job_vals_list)

    def _sale_community_iot_build_page_image_filename(self, filename, page_number, page_count, extension):
        self.ensure_one()
        base_name = Path(filename or "community_iot_report.pdf").stem or "community_iot_report"
        safe_extension = (extension or "png").strip(".") or "png"
        if page_count > 1:
            return f"{base_name}_p{page_number}.{safe_extension}"
        return f"{base_name}.{safe_extension}"

    def _sale_community_iot_success_message(
        self,
        route_label,
        printer_name,
        copies,
        page_count,
        total_prints,
    ):
        self.ensure_one()
        if page_count <= 1:
            return _(
                "Se enviaron %(copies)s copia(s) de %(label)s a %(printer)s.",
                copies=copies,
                label=route_label,
                printer=printer_name,
            )
        return _(
            "Se enviaron %(total_prints)s impresion(es) de %(label)s "
            "(%(pages)s pagina(s) x %(copies)s copia(s)) a %(printer)s.",
            total_prints=total_prints,
            label=route_label,
            pages=page_count,
            copies=copies,
            printer=printer_name,
        )

    def _sale_community_iot_result(self, success, message, job_ids=None, level="warning"):
        return {
            "success": success,
            "message": message,
            "job_ids": job_ids or [],
            "level": level,
            "title": "Community IoT",
        }
