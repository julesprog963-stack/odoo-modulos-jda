from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestLegacyIncidentRecovery(TransactionCase):
    def test_recovery_preserves_history_and_is_idempotent(self):
        now = fields.Datetime.now()
        cutoff, old = now + timedelta(days=1), now - timedelta(days=10)
        company = self.env.company
        company.sudo().inventory_dashboard_started_at = cutoff
        stock = self.env.ref("stock.stock_location_stock")
        location = self.env["pos.inventory.physical.location"].sudo().create({
            "zone": "M", "aisle": "LEGACY", "shelf": "A1", "stock_location_id": stock.id,
        })
        session = self.env["pos.initial.inventory.session"].sudo().create({
            "user_id": self.env.user.id, "company_id": company.id,
            "zone_name": "QA legacy", "stock_location_id": stock.id, "started_at": old,
        })
        task = self.env["pos.initial.inventory.task"].sudo().create({
            "session_id": session.id, "physical_location_id": location.id,
        })
        products = self.env["product.product"].sudo().create([
            {"name": "Legacy incident QA %s" % i, "type": "product"} for i in range(6)
        ])
        line_model = self.env["pos.initial.inventory.line"].sudo()

        def make_line(product, code, when=old):
            return line_model.create({"session_id": session.id, "task_id": task.id,
                "product_id": product.id, "incidence_type": code, "counted_at": when,
                "comments": "Comentario original"})

        historical = make_line(products[0], "wrong_price")
        attended_line = make_line(products[1], "wrong_price")
        recent_line = make_line(products[2], "wrong_price", cutoff + timedelta(days=1))
        missing_line = make_line(products[3], "not_present")
        absent_linked = self.env["pos.initial.inventory.missing"].sudo().create({
            "task_id": task.id, "product_id": products[3].id, "state": "resolved",
            "resolution": "not_present", "resolved_at": old,
        })
        absent_only = self.env["pos.initial.inventory.missing"].sudo().create({
            "task_id": task.id, "product_id": products[4].id, "state": "resolved",
            "resolution": "not_present", "resolved_at": old, "comments": "No localizado",
        })
        represented_line = make_line(products[5], "not_present")
        represented_missing = self.env["pos.initial.inventory.missing"].sudo().create({
            "task_id": task.id, "product_id": products[5].id, "state": "resolved",
            "resolution": "not_present", "resolved_at": old,
        })
        unregistered = self.env["pos.initial.inventory.unregistered"].sudo().create({
            "session_id": session.id, "task_id": task.id, "description": "Sin alta histórico QA",
            "quantity": 1, "reported_by": self.env.user.id, "reported_at": old,
            "state": "validated", "comments": "Comentario sin alta",
        })
        incidents = self.env["pos.inventory.incident"].sudo()
        wrong_price = self.env.ref("pos_inventario_inicial.incident_type_wrong_price")
        existing = incidents.create({"source_key": "test:legacy:attended:%s" % attended_line.id,
            "company_id": company.id, "type_id": wrong_price.id, "name": "Ya atendida",
            "session_id": session.id, "line_id": attended_line.id, "state": "done"})
        existing_missing = incidents.create({"source_key": "test:legacy:missing:%s" % represented_missing.id,
            "company_id": company.id, "type_id": self.env.ref("pos_inventario_inicial.incident_type_not_present").id,
            "name": "Faltante ya atendido", "session_id": session.id,
            "missing_id": represented_missing.id, "state": "done"})

        incidents._recover_legacy_incidents(company)
        first = incidents.search([("line_id", "=", historical.id)])
        self.assertEqual(len(first), 1)
        self.assertEqual(first.state, "pending")
        self.assertEqual(first.reported_at, old)
        self.assertIn("Comentario original", first.origin_note)
        self.assertIn("histórica", first.origin_note)
        self.assertEqual(incidents.search([("line_id", "=", attended_line.id)]), existing)
        self.assertEqual(existing.state, "done")
        self.assertFalse(incidents.search([("line_id", "=", recent_line.id)]))
        self.assertEqual(len(incidents.search([("line_id", "=", missing_line.id)])), 1)
        self.assertFalse(incidents.search([("missing_id", "=", absent_linked.id)]))
        self.assertFalse(incidents.search([("line_id", "=", represented_line.id)]))
        self.assertEqual(existing_missing.state, "done")
        self.assertEqual(incidents.search([("missing_id", "=", absent_only.id)]).state, "pending")
        unregistered_case = incidents.search([("unregistered_id", "=", unregistered.id)])
        self.assertEqual(unregistered_case.state, "pending")
        self.assertEqual(unregistered_case.reported_at, old)

        incidents._recover_legacy_incidents(company)
        self.assertEqual(len(incidents.search([("line_id", "=", historical.id)])), 1)
        self.assertEqual(len(incidents.search([("missing_id", "=", absent_only.id)])), 1)
        self.assertEqual(len(incidents.search([("unregistered_id", "=", unregistered.id)])), 1)
