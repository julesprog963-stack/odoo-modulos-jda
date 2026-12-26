from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    zk_pin = fields.Char(
        string="ID / PIN Checador ZKTeco",
        index=True,
        copy=False,
        groups="hr.group_hr_user",
        help="Número de ID/PIN registrado para este empleado en el checador biométrico ZKTeco.",
    )
    zk_device_user_id = fields.Many2one(
        "zk.device.user",
        string="Usuario en Checador",
        compute="_compute_zk_device_user_id",
        inverse="_inverse_zk_device_user_id",
        store=False,
        groups="hr.group_hr_user",
        help="Despliega los usuarios del checador pendientes de asignar (PIN y nombre en el reloj) para alinearlos.",
    )
    zk_log_ids = fields.One2many(
        "zk.attendance.log",
        "employee_id",
        string="Checadas ZKTeco",
        groups="hr_attendance.group_hr_attendance_officer,hr.group_hr_user",
    )
    zk_log_count = fields.Integer(
        string="Checadas Biométricas",
        compute="_compute_zk_log_count",
        groups="hr_attendance.group_hr_attendance_officer,hr.group_hr_user",
    )

    @api.depends("zk_pin", "company_id")
    def _compute_zk_device_user_id(self):
        ZkUser = self.env["zk.device.user"].sudo()
        for employee in self:
            pin = (employee.zk_pin or "").strip()
            if not pin:
                employee.zk_device_user_id = False
                continue
            user = ZkUser.search([
                ("employee_id", "=", employee.id),
                ("pin", "=", pin),
            ], limit=1)
            if not user:
                user_domain = [("pin", "=", pin)]
                if employee.company_id:
                    user_domain.append(("company_id", "in", (employee.company_id.id, False)))
                user = ZkUser.search(user_domain, limit=1)
            employee.zk_device_user_id = user

    def _inverse_zk_device_user_id(self):
        for employee in self:
            if employee.zk_device_user_id:
                employee.zk_pin = employee.zk_device_user_id.pin
            elif not self.env.context.get("keep_zk_pin_on_clear"):
                employee.zk_pin = False

    @api.onchange("zk_device_user_id")
    def _onchange_zk_device_user_id(self):
        if self.zk_device_user_id:
            self.zk_pin = self.zk_device_user_id.pin
        else:
            self.zk_pin = False

    @api.onchange("zk_pin")
    def _onchange_zk_pin(self):
        pin = (self.zk_pin or "").strip()
        if pin:
            self.zk_device_user_id = self.env["zk.device.user"].sudo().search([
                ("pin", "=", pin),
                ("company_id", "in", (self.company_id.id, False)),
            ], limit=1)
        else:
            self.zk_device_user_id = False

    def _compute_zk_log_count(self):
        Log = self.env["zk.attendance.log"]
        if not Log.check_access_rights("read", raise_exception=False):
            for employee in self:
                employee.zk_log_count = 0
            return
        for employee in self:
            employee.zk_log_count = Log.search_count([("employee_id", "=", employee.id)])

    @api.constrains("zk_pin", "company_id", "active")
    def _check_unique_zk_pin(self):
        for employee in self:
            pin = (employee.zk_pin or "").strip()
            if not pin or not employee.active:
                continue
            domain = [
                ("id", "!=", employee.id),
                ("active", "=", True),
                ("zk_pin", "=", pin),
            ]
            if employee.company_id:
                domain.append(("company_id", "in", (employee.company_id.id, False)))
            duplicate = self.sudo().search(domain, limit=1)
            if duplicate:
                raise ValidationError(_(
                    "El ID/PIN ZKTeco '%(pin)s' ya está asignado al empleado %(emp)s.",
                    pin=pin,
                    emp=duplicate.name,
                ))

    def _sync_zk_device_users_and_logs(self):
        ZkUser = self.env["zk.device.user"].sudo().with_context(skip_zk_user_sync=True)
        Log = self.env["zk.attendance.log"].sudo()
        for employee in self.sudo():
            pin = (employee.zk_pin or "").strip() if employee.active else ""
            old_links = ZkUser.search([("employee_id", "=", employee.id)])
            if pin:
                to_clear = old_links.filtered(lambda u: u.pin != pin)
                if to_clear:
                    to_clear.write({"employee_id": False})
                matching = ZkUser.search([
                    ("pin", "=", pin),
                    ("company_id", "in", (employee.company_id.id, False)),
                ])
                if matching:
                    matching.write({"employee_id": employee.id})
                pending_logs = Log.search([
                    ("pin", "=", pin),
                    ("company_id", "in", (employee.company_id.id, False)),
                    ("state", "in", ("pending", "pending_employee", "error")),
                ], order="punch_time asc, id asc")
                if pending_logs:
                    pending_logs.action_process_logs()
            elif old_links:
                old_links.write({"employee_id": False})

    @api.model_create_multi
    def create(self, vals_list):
        cleaned_list = []
        for vals in vals_list:
            if isinstance(vals.get("zk_pin"), str):
                vals = dict(vals, zk_pin=vals["zk_pin"].strip() or False)
            cleaned_list.append(vals)
        employees = super().create(cleaned_list)
        if not self.env.context.get("skip_zk_user_sync"):
            employees.filtered(lambda e: e.zk_pin)._sync_zk_device_users_and_logs()
        return employees

    def write(self, vals):
        if isinstance(vals.get("zk_pin"), str):
            vals = dict(vals, zk_pin=vals["zk_pin"].strip() or False)
        ctx_self = self
        if "zk_device_user_id" in vals and not vals.get("zk_device_user_id") and vals.get("zk_pin"):
            ctx_self = self.with_context(keep_zk_pin_on_clear=True)
        res = super(HrEmployee, ctx_self).write(vals)
        if not self.env.context.get("skip_zk_user_sync") and any(
            k in vals for k in ("zk_pin", "zk_device_user_id", "active", "company_id")
        ):
            self._sync_zk_device_users_and_logs()
        return res

    def action_open_zk_logs(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Checadas ZKTeco - %s", self.name),
            "res_model": "zk.attendance.log",
            "view_mode": "tree,form",
            "domain": [("employee_id", "=", self.id)],
            "context": {"default_employee_id": self.id},
        }
