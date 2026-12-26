/** @odoo-module **/

import { Component } from "@odoo/owl";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

export class PagoLineaAccionesField extends Component {
    static template = "hr_pago_horas.PagoLineaAccionesField";
    static components = { Dropdown, DropdownItem };
    static props = {
        ...standardFieldProps,
    };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this._running = false;
    }

    get isEditable() {
        const data = this.props.record.data;
        return Boolean(this.props.record.resId) && data.pago_estado === "borrador";
    }

    get status() {
        return this.props.record.data.status || "";
    }

    get hasLatePenalty() {
        const data = this.props.record.data;
        return (
            (data.descuento_final > 0 || (data.penalty_type && data.penalty_type !== "tolerance")) &&
            data.ajuste_retardo !== "perdonado"
        );
    }

    get canResetDay() {
        return this.status === "holiday" || this.status === "vacation";
    }

    async reloadContext() {
        const parent = this.props.record._parentRecord;
        const root = this.props.record.model.root;
        if (parent && parent !== root && typeof parent.load === "function") {
            await parent.load();
        }
        if (root && typeof root.load === "function") {
            await root.load();
        }
    }

    async runAction(actionKey) {
        const resId = this.props.record.resId;
        if (!resId || this._running) {
            return;
        }
        this._running = true;
        try {
            const root = this.props.record.model.root;
            if (root && root.dirty && typeof root.save === "function") {
                const saved = await root.save();
                if (!saved) {
                    return;
                }
            }
            const result = await this.orm.call(
                "hr.pago.empleado.linea",
                "action_quick_day_action",
                [[resId], actionKey]
            );
            if (result && result.type === "ir.actions.act_window") {
                await this.action.doAction(result, {
                    onClose: async () => {
                        await this.reloadContext();
                    },
                });
                return;
            }
            await this.reloadContext();
        } finally {
            this._running = false;
        }
    }
}

export const pagoLineaAccionesField = {
    component: PagoLineaAccionesField,
    displayName: "Acciones del día",
    supportedTypes: ["char"],
};

registry.category("fields").add("pago_linea_acciones", pagoLineaAccionesField);
