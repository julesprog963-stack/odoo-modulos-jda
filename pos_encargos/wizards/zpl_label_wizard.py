import json
import re

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PosEncargoZplWizard(models.TransientModel):
    _name = "pos.encargo.zpl.wizard"
    _description = "Generar etiquetas ZPL de encargos"

    line_ids = fields.One2many("pos.encargo.zpl.wizard.line", "wizard_id", string="Piezas")

    @api.model
    def default_get(self, field_list):
        values = super().default_get(field_list)
        raw_lines = self.env.context.get("default_line_ids") or []
        line_ids = []
        if raw_lines and isinstance(raw_lines[0], (list, tuple)):
            for cmd in raw_lines:
                if cmd[0] == 6:
                    line_ids.extend(cmd[2])
                elif cmd[0] == 4:
                    line_ids.append(cmd[1])
        else:
            line_ids = [int(x) for x in raw_lines if x]
        if line_ids and "line_ids" in field_list:
            lines = self.env["pos.encargo.line"].browse(line_ids).exists()
            values["line_ids"] = [
                (
                    0,
                    0,
                    {
                        "encargo_line_id": line.id,
                        "copies": max(1, int(round(line.quantity_ready or line.quantity_received or line.quantity or 1))),
                    },
                )
                for line in lines
            ]
        return values

    def action_download_zpl(self):
        self.ensure_one()
        if not self.line_ids:
            raise ValidationError(_("Seleccione al menos una pieza para generar las etiquetas."))
        if any(line.copies < 1 for line in self.line_ids):
            raise ValidationError(_("La cantidad de pares de etiquetas debe ser al menos 1."))
        return self.env.ref("pos_encargos.action_report_encargo_labels_zpl").report_action(self)

    def _render_zpl_text(self):
        self.ensure_one()
        content, _content_type = self.env["ir.actions.report"]._render_qweb_text(
            "pos_encargos.action_report_encargo_labels_zpl",
            self.ids,
        )
        if isinstance(content, bytes):
            return content.decode("utf-8", errors="replace")
        return content or ""

    def _try_enqueue_community_iot_zpl(self, origin_line=False):
        self.ensure_one()
        if "community_iot_box.iot_device" not in self.env or "community_iot_box.iot_job" not in self.env:
            return False
        Device = self.env["community_iot_box.iot_device"].sudo()
        devices = Device.search(
            [
                ("active", "=", True),
                ("type", "=", "label_printer"),
                ("box_id", "!=", False),
            ],
            order="id asc",
        )
        if not devices:
            return False
        company = self.env.company
        company_devices = devices.filtered(lambda d: d.box_id.company_id == company) or devices
        zpl_devices = company_devices.filtered(lambda d: (d.backend or "").lower() == "zpl")
        device = (zpl_devices or company_devices)[:1]
        if not device:
            return False
        raw_zpl = self._render_zpl_text()
        if not raw_zpl.strip():
            return False
        payload = device._build_common_device_payload()
        payload.update({
            "backend": "zpl",
            "raw_zpl": raw_zpl,
        })
        folio = origin_line.encargo_id.name if origin_line and origin_line.encargo_id else ""
        return self.env["community_iot_box.iot_job"].sudo().create({
            "name": f"Etiquetas Encargo {folio}".strip(),
            "box_id": device.box_id.id,
            "device_id": device.id,
            "device_key": device.device_key,
            "job_type": "label_print_zpl",
            "state": "pending",
            "origin_model": "pos.encargo.line" if origin_line else False,
            "origin_id": origin_line.id if origin_line else 0,
            "payload": json.dumps(payload),
        })


class PosEncargoZplWizardLine(models.TransientModel):
    _name = "pos.encargo.zpl.wizard.line"
    _description = "Línea de impresión ZPL de encargo"

    wizard_id = fields.Many2one("pos.encargo.zpl.wizard", required=True, ondelete="cascade")
    encargo_line_id = fields.Many2one("pos.encargo.line", required=True, readonly=True)
    folio = fields.Char(related="encargo_line_id.encargo_id.name", string="ID Pedido")
    customer_name = fields.Char(related="encargo_line_id.customer_name", string="Cliente")
    customer_phone = fields.Char(related="encargo_line_id.customer_phone", string="Teléfono")
    product_name = fields.Char(related="encargo_line_id.product_name", string="Pieza")
    received_date = fields.Date(related="encargo_line_id.received_date", string="Fecha de recepción")
    copies = fields.Integer(string="Pares de etiquetas", required=True, default=1)

    @staticmethod
    def _zpl_clean(value):
        text = str(value or "").replace("^", " ").replace("~", " ")
        return re.sub(r"[\r\n]+", " ", text).strip()

    def get_zpl_customer_name(self):
        self.ensure_one()
        return self._zpl_clean(self.customer_name)

    def get_zpl_customer_phone(self):
        self.ensure_one()
        return self._zpl_clean(self.customer_phone)

    def get_zpl_received_date_str(self):
        self.ensure_one()
        target_date = self.received_date or fields.Date.context_today(self)
        return target_date.strftime("%d/%m/%Y")

    def get_zpl_folio(self):
        self.ensure_one()
        return self._zpl_clean(self.folio)
