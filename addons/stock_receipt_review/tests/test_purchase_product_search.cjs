const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("assert/strict");

const moduleRoot = path.join(__dirname, "..");
const baseSource = fs.readFileSync(path.join(moduleRoot, "static/src/js/receipt_barcode_search.js"), "utf8")
    .replace(/^import .*;$/gm, "")
    .replace("export class ReceiptBarcodeSearchField", "class ReceiptBarcodeSearchField")
    + "\nglobalThis.ReceiptBarcodeSearchField = ReceiptBarcodeSearchField;";
const purchaseSource = fs.readFileSync(path.join(moduleRoot, "static/src/js/purchase_product_search.js"), "utf8")
    .replace(/^import .*;$/gm, "")
    .replace("export class PurchaseProductSearchField", "class PurchaseProductSearchField")
    + "\nglobalThis.PurchaseProductSearchField = PurchaseProductSearchField;";

let currentHooks = null;
const cancelledTimers = [];
const context = {
    Component: class { constructor(props) { this.props = props; } },
    useRef: () => ({ el: { closest: () => null } }),
    useState: (value) => value,
    onMounted: () => {},
    onWillUnmount: (callback) => currentHooks?.unmount.push(callback),
    onWillUpdateProps: (callback) => currentHooks?.update.push(callback),
    useService: () => ({ add() {} }),
    standardFieldProps: {},
    registry: { category: () => ({ add() {} }) },
    MutationObserver: class { observe() {} disconnect() {} },
    setTimeout,
    clearTimeout: (timer) => {
        cancelledTimers.push(timer);
        clearTimeout(timer);
    },
    console,
};
vm.createContext(context);
vm.runInContext(baseSource, context);
vm.runInContext(purchaseSource, context);

const sourceRecords = [
    { id: 1, data: { name: "Manguera de radiador", product_id: [11, "[REF-011] Manguera"] , purchase_search_text: "Manguera de radiador REF-011 750000011" } },
    { id: 2, data: { name: "Aceite sintético", product_id: [12, "[REF-012] Aceite"] , purchase_search_text: "Aceite sintético REF-012 750000012" } },
    { id: 3, data: { name: "Batería de arranque", product_id: [13, "[REF-013] Batería"] , purchase_search_text: "Batería de arranque Batería alta capacidad REF-013 750000013 ALT-000013" } },
    { id: 4, data: { name: "Filtro de aire", product_id: [14, "[REF-014] Filtro"] , purchase_search_text: "Filtro de aire REF-014 750000014" } },
    { id: 5, data: { name: "Bujía estándar", product_id: [15, "[REF-015] Bujía"] , purchase_search_text: "Bujía estándar REF-015 750000015" } },
    { id: 6, data: { name: "Limpiador de inyectores", product_id: [16, "[REF-016] Limpiador"] , purchase_search_text: "Limpiador de inyectores REF-016 750000016" } },
];

function makeHarness({ records = sourceRecords, limit = 2, offset = 4, loadHook } = {}) {
    const hooks = { unmount: [], update: [] };
    currentHooks = hooks;
    const calls = { loads: [], leaveEditMode: 0, leaveEditModeOptions: [], recordUpdates: 0 };
    const list = {
        offset,
        limit,
        count: records.length,
        records: records.slice(offset, offset + limit),
        editedRecord: null,
        leaveEditResult: true,
        async leaveEditMode(options) {
            calls.leaveEditMode++;
            calls.leaveEditModeOptions.push(options);
            return this.leaveEditResult;
        },
        async load(params) {
            const nextOffset = params.offset ?? this.offset;
            const nextLimit = params.limit ?? this.limit;
            calls.loads.push(nextOffset);
            if (loadHook) await loadHook(nextOffset, calls.loads.length);
            this.offset = nextOffset;
            this.limit = nextLimit;
            this.records = records.slice(nextOffset, nextOffset + nextLimit);
        },
    };
    for (const record of records) {
        record.update = () => { calls.recordUpdates++; };
    }
    const visibility = new Map();
    const formRoot = {
        querySelectorAll(selector) {
            assert.equal(selector, "[name='order_line'] tr.o_data_row");
            return list.records.map((record) => ({
                dataset: { id: String(record.id) },
                textContent: record.data.name,
                classList: {
                    toggle(className, hidden) {
                        assert.equal(className, "d-none");
                        visibility.set(String(record.id), Boolean(hidden));
                    },
                },
            }));
        },
    };
    const widget = new context.PurchaseProductSearchField({
        value: "",
        record: { id: "purchase-1", resId: 101, data: { order_line: list } },
    });
    widget.setup();
    widget.formRoot = formRoot;
    return { widget, list, calls, visibility, records, hooks };
}

