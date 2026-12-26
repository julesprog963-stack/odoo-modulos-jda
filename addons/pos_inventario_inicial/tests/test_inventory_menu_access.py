# -*- coding: utf-8 -*-

from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryMenuAccess(TransactionCase):
    """Menu visibility is role-specific, including the nested stock route."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.warehouse_group = cls.env.ref(
            "pos_inventario_inicial.group_inventory_dashboard_warehouse"
        )
        cls.dashboard_admin_group = cls.env.ref(
            "pos_inventario_inicial.group_inventory_dashboard_admin"
        )
        cls.stock_user_group = cls.env.ref("stock.group_stock_user")
        cls.system_group = cls.env.ref("base.group_system")

        warehouse_groups = [cls.stock_user_group.id, cls.warehouse_group.id]
        admin_groups = [cls.stock_user_group.id, cls.dashboard_admin_group.id]
        system_admin_groups = admin_groups + [cls.system_group.id]
        cls.users = {
            "warehouse": cls._make_user("warehouse", warehouse_groups),
            "warehouse_copy": cls._make_user("warehouse-copy", warehouse_groups),
            "dashboard_admin": cls._make_user("dashboard-admin", admin_groups),
            "dashboard_admin_copy": cls._make_user("dashboard-admin-copy", admin_groups),
            "system_admin": cls._make_user("system-admin", system_admin_groups),
            "system_admin_copy": cls._make_user("system-admin-copy", system_admin_groups),
            "viewer": cls._make_user("viewer", [cls.stock_user_group.id]),
        }

        cls.menu_ids = {
            "incidents_root": cls.env.ref(
                "pos_inventario_inicial.menu_inventory_incidents_root"
            ).id,
            "warehouse_dashboard": cls.env.ref(
                "pos_inventario_inicial.menu_inventory_incidents_warehouse"
            ).id,
            "admin_dashboard": cls.env.ref(
                "pos_inventario_inicial.menu_inventory_incidents_admin"
            ).id,
            "incident_types": cls.env.ref(
                "pos_inventario_inicial.menu_inventory_incident_types"
            ).id,
            "stock_incidents_root": cls.env.ref(
                "pos_inventario_inicial.menu_inventory_incidents_stock"
            ).id,
            "stock_warehouse_dashboard": cls.env.ref(
                "pos_inventario_inicial.menu_inventory_incidents_stock_warehouse"
            ).id,
            "stock_admin_dashboard": cls.env.ref(
                "pos_inventario_inicial.menu_inventory_incidents_stock_admin"
            ).id,
            "stock_incident_types": cls.env.ref(
                "pos_inventario_inicial.menu_inventory_incidents_stock_types"
            ).id,
        }

    @classmethod
    def _make_user(cls, role, group_ids):
        suffix = uuid4().hex[:10]
        return cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "QA menú %s %s" % (role, suffix),
            "login": "qa-inventory-menu-%s-%s" % (role, suffix),
            "email": "qa-inventory-menu-%s-%s@example.invalid" % (role, suffix),
            "company_id": cls.company.id,
            "company_ids": [(6, 0, [cls.company.id])],
            "groups_id": [(6, 0, group_ids)],
        })

    def _visible_menus(self, user):
        return set(self.env["ir.ui.menu"].with_user(user)._visible_menu_ids())

    def _assert_profile_menus(self, user, expected_keys):
        visible = self._visible_menus(user)
        actual = {
            key for key, menu_id in self.menu_ids.items() if menu_id in visible
        }
        self.assertSetEqual(actual, set(expected_keys), user.login)

    def test_menu_visibility_is_user_specific_after_cache_warmup(self):
        warehouse_expected = {
            "incidents_root",
            "warehouse_dashboard",
            "stock_incidents_root",
            "stock_warehouse_dashboard",
        }
        dashboard_admin_expected = {
            "incidents_root",
            "admin_dashboard",
            "incident_types",
            "stock_incidents_root",
            "stock_admin_dashboard",
            "stock_incident_types",
        }
        system_admin_expected = warehouse_expected | dashboard_admin_expected

        self.assertTrue(self.users["dashboard_admin"].has_group(
            "pos_inventario_inicial.group_inventory_dashboard_warehouse"
        ))
        self.assertFalse(self.users["dashboard_admin"].has_group("base.group_system"))
        self.assertTrue(self.users["system_admin"].has_group("base.group_system"))

        profiles = {
            "warehouse": warehouse_expected,
            "dashboard_admin": dashboard_admin_expected,
            "system_admin": system_admin_expected,
        }
        warmup_orders = (
            ("warehouse", "dashboard_admin", "system_admin"),
            ("system_admin", "dashboard_admin", "warehouse"),
        )
        for order in warmup_orders:
            for role in order:
                self._assert_profile_menus(self.users[role], profiles[role])
                mirror_role = role + "_copy"
                self._assert_profile_menus(self.users[mirror_role], profiles[role])

    def test_dashboard_data_rejects_wrong_mode_and_does_not_leak_types_or_rows(self):
        duplicate_type = self.env.ref(
            "pos_inventario_inicial.incident_type_duplicate"
        )
        visible_type = self.env.ref(
            "pos_inventario_inicial.incident_type_wrong_price"
        )
        incident_model = self.env["pos.inventory.incident"]
        visible_incident = incident_model.sudo().create({
            "name": "Incidencia visible QA %s" % uuid4().hex[:8],
            "type_id": visible_type.id,
            "company_id": self.company.id,
            "source_key": "qa-menu-visible:%s" % uuid4().hex,
        })
        admin_only_incident = incident_model.sudo().create({
            "name": "Incidencia de administración QA %s" % uuid4().hex[:8],
            "type_id": duplicate_type.id,
            "company_id": self.company.id,
            "source_key": "qa-menu-admin-only:%s" % uuid4().hex,
        })

        warehouse_model = incident_model.with_user(self.users["warehouse"])
        with self.assertRaises(AccessError):
            warehouse_model.dashboard_data("admin", state="all")
        warehouse_data = warehouse_model.dashboard_data("warehouse", state="all")
        warehouse_type_ids = {item["id"] for item in warehouse_data["types"]}
        warehouse_item_ids = {item["id"] for item in warehouse_data["items"]}
        self.assertIn(visible_type.id, warehouse_type_ids)
        self.assertNotIn(duplicate_type.id, warehouse_type_ids)
        self.assertIn(visible_incident.id, warehouse_item_ids)
        self.assertNotIn(admin_only_incident.id, warehouse_item_ids)

        admin_data = incident_model.with_user(
            self.users["dashboard_admin"]
        ).dashboard_data("admin", state="all")
        admin_type_ids = {item["id"] for item in admin_data["types"]}
        admin_item_ids = {item["id"] for item in admin_data["items"]}
        self.assertIn(duplicate_type.id, admin_type_ids)
        self.assertIn(admin_only_incident.id, admin_item_ids)
        self.assertIn(visible_incident.id, admin_item_ids)

        system_data = incident_model.with_user(
            self.users["system_admin"]
        ).dashboard_data("admin", state="all")
        self.assertIn(
            admin_only_incident.id,
            {item["id"] for item in system_data["items"]},
        )

        with self.assertRaises(AccessError):
            incident_model.with_user(self.users["viewer"]).dashboard_data(
                "warehouse", state="all"
            )

