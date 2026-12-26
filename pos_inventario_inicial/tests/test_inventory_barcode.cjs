const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("node:assert/strict");

let source = fs.readFileSync(path.join(__dirname, "../static/src/js/inventory_client_action.js"), "utf8");
source = source.replace(/^import .*;$/gm, "").replace("export class ", "class ");
source += "\nglobalThis.InventoryAction = InitialInventoryClientAction;";
const template = fs.readFileSync(path.join(__dirname, "../static/src/xml/inventory_client_action.xml"), "utf8");

let nextTimer = 0;
const timers = new Map();
const context = {
    Component: class {},
    Dialog: class {},
    WarehouseMap: class {},
    registry: { category: () => ({ add() {} }) },
    useBus() {},
    useService() {},
    useRef() {},
    useState: (value) => value,
    onMounted() {},
    onWillStart() {},
    onWillUnmount() {},
    window: { location: { search: "?db=barcode-test" } },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    crypto: require("node:crypto").webcrypto,
    Date,
    Math,
    Number,
    Boolean,
    JSON,
    Intl,
    setTimeout(callback, delay) {
        const id = ++nextTimer;
        timers.set(id, { callback, delay });
        return id;
    },
    clearTimeout(id) { timers.delete(id); },
};
vm.createContext(context);
vm.runInContext(source, context);

function makeAction() {
    const action = new context.InventoryAction();
    action.state = {
        session: { id: 55, state: "active", token: "token", current_task: { id: 8 } },
        query: "", products: [], lines: [], locationDialogOpen: false,
        saving: false, pendingCapture: false,
    };
    action.notification = { add() {} };
    return action;
}

function deferred() {
    let resolve;
    const promise = new Promise((done) => { resolve = done; });
    return { promise, resolve };
}

(async () => {
    const searchTag = template.match(/<input\b[^>]*t-ref="search"[^>]*\/>/s)?.[0];
    assert.ok(searchTag, "template must contain the inventory search input");
    assert.doesNotMatch(searchTag, /data-enable-barcode/i, "editable search input must not be consumed by Odoo's timeout based key buffer");

    const cases = [
        { code: "LLSA132", ending: "Enter" },
        { code: "200-126", ending: "Enter" },
        { code: "200-126", ending: "Tab" },
    ];
    for (const { code, ending } of cases) {
        const action = makeAction();
        const received = [];
        action.onBarcode = async (...args) => received.push(args);
        let typed = "";
        for (const character of code) {
            typed += character;
            action.onSearch({ target: { value: typed } });
        }
        assert.equal(timers.size, 1, "search keystrokes should leave one debounced lookup");
        let prevented = false;
        let stopped = false;
        await action.onSearchKeydown({
            key: ending,
            target: { value: typed },
            preventDefault() { prevented = true; },
            stopPropagation() { stopped = true; },
        });
        assert.deepEqual(received, [[code, true]], `${ending} must submit the complete scanner value, including repeated letters and hyphens`);
        assert.equal(prevented, true);
        assert.equal(stopped, true, "terminator should not also reach Odoo's global barcode service");
        assert.equal(timers.size, 0, "terminator should cancel the pending partial search");
    }

    const action = makeAction();
    const productCalls = new Map();
    action.orm = {
        call(model, method, args) {
            if (method === "search_products_for_inventory") {
                const query = args[2];
                const request = deferred();
                productCalls.set(query, request);
                return request.promise;
            }
            if (method === "get_inventory_lines") return Promise.resolve([]);
            throw new Error(`Unexpected RPC ${method}`);
        },
    };
    action.state.query = "LLSA132";
    const staleRequest = action.refreshWorkspace();
    action.state.query = "200-126";
    const latestRequest = action.refreshWorkspace();
    productCalls.get("200-126").resolve([{ id: 2, default_code: "200-126" }]);
    assert.equal(await latestRequest, true);
    productCalls.get("LLSA132").resolve([{ id: 1, default_code: "LLSA132" }]);
    assert.equal(await staleRequest, false);
    assert.equal(action.state.query, "200-126");
    assert.deepEqual(action.state.products, [{ id: 2, default_code: "200-126" }], "late RPC response must not replace the newest query results");

    console.log("PASS: repeated prefix, hyphenated code, Enter/Tab completion, Odoo buffer bypass, and stale RPC suppression");
})().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
