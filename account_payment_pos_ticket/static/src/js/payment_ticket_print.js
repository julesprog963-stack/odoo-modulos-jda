/** @odoo-module **/

import { registry } from "@web/core/registry";

const PRINT_CONTAINER_CLASS = "account-payment-pos-ticket-print-container";

function buildPrintContainer(html) {
    const parsedDocument = new DOMParser().parseFromString(html, "text/html");
    const container = document.createElement("div");
    container.className = PRINT_CONTAINER_CLASS;

    for (const node of parsedDocument.head.querySelectorAll("style, link[rel='stylesheet']")) {
        container.appendChild(node.cloneNode(true));
    }
    container.insertAdjacentHTML("beforeend", parsedDocument.body.innerHTML);
    document.body.appendChild(container);
    return container;
}

async function printPaymentTicket(env, action) {
    const html = action.params?.html;
    if (!html) {
        env.services.notification.add("No se pudo preparar el ticket de pago.", {
            title: "Error de impresión",
            type: "danger",
        });
        return;
    }

    const container = buildPrintContainer(html);
    let cleaned = false;
    let cleanupTimeout;
    const cleanup = () => {
        if (cleaned) {
            return;
        }
        cleaned = true;
        window.removeEventListener("afterprint", cleanup);
        window.clearTimeout(cleanupTimeout);
        container.remove();
    };

    window.addEventListener("afterprint", cleanup, { once: true });
    cleanupTimeout = window.setTimeout(cleanup, 10 * 60 * 1000);

    await new Promise((resolve) => window.requestAnimationFrame(resolve));
    try {
        window.print();
        cleanup();
        return { type: "ir.actions.act_window_close" };
    } catch (error) {
        cleanup();
        env.services.notification.add("El navegador no pudo abrir la impresión.", {
            title: "Error de impresión",
            type: "danger",
        });
        throw error;
    }
}

registry.category("actions").add(
    "account_payment_pos_ticket.print",
    printPaymentTicket
);
