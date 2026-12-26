"""Recover the source records created before the incident dashboards existed."""
import logging

from odoo import _, api, models

_logger = logging.getLogger(__name__)
BATCH_SIZE = 500
LEGACY_CODES = ("missing_code", "wrong_price", "misplaced", "duplicate", "not_present", "unregistered", "other")


class InventoryIncidentLegacy(models.Model):
    _inherit = "pos.inventory.incident"

    @api.model
    def _legacy_batches(self, model, domain):
        last_id = 0
        while True:
            batch = model.search(domain + [("id", ">", last_id)], order="id", limit=BATCH_SIZE)
            if not batch:
                break
            yield batch
            last_id = batch[-1].id

    @api.model
    def _recover_legacy_incidents(self, companies=None):
        """Create pending cases only for source records older than dashboard activation.

        Historical attention was never tracked, so the origin note explicitly asks
        for review. Existing cases, including attended ones, are always preserved.
        """
        incidents = self.sudo()
        companies = (companies if companies is not None else self.env["res.company"].sudo().search([])).sudo()
        types = self.env["pos.inventory.incident.type"].sudo().with_context(active_test=False).search([])
        type_by_code = {item.code: item for item in types}
        count = {"lines": 0, "unregistered": 0, "missing": 0, "companies_without_start": 0}
        marker = _("Incidencia histórica recuperada; atención pendiente de verificar.")

        def note(value):
            return marker + ("\n" + value if value else "")

        for company in companies:
            cutoff = company.inventory_dashboard_started_at
            if not cutoff:
                count["companies_without_start"] += 1
                _logger.warning("Historical incidents skipped for company %s: dashboard start is missing", company.id)
                continue

            lines = self.env["pos.initial.inventory.line"].sudo()
            domain = [("session_id.company_id", "=", company.id), ("create_date", "<", cutoff),
                      ("incidence_type", "in", LEGACY_CODES), "|", ("counted_at", "<", cutoff),
                      ("counted_at", "=", False)]
            for batch in self._legacy_batches(lines, domain):
                existing = set(incidents.search([("line_id", "in", batch.ids)]).mapped("line_id").ids)
                missing_cases = incidents.search([
                    ("missing_id.task_id", "in", batch.mapped("task_id").ids),
                    ("missing_id.product_id", "in", batch.mapped("product_id").ids),
                ])
                represented_missing = {(item.missing_id.task_id.id, item.missing_id.product_id.id)
                                       for item in missing_cases if item.type_id.code == "not_present"}
                values = []
                for line in batch:
                    kind = type_by_code.get(line.incidence_type)
                    if (not kind or line.id in existing or
                            (line.incidence_type == "not_present" and
                             (line.task_id.id, line.product_id.id) in represented_missing)):
                        continue
                    product = line.product_id
                    values.append({
                        "source_key": "legacy:line:%s" % line.id,
                        "company_id": company.id, "type_id": kind.id, "session_id": line.session_id.id,
                        "line_id": line.id, "product_id": product.id, "name": product.display_name,
                        "sku": product.default_code or False, "barcode": product.barcode or False,
                        "location_name": line.physical_location_id.name or False,
                        "reported_by": (line.first_counted_by or line.session_id.user_id).id,
                        "reported_at": line.counted_at or line.create_date,
                        "origin_note": note(line.comments), "observed_price": line.observed_price,
                        "state": "pending",
                    })
                if values:
                    incidents.create(values)
                    count["lines"] += len(values)

            unregistered = self.env["pos.initial.inventory.unregistered"].sudo()
            domain = [("session_id.company_id", "=", company.id), ("create_date", "<", cutoff),
                      "|", ("reported_at", "<", cutoff), ("reported_at", "=", False)]
            kind = type_by_code.get("unregistered")
            for batch in self._legacy_batches(unregistered, domain):
                existing = set(incidents.search([("unregistered_id", "in", batch.ids)]).mapped("unregistered_id").ids)
                values = []
                for source in batch:
                    if not kind or source.id in existing:
                        continue
                    values.append({
                        "source_key": "legacy:unregistered:%s" % source.id,
                        "company_id": company.id, "type_id": kind.id, "session_id": source.session_id.id,
                        "unregistered_id": source.id, "name": source.description,
                        "barcode": source.barcode or False, "location_name": source.physical_location_id.name or False,
                        "reported_by": (source.reported_by or source.session_id.user_id).id,
                        "reported_at": source.reported_at or source.create_date,
                        "origin_note": note(source.comments), "state": "pending",
                    })
                if values:
                    incidents.create(values)
                    count["unregistered"] += len(values)

            missing = self.env["pos.initial.inventory.missing"].sudo()
            domain = [("session_id.company_id", "=", company.id), ("resolution", "=", "not_present"),
                      ("create_date", "<", cutoff), "|", ("resolved_at", "<", cutoff),
                      ("resolved_at", "=", False)]
            kind = type_by_code.get("not_present")
            for batch in self._legacy_batches(missing, domain):
                existing_missing = set(incidents.search([("missing_id", "in", batch.ids)]).mapped("missing_id").ids)
                # A missing resolution can already be represented by its count line.
                related_lines = lines.search([("task_id", "in", batch.mapped("task_id").ids),
                                              ("product_id", "in", batch.mapped("product_id").ids)])
                linked_lines = incidents.search([("line_id", "in", related_lines.ids)])
                represented = {(item.line_id.task_id.id, item.line_id.product_id.id)
                               for item in linked_lines if item.type_id.code == "not_present"}
                values = []
                for source in batch:
                    if not kind or source.id in existing_missing or (source.task_id.id, source.product_id.id) in represented:
                        continue
                    product = source.product_id
                    values.append({
                        "source_key": "legacy:missing:%s" % source.id,
                        "company_id": company.id, "type_id": kind.id, "session_id": source.session_id.id,
                        "missing_id": source.id, "product_id": product.id, "name": product.display_name,
                        "sku": product.default_code or False, "barcode": product.barcode or False,
                        "location_name": source.task_id.physical_location_id.name or False,
                        "reported_by": (source.resolved_by or source.session_id.user_id).id,
                        "reported_at": source.resolved_at or source.create_date,
                        "origin_note": note(source.comments), "state": "pending",
                    })
                if values:
                    incidents.create(values)
                    count["missing"] += len(values)
        return count
