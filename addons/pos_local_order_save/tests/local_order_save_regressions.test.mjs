import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const source = readFileSync(
    new URL("../static/src/js/local_order_save.js", import.meta.url),
    "utf8"
);

let uuidSequence = 0;

class Component {}
class AbstractAwaitablePopup extends Component {
    setup() {}
}
class ErrorPopup {}
class ConfirmPopup {}
class Navbar {
    static components = {};
}
class Order {
    setup() {}
    init_from_JSON(json) {
        this.baseJson = { ...json };
    }
    export_as_JSON() {
        return { ...(this.baseJson || {}) };
    }
    async pay() {
        this.corePayCalls = (this.corePayCalls || 0) + 1;
        return "core-pay";
    }
}
class PosStore {
    _onReactiveOrderUpdated(order) {
        this.ordersToUpdateSet.add(order);
        return "core-update";
    }
    async sendDraftToServer() {
        this.coreDraftQueue = [...this.ordersToUpdateSet];
        return this.coreDraftQueue;
    }
    async _save_to_server(orders) {
        this.coreOrdersToSave = orders;
        return orders;
    }
}
class SendButton extends Component {
    async _saveCurrentOrderForLater(...args) {
        return this.baseSend(...args);
    }
}
class PaymentScreen extends Component {
    async _isOrderValid() {
        return true;
    }
}

function patch(target, extension) {
    const superLayer = Object.create(Object.getPrototypeOf(target));
    for (const key of Reflect.ownKeys(target)) {
        if (
            typeof target === "function" &&
            ["name", "length", "prototype", "arguments", "caller"].includes(key)
        ) {
            continue;
        }
        Object.defineProperty(superLayer, key, Object.getOwnPropertyDescriptor(target, key));
    }
    Object.setPrototypeOf(extension, superLayer);
    Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
}

const mocks = {
    Component,
    useState: (value) => value,
    _t: (message, ...values) =>
        String(message).replace(/%s/g, () => String(values.shift())),
    useService: () => ({}),
    patch,
    ErrorPopup,
    AbstractAwaitablePopup,
    ConfirmPopup,
    Navbar,
    Order,
    PosStore,
    usePos: () => ({}),
    SendButton,
    PaymentScreen,
    useAsyncLockedMethod: (method) => method,
    uuidv4: () => `fresh-access-${++uuidSequence}`,
};

globalThis.__posLocalOrderMocks = mocks;
const executableSource = source
    .replace(
        /^import\s+\{([^}]+)\}\s+from\s+"[^"]+";\s*$/gm,
        (_statement, names) => `const { ${names} } = globalThis.__posLocalOrderMocks;`
    )
    .concat(
        "\nexport { LocalSaveButton, LocalOrdersButton, PosStore, Order, SendButton };\n"
    );
const moduleUrl = `data:text/javascript;base64,${Buffer.from(executableSource).toString("base64")}`;
const { LocalSaveButton, LocalOrdersButton } = await import(moduleUrl);

globalThis.luxon = { DateTime: { now: () => "mock-now" } };

function makeStore(trustedConfigs = [12]) {
    const pos = new mocks.PosStore();
    pos.config = { id: 5, trusted_config_ids: trustedConfigs };
    pos.ordersToUpdateSet = new Set();
    return pos;
}

function draft(data) {
    return { data };
}

test("mantiene sincronización nativa del servidor y excluye órdenes locales/no compartibles de la cola", async () => {
    const pos = makeStore();
    const nativeServerDraft = draft({ uid: "server-1", server_id: 301 });
    const unsentLocal = draft({ uid: "local-1", local_saved_order_id: 71 });
    const freshShared = draft({ uid: "shared-1" });

    assert.equal(pos._onReactiveOrderUpdated(nativeServerDraft), "core-update");
    pos._onReactiveOrderUpdated(unsentLocal);
    pos._onReactiveOrderUpdated(freshShared);
    assert.deepEqual([...pos.ordersToUpdateSet], [nativeServerDraft]);

    const privatePos = makeStore([]);
    const freshPrivate = draft({ uid: "private-1" });
    privatePos._onReactiveOrderUpdated(freshPrivate);
    assert.deepEqual([...privatePos.ordersToUpdateSet], [freshPrivate]);

    pos.ordersToUpdateSet.add(unsentLocal);
    pos.ordersToUpdateSet.add(freshShared);
    const queue = await pos.sendDraftToServer();
    assert.deepEqual(queue, [nativeServerDraft]);
});

