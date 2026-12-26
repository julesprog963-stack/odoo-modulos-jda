# -*- coding: utf-8 -*-

from datetime import timedelta
from uuid import uuid4

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryShelfDetails(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.suffix = uuid4().hex[:8]
        cls.stock_location = cls.env["stock.location"].sudo().create({
            "name": "Ubicación detalle mapa QA %s" % cls.suffix,
            "location_id": cls.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": cls.company.id,
        })
        cls.shelf = cls._make_shelf("A1")
        cls.unmapped_shelf = cls._make_shelf("B2")
        cls.plan = cls._make_map([cls.shelf])
        cls.product = cls.env["product.product"].sudo().create({
            "name": "Producto detalle mapa QA %s" % cls.suffix,
            "type": "product",
            "default_code": "MAP-%s" % cls.suffix.upper(),
        })

        stock_user = cls.env.ref("stock.group_stock_user")
        stock_manager = cls.env.ref("stock.group_stock_manager")
        dashboard_warehouse = cls.env.ref(
            "pos_inventario_inicial.group_inventory_dashboard_warehouse"
        )
        dashboard_admin = cls.env.ref(
            "pos_inventario_inicial.group_inventory_dashboard_admin"
        )
        base_user = cls.env.ref("base.group_user")
        cls.counter = cls._make_user("counter", [stock_user.id])
        cls.manager = cls._make_user("manager", [stock_manager.id])
        cls.viewer = cls._make_user("viewer", [base_user.id])
        cls.warehouse_user = cls._make_user(
            "warehouse", [stock_user.id, dashboard_warehouse.id]
        )
        cls.dashboard_admin = cls._make_user(
            "dashboard-admin", [stock_user.id, dashboard_admin.id]
        )

    @classmethod
    def _make_user(cls, role, group_ids, **values):
        return cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Usuario mapa %s %s" % (role, cls.suffix),
            "login": "inventory-map-%s-%s" % (role, cls.suffix),
            "email": "inventory-map-%s-%s@example.invalid" % (role, cls.suffix),
            "company_id": cls.company.id,
            "company_ids": [(6, 0, [cls.company.id])],
            "groups_id": [(6, 0, group_ids)],
            **values,
        })

    @classmethod
    def _make_shelf(cls, code, stock_location=None, company=None):
        return cls.env["pos.inventory.physical.location"].sudo().create({
            "code": "%s-%s" % (code, cls.suffix.upper()),
            "stock_location_id": (stock_location or cls.stock_location).id,
            "company_id": (company or cls.company).id,
            "active": True,
        })

    @classmethod
    def _make_map(cls, shelves, stock_location=None, company=None, name="Plano QA"):
        return cls.env["pos.inventory.map"].sudo().create({
            "name": "%s %s" % (name, cls.suffix),
            "company_id": (company or cls.company).id,
            "stock_location_id": (stock_location or cls.stock_location).id,
            "layout": {
                "entry": {"x": 25, "y": 25},
                "elements": [
                    {
                        "id": "shelf-%s" % index,
                        "kind": "shelf",
                        "shelf_id": shelf.id,
                        "label": "Anaquel",
                        "x": 100 + index * 150,
                        "y": 100,
                        "w": 120,
                        "h": 50,
                        "side": "top",
                    }
                    for index, shelf in enumerate(shelves)
                ],
            },
        })

    def _make_session(
        self, user, state="closed", started_at=None, ended_at=None,
        company=None, stock_location=None,
    ):
        token = "shelf-details-%s" % uuid4().hex
        now = fields.Datetime.now()
        session = self.env["pos.initial.inventory.session"].sudo().create({
            "company_id": (company or self.company).id,
            "user_id": user.id,
            "zone_name": self.shelf.name,
            "inventory_type": "initial",
            "stock_location_id": (stock_location or self.stock_location).id,
            "state": state,
            "started_at": started_at or now,
            "ended_at": ended_at,
            "access_token": token,
            "initial_pin_authorized": True,
        })
        return session, token

    def _make_task(
        self, session, state="done", started_at=None, ended_at=None, shelf=None,
    ):
        now = fields.Datetime.now()
        return self.env["pos.initial.inventory.task"].sudo().create({
            "session_id": session.id,
            "physical_location_id": (shelf or self.shelf).id,
            "sequence": 1,
            "state": state,
            "started_at": started_at or now,
            "ended_at": ended_at,
        })

    def _make_line(
        self, session, task, product=None, *, state="applied", quantity=1,
        revision=1, active_revision=True, counted_at=None, difference=0,
    ):
        counted_at = counted_at or fields.Datetime.now()
        return self.env["pos.initial.inventory.line"].sudo().create({
            "session_id": session.id,
            "task_id": task.id,
            "product_id": (product or self.product).id,
            "revision": revision,
            "active_revision": active_revision,
            "state": state,
            "physical_quantity": quantity,
            "first_count": quantity,
            "final_quantity": quantity,
            "applied_quantity": quantity,
            "expected_quantity": quantity - difference,
            "difference_quantity": difference,
            "counted_at": counted_at,
            "final_confirmed_at": counted_at,
            "first_counted_by": session.user_id.id,
            "final_confirmed_by": session.user_id.id,
            "applied_at": counted_at if state == "applied" else False,
        })

    def _details(self, user, *, plan=None, shelf=None, session=None, token=False):
        plan = (plan or self.plan).with_user(user).with_context(
            allowed_company_ids=[self.company.id]
        )
        return plan.shelf_details(
            shelf.id if shelf else self.shelf.id,
            session.id if session else False,
            token,
        )

    def _search(self, user, query, plan=None):
        plan = (plan or self.plan).with_user(user).with_context(
            allowed_company_ids=[self.company.id]
        )
        return plan.virtual_store_search(query)

    def test_access_requires_stock_user_and_validates_optional_session(self):
        with self.assertRaises(AccessError):
            self._details(self.viewer)

        manager_payload = self._details(self.manager)
        self.assertEqual(manager_payload["status"], "empty")
        self.assertTrue(manager_payload["manager"])

        session, token = self._make_session(self.counter, state="active")
        task = self._make_task(session, state="done", ended_at=fields.Datetime.now())
        self._make_line(session, task)
        with self.assertRaises(AccessError):
            self._details(self.counter, session=session, token="invalid-token")

        counter_payload = self._details(self.counter, session=session, token=token)
        self.assertEqual(counter_payload["status"], "done")
        self.assertFalse(counter_payload["manager"])
        self.assertIn("quantity", counter_payload["items"][0])
        self.assertNotIn("current_stock", counter_payload["items"][0])
        self.assertNotIn("difference", counter_payload["items"][0])

        public_payload = self._details(self.counter)
        self.assertEqual(public_payload["status"], "done")
        self.assertEqual(public_payload["items"], counter_payload["items"])
        self.assertFalse(public_payload["manager"])
        self.assertNotIn("current_stock", public_payload["items"][0])
        self.assertNotIn("difference", public_payload["items"][0])

        plan = self.plan.with_user(self.counter).with_context(
            allowed_company_ids=[self.company.id]
        )
        with self.assertRaises(AccessError):
            plan.shelf_details(self.shelf.id, 0, False)

    def test_map_company_and_shelf_membership_are_enforced(self):
        session, token = self._make_session(self.counter, state="active")
        with self.assertRaises(AccessError):
            self._details(
                self.counter,
                session=session,
                token=token,
                shelf=self.unmapped_shelf,
            )

        other_company = self.env["res.company"].sudo().create({
            "name": "Compañía mapa QA %s" % uuid4().hex[:8],
        })
        other_stock_location = self.env["stock.location"].sudo().create({
            "name": "Ubicación externa mapa QA %s" % self.suffix,
            "location_id": self.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": other_company.id,
        })
        other_shelf = self._make_shelf(
            "X1", stock_location=other_stock_location, company=other_company
        )
        other_plan = self._make_map(
            [other_shelf], stock_location=other_stock_location, company=other_company
        )
        with self.assertRaises(AccessError):
            self._details(
                self.manager,
                plan=other_plan,
                shelf=other_shelf,
            )

        other_session, other_token = self._make_session(self.counter, state="active")
        other_session.sudo().write({
            "company_id": other_company.id,
            "stock_location_id": other_stock_location.id,
            "zone_name": other_shelf.name,
        })
        with self.assertRaises(AccessError):
            self._details(self.counter, session=other_session, token=other_token)

    def test_open_pending_active_and_incomplete_tasks_hide_shelf_details(self):
        old_time = fields.Datetime.now() - timedelta(days=1)
        old_session, _old_token = self._make_session(
            self.counter, state="closed", started_at=old_time, ended_at=old_time
        )
        old_task = self._make_task(old_session, state="done", ended_at=old_time)
        self._make_line(old_session, old_task, quantity=7, counted_at=old_time)

        cases = [
            (session_state, task_state)
            for session_state in ("active", "paused")
            for task_state in ("pending", "active", "incomplete")
        ]
        for session_state, task_state in cases:
            with self.subTest(session_state=session_state, task_state=task_state):
                session, token = self._make_session(self.counter, state=session_state)
                task = self._make_task(session, state=task_state)
                self._make_line(session, task, state="recount", quantity=99)

                payload = self._details(
                    self.counter, session=session, token=token
                )

                self.assertEqual(payload["status"], "counting")
                self.assertEqual(payload["items"], [])
                self.assertEqual(payload["incidents"], [])
                self.assertNotIn("counted_by", payload)
                self.assertNotIn("counted_at", payload)

                public_payload = self._details(self.counter)
                self.assertEqual(public_payload["status"], "counting")
                self.assertEqual(public_payload["items"], [])
                self.assertEqual(public_payload["incidents"], [])
                self.assertNotIn("counted_by", public_payload)
                self.assertNotIn("counted_at", public_payload)
                session.sudo().write({
                    "state": "closed",
                    "ended_at": fields.Datetime.now(),
                })
                task.sudo().write({
                    "state": "done",
                    "ended_at": fields.Datetime.now(),
                })

    def test_latest_done_task_and_active_revision_are_selected(self):
        now = fields.Datetime.now()
        earlier = now - timedelta(days=2)
        latest = now - timedelta(days=1)
        old_session, _old_token = self._make_session(
            self.counter, started_at=earlier, ended_at=earlier
        )
        old_task = self._make_task(old_session, state="done", ended_at=earlier)
        self._make_line(old_session, old_task, quantity=7, counted_at=earlier)

        latest_session, _latest_token = self._make_session(
            self.warehouse_user, started_at=latest, ended_at=latest
        )
        latest_task = self._make_task(latest_session, state="done", ended_at=latest)
        self._make_line(
            latest_session,
            latest_task,
            quantity=8,
            revision=1,
            active_revision=False,
            counted_at=latest,
        )
        current_line = self._make_line(
            latest_session,
            latest_task,
            quantity=12,
            revision=2,
            active_revision=True,
            counted_at=latest + timedelta(minutes=1),
            difference=3,
        )
        review_product = self.env["product.product"].sudo().create({
            "name": "Producto revisión mapa QA %s" % self.suffix,
            "type": "product",
            "default_code": "MAP-REVIEW-%s" % self.suffix.upper(),
        })
        self._make_line(
            latest_session,
            latest_task,
            product=review_product,
            state="review",
            quantity=3,
            counted_at=latest + timedelta(minutes=2),
        )
        for state in ("draft", "recount", "final"):
            product = self.env["product.product"].sudo().create({
                "name": "Producto %s mapa QA %s" % (state, self.suffix),
                "type": "product",
                "default_code": "MAP-%s-%s" % (state.upper(), self.suffix.upper()),
            })
            self._make_line(
                latest_session,
                latest_task,
                product=product,
                state=state,
                quantity=100,
                counted_at=latest + timedelta(minutes=3),
            )

        payload = self._details(self.manager)

        self.assertEqual(payload["status"], "done")
        self.assertEqual(payload["counted_at"], fields.Datetime.to_string(latest))
        self.assertEqual(payload["counted_by"], self.warehouse_user.name)
        self.assertEqual(payload["session"], latest_session.name)
        self.assertEqual(
            {(item["sku"], item["quantity"], item["state"]) for item in payload["items"]},
            {
                (self.product.default_code, 12, "applied"),
                (review_product.default_code, 3, "review"),
            },
        )
        current_item = next(item for item in payload["items"] if item["id"] == current_line.id)
        self.assertEqual(current_item["date"], fields.Datetime.to_string(current_line.final_confirmed_at))
        self.assertIn("current_stock", current_item)
        self.assertEqual(current_item["difference"], 3)

    def test_incidents_require_dashboard_group_and_respect_warehouse_visibility(self):
        session, token = self._make_session(self.warehouse_user, state="active")
        task = self._make_task(session, state="done", ended_at=fields.Datetime.now())
        line = self._make_line(session, task)
        visible_type = self.env.ref("pos_inventario_inicial.incident_type_wrong_price")
        hidden_type = self.env.ref("pos_inventario_inicial.incident_type_duplicate")
        incident_model = self.env["pos.inventory.incident"].sudo()
        incident_model.create([
            {
                "name": "Incidencia visible %s %s" % (index, self.suffix),
                "type_id": visible_type.id,
                "company_id": self.company.id,
                "source_key": "map-visible-%s-%s" % (self.suffix, index),
                "session_id": session.id,
                "line_id": line.id,
            }
            for index in range(201)
        ])
        incident_model.create({
            "name": "Incidencia oculta %s" % self.suffix,
            "type_id": hidden_type.id,
            "company_id": self.company.id,
            "source_key": "map-hidden-%s" % self.suffix,
            "session_id": session.id,
            "line_id": line.id,
        })

        counter_payload = self._details(
            self.counter,
            session=session,
            token=token,
        )
        warehouse_payload = self._details(
            self.warehouse_user,
            session=session,
            token=token,
        )
        admin_payload = self._details(
            self.dashboard_admin,
            session=session,
            token=token,
        )

        self.assertEqual(counter_payload["incidents"], [])
        self.assertEqual(len(warehouse_payload["incidents"]), 201)
        self.assertTrue(
            all(item["type"] == visible_type.name for item in warehouse_payload["incidents"])
        )
        self.assertEqual(len(admin_payload["incidents"]), 202)
        self.assertIn(hidden_type.name, {item["type"] for item in admin_payload["incidents"]})

    def test_reading_details_does_not_change_session_count_or_stock(self):
        session, _token = self._make_session(self.counter, state="closed")
        task = self._make_task(session, state="done", ended_at=fields.Datetime.now())
        line = self._make_line(session, task, quantity=6, difference=2)
        self.env["stock.quant"].sudo()._update_available_quantity(
            self.product, self.stock_location, 11
        )
        before_stock = self.product.with_context(
            location=self.stock_location.id
        ).qty_available
        before_count = (session.state, task.state, line.state, line.final_quantity)

        payload = self._details(self.manager)

        after_stock = self.product.with_context(
            location=self.stock_location.id
        ).qty_available
        self.assertEqual(payload["items"][0]["current_stock"], before_stock)
        self.assertEqual(after_stock, before_stock)
        self.assertEqual((session.state, task.state, line.state, line.final_quantity), before_count)

    def test_virtual_store_search_requires_inventory_group_and_two_characters(self):
        with self.assertRaises(AccessError):
            self._search(self.viewer, self.product.default_code)

        result = self._search(self.counter, "M")
        self.assertEqual(result, {"items": [], "truncated": False})

    def test_virtual_store_search_uses_latest_finished_revision_and_safe_fields(self):
        now = fields.Datetime.now()
        earlier = now - timedelta(days=2)
        latest = now - timedelta(days=1)
        self.product.sudo().write({"barcode": "MAPBAR-%s" % self.suffix.upper()})

        old_session, _old_token = self._make_session(
            self.counter, started_at=earlier, ended_at=earlier
        )
        old_task = self._make_task(old_session, state="done", ended_at=earlier)
        self._make_line(old_session, old_task, quantity=7, counted_at=earlier)

        latest_session, _latest_token = self._make_session(
            self.counter, started_at=latest, ended_at=latest
        )
        latest_task = self._make_task(latest_session, state="done", ended_at=latest)
        self._make_line(
            latest_session,
            latest_task,
            quantity=9,
            revision=1,
            active_revision=False,
            counted_at=latest,
        )
        current_line = self._make_line(
            latest_session,
            latest_task,
            quantity=12,
            revision=2,
            active_revision=True,
            counted_at=latest + timedelta(minutes=1),
            difference=3,
        )
        review_product = self.env["product.product"].sudo().create({
            "name": "Producto revisión tienda QA %s" % self.suffix,
            "type": "product",
            "default_code": "MAP-REVIEW-%s" % self.suffix.upper(),
        })
        review_line = self._make_line(
            latest_session,
            latest_task,
            product=review_product,
            state="review",
            quantity=3,
            counted_at=latest + timedelta(minutes=2),
        )
        for state in ("draft", "recount", "final", "confirmed"):
            product = self.env["product.product"].sudo().create({
                "name": "Producto %s tienda QA %s" % (state, self.suffix),
                "type": "product",
                "default_code": "MAP-%s-%s" % (state.upper(), self.suffix.upper()),
            })
            self._make_line(
                latest_session,
                latest_task,
                product=product,
                state=state,
                quantity=100,
                counted_at=latest + timedelta(minutes=3),
            )

        result = self._search(self.counter, self.product.default_code)
        self.assertFalse(result["truncated"])
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertTrue({
            "product_id", "name", "sku", "quantity", "unit", "shelf_id", "shelf", "date", "has_image"
        }.issubset(item))
        self.assertEqual(item["product_id"], self.product.id)
        self.assertEqual(item["quantity"], 12)
        self.assertEqual(item["shelf_id"], self.shelf.id)
        self.assertEqual(item["shelf"], self.shelf.name)
        self.assertEqual(item["date"], fields.Datetime.to_string(
            current_line.final_confirmed_at or current_line.counted_at
        ))
        self.assertIsInstance(item["has_image"], bool)
        self.assertTrue({
            "expected", "expected_quantity", "expected_stock", "current_stock",
            "difference", "difference_quantity", "movement_delta", "applied_quantity",
        }.isdisjoint(item))

        for query in (self.product.name, self.product.barcode):
            match = self._search(self.counter, query)
            self.assertEqual([row["product_id"] for row in match["items"]], [self.product.id])
        review_result = self._search(self.counter, review_product.default_code)
        self.assertEqual([row["product_id"] for row in review_result["items"]], [review_product.id])
        self.assertEqual(review_result["items"][0]["quantity"], review_line.final_quantity)

        manager_result = self._search(self.manager, self.product.default_code)
        self.assertEqual(manager_result["items"], result["items"])
        self.assertTrue({
            "expected", "expected_quantity", "expected_stock", "current_stock",
            "difference", "difference_quantity", "movement_delta", "applied_quantity",
        }.isdisjoint(manager_result["items"][0]))

    def test_virtual_store_search_hides_shelves_with_open_tasks_for_non_managers(self):
        now = fields.Datetime.now()
        completed_session, _completed_token = self._make_session(
            self.counter, state="closed", started_at=now, ended_at=now
        )
        completed_task = self._make_task(completed_session, state="done", ended_at=now)
        self._make_line(completed_session, completed_task, quantity=6, counted_at=now)

        open_session, _open_token = self._make_session(self.counter, state="active")
        open_task = self._make_task(open_session, state="pending")
        for session_state in ("active", "paused"):
            for task_state in ("pending", "active", "incomplete"):
                with self.subTest(session_state=session_state, task_state=task_state):
                    open_session.sudo().write({"state": session_state})
                    open_task.sudo().write({"state": task_state})
                    public_result = self._search(self.counter, self.product.default_code)
                    self.assertEqual(public_result["items"], [])
                    self.assertFalse(public_result["truncated"])

                    manager_result = self._search(self.manager, self.product.default_code)
                    self.assertEqual(
                        [item["product_id"] for item in manager_result["items"]],
                        [self.product.id],
                    )

    def test_virtual_store_search_is_limited_to_mapped_company_location(self):
        now = fields.Datetime.now()
        unmapped_product = self.env["product.product"].sudo().create({
            "name": "Producto anaquel fuera de plano QA %s" % self.suffix,
            "type": "product",
            "default_code": "MAP-UNMAPPED-%s" % self.suffix.upper(),
        })
        unmapped_session, _token = self._make_session(
            self.counter, started_at=now, ended_at=now
        )
        unmapped_task = self._make_task(
            unmapped_session, state="done", ended_at=now, shelf=self.unmapped_shelf
        )
        self._make_line(
            unmapped_session, unmapped_task, product=unmapped_product, quantity=5, counted_at=now
        )

        other_company = self.env["res.company"].sudo().create({
            "name": "Compañía tienda QA %s" % self.suffix,
        })
        other_stock_location = self.env["stock.location"].sudo().create({
            "name": "Ubicación tienda QA %s" % self.suffix,
            "location_id": self.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": other_company.id,
        })
        other_shelf = self._make_shelf(
            "X1", stock_location=other_stock_location, company=other_company
        )
        self._make_map(
            [other_shelf], stock_location=other_stock_location, company=other_company
        )
        other_product = self.env["product.product"].sudo().create({
            "name": "Producto otra compañía QA %s" % self.suffix,
            "type": "product",
            "default_code": "MAP-OTHER-COMPANY-%s" % self.suffix.upper(),
        })
        other_session, _other_token = self._make_session(
            self.counter,
            started_at=now,
            ended_at=now,
            company=other_company,
            stock_location=other_stock_location,
        )
        other_task = self._make_task(
            other_session, state="done", ended_at=now, shelf=other_shelf
        )
        self._make_line(
            other_session, other_task, product=other_product, quantity=4, counted_at=now
        )

        self.assertEqual(
            self._search(self.counter, unmapped_product.default_code),
            {"items": [], "truncated": False},
        )
        self.assertEqual(
            self._search(self.counter, other_product.default_code),
            {"items": [], "truncated": False},
        )

    def test_virtual_store_search_caps_results_and_reports_truncation(self):
        now = fields.Datetime.now()
        session, _token = self._make_session(self.counter, started_at=now, ended_at=now)
        task = self._make_task(session, state="done", ended_at=now)
        products = self.env["product.product"].sudo().create([
            {
                "name": "Producto límite tienda QA %s %s" % (self.suffix, index),
                "type": "product",
                "default_code": "MAP-CAP-%s-%02d" % (self.suffix.upper(), index),
            }
            for index in range(51)
        ])
        for product in products:
            self._make_line(session, task, product=product, quantity=2, counted_at=now)

        result = self._search(self.counter, "MAP-CAP-%s" % self.suffix.upper())
        self.assertEqual(len(result["items"]), 50)
        self.assertTrue(result["truncated"])
        self.assertTrue(all("current_stock" not in item and "difference" not in item
                            for item in result["items"]))
