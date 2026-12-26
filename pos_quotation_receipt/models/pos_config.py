import json
import logging

from odoo import _, fields, models
from odoo.exceptions import ValidationError


_logger = logging.getLogger(__name__)


class PosConfig(models.Model):
    _inherit = "pos.config"

    community_iot_quotation_enabled = fields.Boolean(
        string="Community IoT Quotations",
        help="Send POS quotation sheets to a Community IoT standard printer.",
    )
    community_iot_quotation_box_id = fields.Many2one(
        "community_iot_box.iot_box",
        string="Quotation IoT Box",
        help="Community IoT box used only for POS quotation sheets.",
    )
    community_iot_quotation_device_id = fields.Many2one(
        "community_iot_box.iot_device",
        string="Quotation Printer",
        domain="[('box_id', '=', community_iot_quotation_box_id), ('type', '=', 'standard_printer'), ('active', '=', True)]",
        help="Standard printer used for POS quotation sheets.",
    )
    community_iot_quotation_copies = fields.Integer(
        string="Quotation Copies",
        default=1,
    )

    def action_pos_quotation_receipt_print_iot(self, payload):
        self.ensure_one()
        device = self.community_iot_quotation_device_id
        if not self.community_iot_quotation_enabled:
            return {
                "success": False,
                "message": "La impresion IoT de cotizaciones POS esta desactivada.",
            }
        if not device:
            return {
                "success": False,
                "message": "No hay impresora de cotizaciones Community IoT configurada.",
            }
        if device.box_id != self.community_iot_quotation_box_id:
            return {
                "success": False,
                "message": "La impresora de cotizaciones no pertenece a la IoT Box configurada.",
            }
        if device.type != "standard_printer":
            return {
                "success": False,
                "message": "La impresora de cotizaciones debe ser de tipo Standard Printer.",
            }
        if not device.box_id or not device.box_id.active or device.box_id.state != "online":
            return {
                "success": False,
                "message": "La IoT Box de la impresora de cotizaciones no esta online.",
            }

        quotation_data = payload.get("quotation_data") or {}
        order_ref = payload.get("order_ref") or quotation_data.get("orderName") or "POS"
        copies = max(1, int(payload.get("copies") or self.community_iot_quotation_copies or 1))

        try:
            if quotation_data:
                pages = self._pos_quotation_render_iot_pages(quotation_data)
            elif payload.get("quotation_image_base64"):
                pages = [
                    {
                        "page_number": 1,
                        "page_count": 1,
                        "image_base64": payload["quotation_image_base64"],
                        "image_mime": payload.get("image_mime") or "image/jpeg",
                        "image_extension": "jpg",
                        "render_dpi": payload.get("render_dpi") or 144,
                    }
                ]
            else:
                raise ValidationError(_("No se recibieron datos de la cotizacion para imprimir."))
        except ValidationError as error:
            return {"success": False, "message": error.args[0]}
        except Exception as error:
            _logger.exception("POS quotation IoT document rendering failed")
            return {
                "success": False,
                "message": _("No se pudo preparar la cotizacion para impresion IoT: %s", error),
            }

        base_payload = device._build_common_device_payload()
        base_payload.update(
            {
                "backend": "standard",
                "document_format": "image",
                "prefer_image_payload": True,
                "source": "pos_quotation_receipt",
                "print_key": "pos_quotation",
                "order_ref": order_ref,
                "pos_config_id": self.id,
            }
        )

        job_vals_list = []
        safe_order_ref = order_ref.replace("/", "_").replace(" ", "_")
        page_count = len(pages)
        for copy_index in range(copies):
            copy_suffix = f" ({copy_index + 1}/{copies})" if copies > 1 else ""
            for page in pages:
                page_number = page["page_number"]
                page_suffix = f" - Pagina {page_number}/{page_count}" if page_count > 1 else ""
                page_payload = dict(base_payload)
                page_payload.update(
                    {
                        "image_base64": page["image_base64"],
                        "image_mime": page["image_mime"],
                        "image_filename": (
                            f"{safe_order_ref}_cotizacion"
                            f"{'_p' + str(page_number) if page_count > 1 else ''}."
                            f"{page['image_extension']}"
                        ),
                        "page_number": page_number,
                        "page_count": page_count,
                        "render_dpi": page["render_dpi"],
                    }
                )
                job_vals_list.append(
                    {
                        "name": f"POS Quotation - {order_ref}{page_suffix}{copy_suffix}",
                        "box_id": device.box_id.id,
                        "device_id": device.id,
                        "device_key": device.device_key,
                        "job_type": "ticket_print",
                        "state": "pending",
                        "payload": json.dumps(page_payload),
                        "origin_model": "pos.config",
                        "origin_id": self.id,
                    }
                )
        jobs = self.env["community_iot_box.iot_job"].sudo().create(job_vals_list)
        return {"success": True, "job_ids": jobs.ids, "page_count": page_count}
