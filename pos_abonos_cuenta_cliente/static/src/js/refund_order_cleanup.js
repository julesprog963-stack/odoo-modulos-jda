/** @odoo-module **/

/** Retira borradores cuyo remanente ya fue consumido o cambió en el servidor. */
export function clearObsoleteRefundOrders(pos, credit) {
    const selected = pos.get_order();
    let selectedRemoved = false;
    for (const order of [...pos.get_order_list()]) {
        if (order.finalized || order.customer_refund_credit_id !== credit.id) continue;
        const stale = credit.remaining_amount <= 0 ||
            Math.abs(-order.get_total_with_tax() - credit.remaining_amount) > 0.00001;
        if (!stale) continue;
        pos.ordersToUpdateSet.delete(order);
        // Usa la retirada normal del core: limpia almacenamiento local y, si existe,
        // agenda la retirada del borrador compartido. No altera abonos confirmados.
        pos.removeOrder(order);
        selectedRemoved ||= order === selected;
    }
    if (selectedRemoved) {
        pos.add_new_order().set_partner(selected.get_partner());
    }
    return selectedRemoved;
}
