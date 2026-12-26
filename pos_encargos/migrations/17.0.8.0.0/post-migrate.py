from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    cr.execute(
        """
        UPDATE pos_encargo_line
        SET state = 'not_received_reorder'
        WHERE state = 'not_received'
          AND needs_reorder IS TRUE
          AND (cancel_reason IS NULL OR cancel_reason != 'wrong_item')
        """
    )
    cr.execute(
        """
        UPDATE pos_encargo_line
        SET state = 'partial_reorder'
        WHERE state = 'partial'
          AND needs_reorder IS TRUE
        """
    )
    env = api.Environment(cr, SUPERUSER_ID, {})
    encargos = env["pos.encargo"].search([])
    if encargos:
        encargos._compute_state()
