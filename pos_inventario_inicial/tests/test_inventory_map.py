# -*- coding: utf-8 -*-

from uuid import uuid4

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryMap(TransactionCase):
    individual_pin = "7391"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.suffix = uuid4().hex[:8]
        cls.stock_location = cls._make_stock_location(cls.company)
        cls.company.sudo().inventory_default_stock_location_id = cls.stock_location
        cls.shelves = {
            code: cls._make_shelf(code)
            for code in ("A1", "B2", "C3")
        }
        stock_user_group = cls.env.ref("stock.group_stock_user")
        stock_manager_group = cls.env.ref("stock.group_stock_manager")
        cls.counter = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Inventariador mapa QA %s" % cls.suffix,
            "login": "inventory-map-counter-%s" % cls.suffix,
            "email": "inventory-map-counter-%s@example.invalid" % cls.suffix,
            "groups_id": [(6, 0, [stock_user_group.id])],
            "company_id": cls.company.id,
            "company_ids": [(6, 0, [cls.company.id])],
            "inventory_count_pin": cls.individual_pin,
        })
        cls.manager = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Responsable mapa QA %s" % cls.suffix,
            "login": "inventory-map-manager-%s" % cls.suffix,
            "email": "inventory-map-manager-%s@example.invalid" % cls.suffix,
            "groups_id": [(6, 0, [stock_manager_group.id])],
            "company_id": cls.company.id,
            "company_ids": [(6, 0, [cls.company.id])],
        })

    @classmethod
    def _make_stock_location(cls, company):
        return cls.env["stock.location"].sudo().create({
            "name": "Ubicación mapa QA %s" % uuid4().hex[:8],
            "location_id": cls.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": company.id,
        })

    @classmethod
    def _make_shelf(cls, code, stock_location=None, company=None, active=True):
        return cls.env["pos.inventory.physical.location"].sudo().create({
            "code": code,
            "stock_location_id": (stock_location or cls.stock_location).id,
            "company_id": (company or cls.company).id,
            "active": active,
        })

    @staticmethod
    def _shelf_element(element_id, shelf, x=100, y=100):
        return {
            "id": element_id,
            "kind": "shelf",
            "shelf_id": shelf.id,
            "label": "Nombre reemplazable",
            "x": x,
            "y": y,
            "w": 120,
            "h": 50,
            "side": "top",
        }

    @staticmethod
    def _obstacle_element(element_id, x=300, y=100):
        return {
            "id": element_id,
            "kind": "obstacle",
            "shelf_id": False,
            "label": "Pilar",
            "x": x,
            "y": y,
            "w": 50,
            "h": 50,
            "side": "right",
        }

    @staticmethod
    def _layout(elements=(), entry=None):
        return {
            "entry": entry or {"x": 25, "y": 25},
            "elements": list(elements),
        }

    def _make_map(self, layout=None, stock_location=None, company=None, name="Plano QA"):
        return self.env["pos.inventory.map"].sudo().create({
            "name": name,
            "company_id": (company or self.company).id,
            "stock_location_id": (stock_location or self.stock_location).id,
            "layout": layout or self._layout(),
        })

    def test_map_labels_are_preserved_and_cannot_reference_a_shelf(self):
        label = dict(self._obstacle_element("label-1"), kind="label", label="Pasillo 1")
        plan = self._make_map(layout=self._layout([label]))
        self.assertEqual(plan._map_payload()["elements"][0]["label"], "Pasillo 1")
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            plan.write({"layout": self._layout([dict(label, shelf_id=self.shelves["A1"].id)])})

    def test_layout_rejects_invalid_entry_dimensions_and_element_limit(self):
        base_element = self._obstacle_element("obstacle-1")
        invalid_layouts = [
            ("entry outside canvas", self._layout(entry={"x": 1001, "y": 25})),
            ("boolean is not a coordinate", self._layout(entry={"x": True, "y": 25})),
            ("element below minimum width", self._layout([dict(base_element, w=24)])),
            (
                "more than 200 elements",
                self._layout([
                    self._obstacle_element("obstacle-%03d" % index)
                    for index in range(201)
                ]),
            ),
        ]
        for case, layout in invalid_layouts:
            with self.subTest(case=case):
                with self.assertRaises(ValidationError), self.cr.savepoint():
                    self._make_map(layout=layout)

    def test_legacy_layout_reads_with_canvas_and_element_defaults_without_rewrite(self):
        legacy = self._layout([self._shelf_element("shelf-a1", self.shelves["A1"])])
        plan = self._make_map(layout=legacy)

        payload = plan._map_payload()

        self.assertEqual(payload["width"], 1000)
        self.assertEqual(payload["height"], 700)
        self.assertEqual(payload["background"], "#f7faf9")
        self.assertEqual(payload["elements"][0]["rotation"], 0)
        self.assertEqual(payload["elements"][0]["color"], "#e2ece9")
        self.assertEqual(plan.layout, legacy)
        plan.invalidate_recordset(["layout"])
        self.assertEqual(plan.layout, legacy)

    def test_extended_canvas_and_rotated_colored_elements_round_trip(self):
        element = dict(
            self._shelf_element("shelf-a1", self.shelves["A1"], x=140, y=120),
            rotation=37,
            color="#b2d8c8",
        )
        layout = {
            "width": 1400,
            "height": 1000,
            "background": "#dce9ef",
            "entry": {"x": 40, "y": 40},
            "elements": [element],
        }

        plan = self._make_map(layout=layout)
        payload = plan._map_payload()

        self.assertEqual(payload["width"], 1400)
        self.assertEqual(payload["height"], 1000)
        self.assertEqual(payload["background"], "#dce9ef")
        self.assertEqual(payload["elements"][0]["rotation"], 37)
        self.assertEqual(payload["elements"][0]["color"], "#b2d8c8")
        plan.invalidate_recordset(["layout"])
        self.assertEqual(plan.layout, layout)

    def test_layout_rejects_invalid_canvas_colors_rotations_and_rotated_bounds(self):
        base = self._layout([self._obstacle_element("obstacle-1", x=100, y=100)])
        invalid_layouts = [
            ("canvas too small", dict(base, width=249)),
            ("canvas too large", dict(base, height=3001)),
            ("boolean canvas dimension", dict(base, width=True)),
            ("entry outside resized canvas", dict(base, width=500, height=400, entry={"x": 501, "y": 25})),
            ("short background hex", dict(base, background="#abc")),
            ("invalid background hex", dict(base, background="#gg0000")),
            ("negative rotation", self._layout([dict(self._obstacle_element("obstacle-1", x=100, y=100), rotation=-1)])),
            ("rotation reaches 360", self._layout([dict(self._obstacle_element("obstacle-1", x=100, y=100), rotation=360)])),
            ("boolean rotation", self._layout([dict(self._obstacle_element("obstacle-1", x=100, y=100), rotation=True)])),
            ("invalid element color", self._layout([dict(self._obstacle_element("obstacle-1", x=100, y=100), color="red")])),
            ("rotated bounds outside canvas", self._layout([dict(self._obstacle_element("obstacle-1", x=0, y=0), rotation=45)])),
        ]
        for case, layout in invalid_layouts:
            with self.subTest(case=case):
                with self.assertRaises(ValidationError), self.cr.savepoint():
                    self._make_map(layout=layout)

    def test_shelf_must_belong_to_the_map_stock_location(self):
        other_stock_location = self._make_stock_location(self.company)
        other_shelf = self._make_shelf("X1", stock_location=other_stock_location)
        layout = self._layout([self._shelf_element("wrong-location", other_shelf)])

        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._make_map(layout=layout)

    def test_duplicate_shelf_and_duplicate_company_location_map_are_rejected(self):
        shelf = self.shelves["A1"]
        duplicate_shelf_layout = self._layout([
            self._shelf_element("shelf-a", shelf, x=100),
            self._shelf_element("shelf-a-copy", shelf, x=250),
        ])
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._make_map(layout=duplicate_shelf_layout)

        self._make_map()
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self._make_map(name="Segundo plano para la misma ubicación")

    def test_manager_edits_and_counter_reads_only_with_company_isolation(self):
        plan = self._make_map()
        counter_plan = plan.with_user(self.counter).with_context(
            allowed_company_ids=[self.company.id]
        )
        self.assertEqual(counter_plan.read(["name"])[0]["name"], "Plano QA")
        with self.assertRaises(AccessError):
            counter_plan.write({"name": "Edición no permitida"})
        with self.assertRaises(AccessError):
            self.env["pos.inventory.map"].with_user(self.counter).with_context(
                allowed_company_ids=[self.company.id]
            ).create({
                "name": "Creación no permitida",
                "company_id": self.company.id,
                "stock_location_id": self.stock_location.id,
                "layout": self._layout(),
            })
        plan.with_user(self.manager).write({"name": "Plano editado"})
        self.assertEqual(plan.name, "Plano editado")

        other_company = self.env["res.company"].sudo().create({
            "name": "Compañía mapa QA %s" % self.suffix,
        })
        other_stock_location = self._make_stock_location(other_company)
        other_plan = self._make_map(
            stock_location=other_stock_location,
            company=other_company,
            name="Plano de otra compañía",
        )
        visible_other_map = self.env["pos.inventory.map"].with_user(self.counter).with_context(
            allowed_company_ids=[self.company.id]
        ).search_count([("id", "=", other_plan.id)])
        self.assertEqual(visible_other_map, 0)

    def test_session_payload_includes_scoped_map_without_reordering_route(self):
        first, second, third = self.shelves["A1"], self.shelves["B2"], self.shelves["C3"]
        map_layout = self._layout([
            self._shelf_element("shelf-a1", first),
            self._obstacle_element("pillar", x=400, y=100),
        ], entry={"x": 35, "y": 45})
        map_layout.update({"width": 1200, "height": 900, "background": "#edf2ee"})
        map_layout["elements"][0].update({"rotation": 30, "color": "#b2d8c8"})
        plan = self._make_map(layout=map_layout)

        other_stock_location = self._make_stock_location(self.company)
        other_shelf = self._make_shelf("X2", stock_location=other_stock_location)
        other_plan = self._make_map(
            layout=self._layout([self._shelf_element("other-shelf", other_shelf)]),
            stock_location=other_stock_location,
            name="Plano de otra ubicación",
        )

        route = self.env["pos.inventory.route"].sudo().create({
            "name": "Ruta mapa QA %s" % self.suffix,
            "company_id": self.company.id,
            "stock_location_id": self.stock_location.id,
            "line_ids": [
                (0, 0, {"sequence": 30, "physical_location_id": third.id}),
                (0, 0, {"sequence": 10, "physical_location_id": first.id}),
                (0, 0, {"sequence": 20, "physical_location_id": second.id}),
            ],
        })
        session_model = self.env["pos.initial.inventory.session"].with_user(self.counter).with_context(
            allowed_company_ids=[self.company.id]
        )
        payload = session_model.start_from_inventory(
            self.individual_pin,
            False,
            "initial",
            self.stock_location.id,
            False,
            False,
            False,
            route.id,
        )
        session = self.env["pos.initial.inventory.session"].sudo().browse(payload["id"])
        expected_route_order = [first.id, second.id, third.id]

        self.assertEqual(payload["warehouse_map"]["id"], plan.id)
        self.assertEqual(payload["warehouse_map"]["width"], 1200)
        self.assertEqual(payload["warehouse_map"]["height"], 900)
        self.assertEqual(payload["warehouse_map"]["background"], "#edf2ee")
        self.assertEqual(payload["warehouse_map"]["entry"], {"x": 35, "y": 45})
        self.assertEqual(payload["warehouse_map"]["elements"][0]["label"], first.name)
        self.assertEqual(payload["warehouse_map"]["elements"][0]["rotation"], 30)
        self.assertEqual(payload["warehouse_map"]["elements"][0]["color"], "#b2d8c8")
        self.assertNotEqual(payload["warehouse_map"]["id"], other_plan.id)
        self.assertEqual(
            session.run_id.stop_ids.sorted("sequence").mapped("physical_location_id").ids,
            expected_route_order,
        )
        self.assertEqual(session.current_task_id.physical_location_id, first)

    def test_map_payload_replaces_shelf_label_with_current_location_name(self):
        shelf = self.shelves["A1"]
        plan = self._make_map(layout=self._layout([
            self._shelf_element("shelf-a1", shelf),
        ]))
        shelf.code = "A1X"

        payload = plan._map_payload()

        self.assertEqual(payload["elements"][0]["label"], "A1X")
