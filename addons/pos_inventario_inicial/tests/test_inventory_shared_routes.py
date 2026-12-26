# -*- coding: utf-8 -*-

from uuid import uuid4

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventorySharedRoutes(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        suffix = uuid4().hex[:8]
        cls.stock_location = cls.env["stock.location"].sudo().create({
            "name": "Bodega vueltas QA %s" % suffix,
            "location_id": cls.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": cls.company.id,
        })
        cls.company.sudo().inventory_initial_pin_enabled = False
        cls.shelves = {
            code: cls.env["pos.inventory.physical.location"].sudo().create({
                "code": code,
                "stock_location_id": cls.stock_location.id,
                "company_id": cls.company.id,
            })
            for code in ("A1", "B2", "C3", "D4")
        }
        pin_base = int(suffix[:4], 16) % 7000 + 1000
        cls.counters = {}
        cls.pins = {}
        for index in range(1, 4):
            pin = str(pin_base + index)
            user = cls.env["res.users"].with_context(no_reset_password=True).create({
                "name": "Inventarista compartido %s %s" % (index, suffix),
                "login": "inventory-shared-%s-%s" % (index, suffix),
                "email": "inventory-shared-%s@example.invalid" % index,
                "groups_id": [(6, 0, [cls.env.ref("stock.group_stock_user").id])],
                "inventory_count_pin": pin,
            })
            cls.counters[index] = user
            cls.pins[index] = pin
        cls.cyclic_pin = "482916"

    def _route(self, codes, name=None):
        return self._route_with_locations([self.shelves[code] for code in codes], name=name)

    def _route_with_locations(self, locations, name=None):
        return self.env["pos.inventory.route"].sudo().create({
            "name": name or "Ruta compartida QA %s" % uuid4().hex[:8],
            "company_id": self.company.id,
            "stock_location_id": self.stock_location.id,
            "line_ids": [
                (0, 0, {
                    "sequence": sequence,
                    "physical_location_id": location.id,
                })
                for sequence, location in enumerate(locations, start=1)
            ],
        })

    def _new_shelf(self, code):
        return self.env["pos.inventory.physical.location"].sudo().create({
            "code": code,
            "stock_location_id": self.stock_location.id,
            "company_id": self.company.id,
        })

    def _start(self, user_index, route, inventory_type="initial"):
        kwargs = {}
        if inventory_type == "cyclic":
            kwargs["cyclic_pin"] = self.cyclic_pin
        result = self.env["pos.initial.inventory.session"].start_from_inventory(
            self.pins[user_index],
            False,
            inventory_type,
            self.stock_location.id,
            False,
            False,
            route_id=route.id,
            **kwargs,
        )
        return self.env["pos.initial.inventory.session"].browse(result["id"]), result["token"]

    def _product(self, shelf, name="Producto esperado QA"):
        product = self.env["product.product"].create({
            "name": "%s %s" % (name, uuid4().hex[:8]),
            "type": "product",
            "default_code": "SHARED-%s" % uuid4().hex[:8].upper(),
        })
        self.env["pos.inventory.product.location"].create({
            "product_id": product.id,
            "physical_location_id": shelf.id,
        })
        return product

    def test_shared_run_snapshots_route_and_assigns_only_unreserved_stops(self):
        route = self._route(("A1", "B2", "C3"))
        first, first_token = self._start(1, route)
        second, second_token = self._start(2, route)

        self.assertEqual(first.run_id, second.run_id)
        self.assertEqual(
            first.run_id.stop_ids.sorted("sequence").mapped("physical_location_id").ids,
            [self.shelves[code].id for code in ("A1", "B2", "C3")],
        )
        self.assertEqual(first.task_ids.mapped("physical_location_id"), self.shelves["A1"])
        self.assertEqual(second.task_ids.mapped("physical_location_id"), self.shelves["B2"])
        self.assertEqual(first.task_count, 3)
        self.assertEqual(second.completed_task_count, 0)

        first_status = first.get_shared_status(first_token)
        second_status = second.get_shared_status(second_token)
        self.assertEqual(first_status["occupied_locations"][0]["physical_location_id"], self.shelves["B2"].id)
        self.assertEqual(second_status["occupied_locations"][0]["physical_location_id"], self.shelves["A1"].id)
        self.assertEqual(second_status["occupied_locations"][0]["user_name"], self.counters[1].name)
        self.assertIn("Estás en A1", first_status["allocation_notice"])

    def test_distinct_routes_never_assign_the_same_active_shelf(self):
        first_route = self._route(("A1", "B2"))
        second_route = self._route(("A1", "C3"))
        first, _first_token = self._start(1, first_route)
        second, _second_token = self._start(2, second_route)

        self.assertNotEqual(first.run_id, second.run_id)
        self.assertEqual(first.current_task_id.physical_location_id, self.shelves["A1"])
        self.assertEqual(second.current_task_id.physical_location_id, self.shelves["C3"])
        active_a1 = self.env["pos.inventory.route.stop"].sudo().search_count([
            ("physical_location_id", "=", self.shelves["A1"].id), ("state", "=", "active"),
        ])
        self.assertEqual(active_a1, 1)

    def test_expected_unscanned_shelf_stays_reserved_until_resolution(self):
        route = self._route(("A1", "B2"))
        first, first_token = self._start(1, route)
        second, _second_token = self._start(2, route)
        self._product(self.shelves["A1"])
        first_task = first.current_task_id

        result = first.finish_current_task(first_token, expected_task_id=first_task.id)
        self.assertTrue(result["needs_resolution"])
        self.assertEqual(first.current_task_id, first_task)
        self.assertEqual(first_task.run_stop_id.state, "active")
        self.assertEqual(second.current_task_id.physical_location_id, self.shelves["B2"])

        missing = result["missing"][0]
        self.env["pos.initial.inventory.missing"].resolve_missing(
            first.id, first_token, missing["id"], "not_present",
            "shared-missing-%s" % uuid4().hex, "No está físicamente", False,
        )
        result = first.finish_current_task(first_token, expected_task_id=first_task.id)
        self.assertFalse(result["needs_resolution"])
        self.assertEqual(first_task.run_stop_id.state, "done")
        self.assertEqual(first.completed_task_count, 1)
        self.assertEqual(second.current_task_id.run_stop_id.state, "active")

    def test_interleaved_workers_skip_done_and_active_stops_in_shared_progress(self):
        route = self._route(("A1", "B2", "C3", "D4"))
        first, first_token = self._start(1, route)
        second, second_token = self._start(2, route)
        first_task = first.current_task_id
        second_task = second.current_task_id
        self.assertEqual(first_task.physical_location_id, self.shelves["A1"])
        self.assertEqual(second_task.physical_location_id, self.shelves["B2"])

        second.finish_current_task(second_token, expected_task_id=second_task.id)
        self.assertEqual(second.current_task_id.physical_location_id, self.shelves["C3"])
        self.assertEqual(first.completed_task_count, 1)
        self.assertEqual(first.task_count, 4)

        first.finish_current_task(first_token, expected_task_id=first_task.id)
        self.assertEqual(first.current_task_id.physical_location_id, self.shelves["D4"])
        self.assertEqual(first.completed_task_count, 2)
        self.assertEqual(second.completed_task_count, 2)
        self.assertEqual(
            first.run_id.stop_ids.sorted("sequence").mapped("state"),
            ["done", "done", "active", "active"],
        )

    def test_incomplete_cyclic_capture_does_not_release_stop(self):
        self.company.sudo().write({
            "inventory_cyclic_pin_enabled": True,
            "inventory_cyclic_pin_hash": self.env["res.users"]._crypt_context().hash(self.cyclic_pin),
        })
        route = self._route(("A1", "B2"))
        first, first_token = self._start(1, route, "cyclic")
        second, _second_token = self._start(2, route, "cyclic")
        product = self._product(self.shelves["A1"], "Reconteo compartido")
        first_task = first.current_task_id

        first_line = self.env["pos.initial.inventory.line"].capture_from_inventory(
            first.id, first_token, {
                "task_id": first_task.id,
                "product_id": product.id,
                "request_key": "shared-recount-%s" % uuid4().hex,
                "bodega": 1,
                "mostrador": 0,
            },
        )
        self.assertEqual(first_line["state"], "recount")
        with self.assertRaises(UserError):
            first.finish_current_task(first_token, expected_task_id=first_task.id)
        self.assertEqual(first_task.run_stop_id.state, "active")
        self.assertEqual(second.current_task_id.physical_location_id, self.shelves["B2"])

        confirmed = self.env["pos.initial.inventory.line"].capture_from_inventory(
            first.id, first_token, {
                "task_id": first_task.id,
                "product_id": product.id,
                "request_key": "shared-recount-confirm-%s" % uuid4().hex,
                "bodega": 1,
                "mostrador": 0,
            },
        )
        self.assertEqual(confirmed["state"], "applied")
        result = first.finish_current_task(first_token, expected_task_id=first_task.id)
        self.assertFalse(result["needs_resolution"])
        self.assertEqual(first_task.run_stop_id.state, "done")

    def test_pause_and_incomplete_close_preserve_reservation_and_resume_rotates_token(self):
        route = self._route(("A1", "B2", "C3"))
        first, old_token = self._start(1, route)
        first_task = first.current_task_id

        first.pause_session(old_token)
        self.assertEqual(first_task.run_stop_id.state, "active")
        second, _second_token = self._start(2, route)
        self.assertEqual(second.current_task_id.physical_location_id, self.shelves["B2"])
        first.resume_session(old_token)
        self.assertEqual(first.current_task_id, first_task)

        closed = first.close_session(old_token)
        self.assertEqual(closed["state"], "incomplete")
        self.assertEqual(first_task.state, "incomplete")
        self.assertEqual(first_task.run_stop_id.state, "active")
        with self.assertRaises(UserError):
            self._start(1, self._route(("D4",)))

        resumed = self.env["pos.initial.inventory.session"].resume_with_pin(self.pins[1])
        self.assertNotEqual(resumed["token"], old_token)
        self.assertEqual(resumed["current_task"]["physical_location_id"], self.shelves["A1"].id)
        with self.assertRaises(AccessError):
            first.get_shared_status(old_token)
        self.assertEqual(first.get_shared_status(resumed["token"])["current_task"]["id"], first_task.id)

    def test_waiting_session_can_close_and_switch_route_without_releasing_other_reservation(self):
        first_route = self._route(("A1",))
        first, _first_token = self._start(1, first_route)
        waiting, waiting_token = self._start(2, first_route)
        self.assertFalse(waiting.current_task_id)
        self.assertFalse(waiting._payload()["route_complete"])
        self.assertIn("No hay anaqueles disponibles", waiting._payload()["allocation_notice"])
        self.assertEqual(waiting._payload()["occupied_locations"][0]["user_name"], self.counters[1].name)

        self.assertEqual(waiting.close_session(waiting_token)["state"], "closed")
        second_route = self._route(("D4",))
        switched, _switched_token = self._start(2, second_route)
        self.assertEqual(switched.route_id, second_route)
        self.assertEqual(switched.current_task_id.physical_location_id, self.shelves["D4"])
        self.assertEqual(first.current_task_id.physical_location_id, self.shelves["A1"])

    def test_previous_shelf_uses_employee_history_and_keeps_both_reservations(self):
        extra_shelves = [self._new_shelf("E5"), self._new_shelf("F6")]
        locations = [self.shelves[code] for code in ("A1", "B2", "C3", "D4")] + extra_shelves
        route = self._route_with_locations(locations)
        first, first_token = self._start(1, route)
        second, second_token = self._start(2, route)

        first_a1 = first.current_task_id
        second_b2 = second.current_task_id
        self.assertEqual(first_a1.physical_location_id, self.shelves["A1"])
        self.assertEqual(second_b2.physical_location_id, self.shelves["B2"])
        first.finish_current_task(first_token, expected_task_id=first_a1.id)
        second.finish_current_task(second_token, expected_task_id=second_b2.id)
        self.assertEqual(first.current_task_id.physical_location_id, self.shelves["C3"])
        self.assertEqual(second.current_task_id.physical_location_id, self.shelves["D4"])
        first_c3 = first.current_task_id
        self.assertEqual(first.task_ids.sorted("id").mapped("physical_location_id"),
                         self.shelves["A1"] | self.shelves["C3"])

        returned = first.return_to_previous_task(
            first_token,
            expected_task_id=first.current_task_id.id,
            expected_previous_id=first_a1.id,
        )
        self.assertEqual(returned["current_task"]["id"], first_a1.id)
        self.assertEqual(returned["reserved_task"]["id"], first_c3.id)
        self.assertEqual(first.correction_task_id, first_a1)
        self.assertEqual(first_a1.run_stop_id.state, "active")
        self.assertEqual(first_c3.run_stop_id.state, "active")

        # A third worker must skip the correction shelf and the employee's
        # reserved return shelf while claiming and advancing through the run.
        third, third_token = self._start(3, route)
        self.assertEqual(third.current_task_id.physical_location_id, extra_shelves[0])
        third_task = third.current_task_id
        third.finish_current_task(third_token, expected_task_id=third_task.id)
        self.assertEqual(third.current_task_id.physical_location_id, extra_shelves[1])
        self.assertEqual(first_a1.run_stop_id.state, "active")
        self.assertEqual(first_c3.run_stop_id.state, "active")
        self.assertEqual(second.current_task_id.run_stop_id.state, "active")

        corrected = first.finish_current_task(first_token, expected_task_id=first_a1.id)
        self.assertEqual(corrected["session"]["current_task"]["id"], first_c3.id)
        self.assertEqual(first.current_task_id.physical_location_id, self.shelves["C3"])
        self.assertEqual(first.correction_task_id, self.env["pos.initial.inventory.task"])
        self.assertEqual(first.current_task_id.run_stop_id.state, "active")
        self.assertEqual(first_a1.run_stop_id.state, "done")

    def test_return_to_previous_rejects_stale_targets_and_is_idempotent(self):
        route = self._route(("A1", "B2", "C3"))
        session, token = self._start(1, route)
        previous = session.current_task_id
        session.finish_current_task(token, expected_task_id=previous.id)
        current = session.current_task_id
        self.assertEqual(current.physical_location_id, self.shelves["B2"])

        with self.assertRaises(UserError):
            session.return_to_previous_task(
                token, expected_task_id=previous.id, expected_previous_id=previous.id
            )
        with self.assertRaises(UserError):
            session.return_to_previous_task(
                token, expected_task_id=current.id, expected_previous_id=current.id
            )
        with self.assertRaises(AccessError):
            session.return_to_previous_task(
                "token-obsoleto", expected_task_id=current.id, expected_previous_id=previous.id
            )

        returned = session.return_to_previous_task(
            token, expected_task_id=current.id, expected_previous_id=previous.id
        )
        retry = session.return_to_previous_task(
            token, expected_task_id=current.id, expected_previous_id=previous.id
        )
        self.assertEqual(returned["current_task"]["id"], previous.id)
        self.assertEqual(retry["current_task"]["id"], previous.id)
        self.assertEqual(len(session.event_ids.filtered(lambda event: event.event_type == "task_return")), 1)

        session.finish_current_task(token, expected_task_id=previous.id)
        duplicate_finish = session.finish_current_task(token, expected_task_id=previous.id)
        self.assertTrue(duplicate_finish["already_finished"])
        self.assertEqual(session.current_task_id, current)
        self.assertEqual(current.run_stop_id.state, "active")
        self.assertEqual(previous.run_stop_id.state, "done")

    def test_correction_reservation_survives_pause_and_incomplete_resume(self):
        route = self._route(("A1", "B2", "C3"))
        session, old_token = self._start(1, route)
        previous = session.current_task_id
        session.finish_current_task(old_token, expected_task_id=previous.id)
        reserved = session.current_task_id
        session.return_to_previous_task(
            old_token, expected_task_id=reserved.id, expected_previous_id=previous.id
        )

        session.pause_session(old_token)
        self.assertEqual(previous.run_stop_id.state, "active")
        self.assertEqual(reserved.run_stop_id.state, "active")
        session.resume_session(old_token)
        self.assertEqual(session.current_task_id, previous)
        self.assertEqual(session._payload()["reserved_task"]["id"], reserved.id)

        closed = session.close_session(old_token)
        self.assertEqual(closed["state"], "incomplete")
        self.assertEqual(previous.state, "incomplete")
        self.assertEqual(previous.run_stop_id.state, "active")
        self.assertEqual(reserved.run_stop_id.state, "active")
        resumed = self.env["pos.initial.inventory.session"].resume_with_pin(self.pins[1])
        self.assertNotEqual(resumed["token"], old_token)
        self.assertEqual(resumed["current_task"]["id"], previous.id)
        self.assertEqual(resumed["reserved_task"]["id"], reserved.id)
        with self.assertRaises(AccessError):
            session.get_shared_status(old_token)

        session.finish_current_task(resumed["token"], expected_task_id=previous.id)
        self.assertEqual(session.current_task_id, reserved)
        self.assertEqual(reserved.run_stop_id.state, "active")

    def test_return_is_blocked_by_another_route_reservation(self):
        first_route = self._route(("A1", "B2"))
        first, first_token = self._start(1, first_route)
        previous = first.current_task_id
        first.finish_current_task(first_token, expected_task_id=previous.id)

        other_route = self._route(("A1", "C3"))
        other, _other_token = self._start(2, other_route)
        self.assertEqual(other.current_task_id.physical_location_id, self.shelves["A1"])
        with self.assertRaises(UserError):
            first.return_to_previous_task(
                first_token,
                expected_task_id=first.current_task_id.id,
                expected_previous_id=previous.id,
            )
        self.assertFalse(first.correction_task_id)
        self.assertEqual(previous.run_stop_id.state, "done")

    def test_return_is_blocked_after_a_newer_round_starts(self):
        route = self._route(("A1", "B2"))
        old_round, old_token = self._start(1, route)
        old_first = old_round.current_task_id
        old_round.finish_current_task(old_token, expected_task_id=old_first.id)
        old_second = old_round.current_task_id
        old_round.finish_current_task(old_token, expected_task_id=old_second.id)
        self.assertEqual(old_round.run_id.state, "done")
        # A completed shared run can start a new round. Its old session must
        # not reopen a shelf from that earlier round after the new round starts.
        new_round, _new_token = self._start(2, route)
        self.assertNotEqual(old_round.run_id, new_round.run_id)
        with self.assertRaises(UserError):
            old_round.return_to_previous_task(
                old_token, expected_task_id=False, expected_previous_id=old_second.id
            )
        self.assertFalse(old_round.correction_task_id)
        self.assertEqual(old_second.run_stop_id.state, "done")

    def test_correction_of_applied_count_creates_revision_without_adding_stock_twice(self):
        route = self._route(("A1", "B2"))
        session, token = self._start(1, route)
        product = self._product(self.shelves["A1"], "Conteo corregible QA")
        original_task = session.current_task_id
        model = self.env["pos.initial.inventory.line"]
        first = model.capture_from_inventory(session.id, token, {
            "task_id": original_task.id,
            "product_id": product.id,
            "request_key": "history-original-%s" % uuid4().hex,
            "bodega": 6,
            "mostrador": 0,
        })
        self.assertEqual(first["state"], "applied")
        self.assertEqual(first["applied_quantity"], 6)
        self.assertEqual(model._expected_quantity(session, product), 6)

        session.finish_current_task(token, expected_task_id=original_task.id)
        reserved_task = session.current_task_id
        session.return_to_previous_task(
            token, expected_task_id=reserved_task.id, expected_previous_id=original_task.id
        )
        corrected = model.capture_from_inventory(session.id, token, {
            "task_id": original_task.id,
            "product_id": product.id,
            "request_key": "history-replace-%s" % uuid4().hex,
            "bodega": 4,
            "mostrador": 0,
            "correction_mode": "replace",
        })

        original_line = model.browse(first["id"])
        corrected_line = model.browse(corrected["id"])
        self.assertEqual(corrected["revision"], 2)
        self.assertEqual(corrected["state"], "applied")
        self.assertEqual(corrected["applied_quantity"], 4)
        self.assertEqual(corrected_line.correction_of_id, original_line)
        self.assertEqual(corrected_line.task_id, original_task)
        self.assertFalse(original_line.active_revision)
        self.assertEqual(original_line.state, "applied")
        self.assertEqual(model._expected_quantity(session, product), 4)

        session.finish_current_task(token, expected_task_id=original_task.id)
        self.assertEqual(session.current_task_id, reserved_task)
        self.assertEqual(reserved_task.run_stop_id.state, "active")

    def test_stale_finish_is_a_noop_and_last_stop_completes_run_before_new_round(self):
        route = self._route(("A1", "B2", "C3"))
        first, first_token = self._start(1, route)
        second, second_token = self._start(2, route)
        third, third_token = self._start(3, route)
        first_task = first.current_task_id
        second_task = second.current_task_id
        third_task = third.current_task_id

        result = first.finish_current_task(first_token, expected_task_id=first_task.id)
        self.assertFalse(result["needs_resolution"])
        self.assertTrue(result["session"]["current_task"] is False)
        duplicate = first.finish_current_task(first_token, expected_task_id=first_task.id)
        self.assertTrue(duplicate["already_finished"])
        self.assertEqual(duplicate["session"]["current_task"], False)
        self.assertEqual(second.current_task_id, second_task)
        self.assertEqual(third.current_task_id, third_task)

        second.finish_current_task(second_token, expected_task_id=second_task.id)
        third.finish_current_task(third_token, expected_task_id=third_task.id)
        old_run = first.run_id
        self.assertEqual(old_run.state, "done")
        self.assertEqual(first.close_session(first_token)["state"], "closed")
        self.assertEqual(second.close_session(second_token)["state"], "closed")
        self.assertEqual(third.close_session(third_token)["state"], "closed")

        new_round, _new_token = self._start(1, route)
        self.assertNotEqual(new_round.run_id, old_run)
        self.assertEqual(new_round.current_task_id.physical_location_id, self.shelves["A1"])
        self.assertEqual(new_round.run_id.state, "active")

    def test_claim_rejects_archived_or_out_of_scope_snapshot_stop(self):
        route = self._route(("A1",))
        _first, _first_token = self._start(1, route)
        waiting, token = self._start(2, route)

        archived = self.env["pos.inventory.physical.location"].sudo().create({
            "code": "Z9",
            "stock_location_id": self.stock_location.id,
            "company_id": self.company.id,
            "active": False,
        })
        archived_stop = self.env["pos.inventory.route.stop"].sudo().create({
            "run_id": waiting.run_id.id,
            "physical_location_id": archived.id,
            "sequence": 2,
        })
        with self.assertRaises(UserError):
            waiting.claim_next_location(token)
        archived_stop.write({"state": "done"})

        foreign_company = self.env["res.company"].sudo().create({
            "name": "Compañía stop QA %s" % uuid4().hex[:8],
        })
        foreign_stock = self.env["stock.location"].sudo().create({
            "name": "Bodega externa QA %s" % uuid4().hex[:8],
            "location_id": self.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": foreign_company.id,
        })
        foreign_shelf = self.env["pos.inventory.physical.location"].sudo().create({
            "code": "Z9",
            "stock_location_id": foreign_stock.id,
            "company_id": foreign_company.id,
        })
        # Simulate a stale/corrupted stop snapshot that is outside this run's scope.
        self.env["pos.inventory.route.stop"].sudo().create({
            "run_id": waiting.run_id.id,
            "physical_location_id": foreign_shelf.id,
            "sequence": 3,
        })
        with self.assertRaises(UserError):
            waiting.claim_next_location(token)