test("Enviar concede permiso sólo al UID activo y limpia permisos locales/UID si el envío falla", async () => {
    const pos = makeStore();
    const orderA = { uid: "send-A" };
    const orderB = { uid: "other-B" };
    pos.get_order = () => orderA;
    const button = new mocks.SendButton();
    button.pos = pos;
    button._ensureOrderCanBeSavedAsDraft = async () => {};
    button.baseSend = async () =>
        pos._save_to_server([draft(orderA), draft(orderB)], { draft: true });

    const sent = await button._saveCurrentOrderForLater();
    assert.deepEqual(sent.map((item) => item.data.uid), ["send-A"]);

    const savedLocal = {
        uid: "failed-local",
        local_saved_order_id: 88,
        save_to_db() {},
    };
    const sharedCopy = { uid: "failed-local" };
    pos.get_order = () => savedLocal;
    button.baseSend = async () => {
        const duringSend = await pos._save_to_server(
            [draft(savedLocal), draft(sharedCopy)],
            { draft: true }
        );
        assert.deepEqual(duringSend, [draft(savedLocal), draft(sharedCopy)]);
        throw new Error("network failure");
    };

    await assert.rejects(button._saveCurrentOrderForLater(), /network failure/);
    const afterFailure = await pos._save_to_server(
        [draft(savedLocal), draft(sharedCopy)],
        { draft: true }
    );
    assert.deepEqual(afterFailure, []);
});

test("carga dos órdenes guardadas consecutivas como tickets distintos", async () => {
    const records = [
        { id: 201, name: "Orden A" },
        { id: 202, name: "Orden B" },
    ];
    const responses = new Map(
        records.map((record, index) => [
            record.id,
            {
                id: record.id,
                order: {
                    uid: `saved-uid-${index + 1}`,
                    lines: [[0, 0, { product_id: index + 1 }]],
                },
            },
        ])
    );
    const pos = {
        config: { id: 5 },
        pos_session: { id: 19 },
        orders: new Set(),
        db: { get_product_by_id: () => ({}) },
        get_order_list() {
            return [...this.orders];
        },
        createReactiveOrder(data = {}) {
            return {
                ...data,
                get_orderlines() {
                    return this.lines || [];
                },
            };
        },
        removeOrder(order) {
            this.orders.delete(order);
        },
        set_order(order) {
            this.currentOrder = order;
        },
        showScreen(screen) {
            this.screen = screen;
        },
        async _loadMissingProducts() {},
        async _loadMissingPartners() {},
        async _addPricelists() {},
        async _addFiscalPositions() {},
    };
    let chosen = 0;
    const button = new LocalOrdersButton();
    button.pos = pos;
    button.env = { utils: { formatCurrency: (amount) => amount } };
    button.orm = {
        async call(_model, method, args) {
            return method === "list_for_pos" ? records : responses.get(args[0]);
        },
    };
    button.popup = {
        async add() {
            return { confirmed: true, payload: { record: records[chosen++] } };
        },
    };
    button.notification = { add() {} };

    await button.onClick();
    const first = pos.currentOrder;
    await button.onClick();
    const second = pos.currentOrder;

    assert.notEqual(first, second);
    assert.equal(first.local_saved_order_id, 201);
    assert.equal(second.local_saved_order_id, 202);
    assert.notEqual(first.uid, second.uid);
    assert.deepEqual([...pos.orders], [first, second]);
    assert.equal(pos.screen, "ProductScreen");
});

test("después de enviar una orden, salvar el ticket nuevo crea otro registro local", async () => {
    const sentOrder = {
        uid: "already-sent",
        local_saved_order_id: 45,
        server_id: 901,
        local_explicit_send: true,
    };
    const newOrder = {
        uid: "new-after-send",
        get_orderlines: () => [{}],
        get_paymentlines: () => [],
        export_as_JSON: () => ({ uid: "new-after-send" }),
        ensureOriginCashier() {},
        save_to_db() {},
    };
    const pos = makeStore();
    pos.pos_session = { id: 19, sequence_number: 4 };
    pos.orders = new Set([newOrder]);
    pos.get_order = () => newOrder;
    pos.get_order_list = () => [...pos.orders];
    pos.removeOrder = (order) => pos.orders.delete(order);
    pos.createReactiveOrder = () => ({ is_empty: () => true });
    pos.set_order = (order) => {
        pos.currentOrder = order;
    };
    pos.db = { remove_unpaid_order() {} };

    let saveArgs;
    const button = new LocalSaveButton();
    button.pos = pos;
    button.orm = {
        async call(_model, method, args) {
            assert.equal(method, "save_from_ui");
            saveArgs = args;
            return { id: 206 };
        },
    };
    button.popup = { async add() { return { confirmed: true }; } };
    button.notification = { add() {} };

    await button.onClick();

    assert.equal(saveArgs[3], false);
    assert.equal(newOrder.local_saved_order_id, 206);
    assert.equal(newOrder.local_saved_config_id, pos.config.id);
    assert.equal(sentOrder.local_saved_order_id, 45);
    assert.equal(sentOrder.local_explicit_send, true);
    assert.notEqual(pos.currentOrder, newOrder);
});

