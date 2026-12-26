from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    cr.execute(
        """
        INSERT INTO ir_config_parameter (key, value, create_uid, create_date, write_uid, write_date)
        SELECT 'pos_encargos.pickup_alert_days', '90', 1, NOW(), 1, NOW()
        WHERE NOT EXISTS (
            SELECT 1 FROM ir_config_parameter WHERE key = 'pos_encargos.pickup_alert_days'
        )
        """
    )
    cr.execute(
        """
        UPDATE pos_config
        SET encargo_pickup_alert_days = 90
        WHERE encargo_pickup_alert_days = 7 OR encargo_pickup_alert_days IS NULL
        """
    )
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["pos.encargo"].cron_refresh_alerts()
