# -*- coding: utf-8 -*-

from uuid import uuid4

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryIncidentDashboard(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        suffix = uuid4().hex[:10]
        cls.company = cls.env.company
        cls.stock_location = cls.env["stock.location"].sudo().create({
            "name": "Incidencias QA %s" % suffix,
            "location_id": cls.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": cls.company.id,
        })
        cls.physical_location = cls.env["pos.inventory.physical.location"].create({
            "zone": "M",
            "aisle": "I%s" % suffix.upper(),
            "shelf": "A1",
            "stock_location_id": cls.stock_location.id,
            "route_sequence": 1,
        })
        cls.route = cls.env["pos.inventory.route"].create({
            "name": "Ruta incidencias QA %s" % suffix,
            "company_id": cls.company.id,
            "stock_location_id": cls.stock_location.id,
            "line_ids": [(0, 0, {
                "sequence": 1,
                "physical_location_id": cls.physical_location.id,
            })],
        })
        cls.product = cls.env["product.product"].create({
            "name": "Producto dashboard QA %s" % suffix,
            "type": "product",
            "default_code": "INC-%s" % suffix.upper(),
            "barcode": "INC%s" % suffix.upper(),
            "list_price": 100.0,
        })
        cls.env["pos.inventory.product.location"].create({
            "product_id": cls.product.id,
            "physical_location_id": cls.physical_location.id,
        })

        cls.warehouse_group = cls.env.ref(
            "pos_inventario_inicial.group_inventory_dashboard_warehouse"
        )
        cls.admin_group = cls.env.ref(
            "pos_inventario_inicial.group_inventory_dashboard_admin"
        )
        cls.stock_user_group = cls.env.ref("stock.group_stock_user")
        cls.personal_pin = str(uuid4().int % 1000000).zfill(6)
        cls.cyclic_pin = str(uuid4().int % 1000000).zfill(6)
        cls.company.sudo().inventory_cyclic_pin_hash = cls.env["res.users"]._crypt_context().hash(
            cls.cyclic_pin
        )
        cls.counter = cls._make_user(
            suffix, "counter", [cls.stock_user_group.id], inventory_count_pin=cls.personal_pin
        )
        cls.warehouse_user = cls._make_user(suffix, "warehouse", [cls.warehouse_group.id])
        cls.dashboard_admin = cls._make_user(suffix, "dashboard-admin", [cls.admin_group.id])
        cls.viewer = cls._make_user(suffix, "viewer", [cls.env.ref("base.group_user").id])

    @classmethod
    def _make_user(cls, suffix, role, group_ids, **values):
        vals = {
            "name": "Usuario incidencias %s %s" % (role, suffix),
            "login": "incident-%s-%s" % (role, suffix),
            "email": "incident-%s-%s@example.invalid" % (role, suffix),
            "company_id": cls.company.id,
            "company_ids": [(6, 0, [cls.company.id])],
            "groups_id": [(6, 0, group_ids)],
            **values,
        }
        return cls.env["res.users"].with_context(no_reset_password=True).create(vals)

    def _make_incident(self, company=None, type_record=None, product=None, **values):
        return self.env["pos.inventory.incident"].sudo().create({
            "name": values.pop("name", "Ficha QA %s" % uuid4().hex[:8]),
            "type_id": (type_record or self.env.ref(
                "pos_inventario_inicial.incident_type_wrong_price"
            )).id,
            "company_id": (company or self.company).id,
            "product_id": product.id if product else False,
            "source_key": "test:%s" % uuid4().hex,
            **values,
        })

    def _start(self, inventory_type="initial"):
        payload = self.env["pos.initial.inventory.session"].with_company(
            self.company
        ).start_from_inventory(
            self.personal_pin,
            self.physical_location.name,
            inventory_type,
            self.stock_location.id,
            self.physical_location.id,
            False,
            cyclic_pin=self.cyclic_pin if inventory_type == "cyclic" else False,
            route_id=self.route.id,
        )
        session = self.env["pos.initial.inventory.session"].sudo().browse(payload["id"])
        return session, payload["token"]

    def _capture(self, session, token, product, request_key, **values):
        payload = {
            "task_id": session.current_task_id.id,
            "product_id": product.id,
            "request_key": request_key,
            "bodega": 0,
            "mostrador": 0,
            **values,
        }
        return self.env["pos.initial.inventory.line"].capture_from_inventory(
            session.id, token, payload
        )

    def _set_on_hand(self, product, quantity):
        self.env["stock.quant"]._update_available_quantity(
            product, self.stock_location, quantity
        )

    def _on_hand(self, product):
        quants = self.env["stock.quant"].sudo().search([
            ("product_id", "=", product.id),
            ("location_id", "child_of", self.stock_location.id),
        ])
        return sum(quants.mapped("quantity"))

    def _case_for(self, line_id):
        return self.env["pos.inventory.incident"].sudo().search(
            [("line_id", "=", line_id)], order="id"
        )

    def test_dashboard_roles_default_visibility_and_duplicate_type(self):
        warehouse = self.warehouse_user.with_user(self.warehouse_user)
        administrator = self.dashboard_admin.with_user(self.dashboard_admin)
        self.assertFalse(warehouse.has_group("stock.group_stock_manager"))
        self.assertFalse(administrator.has_group("stock.group_stock_manager"))

        incident_model = self.env["pos.inventory.incident"]
        warehouse_data = incident_model.with_user(warehouse).dashboard_data("warehouse")
        admin_data = incident_model.with_user(administrator).dashboard_data("admin")
        warehouse_codes = {
            self.env["pos.inventory.incident.type"].sudo().browse(item["id"]).code
            for item in warehouse_data["types"]
        }
        admin_codes = {
            self.env["pos.inventory.incident.type"].sudo().browse(item["id"]).code
            for item in admin_data["types"]
        }
        self.assertTrue(
            {"missing_code", "wrong_price", "not_present", "unregistered"}.issubset(
                warehouse_codes
            )
        )
        self.assertTrue(warehouse_codes.issubset(admin_codes))
        self.assertIn("duplicate", admin_codes)
        self.assertNotIn("duplicate", warehouse_codes)

    def test_dashboard_admin_can_manage_catalog_but_not_assign_dashboard_access(self):
        type_model = self.env["pos.inventory.incident.type"].with_user(self.dashboard_admin)
        custom_type = type_model.create({
            "name": "Etiqueta especial",
            "visible_warehouse": True,
            "capture_allowed": True,
        })
        self.assertTrue(custom_type.code.startswith("custom_"))
        self.assertFalse(
            self.dashboard_admin.with_user(self.dashboard_admin).has_group(
                "stock.group_stock_manager"
            )
        )

        warehouse_data = self.env["pos.inventory.incident"].with_user(
            self.warehouse_user
        ).dashboard_data("warehouse")
        self.assertIn(custom_type.id, [item["id"] for item in warehouse_data["types"]])
        with self.assertRaises(AccessError):
            self.env["res.users"].with_user(self.dashboard_admin).browse(
                self.warehouse_user.id
            ).write({"groups_id": [(4, self.admin_group.id)]})

    def test_reserved_catalog_types_codes_and_history_are_protected(self):
        type_model = self.env["pos.inventory.incident.type"].with_user(self.dashboard_admin)
        unregistered_type = self.env.ref("pos_inventario_inicial.incident_type_unregistered")
        with self.assertRaises(ValidationError):
            unregistered_type.with_user(self.dashboard_admin).write({"capture_allowed": True})
        for reserved_code in ("none", "validated_new"):
            with self.assertRaises(ValidationError):
                type_model.create({"name": "Tipo reservado", "code": reserved_code})
        with self.assertRaises(ValidationError):
            unregistered_type.with_user(self.dashboard_admin).write({"code": "other"})

        incident = self._make_incident(product=self.product)
        event = self.env["pos.inventory.incident.event"].sudo().create({
            "incident_id": incident.id,
            "action": "attend",
            "note": "Evento inmutable de prueba",
            "user_id": self.dashboard_admin.id,
        })
        with self.assertRaises(AccessError):
            event.with_user(self.dashboard_admin).write({"note": "Alteración"})
        with self.assertRaises(AccessError):
            event.with_user(self.dashboard_admin).unlink()

    def test_dashboard_access_and_company_rules_reject_read_write_and_actions(self):
        incident = self._make_incident(product=self.product, observed_price=87.5)
        other_company = self.env["res.company"].sudo().create({
            "name": "Compañía externa incidencias QA %s" % uuid4().hex[:8],
        })
        other_incident = self._make_incident(company=other_company)
        other_event = self.env["pos.inventory.incident.event"].sudo().create({
            "incident_id": other_incident.id,
            "action": "attend",
            "note": "Evento de otra compañía",
            "user_id": self.dashboard_admin.id,
        })

        model = self.env["pos.inventory.incident"].with_user(self.viewer)
        with self.assertRaises(AccessError):
            model.dashboard_data("warehouse")

        warehouse_model = self.env["pos.inventory.incident"].with_user(self.warehouse_user)
        self.assertFalse(warehouse_model.search([("id", "=", other_incident.id)]))
        with self.assertRaises(AccessError):
            other_incident.with_user(self.warehouse_user).read(["name"])
        with self.assertRaises(AccessError):
            other_incident.with_user(self.warehouse_user).write({"attention_note": "Cambio"})
        with self.assertRaises(AccessError):
            other_incident.with_user(self.warehouse_user).action_attend("Revisión")
        with self.assertRaises(AccessError):
            other_event.with_user(self.warehouse_user).read(["note"])

        with self.assertRaises(AccessError):
            incident.with_user(self.warehouse_user).write({"attention_note": "Edición directa"})
        with self.assertRaises(AccessError):
            incident.with_user(self.warehouse_user).action_reopen("No permitido")

    def test_attend_and_admin_reopen_share_history_are_idempotent_and_do_not_change_stock(self):
        self._set_on_hand(self.product, 6)
        before_stock = self._on_hand(self.product)
        before_price = self.product.lst_price
        incident = self._make_incident(
            product=self.product,
            observed_price=92.0,
            origin_note="Precio observado en captura",
        )

        with self.assertRaises(ValidationError):
            incident.with_user(self.warehouse_user).action_attend("   ")
        result = incident.with_user(self.warehouse_user).action_attend("Precio revisado")
        self.assertEqual(result["changed"], 1)
        record = self.env["pos.inventory.incident"].sudo().browse(incident.id)
        self.assertEqual(record.state, "done")
        self.assertEqual(record.attended_by, self.warehouse_user)
        self.assertTrue(record.attended_at)
        self.assertEqual(record.attention_note, "Precio revisado")

        repeated = incident.with_user(self.warehouse_user).action_attend("Nota repetida")
        self.assertEqual(repeated["changed"], 0)
        self.assertEqual(record.attention_note, "Precio revisado")
        self.assertEqual(len(record.event_ids.sudo()), 1)

        with self.assertRaises(ValidationError):
            incident.with_user(self.dashboard_admin).action_reopen("  ")
        self.assertEqual(
            incident.with_user(self.dashboard_admin).action_reopen("Revisión adicional")["changed"],
            1,
        )
        self.assertEqual(record.state, "pending")
        self.assertFalse(record.attended_by)
        self.assertFalse(record.attended_at)
        self.assertEqual(record.attention_note, "Revisión adicional")
        events = record.event_ids.sudo().sorted("id")
        self.assertEqual([event.action for event in events], ["attend", "reopen"])
        self.assertEqual([event.user_id for event in events], [self.warehouse_user, self.dashboard_admin])
        self.assertEqual(events[0].note, "Precio revisado")
        self.assertEqual(events[1].note, "Revisión adicional")
        self.assertEqual(
            incident.with_user(self.dashboard_admin).action_reopen("Ignorar repetición")["changed"],
            0,
        )
        self.assertEqual(len(record.event_ids.sudo()), 2)

        warehouse_data = self.env["pos.inventory.incident"].with_user(
            self.warehouse_user
        ).dashboard_data("warehouse", state="all")
        admin_data = self.env["pos.inventory.incident"].with_user(
            self.dashboard_admin
        ).dashboard_data("admin", state="all")
        self.assertIn(incident.id, [item["id"] for item in warehouse_data["items"]])
        self.assertIn(incident.id, [item["id"] for item in admin_data["items"]])

        after_stock = self._on_hand(self.product)
        self.assertEqual(after_stock, before_stock)
        self.assertEqual(self.product.lst_price, before_price)

    def test_custom_type_capture_and_archive_preserve_case_history(self):
        custom_type = self.env["pos.inventory.incident.type"].with_user(
            self.dashboard_admin
        ).create({
            "name": "Etiqueta de prueba",
            "visible_warehouse": True,
            "capture_allowed": True,
        })
        capture_options = self.env["pos.inventory.incident.type"].with_user(
            self.counter
        ).capture_options()
        self.assertIn(custom_type.code, [item["code"] for item in capture_options])

        self._set_on_hand(self.product, 5)
        session, token = self._start()
        result = self._capture(
            session, token, self.product, "custom-type-capture",
            bodega=5, incidence_type=custom_type.code,
            comments="Etiqueta capturada", observed_price=81.25,
        )
        self.assertEqual(result["incidence_type"], custom_type.code)
        cases = self._case_for(result["id"])
        self.assertEqual(len(cases), 1)
        incident = cases[0]
        self.assertEqual(incident.type_id, custom_type)
        self.assertEqual(incident.origin_note, "Etiqueta capturada")
        self.assertEqual(incident.observed_price, 81.25)

        custom_type.with_user(self.dashboard_admin).write({"active": False})
        self.assertFalse(custom_type.active)
        self.assertNotIn(
            custom_type.code,
            [item["code"] for item in self.env["pos.inventory.incident.type"].with_user(
                self.counter
            ).capture_options()],
        )
        history = incident.with_user(self.warehouse_user).incident_details()
        self.assertEqual(history["type"], "Etiqueta de prueba")
        admin_data = self.env["pos.inventory.incident"].with_user(
            self.dashboard_admin
        ).dashboard_data("admin")
        self.assertIn(incident.id, [item["id"] for item in admin_data["items"]])
        self.assertIn(custom_type.id, [item["id"] for item in admin_data["types"]])

    def test_capture_retry_creates_one_case_and_none_creates_no_case(self):
        self._set_on_hand(self.product, 4)
        session, token = self._start()
        first = self._capture(
            session, token, self.product, "incident-capture-retry",
            bodega=4, incidence_type="missing_code", comments="Etiqueta ilegible",
            observed_price=75.0,
        )
        stock_after_first = self.env["pos.initial.inventory.line"]._expected_quantity(
            session, self.product
        )
        retry = self._capture(
            session, token, self.product, "incident-capture-retry",
            bodega=99, incidence_type="wrong_price", comments="No debe reemplazar la captura",
            observed_price=1.0,
        )
        cases = self._case_for(first["id"])
        self.assertEqual(retry["id"], first["id"])
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases.origin_note, "Etiqueta ilegible")
        self.assertEqual(cases.observed_price, 75.0)
        self.assertEqual(
            self.env["pos.initial.inventory.line"]._expected_quantity(session, self.product),
            stock_after_first,
        )

        other_product = self.env["product.product"].create({
            "name": "Producto sin incidencia QA %s" % uuid4().hex[:8],
            "type": "product",
        })
        none_capture = self._capture(
            session, token, other_product, "incident-none",
            bodega=0, incidence_type="none", comments="",
        )
        self.assertFalse(self._case_for(none_capture["id"]))

    def test_count_without_incident_remains_in_admin_count_history(self):
        self._set_on_hand(self.product, 10)
        session, token = self._start()
        result = self._capture(
            session, token, self.product, "count-without-incident",
            bodega=8, incidence_type="none",
        )
        line = self.env["pos.initial.inventory.line"].sudo().browse(result["id"])
        self.assertFalse(self._case_for(line.id))

        history = self.env["pos.inventory.incident"].with_user(
            self.dashboard_admin
        ).dashboard_counts()
        count_row = next(item for item in history["items"] if item["id"] == line.id)
        self.assertEqual(count_row["expected"], 10)
        self.assertEqual(count_row["first"], 8)
        self.assertEqual(count_row["difference"], -2)
        self.assertEqual([attempt["quantity"] for attempt in count_row["attempts"]], [8])

    def test_unregistered_hook_is_idempotent_and_does_not_create_product(self):
        session, token = self._start()
        report_model = self.env["pos.initial.inventory.unregistered"]
        result = report_model.report_from_inventory(
            session.id, token, "Balata sin catálogo", "SIN-ALTA-44", 3,
            "Sin etiqueta de producto", "unregistered-report-once",
        )
        retry = report_model.report_from_inventory(
            session.id, token, "Texto distinto en reintento", "CAMBIO", 99,
            "No debe reemplazar la ficha", "unregistered-report-once",
        )
        self.assertEqual(result["id"], retry["id"])
        source = report_model.sudo().browse(result["id"])
        cases = self.env["pos.inventory.incident"].sudo().search(
            [("unregistered_id", "=", source.id)]
        )
        self.assertEqual(len(cases), 1)
        self.assertFalse(cases.product_id)
        self.assertEqual(cases.name, "Balata sin catálogo")
        self.assertEqual(cases.barcode, "SIN-ALTA-44")
        self.assertEqual(cases.origin_note, "Sin etiqueta de producto")
        self.assertFalse(self.env["product.product"].search([
            ("barcode", "=", "SIN-ALTA-44")
        ]))

    def test_not_present_resolution_links_missing_and_synthetic_line_once(self):
        session, token = self._start()
        task_result = session.finish_current_task(token)
        self.assertTrue(task_result["needs_resolution"])
        missing_payload = next(
            item for item in task_result["missing"] if item["product_id"] == self.product.id
        )
        resolved = self.env["pos.initial.inventory.missing"].resolve_missing(
            session.id, token, missing_payload["id"], "not_present",
            "missing-not-present-once", "No apareció en el anaquel", False,
        )
        self.assertEqual(resolved["state"], "resolved")
        missing = self.env["pos.initial.inventory.missing"].sudo().browse(
            missing_payload["id"]
        )
        cases = self.env["pos.inventory.incident"].sudo().search([
            ("missing_id", "=", missing.id),
        ])
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases.type_id.code, "not_present")
        self.assertTrue(cases.line_id)
        self.assertEqual(cases.line_id.product_id, self.product)
        self.assertEqual(self._case_for(cases.line_id.id).ids, cases.ids)

    def test_not_present_core_resolution_survives_capture_disabled_or_archived_type(self):
        second_product = self.env["product.product"].create({
            "name": "Segundo faltante QA %s" % uuid4().hex[:8],
            "type": "product",
            "default_code": "INC-MISSING-%s" % uuid4().hex[:8].upper(),
        })
        self.env["pos.inventory.product.location"].create({
            "product_id": second_product.id,
            "physical_location_id": self.physical_location.id,
        })
        session, token = self._start()
        task_result = session.finish_current_task(token)
        missing_by_product = {
            item["product_id"]: item["id"] for item in task_result["missing"]
        }
        self.assertIn(self.product.id, missing_by_product)
        self.assertIn(second_product.id, missing_by_product)

        incident_type = self.env.ref("pos_inventario_inicial.incident_type_not_present")
        incident_type.with_user(self.dashboard_admin).write({"capture_allowed": False})
        first_result = self.env["pos.initial.inventory.missing"].resolve_missing(
            session.id, token, missing_by_product[self.product.id], "not_present",
            "missing-capture-disabled", "No localizado", False,
        )
        self.assertEqual(first_result["state"], "resolved")

        incident_type.with_user(self.dashboard_admin).write({"active": False})
        second_result = self.env["pos.initial.inventory.missing"].resolve_missing(
            session.id, token, missing_by_product[second_product.id], "not_present",
            "missing-type-archived", "Tampoco localizado", False,
        )
        self.assertEqual(second_result["state"], "resolved")
        lines = self.env["pos.initial.inventory.line"].sudo().search([
            ("session_id", "=", session.id),
            ("product_id", "in", [self.product.id, second_product.id]),
            ("active_revision", "=", True),
        ])
        self.assertEqual(set(lines.mapped("product_id").ids), {self.product.id, second_product.id})

    def test_cyclic_8_then_8_confirms_difference_and_preserves_incident_snapshot(self):
        self._set_on_hand(self.product, 10)
        session, token = self._start("cyclic")
        first = self._capture(
            session, token, self.product, "cyclic-8-8-first",
            bodega=8, incidence_type="wrong_price", comments="Nota original",
            observed_price=88.0,
        )
        self.assertEqual(first["state"], "recount")
        second = self._capture(
            session, token, self.product, "cyclic-8-8-second",
            bodega=8, incidence_type="none", comments="",
        )
        line = self.env["pos.initial.inventory.line"].sudo().browse(first["id"])
        case = self._case_for(first["id"])
        self.assertEqual(second["id"], first["id"])
        self.assertEqual(line.state, "applied")
        self.assertTrue(line.was_recounted)
        self.assertFalse(line.was_inconsistent)
        self.assertEqual(line.expected_quantity, 10)
        self.assertEqual(line.first_count, 8)
        self.assertEqual(line.recount_quantity, 8)
        self.assertEqual(line.final_quantity, 8)
        self.assertEqual(line.movement_delta, 0)
        self.assertEqual(line.difference_quantity, -2)
        self.assertEqual(len(case), 1)
        self.assertEqual(case.origin_note, "Nota original")
        self.assertEqual(case.observed_price, 88.0)

        summary = self.env["pos.inventory.incident"].with_user(
            self.dashboard_admin
        ).dashboard_counts()
        count_row = next(item for item in summary["items"] if item["id"] == line.id)
        self.assertEqual([attempt["quantity"] for attempt in count_row["attempts"]], [8, 8])
        self.assertEqual(count_row["expected"], 10)
        self.assertEqual(count_row["movement_delta"], 0)
        self.assertEqual(count_row["difference"], -2)

    def test_cyclic_8_10_10_and_correction_keep_each_revision_snapshot(self):
        self._set_on_hand(self.product, 10)
        session, token = self._start("cyclic")
        first = self._capture(
            session, token, self.product, "cyclic-8-10-10-first",
            bodega=8, incidence_type="missing_code", comments="Etiqueta original",
            observed_price=80.0,
        )
        self.assertEqual(first["state"], "recount")
        second = self._capture(
            session, token, self.product, "cyclic-8-10-10-second",
            bodega=10, incidence_type="none", comments="",
        )
        self.assertEqual(second["state"], "final")
        third = self._capture(
            session, token, self.product, "cyclic-8-10-10-third",
            bodega=10, incidence_type="none", comments="",
        )
        original_line = self.env["pos.initial.inventory.line"].sudo().browse(first["id"])
        original_case = self._case_for(first["id"])
        self.assertEqual(third["state"], "applied")
        self.assertEqual(original_line.state, "applied")
        self.assertTrue(original_line.was_recounted)
        self.assertTrue(original_line.was_inconsistent)
        self.assertEqual(original_line.expected_quantity, 10)
        self.assertEqual(original_line.first_count, 8)
        self.assertEqual(original_line.recount_quantity, 10)
        self.assertEqual(original_line.final_quantity, 10)
        self.assertEqual(original_line.movement_delta, 0)
        self.assertEqual(original_line.difference_quantity, 0)
        self.assertEqual(original_case.origin_note, "Etiqueta original")
        self.assertEqual(original_case.observed_price, 80.0)

        correction = self._capture(
            session, token, self.product, "cyclic-8-10-10-correction",
            bodega=9, incidence_type="none", comments="",
            correction_mode="replace",
        )
        revised_line = self.env["pos.initial.inventory.line"].sudo().browse(correction["id"])
        self.assertEqual(correction["revision"], 2)
        self.assertEqual(correction["state"], "applied")
        self.assertFalse(original_line.active_revision)
        self.assertEqual(original_line.final_quantity, 10)
        self.assertEqual(original_line.applied_quantity, 10)
        self.assertEqual(original_case.line_id, original_line)
        self.assertEqual(original_case.origin_note, "Etiqueta original")
        self.assertEqual(original_case.observed_price, 80.0)
        self.assertEqual(revised_line.correction_of_id, original_line)
        self.assertEqual(revised_line.revision, 2)
        self.assertEqual(revised_line.final_quantity, 9)
        self.assertTrue(revised_line.active_revision)
        self.assertEqual(len(self._case_for(original_line.id)), 1)

        summary = self.env["pos.inventory.incident"].with_user(
            self.dashboard_admin
        ).dashboard_counts()
        original_row = next(item for item in summary["items"] if item["id"] == original_line.id)
        revised_row = next(item for item in summary["items"] if item["id"] == revised_line.id)
        self.assertEqual([attempt["quantity"] for attempt in original_row["attempts"]], [8, 10, 10])
        self.assertEqual([attempt["quantity"] for attempt in revised_row["attempts"]], [9])

