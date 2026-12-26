import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    result = env["pos.inventory.incident"]._recover_legacy_incidents()
    _logger.info("Historical inventory incidents recovered: %s", result)
