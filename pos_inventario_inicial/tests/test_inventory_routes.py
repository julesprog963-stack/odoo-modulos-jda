# -*- coding: utf-8 -*-

from uuid import uuid4

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryRoutes(TransactionCase):
    individual_pin = "7391"
    cyclic_pin = "481206"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        suffix = uuid4().hex[:8]
        cls.stock_location = cls.env["stock.location"].sudo().create({
            "name": "Ubicación rutas QA %s" % suffix,
            "location_id": cls.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": cls.company.id,
        })
        cls.company.sudo().write({
            "inventory_default_stock_location_id": cls.stock_location.id,
            "inventory_cyclic_pin_hash": cls.env["res.users"]._crypt_context().hash(
                cls.cyclic_pin
            ),
        })
        cls.counter = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Inventariador rutas %s" % suffix,
            "login": "inventory-route-counter-%s" % suffix,
            "email": "inventory-route-counter@example.invalid",
            "groups_id": [(6, 0, [cls.env.ref("stock.group_stock_user").id])],
            "inventory_count_pin": cls.individual_pin,
        })
        cls.manager = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Responsable rutas %s" % suffix,
            "login": "inventory-route-manager-%s" % suffix,
            "email": "inventory-route-manager@example.invalid",
            "groups_id": [(6, 0, [cls.env.ref("stock.group_stock_manager").id])],
        })
        cls.shelves = {
            code: cls._make_shelf(code)
            for code in ("A1", "B2", "C3")
        }

    @classmethod
    def _make_shelf(cls, code, stock_location=None, company=None, active=True):
        return cls.env["pos.inventory.physical.location"].sudo().create({
            "code": code,
            "stock_location_id": (stock_location or cls.stock_location).id,
            "company_id": (company or cls.company).id,
            "active": active,
        })

    def _make_stock_location(self, company=None):
        suffix = uuid4().hex[:8]
        return self.env["stock.location"].sudo().create({
            "name": "Ubicación ruta QA %s" % suffix,
            "location_id": self.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": (company or self.company).id,
        })

    def _make_route(self, name, shelves=(), stock_location=None, company=None):
        values = {
            "name": name,
            "company_id": (company or self.company).id,
            "stock_location_id": (stock_location or self.stock_location).id,
            "line_ids": [
                (0, 0, {"sequence": sequence, "physical_location_id": shelf.id})
                for sequence, shelf in shelves
            ],
        }
        return self.env["pos.inventory.route"].sudo().create(values)

    def test_simple_code_is_normalized_and_unique_per_stock_location(self):
        normalized = self._make_shelf(" z9 ")
        self.assertEqual(normalized.code, "Z9")
        self.assertEqual(normalized.name, "Z9")

        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self._make_shelf("Z9")

        other_stock_location = self._make_stock_location()
        same_code_elsewhere = self._make_shelf(
            "A1", stock_location=other_stock_location
        )
        self.assertEqual(same_code_elsewhere.code, "A1")
        self.assertEqual(same_code_elsewhere.stock_location_id, other_stock_location)

    def test_legacy_location_code_still_parses_and_creates(self):
        model = self.env["pos.inventory.physical.location"]
        self.assertEqual(
            model.parse_code("m-p2-b3"),
            {"zone": "M", "aisle": "P2", "shelf": "B3"},
        )

        with self.assertRaises(AccessError):
            model.with_user(self.counter).get_or_create_from_code(
                "m-p2-b3", self.stock_location.id
            )
        location = model.with_user(self.manager).get_or_create_from_code(
            "m-p2-b3", self.stock_location.id
        )
        self.assertEqual(location.name, "M-P2-B3")
        self.assertFalse(location.code)
        self.assertEqual(location.stock_location_id, self.stock_location)

    def test_route_preview_and_session_tasks_keep_exact_ordered_snapshot(self):
        extra_shelf = self._make_shelf("D4")
        route = self._make_route("Ruta QA A", [
            (30, self.shelves["C3"]),
            (10, self.shelves["A1"]),
            (20, self.shelves["B2"]),
        ])
        expected_ids = [
            self.shelves["A1"].id,
            self.shelves["B2"].id,
            self.shelves["C3"].id,
        ]
        self.assertEqual(
            route._capture_locations(self.stock_location).ids,
            expected_ids,
        )

        routes = self.env["pos.inventory.route"].with_user(self.counter).get_capture_routes()
        payload = next(item for item in routes if item["id"] == route.id)
        self.assertEqual(payload["stops"], ["A1", "B2", "C3"])

        session_payload = self.env["pos.initial.inventory.session"].start_from_inventory(
            self.individual_pin,
            "M-XX-Z9",
            "initial",
            self.stock_location.id,
            extra_shelf.id,
            "M-XX-Z9",
            False,
            route.id,
        )
        session = self.env["pos.initial.inventory.session"].browse(session_payload["id"])
        self.assertEqual(session.run_id.stop_ids.sorted("sequence").mapped("physical_location_id").ids, expected_ids)
        self.assertEqual(session.task_ids.sorted("sequence").mapped("physical_location_id").ids, [self.shelves["A1"].id])
        self.assertNotIn(extra_shelf, session.run_id.stop_ids.mapped("physical_location_id"))
        self.assertEqual(session.route_id, route)
        self.assertFalse(self.env["pos.inventory.physical.location"].search([
            ("zone", "=", "M"),
            ("aisle", "=", "XX"),
            ("shelf", "=", "Z9"),
            ("stock_location_id", "=", self.stock_location.id),
        ]))

        route.line_ids.filtered(
            lambda line: line.physical_location_id == self.shelves["A1"]
        ).write({"sequence": 40})
        self.assertEqual(
            route._capture_locations(self.stock_location).ids,
            [self.shelves["B2"].id, self.shelves["C3"].id, self.shelves["A1"].id],
        )
        self.assertEqual(
            session.run_id.stop_ids.sorted("sequence").mapped("physical_location_id").ids,
            expected_ids,
        )
        self.assertEqual(
            session.task_ids.sorted("sequence").mapped("physical_location_id").ids,
            [self.shelves["A1"].id],
        )

    def test_start_without_route_rejects_legacy_location_and_creates_nothing(self):
        sessions = self.env["pos.initial.inventory.session"]
        location_domain = [
            ("zone", "=", "M"),
            ("aisle", "=", "NO-ROUTE"),
            ("shelf", "=", "Q9"),
            ("stock_location_id", "=", self.stock_location.id),
        ]
        before = self.env["pos.inventory.physical.location"].search_count(location_domain)
        with self.assertRaises(ValidationError):
            sessions.start_from_inventory(
                self.individual_pin,
                "M-NO-ROUTE-Q9",
                "initial",
                self.stock_location.id,
                False,
                "M-NO-ROUTE-Q9",
            )
        self.assertEqual(
            self.env["pos.inventory.physical.location"].search_count(location_domain),
            before,
        )

    def test_empty_archived_and_wrong_scope_routes_are_rejected(self):
        empty_route = self._make_route("Ruta vacía")
        with self.assertRaises(ValidationError):
            empty_route._capture_locations(self.stock_location)

        archived_shelf = self._make_shelf("E5")
        archived_route = self._make_route("Ruta archivada", [(10, archived_shelf)])
        archived_shelf.active = False
        with self.assertRaises(ValidationError):
            archived_route._capture_locations(self.stock_location)

        other_stock_location = self._make_stock_location()
        other_stock_shelf = self._make_shelf("F6", stock_location=other_stock_location)
        with self.assertRaises(ValidationError):
            self._make_route("Ruta cruzada", [(10, other_stock_shelf)])

        other_company = self.env["res.company"].sudo().create({
            "name": "Compañía ruta QA %s" % uuid4().hex[:8],
        })
        other_company_location = self._make_stock_location(other_company)
        other_company_shelf = self._make_shelf(
            "G7", stock_location=other_company_location, company=other_company
        )
        other_company_route = self._make_route(
            "Ruta de otra compañía",
            [(10, other_company_shelf)],
            stock_location=other_company_location,
            company=other_company,
        )
        with self.assertRaises(ValidationError):
            other_company_route._capture_locations(other_company_location)

    def test_route_acl_allows_stock_user_read_and_manager_write(self):
        route = self._make_route("Ruta permisos", [(10, self.shelves["A1"])])
        self.assertEqual(route.with_user(self.counter).read(["name"])[0]["name"], "Ruta permisos")
        with self.assertRaises(AccessError):
            route.with_user(self.counter).write({"name": "No permitido"})
        route.with_user(self.manager).write({"name": "Ruta editada"})
        self.assertEqual(route.name, "Ruta editada")

        line = route.line_ids[:1]
        with self.assertRaises(AccessError):
            line.with_user(self.counter).write({"sequence": 20})
        line.with_user(self.manager).write({"sequence": 20})
        self.assertEqual(line.sequence, 20)

    def test_active_session_cannot_switch_to_another_explicit_route(self):
        first_route = self._make_route("Ruta A", [(10, self.shelves["A1"])])
        second_route = self._make_route("Ruta B", [(10, self.shelves["B2"])])
        sessions = self.env["pos.initial.inventory.session"]
        started = sessions.start_from_inventory(
            self.individual_pin, False, "initial", self.stock_location.id,
            False, False, False, first_route.id,
        )
        with self.assertRaises(UserError):
            sessions.start_from_inventory(
                self.individual_pin, False, "initial", self.stock_location.id,
                False, False, False, second_route.id,
            )
        self.assertEqual(sessions.browse(started["id"]).route_id, first_route)

    def test_route_edits_preserve_company_cyclic_pin_hash(self):
        original_hash = self.company.sudo().inventory_cyclic_pin_hash
        route = self._make_route("Ruta PIN", [(10, self.shelves["A1"])])
        route.write({"name": "Ruta PIN editada"})
        route.line_ids.write({"sequence": 25})

        self.assertEqual(self.company.sudo().inventory_cyclic_pin_hash, original_hash)
        self.company._check_inventory_cyclic_pin(self.cyclic_pin)
