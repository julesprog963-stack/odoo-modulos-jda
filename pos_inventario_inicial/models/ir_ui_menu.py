# -*- coding: utf-8 -*-

from odoo import api, models


class IrUiMenu(models.Model):
    _inherit = "ir.ui.menu"

    @api.model
    def _visible_menu_ids(self, debug=False):
        visible = super()._visible_menu_ids(debug=debug)
        excluded = set()
        hidden = self.env["ir.config_parameter"].sudo().get_param(
            "pos_inventario_inicial.hide_standard_inventory_menu", "0"
        ) == "1"
        if hidden:
            standard = self.env.ref("stock.menu_action_inventory_tree", raise_if_not_found=False)
            if standard:
                excluded.add(standard.id)
        # The dashboard admin inherits the warehouse role for its shared
        # permissions, but only system administrators need both menu entries.
        if (self.env.user.has_group("pos_inventario_inicial.group_inventory_dashboard_admin")
                and not self.env.user.has_group("base.group_system")):
            for xmlid in (
                "pos_inventario_inicial.menu_inventory_incidents_warehouse",
                "pos_inventario_inicial.menu_inventory_incidents_stock_warehouse",
            ):
                menu = self.env.ref(xmlid, raise_if_not_found=False)
                if menu:
                    excluded.add(menu.id)
        # The parent's result may be cached and shared between users.
        return visible - excluded if excluded else visible
