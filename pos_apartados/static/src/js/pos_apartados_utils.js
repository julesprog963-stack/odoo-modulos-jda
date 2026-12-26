/** @odoo-module **/

export function normalizeCustomerPhone(value) {
    return String(value || "").replace(/\D/g, "");
}

export function isValidCustomerPhone(value) {
    return /^\d{10}$/.test(normalizeCustomerPhone(value));
}

export function getApartadoTicketNote(apartado) {
    const productLines = (apartado.lines || [])
        .map((line) => `${line.qty} x ${line.product_name}`)
        .join("\n");
    return [
        `Abono apartado ${apartado.name}`,
        productLines,
    ]
        .filter(Boolean)
        .join("\n");
}

export function getApartadoTicketCustomerName(payload, notes = [], isApartadoOrder = false) {
    if (!payload && !isApartadoOrder) {
        return "";
    }
    const customerName = String(payload?.customer_name || "").trim();
    if (customerName) {
        return customerName;
    }
    for (const note of notes) {
        const match = String(note || "").match(/^Cliente:\s*(.+)$/m);
        if (match?.[1]?.trim()) {
            return match[1].trim();
        }
    }
    return "";
}
