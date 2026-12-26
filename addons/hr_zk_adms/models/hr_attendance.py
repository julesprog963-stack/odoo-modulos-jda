from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models, _

_SPANISH_DAYS = (
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
)
_SPANISH_MONTHS = (
    "",
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sep",
    "oct",
    "nov",
    "dic",
)
ATTENDANCE_BUS_CHANNEL = "hr_zk_adms.attendance"


def _format_spanish_date(date_val):
    if not date_val:
        return ""
    return f"{_SPANISH_DAYS[date_val.weekday()]} {date_val.day} {_SPANISH_MONTHS[date_val.month]} {date_val.year}"


def _to_local_dt(dt_utc, tz_name):
    if not dt_utc:
        return None
    tz = pytz.timezone(tz_name or "America/Mexico_City")
    return pytz.utc.localize(dt_utc).astimezone(tz)


def _format_ampm_time(dt_utc, tz_name):
    local_dt = _to_local_dt(dt_utc, tz_name)
    if not local_dt:
        return ""
    hour24 = local_dt.hour
    suffix = "am" if hour24 < 12 else "pm"
    hour12 = hour24 % 12 or 12
    return f"{hour12}:{local_dt.minute:02d} {suffix}"


def _format_full_spanish_dt(dt_utc, tz_name):
    local_dt = _to_local_dt(dt_utc, tz_name)
    if not local_dt:
        return ""
    return f"{_format_spanish_date(local_dt.date())}, {_format_ampm_time(dt_utc, tz_name)}"


def _format_duration_hhmm(hours_float):
    total_minutes = max(int(round((hours_float or 0.0) * 60)), 0)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:02d}:{minutes:02d}"


def _format_duration_human(hours_float):
    total_minutes = max(int(round((hours_float or 0.0) * 60)), 0)
    hours, minutes = divmod(total_minutes, 60)
    if hours and minutes:
        return f"{hours} h {minutes} min"
    if hours:
        return f"{hours} h"
    return f"{minutes} min"


