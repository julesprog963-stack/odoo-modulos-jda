/** @odoo-module **/

import { registry } from "@web/core/registry";

async function autoPrintZplAndNext(env, action) {
    const params = action.params || {};
    if (params.report_action) {
        try {
            await env.services.action.doAction(params.report_action);
        } catch (err) {
            console.error("Error al descargar/imprimir etiquetas ZPL automáticas:", err);
        }
    }
    if (params.next_action) {
        if (params.next_action.type === "ir.actions.act_window" && !params.next_action.views) {
            params.next_action.views = [[false, params.next_action.view_mode || "form"]];
        }
        return env.services.action.doAction(params.next_action);
    }
}

registry.category("actions").add("pos_encargos.auto_print_zpl_and_next", autoPrintZplAndNext);
