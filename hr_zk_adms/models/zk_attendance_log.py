import logging
from datetime import datetime, timedelta

import psycopg2
import pytz

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)

_VERIFY_METHOD_MAP = {
    "0": "password",
    "1": "fingerprint",
    "2": "card",
    "3": "password",
    "4": "card",
    "15": "face",
    "20": "face",
    "21": "face",
    "25": "face",
}


class ZkAttendanceLog(models.Model):
    _name = "zk.attendance.log"
    _description = "Bitácora de Checadas Biométricas ZKTeco"
    _order = "punch_time desc, id desc"

    device_id = fields.Many2one(
        "zk.device",
        string="Checador",
        required=True,
        ondelete="restrict",
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Empresa",
        related="device_id.company_id",
        store=True,
        readonly=True,
    )
    sn = fields.Char(
        string="SN",
        related="device_id.sn",
        store=True,
        readonly=True,
    )
    pin = fields.Char(string="PIN Checador", required=True, index=True)
    device_user_name = fields.Char(
        string="Nombre en Reloj",
        compute="_compute_device_user_name",
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        index=True,
        ondelete="set null",
    )
    punch_time = fields.Datetime(string="Fecha y Hora (UTC)", required=True, index=True)
    punch_local_str = fields.Char(string="Hora Original del Reloj", readonly=True)
    punch_date_local = fields.Date(
        string="Fecha Local",
        compute="_compute_punch_date_local",
        store=True,
        index=True,
    )
    raw_status = fields.Char(string="Código Estado Reloj", default="0")
    verify_type = fields.Char(string="Código Verificación", default="0")
    verify_method = fields.Selection(
        selection=[
            ("face", "Rostro"),
            ("fingerprint", "Huella"),
            ("card", "Tarjeta / RFID"),
            ("password", "Contraseña / PIN"),
            ("other", "Otro"),
        ],
        string="Método",
        compute="_compute_verify_method",
        store=True,
    )
    work_code = fields.Char(string="WorkCode")
    raw_line = fields.Text(string="Línea Cruda", readonly=True)

    attendance_id = fields.Many2one(
        "hr.attendance",
        string="Asistencia Generada",
        ondelete="set null",
        index=True,
    )
    attendance_action = fields.Selection(
        selection=[
            ("none", "Sin acción"),
            ("check_in", "Entrada"),
            ("check_out", "Salida"),
        ],
        string="Acción en Asistencia",
        default="none",
        readonly=True,
    )
    state = fields.Selection(
        selection=[
            ("pending", "Pendiente"),
            ("processed", "Procesado"),
            ("pending_employee", "Empleado sin vincular"),
            ("duplicate", "Rebote ignorado"),
            ("error", "Error"),
        ],
        string="Estado",
        default="pending",
        required=True,
        index=True,
    )
    error_message = fields.Text(string="Detalle / Error", readonly=True)

    _sql_constraints = [
        (
            "zk_log_unique_device_pin_time",
            "unique(device_id, pin, punch_time)",
            "Ya existe un registro idéntico para este dispositivo, PIN y fecha/hora.",
        ),
    ]

    @api.depends("device_id", "pin")
    def _compute_device_user_name(self):
        device_ids = {log.device_id.id for log in self if log.device_id and log.pin}
        pins = {log.pin for log in self if log.device_id and log.pin}
        name_map = {}
        if device_ids and pins:
            users = self.env["zk.device.user"].sudo().search([
                ("device_id", "in", list(device_ids)),
                ("pin", "in", list(pins)),
            ])
            name_map = {(u.device_id.id, u.pin): u.name for u in users}
        for log in self:
            if not log.device_id or not log.pin:
                log.device_user_name = False
            else:
                log.device_user_name = name_map.get((log.device_id.id, log.pin), False)

    @api.depends("punch_time", "device_id.tz")
    def _compute_punch_date_local(self):
        for log in self:
            if not log.punch_time:
                log.punch_date_local = False
                continue
            log.punch_date_local = log._to_local_dt(log.punch_time).date()

    @api.depends("verify_type")
    def _compute_verify_method(self):
        for log in self:
            code = (log.verify_type or "").strip()
            log.verify_method = _VERIFY_METHOD_MAP.get(code, "other")

    def _to_local_dt(self, utc_naive_dt):
        self.ensure_one()
        tz_name = self.device_id.tz or self.company_id.partner_id.tz or "America/Mexico_City"
        tz = pytz.timezone(tz_name)
        return pytz.utc.localize(utc_naive_dt).astimezone(tz)

    @api.model
    def _parse_local_timestamp_to_utc(self, ts_str, tz_name):
        clean = (ts_str or "").strip()
        if not clean:
            return None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                naive_local = datetime.strptime(clean, fmt)
                break
            except ValueError:
                naive_local = None
        if naive_local is None:
            return None

        tz = pytz.timezone(tz_name or "America/Mexico_City")
        try:
            localized = tz.localize(naive_local, is_dst=None)
        except Exception:
            localized = tz.localize(naive_local, is_dst=False)
        return localized.astimezone(pytz.utc).replace(tzinfo=None)

    @api.model
    def _parse_adms_line(self, line):
        """Parsea una línea ATTLOG clásica (tabulada) o Push v3/v4 (clave=valor)."""
        raw = line.strip()
        if not raw:
            return None

        if "=" in raw and ("pin=" in raw.lower() or "time=" in raw.lower()):
            sep = "\t" if "\t" in raw else "&"
            kv = {}
            for token in raw.split(sep):
                if "=" in token:
                    k, v = token.split("=", 1)
                    kv[k.strip().lower()] = v.strip()
            pin = kv.get("pin") or kv.get("userid") or ""
            ts_str = kv.get("time") or kv.get("checktime") or kv.get("att_time") or ""
            if not pin or pin == "0" or not ts_str:
                return None
            return {
                "pin": pin,
                "ts_str": ts_str,
                "raw_status": kv.get("inoutstatus") or kv.get("status") or "0",
                "verify_type": kv.get("verifytype") or kv.get("verify") or "0",
                "work_code": kv.get("workcode") or "",
                "raw_line": raw,
            }

        parts = [p.strip() for p in raw.split("\t")]
        if len(parts) < 2:
            parts = raw.split()
            if len(parts) >= 3 and len(parts[1]) == 10 and ":" in parts[2]:
                parts = [parts[0], f"{parts[1]} {parts[2]}"] + parts[3:]
        if len(parts) < 2:
            return None

        pin = parts[0].strip()
        ts_str = parts[1].strip()
        if not pin or pin == "0" or not ts_str:
            return None
        return {
            "pin": pin,
            "ts_str": ts_str,
            "raw_status": parts[2] if len(parts) > 2 else "0",
            "verify_type": parts[3] if len(parts) > 3 else "0",
            "work_code": parts[4] if len(parts) > 4 else "",
            "raw_line": raw,
        }

    @api.model
    def ingest_adms_payload(self, device, body_text):
        """Ingesta idempotente de un lote ATTLOG/rtlog enviado por ADMS Push.

        Retorna (received_count, created_logs).
        """
        parsed_entries = []
        for raw_line in (body_text or "").splitlines():
            entry = self._parse_adms_line(raw_line)
            if not entry:
                continue
            utc_dt = self._parse_local_timestamp_to_utc(entry["ts_str"], device.tz)
            if not utc_dt:
                _logger.warning("ZKTeco ADMS (%s): timestamp inválido %r", device.sn, entry["ts_str"])
                continue
            entry["punch_time"] = utc_dt
            parsed_entries.append(entry)

        if not parsed_entries:
            return 0, self.browse()

        parsed_entries.sort(key=lambda item: item["punch_time"])
        Log = self.sudo()
        created_logs = Log.browse()
        seen_keys = set()

        for entry in parsed_entries:
            dedup_key = (device.id, entry["pin"], entry["punch_time"])
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            existing = Log.search([
                ("device_id", "=", device.id),
                ("pin", "=", entry["pin"]),
                ("punch_time", "=", entry["punch_time"]),
            ], limit=1)
            if existing:
                continue

            vals = {
                "device_id": device.id,
                "pin": entry["pin"],
                "punch_time": entry["punch_time"],
                "punch_local_str": entry["ts_str"],
                "raw_status": entry["raw_status"],
                "verify_type": entry["verify_type"],
                "work_code": entry["work_code"],
                "raw_line": entry["raw_line"],
                "state": "pending",
            }
            try:
                with self.env.cr.savepoint():
                    log = Log.create(vals)
                created_logs |= log
            except psycopg2.IntegrityError as exc:
                _logger.warning("ZKTeco ADMS (%s): registro duplicado al crear log: %s", device.sn, exc)

        if created_logs:
            device.sudo().write({"last_attlog_at": fields.Datetime.now()})
            created_logs.action_process_logs()

        return len(parsed_entries), created_logs

    def _find_employee_for_log(self):
        self.ensure_one()
        return self.env["hr.employee"].sudo().search([
            ("active", "=", True),
            ("zk_pin", "=", self.pin),
            ("company_id", "in", (self.company_id.id, False)),
        ], limit=1)

    def _is_debounce_duplicate(self, employee):
        self.ensure_one()
        debounce = max(self.device_id.debounce_seconds or 0, 0)
        if not debounce:
            return False
        min_dt = self.punch_time - timedelta(seconds=debounce)
        max_dt = self.punch_time + timedelta(seconds=debounce)
        nearby = self.sudo().search([
            ("id", "!=", self.id),
            ("employee_id", "=", employee.id),
            ("state", "=", "processed"),
            ("punch_time", ">=", min_dt),
            ("punch_time", "<=", max_dt),
        ], limit=1)
        return bool(nearby)

    def _pair_with_attendance(self, employee):
        self.ensure_one()
        Attendance = self.env["hr.attendance"].sudo()
        open_att = Attendance.search([
            ("employee_id", "=", employee.id),
            ("check_out", "=", False),
        ], order="check_in desc", limit=1)

        if open_att:
            if self.punch_time <= open_att.check_in:
                self.write({
                    "state": "error",
                    "error_message": _(
                        "La checada (%s) es anterior o igual a la entrada abierta actual (%s).",
                        self.punch_local_str or self.punch_time,
                        open_att.check_in,
                    ),
                })
                return False

            open_local_date = self._to_local_dt(open_att.check_in).date()
            if open_local_date == self.punch_date_local:
                with self.env.cr.savepoint():
                    open_att.write({
                        "check_out": self.punch_time,
                        "out_mode": "zkteco",
                        "out_ip_address": self.device_id.ip_address,
                    })
                self.write({
                    "attendance_id": open_att.id,
                    "attendance_action": "check_out",
                    "state": "processed",
                    "error_message": False,
                })
                return True

            # Turno de día anterior sin salida: se cierra en 0h con bandera de revisión para no bloquear el día actual.
            with self.env.cr.savepoint():
                open_att.write({
                    "check_out": open_att.check_in,
                    "out_mode": "zkteco",
                    "out_ip_address": self.device_id.ip_address,
                    "zk_incomplete_checkout": True,
                })
                open_att.message_post(
                    body=_(
                        "Cierre automático con 0 horas trabajadas por falta de checada de salida en día anterior "
                        "(nueva entrada recibida el %s).",
                        self.punch_local_str or self.punch_time,
                    )
                )
                new_att = Attendance.create({
                    "employee_id": employee.id,
                    "check_in": self.punch_time,
                    "in_mode": "zkteco",
                    "in_ip_address": self.device_id.ip_address,
                    "zk_device_id": self.device_id.id,
                })
            self.write({
                "attendance_id": new_att.id,
                "attendance_action": "check_in",
                "state": "processed",
                "error_message": False,
            })
            return True

        with self.env.cr.savepoint():
            new_att = Attendance.create({
                "employee_id": employee.id,
                "check_in": self.punch_time,
                "in_mode": "zkteco",
                "in_ip_address": self.device_id.ip_address,
                "zk_device_id": self.device_id.id,
            })
        self.write({
            "attendance_id": new_att.id,
            "attendance_action": "check_in",
            "state": "processed",
            "error_message": False,
        })
        return True

    def action_process_logs(self):
        """Vincula empleados y empareja cada log cronológicamente con hr.attendance."""
        processed_count = 0
        for log in self.sudo().sorted(key=lambda r: (r.punch_time, r.id)):
            if log.state in ("processed", "duplicate"):
                continue

            employee = log.employee_id or log._find_employee_for_log()
            if not employee:
                log.write({
                    "state": "pending_employee",
                    "error_message": _("No hay empleado activo con ID/PIN ZKTeco '%s'.", log.pin),
                })
                continue

            if log.employee_id != employee:
                log.employee_id = employee.id

            if not log.device_id.auto_create_attendance:
                log.write({
                    "state": "processed",
                    "attendance_action": "none",
                    "error_message": False,
                })
                processed_count += 1
                continue

            if log._is_debounce_duplicate(employee):
                log.write({
                    "state": "duplicate",
                    "attendance_action": "none",
                    "error_message": _(
                        "Checada repetida dentro de la ventana antirrebote (%s seg).",
                        log.device_id.debounce_seconds,
                    ),
                })
                continue

            try:
                if log._pair_with_attendance(employee):
                    processed_count += 1
            except Exception as exc:
                _logger.exception("Error procesando checada ZKTeco %s", log.id)
                log.write({
                    "state": "error",
                    "error_message": str(exc),
                })
        return processed_count
