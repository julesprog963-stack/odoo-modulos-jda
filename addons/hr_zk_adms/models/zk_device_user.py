import re

from odoo import api, fields, models, _

_MAX_INT32 = 2147483647
_TIMESTAMP_RE = re.compile(r"^\d{4}[-/]\d{2}[-/]\d{2}[ T]\d{2}:\d{2}(:\d{2})?$")


class ZkDeviceUser(models.Model):
    _name = "zk.device.user"
    _description = "Usuario Registrado en Checador ZKTeco"
    _order = "pin_int, pin, id"
    _rec_names_search = ["pin", "name"]

    device_id = fields.Many2one(
        "zk.device",
        string="Checador",
        required=True,
        ondelete="cascade",
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        related="device_id.company_id",
        store=True,
        readonly=True,
    )
    pin = fields.Char(string="PIN Checador", required=True, index=True)
    pin_int = fields.Integer(
        string="PIN Numérico",
        compute="_compute_pin_int",
        store=True,
    )
    name = fields.Char(string="Nombre en Reloj")
    privilege = fields.Char(string="Privilegio")
    card_no = fields.Char(string="Tarjeta / RFID")
    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado en Odoo",
        index=True,
        ondelete="set null",
    )
    raw_line = fields.Text(string="Línea Cruda", readonly=True)
    last_synced_at = fields.Datetime(string="Última Sincronización", readonly=True)

    _sql_constraints = [
        (
            "zk_device_user_unique_device_pin",
            "unique(device_id, pin)",
            "Ya existe un usuario con ese PIN en este checador.",
        ),
    ]

    @api.model
    def _sync_existing_employee_links(self):
        self.env.cr.execute("""
            UPDATE zk_device_user u
               SET employee_id = e.id
              FROM hr_employee e, zk_device d
             WHERE d.id = u.device_id
               AND e.active IS TRUE
               AND e.zk_pin IS NOT NULL
               AND e.zk_pin <> ''
               AND u.pin = TRIM(e.zk_pin)
               AND (e.company_id IS NULL OR e.company_id = d.company_id)
               AND (u.employee_id IS NULL OR u.employee_id <> e.id)
        """)

    @api.depends("pin")
    def _compute_pin_int(self):
        for rec in self:
            raw = (rec.pin or "").strip()
            rec.pin_int = min(int(raw), _MAX_INT32) if raw.isdigit() else 999999999

    @api.depends("pin", "name", "device_id.name")
    def _compute_display_name(self):
        multi_device = self.env["zk.device"].sudo().search_count([]) > 1
        for rec in self:
            label = f"{rec.pin} - {rec.name or _('Sin nombre')}"
            if multi_device and rec.device_id:
                label = f"{label} ({rec.device_id.name})"
            rec.display_name = label

    def write(self, vals):
        prev_employees = {rec.id: rec.employee_id for rec in self} if "employee_id" in vals else {}
        res = super().write(vals)
        if "employee_id" in vals and not self.env.context.get("skip_zk_user_sync"):
            for rec in self.sudo():
                prev_emp = prev_employees.get(rec.id)
                if prev_emp and prev_emp != rec.employee_id and (prev_emp.zk_pin or "").strip() == rec.pin:
                    prev_emp.with_context(skip_zk_user_sync=True).write({"zk_pin": False})
                if rec.employee_id:
                    rec.employee_id.write({"zk_pin": rec.pin})
        return res

    @api.model
    def _parse_user_line(self, line):
        raw = (line or "").strip()
        if not raw:
            return None

        content = raw
        upper = raw.upper()
        if upper.startswith("USER "):
            content = raw[5:].strip()
        elif "PIN=" not in upper and "NAME=" not in upper:
            parts = [p.strip() for p in raw.split("\t")]
            if len(parts) >= 2 and parts[0].isdigit() and not _TIMESTAMP_RE.match(parts[1]):
                return {
                    "pin": parts[0],
                    "name": parts[1],
                    "privilege": parts[2] if len(parts) > 2 else "",
                    "card_no": parts[4] if len(parts) > 4 else "",
                    "raw_line": raw,
                }
            return None

        kv = {}
        sep = "\t" if "\t" in content else "&"
        for token in content.split(sep):
            if "=" in token:
                k, v = token.split("=", 1)
                kv[k.strip().lower()] = v.strip()

        pin = kv.get("pin") or ""
        if not pin or pin == "0":
            return None
        return {
            "pin": pin,
            "name": kv.get("name") or "",
            "privilege": kv.get("pri") or kv.get("privilege") or "",
            "card_no": kv.get("card") or kv.get("cardno") or "",
            "raw_line": raw,
        }

    @api.model
    def ingest_adms_users(self, device, body_text):
        User = self.sudo()
        Employee = self.env["hr.employee"].sudo()
        now = fields.Datetime.now()
        synced = 0
        for line in (body_text or "").splitlines():
            parsed = self._parse_user_line(line)
            if not parsed:
                continue
            existing = User.search([
                ("device_id", "=", device.id),
                ("pin", "=", parsed["pin"]),
            ], limit=1)
            matched_emp = Employee.search([
                ("active", "=", True),
                ("zk_pin", "=", parsed["pin"]),
                ("company_id", "in", (device.company_id.id, False)),
            ], limit=1)
            vals = {
                "name": parsed["name"] or (existing.name if existing else False),
                "privilege": parsed["privilege"],
                "card_no": parsed["card_no"],
                "raw_line": parsed["raw_line"],
                "last_synced_at": now,
                "employee_id": matched_emp.id if matched_emp else False,
            }
            if existing:
                existing.with_context(skip_zk_user_sync=True).write(vals)
            else:
                vals.update({
                    "device_id": device.id,
                    "pin": parsed["pin"],
                })
                User.with_context(skip_zk_user_sync=True).create(vals)
            synced += 1
        return synced

    def action_sync_pending_logs(self):
        for rec in self:
            pending_logs = self.env["zk.attendance.log"].sudo().search([
                ("device_id", "=", rec.device_id.id),
                ("pin", "=", rec.pin),
                ("state", "in", ("pending", "pending_employee", "error")),
            ], order="punch_time asc, id asc")
            if pending_logs:
                pending_logs.action_process_logs()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Checadas reprocesadas"),
                "message": _("Se actualizaron las checadas pendientes para los PINs seleccionados."),
                "type": "success",
                "sticky": False,
            },
        }
