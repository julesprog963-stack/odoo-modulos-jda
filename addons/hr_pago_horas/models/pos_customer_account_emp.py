from odoo import api, fields, models


class PosCustomerAccount(models.Model):
    _inherit = "pos.customer.account"

    is_employee_account = fields.Boolean(
        string="Es cuenta de empleado",
        compute="_compute_is_employee_account",
        search="_search_is_employee_account",
        help="Verdadero cuando el cliente/contacto coincide con 'Cuenta de Saldos', "
             "'Contacto de trabajo' o usuario de algún empleado activo.",
    )

    @api.model
    def _get_employee_partner_ids(self):
        company_ids = self.env.companies.ids or [self.env.company.id]
        Employee = self.env["hr.employee"].sudo().with_context(active_test=False)
        employees = Employee.search([
            ("company_id", "in", company_ids),
        ])
        open_partner_ids = set(
            self.env["pos.customer.account"].sudo().search([
                ("company_id", "in", company_ids),
                ("state", "=", "open"),
            ]).mapped("partner_id").ids
        )
        partner_ids = set()
        for emp in employees:
            emp_pids = set()
            if emp.cuenta_partner_id:
                emp_pids.add(emp.cuenta_partner_id.id)
            if emp.work_contact_id:
                emp_pids.add(emp.work_contact_id.id)
            if emp.user_id and emp.user_id.partner_id:
                emp_pids.add(emp.user_id.partner_id.id)
            if emp.active or (emp_pids & open_partner_ids):
                partner_ids |= emp_pids
        return list(partner_ids)

    def _compute_is_employee_account(self):
        emp_partner_ids = set(self._get_employee_partner_ids())
        for rec in self:
            rec.is_employee_account = bool(rec.partner_id and rec.partner_id.id in emp_partner_ids)

    def _search_is_employee_account(self, operator, value):
        partner_ids = self._get_employee_partner_ids()
        if operator in ("in", "not in"):
            vals = set(bool(v) for v in (value or []))
            if not vals or vals == {True, False}:
                return [(1, "=", 1)] if operator == "in" else [("id", "=", 0)]
            want_true = (operator == "in" and True in vals) or (operator == "not in" and False in vals)
        else:
            want_true = (operator == "=" and bool(value)) or (operator == "!=" and not bool(value))
        if want_true:
            if not partner_ids:
                return [("id", "=", 0)]
            return [("partner_id", "in", partner_ids)]
        if not partner_ids:
            return [(1, "=", 1)]
        return [("partner_id", "not in", partner_ids)]
