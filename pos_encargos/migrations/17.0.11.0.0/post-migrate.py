from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    pending = env["pos.encargo.whatsapp.log"].search([
        ("delivery_mode", "=", "webhook_auto"),
        ("direction", "=", "inbound"),
        ("status", "=", "received"),
        ("attention_state", "=", "pending"),
        ("wa_conversation_phone", "!=", False),
    ], order="create_date, id")
    for log in pending:
        log._wa_open_channel(create=True)
