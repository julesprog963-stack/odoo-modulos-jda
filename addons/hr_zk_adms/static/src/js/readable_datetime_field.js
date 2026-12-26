/** @odoo-module **/

import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const DAYS_ES = ["Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"];
const MONTHS_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

export function formatReadableSpanishDateTime(value) {
    if (!value) {
        return "";
    }
    const local = value.setZone("default");
    const dayName = DAYS_ES[local.weekday % 7];
    const monthName = MONTHS_ES[local.month - 1];
    const hour24 = local.hour;
    const suffix = hour24 < 12 ? "am" : "pm";
    const hour12 = hour24 % 12 || 12;
    const minute = String(local.minute).padStart(2, "0");
    return `${dayName} ${local.day} ${monthName} ${local.year}, ${hour12}:${minute} ${suffix}`;
}

export class ZkReadableDateTimeField extends Component {
    static template = "hr_zk_adms.ZkReadableDateTimeField";
    static props = {
        ...standardFieldProps,
    };

    get formattedValue() {
        return formatReadableSpanishDateTime(this.props.record.data[this.props.name]);
    }
}

export const zkReadableDateTimeField = {
    component: ZkReadableDateTimeField,
    displayName: "Fecha y hora legible",
    supportedTypes: ["datetime"],
    isEmpty: (record, fieldName) => !record.data[fieldName],
};

registry.category("fields").add("zk_readable_datetime", zkReadableDateTimeField);