async function testSearchFieldsAndPaging() {
    const { widget, list, calls, visibility, records } = makeHarness();
    const battery = records[2];
    for (const query of ["bateria", "alta capacidad", "REF-013", "750000013", "ALT-000013"]) {
        assert.ok(widget.recordText(battery).includes(widget.normalize(query)), `missing search value: ${query}`);
    }
    assert.ok(widget.recordText(records[0]).includes(widget.normalize("Manguera de radiador")));
    assert.ok(widget.recordText(records[0]).includes(widget.normalize("Manguera")));

    widget.state.value = "ALT-000013";
    widget.searchRun = 1;
    await widget.searchAllPages(1);
    assert.deepEqual(calls.loads, [0, 2]);
    assert.equal(list.offset, 2, "search should switch to the page containing the match");
    assert.equal(visibility.get("3"), false, "matching page row should remain visible");
    assert.equal(visibility.get("4"), true, "nonmatching row on matching page should be hidden");

    widget.state.value = "";
    widget.searchRun = 2;
    await widget.searchAllPages(2);
    assert.equal(list.offset, 4, "clearing should restore the original page");
    assert.equal(widget.searchPage, null);
    assert.equal(visibility.get("5"), false);
    assert.equal(visibility.get("6"), false);
    assert.equal(calls.recordUpdates, 0, "search must not call record.update");
    assert.equal(calls.leaveEditMode, 2);
    console.log("PASS: name/description/internal ref/barcodes, accents, page 2 and page restore without record updates");
}

async function testSupersededQuery() {
    let releaseFirstLoad;
    let firstLoadStarted = false;
    const gate = new Promise((resolve) => { releaseFirstLoad = resolve; });
    const { widget, list, calls } = makeHarness({
        offset: 4,
        loadHook: async (offset, loadNumber) => {
            if (offset === 0 && loadNumber === 1) {
                firstLoadStarted = true;
                await gate;
            }
        },
    });
    widget.state.value = "manguera";
    widget.searchRun = 1;
    const oldSearch = widget.searchAllPages(1);
    for (let i = 0; i < 10 && !firstLoadStarted; i++) {
        await new Promise((resolve) => setImmediate(resolve));
    }
    assert.equal(firstLoadStarted, true, "first query did not reach its delayed page load");

    widget.state.value = "bateria";
    widget.searchRun = 2;
    const newSearch = widget.searchAllPages(2);
    releaseFirstLoad();
    await Promise.all([oldSearch, newSearch]);
    assert.equal(list.offset, 2, "superseding query should select its matching page");
    assert.deepEqual(calls.loads, [0, 0, 2]);
    console.log("PASS: a superseded search cannot leave the list on the stale query's page");
}

async function testEnterAndTab() {
    for (const key of ["Enter", "Tab"]) {
        const { widget } = makeHarness({ records: sourceRecords.slice(0, 2), limit: 5, offset: 0 });
        const dispatched = [];
        widget.searchAllPages = (run) => {
            dispatched.push({ run, value: widget.state.value });
            return Promise.resolve();
        };
        const event = {
            key,
            target: { value: "200-126" },
            prevented: false,
            stopped: false,
            preventDefault() { this.prevented = true; },
            stopPropagation() { this.stopped = true; },
        };
        widget.onKeydown(event);
        assert.equal(event.prevented, true, `${key} should not submit/leave the field`);
        assert.equal(event.stopped, true, `${key} should not bubble into the order editor`);
        assert.equal(widget.state.value, "200-126", `${key} should keep the complete scanned code`);
        assert.deepEqual(dispatched, [{ run: 1, value: "200-126" }]);
    }
    console.log("PASS: Enter and Tab preserve full hyphenated scanner input and trigger search");
}

async function testOrderLifecycle() {
    const { widget, hooks } = makeHarness();
    widget.state.value = "unsaved order query";
    widget.searchPage = { offset: 4, limit: 2 };
    widget.searchRun = 7;
    widget.searchTimer = setTimeout(() => {}, 10000);
    const oldTimer = widget.searchTimer;
    cancelledTimers.length = 0;

    hooks.update.at(-1)({ record: { id: "purchase-2", resId: 202 } });
    assert.ok(cancelledTimers.includes(oldTimer), "changing the purchase order should cancel its pending search");
    assert.equal(widget.searchPage, null, "a different purchase order should discard the old page snapshot");
    assert.equal(widget.state.value, "", "the next purchase order should start with an empty filter");
    assert.equal(widget.searchRun, 8, "the old search run should be invalidated");
    clearTimeout(oldTimer);

    hooks.unmount.at(-1)();
    assert.equal(widget.destroyed, true, "unmount should stop queued searches");
    assert.equal(widget.searchRun, 9, "unmount should invalidate an in-flight query");
    console.log("PASS: order switch resets draft query/page and unmount invalidates pending work");
}

async function testInvalidEditedLineIsPreserved() {
    const { widget, list, calls, visibility, records } = makeHarness({ offset: 0 });
    list.editedRecord = records[1];
    list.leaveEditResult = false;
    widget.state.value = "not present";
    widget.applyFilter();
    assert.equal(visibility.get("2"), false, "the active draft row must stay visible while filtering");
    assert.equal(visibility.get("1"), true, "a non-edited nonmatch should still be hidden");

    widget.searchRun = 1;
    await widget.searchAllPages(1);
    assert.deepEqual(JSON.parse(JSON.stringify(calls.leaveEditModeOptions)), [{ validate: true, canAbandon: false }]);
    assert.deepEqual(calls.loads, [], "invalid draft rows should block paging without being dropped");
    assert.equal(list.editedRecord, records[1]);
    console.log("PASS: invalid edited draft remains visible and blocks paging with canAbandon=false");
}

(async () => {
    await testSearchFieldsAndPaging();
    await testSupersededQuery();
    await testEnterAndTab();
    await testOrderLifecycle();
    await testInvalidEditedLineIsPreserved();
})().catch((error) => {
    console.error(error);
    process.exit(1);
});
