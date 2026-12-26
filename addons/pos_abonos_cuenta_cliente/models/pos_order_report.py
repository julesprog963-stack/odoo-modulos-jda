# -*- coding: utf-8 -*-

import re

from odoo import models


class PosOrderReport(models.Model):
    _inherit = "report.pos.order"

    def _from(self):
        """Excluye el servicio técnico de abono de los indicadores de ventas."""
        from_clause = super()._from()
        condition = "NOT COALESCE(l.is_customer_account_payment_line, FALSE)"
        updated, count = re.subn(
            r"(INNER\s+JOIN\s+pos_order\s+s\s+ON\s*\(\s*s\.id\s*=\s*l\.order_id)(\s*\))",
            rf"\1 AND {condition}\2",
            from_clause,
            count=1,
            flags=re.IGNORECASE,
        )
        if count:
            return updated
        return f"{from_clause} WHERE {condition}"
