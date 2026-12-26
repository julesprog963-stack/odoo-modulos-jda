# -*- coding: utf-8 -*-

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from uuid import uuid4


@tagged("post_install", "-at_install")
class TestInitialInventoryWorkflow(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        suffix = uuid4().hex[:8].upper()
        cls.stock_location = cls.env["stock.location"].sudo().create({
            "name": "Ubicación workflow QA %s" % suffix,
            "location_id": cls.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": cls.env.company.id,
        })
        cls.cyclic_pin = "481206"
        cls.env.company.sudo().inventory_cyclic_pin_hash = cls.env["res.users"]._crypt_context().hash(
            cls.cyclic_pin
        )
        cls.counter = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Inventariador de prueba",
            "login": "inventory-workflow-test",
            "email": "inventory-test@example.invalid",
            "groups_id": [(6, 0, [cls.env.ref("stock.group_stock_user").id])],
            "inventory_count_pin": "7391",
        })
        cls.physical = cls.env["pos.inventory.physical.location"].create({
            "zone": "M", "aisle": "T%s" % suffix, "shelf": "A1",
            "stock_location_id": cls.stock_location.id,
            "route_sequence": 1,
        })
        cls.product = cls.env["product.product"].create({
            "name": "Producto conteo directo", "type": "product", "default_code": "INV-DIRECT",
        })
        cls.package_product = cls.env["product.product"].create({
            "name": "Producto por caja", "type": "product", "default_code": "INV-PACK",
            "inventory_count_method": "package", "inventory_package_equivalence": 12,
        })
        for product in (cls.product, cls.package_product):
            cls.env["pos.inventory.product.location"].create({
                "product_id": product.id, "physical_location_id": cls.physical.id,
            })
        cls.route = cls._make_route([cls.physical])

    @classmethod
    def _make_route(cls, physical_locations):
        return cls.env["pos.inventory.route"].create({
            "name": "Ruta workflow QA %s" % uuid4().hex[:8],
            "company_id": cls.env.company.id,
            "stock_location_id": cls.stock_location.id,
            "line_ids": [
                (0, 0, {
                    "sequence": sequence,
                    "physical_location_id": location.id,
                })
                for sequence, location in enumerate(physical_locations, start=1)
            ],
        })

    def _start(self, inventory_type="initial", route_locations=None):
        route = self.route
        if route_locations:
            route = self._make_route(route_locations)
        payload = self.env["pos.initial.inventory.session"].start_from_inventory(
            "7391", self.physical.name, inventory_type, self.stock_location.id,
            self.physical.id, False,
            cyclic_pin=self.cyclic_pin if inventory_type == "cyclic" else False,
            route_id=route.id,
        )
        return self.env["pos.initial.inventory.session"].browse(payload["id"]), payload["token"]

    def _capture(self, session, token, product, key, task=None, **values):
        payload = {
            "task_id": (task or session.current_task_id).id,
            "product_id": product.id,
            "request_key": key,
            "bodega": 0,
            "mostrador": 0,
            **values,
        }
        return self.env["pos.initial.inventory.line"].capture_from_inventory(
            session.id, token, payload
        )

    def _new_physical_location(self):
        suffix = uuid4().hex[:8].upper()
        return self.env["pos.inventory.physical.location"].create({
            "zone": "M",
            "aisle": "R%s" % suffix,
            "shelf": "A1",
            "stock_location_id": self.stock_location.id,
            "route_sequence": 9999,
        })

    def _new_mapped_product(self, locations):
        suffix = uuid4().hex[:8].upper()
        product = self.env["product.product"].create({
            "name": "Producto multiubicación %s" % suffix,
            "type": "product",
            "default_code": "INV-MULTI-%s" % suffix,
        })
        for location in locations:
            self.env["pos.inventory.product.location"].create({
                "product_id": product.id,
                "physical_location_id": location.id,
            })
        return product

    def _set_on_hand(self, product, quantity):
        self.env["stock.quant"]._update_available_quantity(
            product, self.stock_location, quantity
        )

    def _complete_outgoing_move(self, product, quantity):
        move = self.env["stock.move"].create({
            "name": "Salida concurrente de prueba",
            "product_id": product.id,
            "product_uom": product.uom_id.id,
            "product_uom_qty": quantity,
            "location_id": self.stock_location.id,
            "location_dest_id": self.env.ref("stock.stock_location_customers").id,
            "company_id": self.env.company.id,
        })
        move._action_confirm()
        if move.state not in ("assigned", "done"):
            move._action_assign()
        self.assertEqual(move.state, "assigned")
        move.picked = True
        move._action_done()
        self.assertEqual(move.state, "done")
        return move.move_line_ids

    def _finish_task_resolving_missing(self, session, token):
        task = session.current_task_id
        result = session.finish_current_task(token, expected_task_id=task.id)
        if result.get("needs_resolution"):
            for item in result["missing"]:
                self.env["pos.initial.inventory.missing"].resolve_missing(
                    session.id, token, item["id"], "review",
                    "workflow-missing-%s" % uuid4().hex, "Fixture de revisión", False,
                )
            result = session.finish_current_task(token, expected_task_id=task.id)
        self.assertFalse(result.get("needs_resolution"))
        return result

    def test_search_returns_count_state_outside_recent_300(self):
        session, token = self._start()
        lines = self.env["pos.initial.inventory.line"]
        previous = lines.create({
            "session_id": session.id,
            "task_id": session.current_task_id.id,
            "product_id": self.product.id,
            "state": "applied",
            "physical_quantity": 17,
        })
        filler_products = self.env["product.product"].create([
            {"name": "Producto reciente %s" % index, "type": "product"}
            for index in range(300)
        ])
        lines.create([
            {
                "session_id": session.id,
                "task_id": session.current_task_id.id,
                "product_id": product.id,
                "state": "applied",
            }
            for product in filler_products
        ])
        previous.flush_recordset()
        self.env.cr.execute(
            "UPDATE pos_initial_inventory_line SET write_date = write_date - INTERVAL '1 day' WHERE id = %s",
            [previous.id],
        )
        recent = lines.get_inventory_lines(session.id, token, limit=300)
        self.assertEqual(len(recent), 300)
        self.assertNotIn(previous.id, [line["id"] for line in recent])

        results = lines.search_products_for_inventory(session.id, token, self.product.default_code)
        self.assertEqual(results[0]["id"], self.product.id)
        self.assertEqual(results[0]["inventory_count_state"], "applied")
        self.assertNotIn("physical_quantity", results[0])
        new_results = lines.search_products_for_inventory(session.id, token, self.package_product.default_code)
        self.assertFalse(new_results[0]["inventory_count_state"])

    def test_initial_package_idempotency_and_versioned_correction(self):
        session, token = self._start()
        first = self._capture(
            session, token, self.product, "direct-first", bodega=4, mostrador=3
        )
        self.assertEqual(first["state"], "applied")
        self.assertEqual(first["applied_quantity"], 7)

        duplicate = self._capture(
            session, token, self.product, "direct-first", bodega=99, mostrador=99
        )
        self.assertEqual(duplicate["id"], first["id"])
        self.assertEqual(duplicate["applied_quantity"], 7)

        package = self._capture(
            session, token, self.package_product, "package-first",
            bodega_packages=1, bodega_loose=2,
            mostrador_packages=2, mostrador_loose=1,
        )
        self.assertEqual(package["applied_quantity"], 39)

        corrected = self._capture(
            session, token, self.product, "direct-add",
            bodega=2, mostrador=0, correction_mode="add",
        )
        self.assertEqual(corrected["revision"], 2)
        self.assertEqual(corrected["correction_mode"], "add")
        self.assertEqual(corrected["applied_quantity"], 9)
        previous = self.env["pos.initial.inventory.line"].browse(first["id"])
        self.assertFalse(previous.active_revision)

        with self.assertRaises(AccessError):
            self._capture(session, "token-incorrecto", self.product, "bad-token", bodega=1)

        finished = session.finish_current_task(token)
        self.assertFalse(finished["needs_resolution"])
        closed = session.close_session(token)
        self.assertEqual(closed["state"], "closed")

    def test_cyclic_recount_and_missing_resolution(self):
        session, token = self._start("cyclic")
        incomplete = session.close_session(token)
        self.assertEqual(incomplete["state"], "incomplete")
        resumed = self.env["pos.initial.inventory.session"].resume_with_pin(
            "7391", self.cyclic_pin
        )
        self.assertEqual(resumed["state"], "active")
        token = resumed["token"]
        first = self._capture(session, token, self.product, "cyclic-first", bodega=3)
        self.assertEqual(first["state"], "recount")
        second = self._capture(session, token, self.product, "cyclic-second", bodega=3)
        self.assertEqual(second["state"], "applied")

        result = session.finish_current_task(token)
        self.assertTrue(result["needs_resolution"])
        missing = next(item for item in result["missing"] if item["product_id"] == self.package_product.id)
        resolved = self.env["pos.initial.inventory.missing"].resolve_missing(
            session.id, token, missing["id"], "not_present", "missing-zero", "No encontrado", False
        )
        self.assertEqual(resolved["state"], "resolved")
        result = session.finish_current_task(token)
        self.assertFalse(result["needs_resolution"])

        event = session.event_ids[:1]
        with self.assertRaises(AccessError):
            event.write({"payload_json": "alterado"})

    def test_movement_between_recount_and_final_is_not_applied_twice(self):
        self._set_on_hand(self.product, 11)
        session, token = self._start("cyclic")

        first = self._capture(
            session, token, self.product, "movement-first", bodega=10
        )
        self.assertEqual(first["state"], "recount")

        sale_lines = self._complete_outgoing_move(self.product, 1)
        self.assertTrue(sale_lines)
        second = self._capture(
            session, token, self.product, "movement-recount", bodega=9
        )
        self.assertEqual(second["state"], "final")

        final = self._capture(
            session, token, self.product, "movement-final", bodega=9
        )
        self.assertEqual(final["state"], "applied")
        line = self.env["pos.initial.inventory.line"].browse(final["id"])
        self.assertEqual(line.applied_quantity, 9)
        self.assertEqual(
            self.env["pos.initial.inventory.line"]._expected_quantity(session, self.product),
            9,
        )
        self.assertEqual(line.movement_delta, 0)
        self.assertTrue(set(sale_lines.ids).issubset(set(line.movement_line_ids.ids)))

    def test_add_correction_uses_stock_after_sale(self):
        self._set_on_hand(self.product, 10)
        session, token = self._start()
        first = self._capture(
            session, token, self.product, "add-base", bodega=10
        )
        self.assertEqual(first["applied_quantity"], 10)

        sale_lines = self._complete_outgoing_move(self.product, 2)
        corrected = self._capture(
            session,
            token,
            self.product,
            "add-after-sale",
            bodega=1,
            correction_mode="add",
        )
        line = self.env["pos.initial.inventory.line"].browse(corrected["id"])
        self.assertEqual(corrected["revision"], 2)
        self.assertEqual(corrected["applied_quantity"], 9)
        self.assertEqual(
            self.env["pos.initial.inventory.line"]._expected_quantity(session, self.product),
            9,
        )
        self.assertTrue(sale_lines.exists())
        self.assertEqual(sale_lines.mapped("state"), ["done"])
        self.assertEqual(line.movement_delta, 0)

    def test_retry_after_task_advance_does_not_consume_recount(self):
        second_location = self._new_physical_location()
        product = self._new_mapped_product([self.physical, second_location])
        session, token = self._start("cyclic", [self.physical, second_location])
        task_a = session.current_task_id
        self.assertEqual(task_a.physical_location_id, self.physical)
        first = self._capture(
            session, token, product, "retry-after-advance", task=task_a, bodega=2
        )
        self.assertEqual(first["state"], "recount")

        recounted = self._capture(
            session, token, product, "retry-after-advance-second", task=task_a, bodega=2
        )
        self.assertEqual(recounted["state"], "applied")
        self._finish_task_resolving_missing(session, token)
        task_b = session.current_task_id
        self.assertEqual(task_b.physical_location_id, second_location)

        duplicate = self._capture(
            session, token, product, "retry-after-advance", task=task_a, bodega=2
        )
        self.assertEqual(duplicate["id"], first["id"])
        self.assertEqual(duplicate["task_id"], task_a.id)
        self.assertEqual(duplicate["state"], "applied")
        self.assertEqual(
            self.env["pos.initial.inventory.line"].browse(first["id"]).recount_quantity,
            2,
        )
        self.assertEqual(
            len(session.event_ids.filtered(
                lambda event: event.request_key == "retry-after-advance"
            )),
            1,
        )

    def test_line_in_other_task_does_not_resolve_location_expected_product(self):
        second_location = self._new_physical_location()
        product = self._new_mapped_product([self.physical, second_location])
        session, token = self._start(route_locations=[self.physical, second_location])
        task_a = session.current_task_id
        self.assertEqual(task_a.physical_location_id, self.physical)

        line = self._capture(session, token, product, "multi-location-a", task=task_a, bodega=3)
        self.assertEqual(line["state"], "applied")
        self._finish_task_resolving_missing(session, token)
        task_b = session.current_task_id
        self.assertEqual(task_b.physical_location_id, second_location)
        task_b._sync_expected_products()
        missing = task_b.missing_product_ids.filtered(lambda item: item.product_id == product)
        self.assertTrue(missing)
        self.assertEqual(missing.state, "pending")

    def test_task_a_keeps_its_completed_history_after_correction_in_task_b(self):
        second_location = self._new_physical_location()
        product = self._new_mapped_product([self.physical, second_location])
        session, token = self._start(route_locations=[self.physical, second_location])
        task_a = session.current_task_id
        self.assertEqual(task_a.physical_location_id, self.physical)

        first = self._capture(
            session, token, product, "history-task-a", task=task_a, bodega=3
        )
        self.assertEqual(first["state"], "applied")
        self._finish_task_resolving_missing(session, token)
        task_b = session.current_task_id
        self.assertEqual(task_b.physical_location_id, second_location)
        second = self._capture(
            session,
            token,
            product,
            "history-task-b-correction",
            task=task_b,
            bodega=2,
            correction_mode="add",
        )
        self.assertEqual(second["revision"], 2)
        self.assertEqual(second["task_id"], task_b.id)

        task_a.invalidate_recordset(["line_ids", "scanned_count"])
        historical = task_a.line_ids.filtered(lambda line: line.product_id == product)
        self.assertEqual(len(historical), 1)
        self.assertFalse(historical.active_revision)
        self.assertEqual(historical.state, "applied")
        self.assertEqual(task_a.scanned_count, 1)

    def _require_mrp_bom(self):
        if "mrp.bom" not in self.env:
            self.skipTest("MRP no está instalado; no hay BOM phantom que excluir")

    def _make_kit_bom(self, product, company_id=False, active=True, bom_type="phantom"):
        return self.env["mrp.bom"].sudo().create({
            "product_tmpl_id": product.product_tmpl_id.id,
            "product_id": product.id if bom_type == "phantom" else False,
            "product_qty": 1.0,
            "product_uom_id": product.uom_id.id,
            "type": bom_type,
            "company_id": company_id,
            "active": active,
        })

    def _new_inventory_product(self, name, default_code, company_id=False):
        return self.env["product.product"].sudo().create({
            "name": name,
            "type": "product",
            "default_code": default_code,
            "company_id": company_id,
        })

    def test_phantom_kit_selector_excludes_kit_but_component_remains_countable(self):
        self._require_mrp_bom()
        suffix = uuid4().hex[:8].upper()
        kit = self._new_inventory_product(
            "Kit phantom selector %s" % suffix, "KIT-SELECT-%s" % suffix
        )
        component = self._new_inventory_product(
            "Componente selector %s" % suffix, "COMP-SELECT-%s" % suffix
        )
        self._make_kit_bom(kit, company_id=False)
        session, token = self._start()
        line_model = self.env["pos.initial.inventory.line"]

        kit_results = line_model.search_products_for_inventory(
            session.id, token, query=kit.default_code
        )
        component_results = line_model.search_products_for_inventory(
            session.id, token, query=component.default_code
        )
        self.assertNotIn(kit.id, [item["id"] for item in kit_results])
        self.assertIn(component.id, [item["id"] for item in component_results])

        result = self._capture(
            session, token, component, "kit-component-count-%s" % suffix, bodega=3
        )
        self.assertEqual(result["state"], "applied")
        self.assertEqual(result["applied_quantity"], 3)
        self.assertEqual(line_model._expected_quantity(session, component), 3)

    def test_phantom_kit_capture_rejected_before_line_event_or_quant_write(self):
        self._require_mrp_bom()
        suffix = uuid4().hex[:8].upper()
        kit = self._new_inventory_product(
            "Kit phantom forged capture %s" % suffix, "KIT-CAPTURE-%s" % suffix,
            company_id=self.env.company.id,
        )
        component = self._new_inventory_product(
            "Componente forged capture %s" % suffix, "COMP-CAPTURE-%s" % suffix,
            company_id=self.env.company.id,
        )
        self._make_kit_bom(kit, company_id=self.env.company.id)
        session, token = self._start()
        request_key = "kit-forged-capture-%s" % suffix
        line_model = self.env["pos.initial.inventory.line"]
        expected_before = {
            "kit": line_model._expected_quantity(session, kit),
            "component": line_model._expected_quantity(session, component),
        }

        with self.assertRaisesRegex(UserError, "Los kits no se cuentan directamente"):
            with self.env.cr.savepoint():
                self._capture(
                    session, token, kit, request_key, bodega=1, mostrador=0
                )

        self.assertFalse(line_model.search_count([
            ("session_id", "=", session.id), ("product_id", "=", kit.id),
        ]))
        self.assertFalse(self.env["pos.initial.inventory.event"].search_count([
            ("session_id", "=", session.id), ("request_key", "=", request_key),
        ]))
        self.assertEqual(line_model._expected_quantity(session, kit), expected_before["kit"])
        self.assertEqual(
            line_model._expected_quantity(session, component), expected_before["component"]
        )

    def test_kit_domain_respects_variant_company_and_active_scope(self):
        self._require_mrp_bom()
        suffix = uuid4().hex[:8].upper()
        company = self.env.company
        product_model = self.env["product.product"].sudo()
        line_model = self.env["pos.initial.inventory.line"]

        attribute = self.env["product.attribute"].create({
            "name": "QA Kit Variant %s" % suffix,
            "create_variant": "always",
        })
        values = self.env["product.attribute.value"].create([
            {"name": "A-%s" % suffix, "attribute_id": attribute.id},
            {"name": "B-%s" % suffix, "attribute_id": attribute.id},
        ])
        template = self.env["product.template"].sudo().create({
            "name": "Kit variant scope %s" % suffix,
            "type": "product",
            "company_id": company.id,
            "attribute_line_ids": [Command.create({
                "attribute_id": attribute.id,
                "value_ids": [Command.set(values.ids)],
            })],
        })
        variants = template.product_variant_ids.sorted("id")
        self.assertEqual(len(variants), 2)
        kit_variant, sibling_variant = variants
        kit_variant.default_code = "KIT-VARIANT-%s" % suffix
        sibling_variant.default_code = "SIBLING-VARIANT-%s" % suffix
        self._make_kit_bom(kit_variant, company_id=company.id)

        shared_template_kit = self._new_inventory_product(
            "Shared template kit %s" % suffix, "KIT-SHARED-%s" % suffix
        )
        shared_bom = self._make_kit_bom(shared_template_kit, company_id=False)
        shared_bom.product_id = False

        other_company = self.env["res.company"].search(
            [("id", "!=", company.id)], limit=1
        )
        if not other_company:
            other_company = self.env["res.company"].create({
                "name": "QA Kit Other Company %s" % suffix,
            })
        other_company_kit = self._new_inventory_product(
            "Other company kit %s" % suffix, "KIT-OTHER-COMPANY-%s" % suffix
        )
        self._make_kit_bom(other_company_kit, company_id=other_company.id)

        archived_kit = self._new_inventory_product(
            "Archived phantom BOM %s" % suffix, "KIT-ARCHIVED-%s" % suffix,
            company_id=company.id,
        )
        self._make_kit_bom(archived_kit, company_id=company.id, active=False)

        normal_bom_product = self._new_inventory_product(
            "Normal BOM product %s" % suffix, "KIT-NORMAL-BOM-%s" % suffix,
            company_id=company.id,
        )
        self._make_kit_bom(
            normal_bom_product, company_id=company.id, bom_type="normal"
        )

        exclusion_domain = line_model._inventory_kit_exclusion_domain(company)
        visible = product_model.search(
            [("id", "in", [
                kit_variant.id, sibling_variant.id, shared_template_kit.id,
                other_company_kit.id, archived_kit.id, normal_bom_product.id,
            ])] + exclusion_domain
        )
        self.assertNotIn(kit_variant, visible)
        self.assertNotIn(shared_template_kit, visible)
        self.assertIn(sibling_variant, visible)
        self.assertIn(other_company_kit, visible)
        self.assertIn(archived_kit, visible)
        self.assertIn(normal_bom_product, visible)
