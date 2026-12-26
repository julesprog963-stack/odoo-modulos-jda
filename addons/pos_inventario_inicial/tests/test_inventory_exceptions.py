# -*- coding: utf-8 -*-

from uuid import uuid4

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryExceptions(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        suffix = uuid4().hex[:8]
        cls.stock_location = cls.env["stock.location"].sudo().create({
            "name": "Ubicación excepciones QA %s" % suffix,
            "location_id": cls.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": cls.company.id,
        })
        cls.company.sudo().write({
            "inventory_initial_pin_enabled": False,
            "inventory_cyclic_pin_enabled": False,
        })
        cls.shelves = {
            code: cls._make_shelf(code)
            for code in ("A1", "B2", "C3", "D4", "E5")
        }
        pin_base = int(suffix[:4], 16) % 7000 + 1000
        cls.users = {}
        cls.pins = {}
        for index in range(1, 4):
            pin = str(pin_base + index)
            cls.users[index] = cls.env["res.users"].with_context(no_reset_password=True).create({
                "name": "Inventarista excepciones %s %s" % (index, suffix),
                "login": "inventory-exception-%s-%s" % (index, suffix),
                "email": "inventory-exception-%s-%s@example.invalid" % (index, suffix),
                "company_id": cls.company.id,
                "company_ids": [(6, 0, [cls.company.id])],
                "groups_id": [(6, 0, [cls.env.ref("stock.group_stock_user").id])],
                "inventory_count_pin": pin,
            })
            cls.pins[index] = pin

    @classmethod
    def _make_shelf(cls, code, stock_location=None, company=None, active=True):
        return cls.env["pos.inventory.physical.location"].sudo().create({
            "code": code,
            "stock_location_id": (stock_location or cls.stock_location).id,
            "company_id": (company or cls.company).id,
            "active": active,
        })

    def _new_stock_location(self, company=None):
        suffix = uuid4().hex[:8]
        return self.env["stock.location"].sudo().create({
            "name": "Ubicación excepción QA %s" % suffix,
            "location_id": self.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": (company or self.company).id,
        })

    def _route(self, codes, name=None, stock_location=None):
        stock_location = stock_location or self.stock_location
        shelves = [self.shelves[code] if code in self.shelves else code for code in codes]
        return self.env["pos.inventory.route"].sudo().create({
            "name": name or "Ruta excepciones QA %s" % uuid4().hex[:8],
            "company_id": self.company.id,
            "stock_location_id": stock_location.id,
            "line_ids": [
                (0, 0, {"sequence": sequence, "physical_location_id": shelf.id})
                for sequence, shelf in enumerate(shelves, start=1)
            ],
        })

    def _start(self, user_index, route):
        result = self.env["pos.initial.inventory.session"].start_from_inventory(
            self.pins[user_index], False, "initial", self.stock_location.id,
            False, False, route_id=route.id,
        )
        return self.env["pos.initial.inventory.session"].browse(result["id"]), result["token"]

    def _product(self, name="Producto excepción QA", barcode=False, company=None, shelf=None):
        product = self.env["product.product"].sudo().create({
            "name": "%s %s" % (name, uuid4().hex[:8]),
            "type": "product",
            "default_code": "EXC-%s" % uuid4().hex[:8].upper(),
            "barcode": barcode or False,
            "company_id": company.id if company else False,
        })
        if shelf:
            self.env["pos.inventory.product.location"].sudo().create({
                "product_id": product.id,
                "physical_location_id": shelf.id,
            })
        return product

    def _start_exception(self, session, token, kind="shelf", shelf=None,
                         products=None, request_key=None, expected_task_id=None):
        return session.start_exception(
            token,
            kind,
            physical_location_id=shelf.id if shelf else False,
            product_ids=[product.id for product in products] if products else None,
            request_key=request_key or "exception-start-%s" % uuid4().hex,
            expected_task_id=expected_task_id or session.current_task_id.id,
        )

    def _capture(self, session, token, product, task=None, quantity=0):
        return self.env["pos.initial.inventory.line"].capture_from_inventory(
            session.id, token, {
                "task_id": (task or session.current_task_id).id,
                "product_id": product.id,
                "request_key": "exception-capture-%s" % uuid4().hex,
                "bodega": quantity,
                "mostrador": 0,
                # Initial and exception shelf captures are learned automatically.
                "assign_current_location": False,
            },
        )

    def test_shelf_exception_preserves_route_reservations_and_returns_to_original_task(self):
        route = self._route(("A1", "B2", "C3"))
        first, first_token = self._start(1, route)
        second, _second_token = self._start(2, route)
        original = first.current_task_id
        other_reserved = second.current_task_id

        payload = self._start_exception(first, first_token, shelf=self.shelves["D4"])

        exception = first.exception_task_id
        self.assertEqual(exception.kind, "shelf_exception")
        self.assertEqual(exception.physical_location_id, self.shelves["D4"])
        self.assertFalse(exception.run_stop_id)
        self.assertEqual(first.current_task_id, exception)
        self.assertEqual(payload["exception_kind"], "shelf_exception")
        self.assertTrue(payload["is_exception"])
        self.assertEqual(payload["reserved_task"]["id"], original.id)
        self.assertFalse(payload["previous_employee_task"])
        self.assertEqual(original.state, "active")
        self.assertEqual(original.run_stop_id.state, "active")
        self.assertEqual(other_reserved.run_stop_id.state, "active")
        self.assertEqual(first.task_count, 3)
        self.assertEqual(first.completed_task_count, 0)

        result = first.finish_current_task(first_token, expected_task_id=exception.id)

        self.assertFalse(result["needs_resolution"])
        self.assertFalse(first.exception_task_id)
        self.assertEqual(exception.state, "done")
        self.assertEqual(first.current_task_id, original)
        self.assertEqual(original.run_stop_id.state, "active")
        self.assertEqual(other_reserved.run_stop_id.state, "active")
        self.assertEqual(first.completed_task_count, 0)
        self.assertEqual(first.run_id.state, "active")

    def test_exception_start_is_idempotent_authorized_and_rejects_stale_or_nested_requests(self):
        route = self._route(("A1", "B2"))
        session, token = self._start(1, route)
        original = session.current_task_id
        key = "exception-idempotent-%s" % uuid4().hex
        payload = self._start_exception(
            session, token, shelf=self.shelves["D4"], request_key=key,
            expected_task_id=original.id,
        )
        exception = session.exception_task_id

        retry = self._start_exception(
            session, token, shelf=self.shelves["D4"], request_key=key,
            expected_task_id=original.id,
        )
        self.assertEqual(retry["current_task"]["id"], payload["current_task"]["id"])
        self.assertEqual(session.task_ids.filtered(lambda task: task.kind == "shelf_exception"), exception)

        with self.assertRaises(AccessError):
            session.start_exception(
                "invalid-token", "shelf", physical_location_id=self.shelves["E5"].id,
                request_key="exception-invalid-token-%s" % uuid4().hex,
                expected_task_id=exception.id,
            )
        with self.assertRaises(UserError):
            self._start_exception(
                session, token, shelf=self.shelves["E5"],
                request_key="exception-stale-%s" % uuid4().hex,
                expected_task_id=original.id,
            )
        with self.assertRaises(UserError):
            self._start_exception(
                session, token, products=[self._product()], kind="products",
                request_key="exception-nested-%s" % uuid4().hex,
                expected_task_id=exception.id,
            )
        self.assertEqual(session.exception_task_id, exception)
        self.assertFalse(session.task_ids.filtered(lambda task: task.kind == "products_exception"))

    def test_shelf_exception_rejects_route_out_of_scope_archived_and_otherly_reserved_shelves(self):
        route = self._route(("A1", "B2"))
        session, token = self._start(1, route)
        current = session.current_task_id

        with self.assertRaises(UserError):
            self._start_exception(session, token, shelf=self.shelves["B2"])

        other_location = self._new_stock_location()
        out_of_scope = self._make_shelf("X1", stock_location=other_location)
        with self.assertRaises(ValidationError):
            self._start_exception(session, token, shelf=out_of_scope)

        archived = self._make_shelf("X2", active=False)
        with self.assertRaises(ValidationError):
            self._start_exception(session, token, shelf=archived)

        other_company = self.env["res.company"].create({"name": "Empresa excepción QA %s" % uuid4().hex[:8]})
        other_company_location = self._new_stock_location(company=other_company)
        foreign_shelf = self._make_shelf("X3", stock_location=other_company_location, company=other_company)
        with self.assertRaises(ValidationError):
            self._start_exception(session, token, shelf=foreign_shelf)

        reserved_route = self._route(("D4",))
        other_session, _other_token = self._start(2, reserved_route)
        with self.assertRaises(UserError):
            self._start_exception(session, token, shelf=self.shelves["D4"])
        self.assertEqual(session.current_task_id, current)
        self.assertFalse(session.exception_task_id)
        self.assertEqual(other_session.current_task_id.physical_location_id, self.shelves["D4"])
        self.assertEqual(other_session.current_task_id.run_stop_id.state, "active")

    def test_products_exception_is_locationless_restricted_to_selection_and_does_not_learn_habit(self):
        route = self._route(("A1", "B2"))
        session, token = self._start(1, route)
        # A product may have an ordinary habitual shelf and still be counted
        # through the product-only exception without requesting a shelf.
        selected = [self._product("Seleccionado A", shelf=self.shelves["A1"]),
                    self._product("Seleccionado B")]
        unselected = self._product("No seleccionado")
        payload = self._start_exception(
            session, token, kind="products", products=selected,
        )
        exception = session.exception_task_id

        self.assertEqual(exception.kind, "products_exception")
        self.assertFalse(exception.physical_location_id)
        self.assertEqual(set(exception.exception_product_ids.ids), {item.id for item in selected})
        self.assertEqual(payload["exception_kind"], "products_exception")
        self.assertEqual(payload["current_task"]["physical_location_id"], False)
        results = self.env["pos.initial.inventory.line"].search_products_for_inventory(
            session.id, token, limit=80,
        )
        self.assertEqual({item["id"] for item in results}, {item.id for item in selected})
        habitual_model = self.env["pos.inventory.product.location"].sudo()
        habitual_links_before = {
            product.id: set(habitual_model.search([("product_id", "=", product.id)]).ids)
            for product in selected
        }

        line = self._capture(session, token, selected[0], task=exception)
        self.assertEqual(line["product_id"], selected[0].id)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._capture(session, token, unselected, task=exception)
        habitual_links_after = {
            product.id: set(habitual_model.search([("product_id", "=", product.id)]).ids)
            for product in selected
        }
        self.assertEqual(habitual_links_after, habitual_links_before)

    def test_paused_and_incomplete_resume_keep_exception_and_original_route_reservation(self):
        route = self._route(("A1", "B2", "C3"))
        session, token = self._start(1, route)
        original = session.current_task_id
        payload = self._start_exception(session, token, shelf=self.shelves["D4"])
        exception = session.exception_task_id
        self.assertEqual(payload["current_task"]["id"], exception.id)

        session.pause_session(token)
        self.assertEqual(session.exception_task_id, exception)
        self.assertEqual(session.current_task_id, exception)
        session.resume_session(token)
        self.assertEqual(session.current_task_id, exception)
        self.assertEqual(original.run_stop_id.state, "active")

        session.pause_session(token)
        closed = session.close_session(token)
        self.assertEqual(closed["state"], "incomplete")
        self.assertEqual(exception.state, "incomplete")
        resumed = self.env["pos.initial.inventory.session"].resume_with_pin(self.pins[1])

        self.assertEqual(resumed["id"], session.id)
        self.assertNotEqual(resumed["token"], token)
        self.assertEqual(session.state, "active")
        self.assertEqual(session.exception_task_id, exception)
        self.assertEqual(session.current_task_id, exception)
        self.assertEqual(exception.state, "active")
        self.assertEqual(original.run_stop_id.state, "active")
        self.assertEqual(resumed["reserved_task"]["id"], original.id)

    def test_standalone_exception_session_requires_authorization_and_resumes_without_route(self):
        authorization_pin = "617204"
        self.company.sudo().write({
            "inventory_cyclic_pin_enabled": True,
            "inventory_cyclic_pin_hash": self.env["res.users"]._crypt_context().hash(authorization_pin),
        })
        session_model = self.env["pos.initial.inventory.session"]

        with self.assertRaises(UserError):
            session_model.start_exception_session(
                "pin-individual-invalido", "cyclic", self.stock_location.id,
                cyclic_pin=authorization_pin,
            )
        with self.assertRaises(AccessError):
            session_model.start_exception_session(
                self.pins[1], "cyclic", self.stock_location.id, cyclic_pin="000000",
            )

        initial_payload = session_model.start_exception_session(
            self.pins[1], "cyclic", self.stock_location.id, cyclic_pin=authorization_pin,
        )
        session = session_model.browse(initial_payload["id"])
        self.assertTrue(initial_payload["exception_only"])
        self.assertFalse(initial_payload["current_task"])
        self.assertFalse(session.route_id)
        self.assertFalse(session.run_id)
        self.assertTrue(session.cyclic_pin_authorized)

        # A normally shelved product is still valid in a standalone products
        # exception, where the operator intentionally does not choose a shelf.
        selected = self._product("Stand-alone habitual", shelf=self.shelves["A1"])
        task_payload = session.start_exception(
            initial_payload["token"], "products", product_ids=[selected.id],
            request_key="standalone-products-%s" % uuid4().hex,
            expected_task_id=False,
        )
        exception = session.exception_task_id
        self.assertEqual(exception.kind, "products_exception")
        self.assertFalse(exception.physical_location_id)
        self.assertEqual(exception.exception_product_ids, selected)
        self.assertTrue(task_payload["exception_only"])
        self.assertFalse(task_payload["reserved_task"])

        session.pause_session(initial_payload["token"])
        resumed = session_model.resume_with_pin(self.pins[1], cyclic_pin=authorization_pin)
        self.assertEqual(resumed["id"], session.id)
        self.assertTrue(resumed["exception_only"])
        self.assertEqual(resumed["current_task"]["id"], exception.id)
        self.assertEqual(session.exception_task_id, exception)
        self.assertFalse(session.route_id)
        self.assertFalse(session.run_id)
        self.assertTrue(session.cyclic_pin_authorized)
        with self.assertRaises(AccessError):
            session.get_shared_status(initial_payload["token"])
        self.assertEqual(session.get_shared_status(resumed["token"])["current_task"]["id"], exception.id)

        reopened = session_model.start_exception_session(
            self.pins[1], "cyclic", self.stock_location.id, cyclic_pin=authorization_pin,
        )
        self.assertEqual(reopened["id"], session.id)
        self.assertEqual(reopened["current_task"]["id"], exception.id)
        self.assertEqual(session.exception_task_id, exception)

    def test_empty_standalone_session_closes_and_allows_a_new_exception_session(self):
        session_model = self.env["pos.initial.inventory.session"]
        first_payload = session_model.start_exception_session(
            self.pins[3], "initial", self.stock_location.id,
        )
        first = session_model.browse(first_payload["id"])

        closed = first.close_session(first_payload["token"])

        self.assertEqual(closed["state"], "closed")
        self.assertEqual(first.state, "closed")
        self.assertFalse(first.task_ids)
        self.assertFalse(first.current_task_id)
        second_payload = session_model.start_exception_session(
            self.pins[3], "initial", self.stock_location.id,
        )
        self.assertNotEqual(second_payload["id"], first.id)
        self.assertTrue(second_payload["exception_only"])
        self.assertFalse(second_payload["current_task"])

    def test_normal_and_shelf_exception_capture_learn_even_when_assignment_flag_is_false(self):
        route = self._route(("A1", "B2"))
        session, token = self._start(1, route)
        ordinary = self._product("Aprende ruta")
        self._capture(session, token, ordinary, quantity=0)
        habitual_model = self.env["pos.inventory.product.location"].sudo()
        ordinary_link = habitual_model.search([
            ("product_id", "=", ordinary.id), ("active", "=", True),
        ])
        self.assertEqual(ordinary_link.mapped("physical_location_id"), self.shelves["A1"])

        self._start_exception(session, token, shelf=self.shelves["D4"])
        exceptional = self._product("Aprende excepción")
        self._capture(session, token, exceptional, task=session.exception_task_id, quantity=0)
        exception_link = habitual_model.search([
            ("product_id", "=", exceptional.id), ("active", "=", True),
        ])
        self.assertEqual(exception_link.mapped("physical_location_id"), self.shelves["D4"])

    def test_product_search_prioritizes_habits_and_exact_barcode_without_company_leaks(self):
        route = self._route(("A1", "B2"))
        session, token = self._start(1, route)
        habitual = self._product("Producto habitual", shelf=self.shelves["A1"])
        for index in range(5):
            self._product("Producto genérico %s" % index)
        habitual_results = self.env["pos.initial.inventory.line"].search_products_for_inventory(
            session.id, token, limit=1,
        )
        self.assertEqual([item["id"] for item in habitual_results], [habitual.id])
        self.assertTrue(habitual_results[0]["expected_here"])

        barcode = "EXACT%s" % uuid4().hex[:12].upper()
        exact_product = self._product("Objetivo código exacto", barcode=barcode)
        self._product("Nombre que contiene %s" % barcode)
        exact_results = self.env["pos.initial.inventory.line"].search_products_for_inventory(
            session.id, token, query=barcode, limit=1,
        )
        self.assertEqual([item["id"] for item in exact_results], [exact_product.id])

        other_company = self.env["res.company"].create({"name": "Empresa búsqueda QA %s" % uuid4().hex[:8]})
        foreign_barcode = "FOREIGN%s" % uuid4().hex[:12].upper()
        foreign_product = self._product("Producto privado", barcode=foreign_barcode, company=other_company)
        isolated = self.env["pos.initial.inventory.line"].search_products_for_inventory(
            session.id, token, query=foreign_barcode, limit=10,
        )
        self.assertNotIn(foreign_product.id, {item["id"] for item in isolated})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._start_exception(
                session, token, kind="products", products=[foreign_product],
                request_key="foreign-product-%s" % uuid4().hex,
            )

    def test_exception_cannot_interrupt_an_active_correction(self):
        route = self._route(("A1", "B2"))
        session, token = self._start(1, route)
        product = self._product("Producto corrección", shelf=self.shelves["A1"])
        original = session.current_task_id
        self._capture(session, token, product, task=original, quantity=0)
        session.finish_current_task(token, expected_task_id=original.id)
        reserved = session.current_task_id
        session.return_to_previous_task(
            token, expected_task_id=reserved.id, expected_previous_id=original.id,
        )
        self.assertEqual(session.correction_task_id, original)
        with self.assertRaises(UserError):
            self._start_exception(
                session, token, shelf=self.shelves["D4"],
                expected_task_id=original.id,
            )
        self.assertEqual(session.correction_task_id, original)
        self.assertFalse(session.exception_task_id)