class HrAttendance(models.Model):
    _inherit = "hr.attendance"

    in_mode = fields.Selection(
        selection_add=[("zkteco", "ZKTeco Biométrico")],
        ondelete={"zkteco": "set default"},
    )
    out_mode = fields.Selection(
        selection_add=[("zkteco", "ZKTeco Biométrico")],
        ondelete={"zkteco": "set default"},
    )
    zk_device_id = fields.Many2one(
        "zk.device",
        string="Checador Origen",
        readonly=True,
        ondelete="set null",
    )
    zk_incomplete_checkout = fields.Boolean(
        string="Salida pendiente de revisión",
        default=False,
        help="Marcado cuando el empleado olvidó checar salida y el sistema cerró el turno en 0 horas al día siguiente.",
    )
    zk_log_ids = fields.One2many(
        "zk.attendance.log",
        "attendance_id",
        string="Marcajes Biométricos",
        readonly=True,
    )

    def _notify_attendance_dashboard(self):
        self.env["bus.bus"]._sendone(ATTENDANCE_BUS_CHANNEL, "attendance_changed", {})

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._notify_attendance_dashboard()
        return records

    def write(self, vals):
        res = super().write(vals)
        if "check_out" in vals and "zk_incomplete_checkout" not in vals:
            to_clear = self.filtered(
                lambda a: a.zk_incomplete_checkout
                and a.check_in
                and a.check_out
                and a.check_out > a.check_in
            )
            if to_clear:
                super(HrAttendance, to_clear).write({"zk_incomplete_checkout": False})
        self._notify_attendance_dashboard()
        return res

    def unlink(self):
        res = super().unlink()
        self._notify_attendance_dashboard()
        return res

    @api.depends("check_in", "check_out")
    def _compute_worked_hours(self):
        """Calcula las horas exactas entre entrada y salida sin descontar pausas de comida."""
        for attendance in self:
            if attendance.check_out and attendance.check_in:
                attendance.worked_hours = (
                    attendance.check_out - attendance.check_in
                ).total_seconds() / 3600.0
            else:
                attendance.worked_hours = 0.0

    @api.model
    def _recompute_worked_hours_without_lunch(self):
        all_attendances = self.sudo().search([])
        if all_attendances:
            all_attendances._compute_worked_hours()
            all_attendances._update_overtime()

    @api.model
    def attendance_dashboard_data(
        self,
        query="",
        employee_id=False,
        status="all",
        date_from=False,
        date_to=False,
        offset=0,
        limit=36,
    ):
        """Devuelve fichas agrupadas por empleado y día local para el Panel Kanban de asistencias."""
        self.check_access_rights("read")
        domain = []
        if employee_id:
            domain.append(("employee_id", "=", int(employee_id)))
        elif query:
            domain.append(("employee_id.name", "ilike", query.strip()))

        parsed_from = fields.Date.to_date(date_from) if date_from else False
        parsed_to = fields.Date.to_date(date_to) if date_to else False
        if parsed_from:
            domain.append(("check_in", ">=", datetime.combine(parsed_from - timedelta(days=1), time.min)))
        if parsed_to:
            domain.append(("check_in", "<=", datetime.combine(parsed_to + timedelta(days=1), time.max)))

        if not parsed_from and not parsed_to:
            attendances = self.search(domain, order="check_in desc, id desc", limit=2000).sorted(
                key=lambda a: (a.check_in, a.id)
            )
        else:
            attendances = self.search(domain, order="check_in asc, id asc")

        user_tz_name = self.env.user.tz or "America/Mexico_City"
        grouped = defaultdict(lambda: self.browse())
        available_employees = {}
        today_by_tz = {}

        for att in attendances:
            emp = att.employee_id
            available_employees[emp.id] = emp.name
            tz_name = emp.tz or user_tz_name
            local_in = _to_local_dt(att.check_in, tz_name)
            local_date = local_in.date()
            if parsed_from and local_date < parsed_from:
                continue
            if parsed_to and local_date > parsed_to:
                continue
            grouped[(local_date, emp.id)] |= att

        # Lista completa de empleados visibles para el selector de filtro cuando no se filtró por fecha/nombre
        if employee_id or query or parsed_from or parsed_to:
            emp_groups = self._read_group([], ["employee_id"], ["__count"])
            for emp_rec, _count in emp_groups:
                if emp_rec:
                    available_employees[emp_rec.id] = emp_rec.name

        cards_all = []
        counts = {"all": 0, "working": 0, "missing_out": 0, "complete": 0}

        sorted_keys = sorted(
            grouped.keys(),
            key=lambda k: (k[0], available_employees.get(k[1], "").lower()),
        )
        # Más recientes primero, manteniendo empleados en orden alfabético dentro de cada día
        sorted_keys.sort(key=lambda k: k[0], reverse=True)

        for local_date, emp_id in sorted_keys:
            day_atts = grouped[(local_date, emp_id)]
            emp = day_atts[0].employee_id
            tz_name = emp.tz or user_tz_name
            if tz_name not in today_by_tz:
                today_by_tz[tz_name] = pytz.utc.localize(fields.Datetime.now()).astimezone(
                    pytz.timezone(tz_name)
                ).date()
            today_local = today_by_tz[tz_name]

            shifts = []
            total_hours = 0.0
            missing_count = 0
            open_count = 0
            devices = set()

            for att in day_atts:
                is_missing = bool(att.zk_incomplete_checkout or (not att.check_out and local_date < today_local))
                is_open = bool(not att.check_out and not is_missing)
                if is_missing:
                    shift_state = "missing_out"
                    missing_count += 1
                elif is_open:
                    shift_state = "working"
                    open_count += 1
                else:
                    shift_state = "complete"
                    total_hours += att.worked_hours or 0.0

                if att.zk_device_id:
                    devices.add(att.zk_device_id.name)
                elif att.in_mode == "manual":
                    devices.add("Manual")

                shifts.append({
                    "id": att.id,
                    "check_in_label": _format_full_spanish_dt(att.check_in, tz_name),
                    "check_in_time": _format_ampm_time(att.check_in, tz_name),
                    "check_out_label": (
                        _format_full_spanish_dt(att.check_out, tz_name)
                        if att.check_out and not is_missing
                        else ""
                    ),
                    "check_out_time": (
                        _format_ampm_time(att.check_out, tz_name)
                        if att.check_out and not is_missing
                        else ""
                    ),
                    "worked_hhmm": _format_duration_hhmm(att.worked_hours or 0.0),
                    "worked_human": _format_duration_human(att.worked_hours or 0.0),
                    "state": shift_state,
                })

            if missing_count:
                day_status = "missing_out"
            elif open_count:
                day_status = "working"
            else:
                day_status = "complete"

            counts["all"] += 1
            counts[day_status] += 1

            if status in ("working", "missing_out", "complete") and day_status != status:
                continue

            cards_all.append({
                "key": f"{emp_id}:{local_date.isoformat()}",
                "employee_id": emp_id,
                "employee_name": emp.name,
                "department_name": emp.department_id.name or "",
                "work_date": local_date.isoformat(),
                "day_label": _format_spanish_date(local_date),
                "status": day_status,
                "total_hours": round(total_hours, 2),
                "total_hhmm": _format_duration_hhmm(total_hours),
                "total_human": _format_duration_human(total_hours),
                "shift_count": len(shifts),
                "missing_count": missing_count,
                "open_count": open_count,
                "devices": sorted(devices),
                "attendance_ids": day_atts.ids,
                "shifts": shifts,
            })

        total = len(cards_all)
        try:
            safe_offset = max(int(offset or 0), 0)
        except (TypeError, ValueError):
            safe_offset = 0
        try:
            safe_limit = min(max(int(limit or 36), 1), 100)
        except (TypeError, ValueError):
            safe_limit = 36
        employees_list = [
            {"id": eid, "name": ename}
            for eid, ename in sorted(available_employees.items(), key=lambda x: x[1].lower())
        ]
        return {
            "items": cards_all[safe_offset:safe_offset + safe_limit],
            "total": total,
            "counts": counts,
            "employees": employees_list,
        }