test("bloquea el cobro en el PDV de origen y conserva el cobro en Caja Central", async () => {
    const popupCalls = [];
    const sourceOrder = new mocks.Order();
    Object.assign(sourceOrder, {
        local_saved_order_id: 55,
        local_saved_config_id: 5,
        server_id: false,
        pos: { config: { id: 5 } },
        env: {
            services: {
                popup: {
                    async add(...args) {
                        popupCalls.push(args);
                        return "blocked-at-origin";
                    },
                },
            },
        },
    });

    assert.equal(await sourceOrder.pay(), "blocked-at-origin");
    assert.equal(sourceOrder.corePayCalls || 0, 0);
    assert.equal(popupCalls.length, 1);

    const centralOrder = new mocks.Order();
    Object.assign(centralOrder, {
        local_saved_order_id: 55,
        local_saved_config_id: 5,
        local_explicit_send: true,
        server_id: 901,
        pos: { config: { id: 12 } },
    });
    assert.equal(await centralOrder.pay(), "core-pay");
    assert.equal(centralOrder.corePayCalls, 1);
});

test("reintento de pago limpia finalized sólo para borrador local recuperable", async () => {
    const recoverable = {
        local_saved_order_id: 61,
        local_saved_config_id: 5,
        server_id: 902,
        state: "draft",
        finalized: true,
        locked: false,
        pos: { config: { id: 12 } },
        save_to_db() {
            this.saveCount = (this.saveCount || 0) + 1;
        },
    };
    const screen = new mocks.PaymentScreen();
    screen.pos = { orm: { silent: { searchRead: async () => [{ state: "draft", local_draft_revision: 0 }] } } };
    screen.currentOrder = recoverable;

    assert.equal(await screen._isOrderValid(), true);
    assert.equal(recoverable.finalized, false);
    assert.equal(recoverable.saveCount, 1);

    const locked = {
        ...recoverable,
        finalized: true,
        locked: true,
        saveCount: 0,
        save_to_db() {
            this.saveCount++;
        },
    };
    screen.currentOrder = locked;
    assert.equal(await screen._isOrderValid(), true);
    assert.equal(locked.finalized, true);
    assert.equal(locked.saveCount, 0);
});

test("recuperar un server_id ausente o pagado regenera identidad completa del ticket", async (t) => {
    for (const [label, lookup] of [
        ["ausente", []],
        ["pagado", [{ id: 601, state: "paid" }]],
    ]) {
        await t.test(label, async () => {
            const removed = [];
            const pos = {
                pos_session: { id: 42, sequence_number: 8 },
                db: { remove_unpaid_order: (order) => removed.push(order) },
            };
            const button = new LocalSaveButton();
            button.pos = pos;
            button.orm = { searchRead: async () => lookup };
            let ticketCodeCalls = 0;
            const order = {
                uid: "stale-uid",
                name: "stale-name",
                server_id: 601,
                backendId: 601,
                state: "paid",
                locked: true,
                finalized: true,
                local_saved_order_id: 77,
                local_saved_config_id: 5,
                local_explicit_send: true,
                sequence_number: 2,
                access_token: "stale-token",
                ticketCode: "stale-ticket",
                trackingNumber: "stale-track",
                _generateTicketCode() {
                    ticketCodeCalls++;
                    return "core-ticket-code";
                },
                generate_unique_id: () => "fresh-order-uid",
                save_to_db() {
                    this.saved = true;
                },
            };

            await button._recoverAutomaticDraft(order);

            assert.deepEqual(removed, [order]);
            assert.equal(order.server_id, false);
            assert.equal(order.backendId, false);
            assert.equal(order.state, false);
            assert.equal(order.locked, false);
            assert.equal(order.finalized, false);
            assert.equal(order.local_saved_order_id, false);
            assert.equal(order.local_saved_config_id, false);
            assert.equal(order.local_explicit_send, false);
            assert.equal(order.pos_session_id, 42);
            assert.equal(order.session_id, 42);
            assert.equal(order.sequence_number, 8);
            assert.equal(pos.pos_session.sequence_number, 9);
            assert.notEqual(order.access_token, "stale-token");
            assert.equal(order.ticketCode, "core-ticket-code");
            assert.equal(ticketCodeCalls, 1);
            assert.equal(order.trackingNumber, "208");
            assert.equal(order.uid, "fresh-order-uid");
            assert.equal(order.name, "Order fresh-order-uid");
            assert.equal(order.date_order, "mock-now");
            assert.equal(order.firstDraft, true);
            assert.equal(order.saved, true);
        });
    }
});

test("bloquea el cobro de una copia anterior al reenvío", async () => {
    const screen = new mocks.PaymentScreen();
    screen.pos = { orm: { silent: { searchRead: async () => [{ state: "draft", local_draft_revision: 2 }] } } };
    screen.currentOrder = { local_saved_order_id: 8, local_saved_config_id: 5, server_id: 12,
        pos: { config: { id: 9 } }, local_draft_revision: 1 };
    screen.popup = { add: async () => {} };
    assert.equal(await screen._isOrderValid(), false);
});
