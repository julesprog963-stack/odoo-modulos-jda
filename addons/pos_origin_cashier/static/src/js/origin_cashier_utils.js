/** @odoo-module **/

const CLOSED_ORDER_STATES = new Set(["paid", "done", "invoiced", "cancel"]);

export function normalizeOriginCashierId(value) {
    if (Array.isArray(value)) {
        value = value[0];
    }
    if (value === false || value === null || value === undefined || value === "") {
        return null;
    }
    const id = Number(value);
    return Number.isInteger(id) && id > 0 ? id : null;
}

export function getOriginCashierName(employeeById, originId, storedName = null) {
    const normalizedId = normalizeOriginCashierId(originId);
    const employee = normalizedId && employeeById
        ? (employeeById.get?.(normalizedId) || employeeById[normalizedId])
        : null;
    const persistedName = Array.isArray(storedName) ? storedName[1] : storedName;
    for (const value of [employee?.name, persistedName]) {
        if (typeof value === "string" && value.trim() && !/^\d+$/.test(value.trim())) {
            return value.trim();
        }
    }
    return null;
}

export function canAutoCaptureOriginCashier(order) {
    return !order?.server_id && !order?.backendId && !order?.local_saved_order_id;
}

export function isOriginCashierChangeLocked(order) {
    return Boolean(
        order?.finalized ||
        ((order?.server_id || order?.backendId) && order?.origin_cashier_id) ||
        CLOSED_ORDER_STATES.has(order?.state)
    );
}
