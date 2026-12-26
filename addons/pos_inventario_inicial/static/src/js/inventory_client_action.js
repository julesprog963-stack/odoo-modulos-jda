/** @odoo-module **/

import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { Dialog } from "@web/core/dialog/dialog";
import { WarehouseMap } from "./warehouse_map";

const requestKey = (prefix) => `${prefix}-${Date.now()}-${crypto.randomUUID?.() || Math.random().toString(36).slice(2)}`;

class InventoryLocationDialog extends Component {
    static template = "pos_inventario_inicial.InventoryLocationDialog";
    static components = { Dialog };
    static props = { close: Function, choose: Function, productName: String, habitualNames: String, currentName: String };
    choose(value) { this.props.choose(value); this.props.close(); }
}

export class InitialInventoryClientAction extends Component {
    static template = "pos_inventario_inicial.InitialInventoryClientAction";
    static components = { WarehouseMap };

    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        const barcode = useService("barcode");
        useBus(barcode.bus, "barcode_scanned", (event) => this.onBarcode(event.detail.barcode));
        this.searchRef = useRef("search");
        this.state = useState({
            locationDialogOpen: false, locationDecision: false, loading: true, saving: false, error: "", pendingCapture: false, pin: "", cyclicPin: "", cyclicPinConfigured: false, cyclicPinRequired: true,
            initialPin: "", initialPinConfigured: false, initialPinRequired: false, inventoryType: "initial",
            stockLocationId: "", routeId: "", routes: [],
            stockLocations: [], physicalLocations: [], categories: [], session: false, query: "", products: [], lines: [],
            selectedProduct: false, bodega: "", mostrador: "", bodegaPackages: "", bodegaLoose: "",
            mostradorPackages: "", mostradorLoose: "", incidence: "none", comments: "", observedPrice: "",
            correctionMode: "", missing: [], panel: "", closeConfirm: false, showMap: true,
            pendingException: false, exception: { kind: "shelf", locationId: "", query: "", matches: [], products: [] },
            unregistered: { description: "", barcode: "", quantity: "1", comments: "" },
            missingDestinationId: "", incidentTypes: [],
            relocation: { destinationId: "", categoryId: "", productIds: [], replaceExisting: false, confirm: false },
        });
        onWillStart(() => this.load());
        onMounted(() => {
            this.focusSearch();
            this.sharedStatusTimer = setInterval(() => this.refreshSharedStatus(), 10000);
        });
        onWillUnmount(() => {
            clearInterval(this.sharedStatusTimer);
            clearTimeout(this.searchTimer);
            this.dismissLocationNotice();
        });
    }

    get token() { return this.state.session?.token || ""; }
    dismissLocationNotice() {
        if (typeof this.closeLocationNotice === "function") this.closeLocationNotice();
        this.closeLocationNotice = null;
    }
    showLocationNotice(type = "success") {
        this.dismissLocationNotice();
        this.closeLocationNotice = this.notification.add(this.state.session.allocation_notice || "Sesión iniciada.", { type, sticky: true });
    }
    get selectedCountState() { return this.state.selectedProduct?.inventory_count_state; }
    get requiresCorrection() { return ["applied", "review"].includes(this.selectedCountState); }
    get isPackage() { return this.state.selectedProduct?.count_method === "package"; }
    get availableRoutes() {
        return this.state.routes.filter((route) => route.stock_location_id === Number(this.state.stockLocationId));
    }
    get selectedRoute() {
        return this.availableRoutes.find((route) => route.id === Number(this.state.routeId));
    }
    onStockLocationChange(event) {
        this.state.stockLocationId = event.target.value;
        this.state.routeId = "";
    }
    get totalPhysical() {
        if (this.isPackage) {
            const eq = Number(this.state.selectedProduct.package_equivalence) || 1;
            return ((Number(this.state.bodegaPackages) || 0) + (Number(this.state.mostradorPackages) || 0)) * eq +
                (Number(this.state.bodegaLoose) || 0) + (Number(this.state.mostradorLoose) || 0);
        }
        return (Number(this.state.bodega) || 0) + (Number(this.state.mostrador) || 0);
    }
    get pendingCaptureKey() { return `jda-inventory-pending:${window.location.search}:${this.state.session?.id}`; }

    restorePendingCapture() {
        const saved = localStorage.getItem(this.pendingCaptureKey);
        this.state.pendingCapture = saved ? JSON.parse(saved) : false;
        const exception = localStorage.getItem(this.pendingCaptureKey + ":exception");
        this.state.pendingException = exception ? JSON.parse(exception) : false;
        if (this.state.pendingException) this.state.panel = "exception";
    }

    get canCapture() {
        if (this.state.locationDialogOpen || this.state.pendingException) return false;
        if (this.state.pendingCapture) return this.state.session?.state === "active" && !this.state.saving;
        const directReady = this.state.bodega !== "" && this.state.mostrador !== "";
        const packageReady = this.state.bodegaPackages !== "" && this.state.bodegaLoose !== "" &&
            this.state.mostradorPackages !== "" && this.state.mostradorLoose !== "";
        return Boolean(this.state.session?.state === "active" && this.state.session.current_task && this.state.selectedProduct &&
            (this.isPackage ? packageReady : directReady) && !this.state.saving &&
            (!this.requiresCorrection || this.state.correctionMode));
    }

    formatCurrency(value) { return new Intl.NumberFormat("es-MX", { style: "currency", currency: "MXN" }).format(Number(value) || 0); }
    message(error, fallback) { return error?.data?.message || error?.message || fallback; }
    focusSearch() { setTimeout(() => this.searchRef.el?.focus({ preventScroll: true }), 40); }
    setQuantity(field, event) { this.state[field] = event.target.value; }
    openPanel(panel) { this.state.panel = this.state.panel === panel ? "" : panel; this.state.closeConfirm = false; }

    get exceptionShelves() {
        const routeIds = new Set((this.state.session?.tasks || []).filter((t) => !t.kind || t.kind === "route").map((t) => t.physical_location_id));
        return this.state.physicalLocations.filter((s) => s.stock_location_id[0] === this.state.session.stock_location_id &&
            s.company_id[0] === this.state.session.company_id && !routeIds.has(s.id));
    }
    get hasUnconfirmedCapture() {
        return this.state.selectedProduct && [this.state.bodega, this.state.mostrador, this.state.bodegaPackages,
            this.state.bodegaLoose, this.state.mostradorPackages, this.state.mostradorLoose, this.state.comments,
            this.state.observedPrice].some((v) => v !== "");
    }
    async openException() {
        if (this.state.saving || this.state.pendingCapture || this.hasUnconfirmedCapture) {
            this.state.error = "Confirma o cancela la captura actual antes de añadir una excepción."; return;
        }
        this.state.panel = "exception";
        if (!this.state.pendingException) {
            this.state.exception = { kind: "shelf", locationId: "", query: "", matches: [], products: [] };
            await this.searchExceptionProducts();
        }
    }
    async searchExceptionProducts(event) {
        if (event) this.state.exception.query = event.target.value;
        const query = this.state.exception.query;
        try {
            const matches = await this.orm.call("pos.initial.inventory.line", "search_products_for_inventory",
                [this.state.session.id, this.token, query, 40, true]);
            if (this.state.exception.query === query) this.state.exception.matches = matches;
        } catch (error) { this.state.error = this.message(error, "No se pudieron buscar los productos."); }
    }
    toggleExceptionProduct(product) {
        if (this.state.pendingException) return;
        const selected = this.state.exception.products, index = selected.findIndex((p) => p.id === product.id);
        if (index >= 0) selected.splice(index, 1); else if (selected.length < 200) selected.push(product);
    }
    async startException() {
        if (this.state.saving || this.state.pendingCapture) return;
        if (this.hasUnconfirmedCapture) { this.state.error = "Confirma o cancela la captura actual antes de continuar."; return; }
        const choice = this.state.exception;
        const pending = this.state.pendingException || { kind: choice.kind, locationId: Number(choice.locationId) || false,
            productIds: choice.products.map((p) => p.id), key: requestKey("exception"), taskId: this.state.session.current_task?.id || false };
        if (!this.state.pendingException && (choice.kind === "shelf" ? !pending.locationId : !pending.productIds.length)) return;
        this.state.saving = true; this.state.error = "";
        this.state.pendingException = pending;
        localStorage.setItem(this.pendingCaptureKey + ":exception", JSON.stringify(pending));
        try {
            this.state.session = await this.orm.call("pos.initial.inventory.session", "start_exception", [
                [this.state.session.id], this.token, pending.kind, pending.locationId, pending.productIds, pending.key, pending.taskId,
            ]);
            localStorage.removeItem(this.pendingCaptureKey + ":exception"); this.state.pendingException = false;
            this.state.panel = ""; this.state.missing = []; this.clearCapture();
            this.showLocationNotice(); await this.refreshWorkspace();
        } catch (error) {
            if (error?.data?.name) { localStorage.removeItem(this.pendingCaptureKey + ":exception"); this.state.pendingException = false; }
            this.state.error = this.message(error, "No se recibió respuesta. Reintenta la misma excepción.");
        } finally { this.state.saving = false; }
    }

    async load() {
        this.state.loading = true;
        try {
            [this.state.stockLocations, this.state.physicalLocations, this.state.categories, this.state.incidentTypes] = await Promise.all([
                this.orm.searchRead("stock.location", [["usage", "=", "internal"], ["active", "=", true]], ["id", "complete_name"], { limit: 200, order: "complete_name" }),
                this.orm.searchRead("pos.inventory.physical.location", [["active", "=", true]], ["id", "name", "stock_location_id", "company_id", "product_count"], { limit: 500, order: "route_sequence,name" }),
                this.orm.searchRead("product.category", [], ["id", "complete_name"], { limit: 500, order: "complete_name" }),
                this.orm.call("pos.inventory.incident.type", "capture_options", []),
            ]);
            const configuration = await this.orm.call("pos.initial.inventory.session", "get_capture_configuration", []);
            this.state.inventoryType = configuration.default_inventory_type === "cyclic" ? "cyclic" : "initial";
            this.state.stockLocationId = configuration.default_stock_location_id ? String(configuration.default_stock_location_id) : "";
            this.state.cyclicPinConfigured = configuration.cyclic_pin_configured;
            this.state.cyclicPinRequired = configuration.cyclic_pin_required;
            this.state.initialPinConfigured = configuration.initial_pin_configured;
            this.state.initialPinRequired = configuration.initial_pin_required;
            this.state.routes = await this.orm.call("pos.inventory.route", "get_capture_routes", []);
            this.state.session = await this.orm.call("pos.initial.inventory.session", "get_active_for_current_user", []);
            if (this.state.session) { await this.refreshWorkspace(); this.restorePendingCapture(); }
        } catch (error) { this.state.error = this.message(error, "No se pudo cargar el conteo."); }
        finally { this.state.loading = false; }
    }

    async refreshWorkspace() {
        if (!this.state.session) return;
        const sessionId = this.state.session.id;
        const taskId = this.state.session.current_task?.id;
        const query = this.state.query;
        const requestId = this.workspaceRequestId = (this.workspaceRequestId || 0) + 1;
        const [products, lines] = await Promise.all([
            this.orm.call("pos.initial.inventory.line", "search_products_for_inventory", [sessionId, this.token, query, 100]),
            this.orm.call("pos.initial.inventory.line", "get_inventory_lines", [sessionId, this.token, "", 300]),
        ]);
        if (requestId !== this.workspaceRequestId || this.state.session?.id !== sessionId ||
            this.state.session.current_task?.id !== taskId || this.state.query !== query) return false;
        this.state.products = products;
        this.state.lines = lines;
        return true;
    }

    async refreshSharedStatus() {
        const originalSession = this.state.session;
        if (!originalSession?.run_id || this.state.saving || this.state.pendingCapture || this.state.pendingException || this.sharedStatusLoading) return;
        this.sharedStatusLoading = true;
        try {
            const payload = await this.orm.call("pos.initial.inventory.session", "get_shared_status", [[originalSession.id], originalSession.token]);
            if (this.state.session === originalSession && !this.state.saving) this.state.session = payload;
        } catch (error) {
            // Foreground actions display authorization/network errors; polling
            // must not repeatedly interrupt an operator who is counting.
        } finally { this.sharedStatusLoading = false; }
    }

    async startSession(resume = false) {
        this.state.error = "";
        if (!this.state.pin) { this.state.error = "Captura tu PIN individual."; return; }
        if (!resume && (!this.state.stockLocationId || (!this.selectedRoute && this.state.routeId !== "exception"))) {
            this.state.error = "Selecciona una ruta de inventariado definida por el administrador."; return;
        }
        this.state.saving = true;
        try {
            this.state.session = resume
                ? await this.orm.call("pos.initial.inventory.session", "resume_with_pin", [this.state.pin, this.state.cyclicPin, this.state.initialPin])
                : this.state.routeId === "exception"
                ? await this.orm.call("pos.initial.inventory.session", "start_exception_session", [this.state.pin, this.state.inventoryType, Number(this.state.stockLocationId), this.state.cyclicPin, this.state.initialPin])
                : await this.orm.call("pos.initial.inventory.session", "start_from_inventory", [
                    this.state.pin, false, this.state.inventoryType, Number(this.state.stockLocationId),
                    false, false,
                    this.state.cyclicPin,
                    Number(this.state.routeId) || false,
                    this.state.initialPin,
                ]);
            this.state.pin = "";
            this.state.cyclicPin = "";
            this.state.initialPin = "";
            this.restorePendingCapture();
            await this.refreshWorkspace();
            if (this.state.session.exception_only && !this.state.session.current_task) {
                this.state.panel = "exception";
                await this.searchExceptionProducts();
            }
            this.showLocationNotice();
            this.focusSearch();
        } catch (error) { this.state.error = this.message(error, "No se pudo iniciar la sesión."); }
        finally { this.state.saving = false; }
    }

    onSearch(event) {
        this.state.query = event.target.value;
        clearTimeout(this.searchTimer);
        this.searchTimer = setTimeout(() => this.refreshWorkspace().catch((error) => {
            this.state.error = this.message(error, "No se pudo buscar el producto.");
        }), 250);
    }
    async onSearchKeydown(event) {
        if (!["Enter", "Tab"].includes(event.key)) return;
        const code = event.target.value.trim();
        if (!code) return;
        event.preventDefault();
        event.stopPropagation();
        clearTimeout(this.searchTimer);
        await this.onBarcode(code, true);
    }
    async onBarcode(code, allowSingleMatch = false) {
        if (this.state.locationDialogOpen || this.state.saving || this.state.pendingCapture || !this.state.session?.current_task || this.state.session.state !== "active") return;
        clearTimeout(this.searchTimer);
        this.state.query = code;
        try {
            if (await this.refreshWorkspace() === false) return;
        } catch (error) {
            this.state.error = this.message(error, "No se pudo buscar el código. Reintenta el escaneo.");
            return;
        }
        const exact = this.state.products.find((product) => product.barcodes.includes(code) || product.default_code === code);
        if (exact) await this.selectProduct(exact);
        else if (allowSingleMatch && this.state.products.length === 1) await this.selectProduct(this.state.products[0]);
        else if (this.state.session.exception_kind === "products_exception") this.state.error = "Este código no pertenece a los productos seleccionados para la excepción.";
        else { this.state.panel = "unregistered"; this.state.unregistered.barcode = code; this.notification.add("Código no localizado. Registra el producto sin alta.", { type: "warning" }); }
    }

    async selectProduct(product) {
        if (this.state.locationDialogOpen || this.state.saving || this.state.pendingCapture) return;
        const sessionId = this.state.session?.id;
        const taskId = this.state.session?.current_task?.id;
        let decision = false;
        if (product.location_names?.length && !product.expected_here) {
            this.state.locationDialogOpen = true;
            this.state.selectedProduct = false;
            try {
                decision = await new Promise((resolve) => {
                    this.dialog.add(InventoryLocationDialog, {
                        productName: product.name,
                        habitualNames: product.location_names.join(", "),
                        currentName: this.state.session.current_task.name,
                        choose: resolve,
                    }, { onClose: () => resolve(false) });
                });
            } finally { this.state.locationDialogOpen = false; }
            if (!decision || this.state.session?.id !== sessionId ||
                this.state.session?.current_task?.id !== taskId || this.state.session.state !== "active") return;
        }
        this.state.locationDecision = decision;
        this.state.selectedProduct = product;
        this.state.bodega = ""; this.state.mostrador = ""; this.state.bodegaPackages = ""; this.state.bodegaLoose = "";
        this.state.mostradorPackages = ""; this.state.mostradorLoose = ""; this.state.incidence = "none";
        this.state.comments = ""; this.state.observedPrice = "";
        this.state.correctionMode = "";
        this.state.panel = "";
    }

    async capture() {
        if (!this.canCapture) return;
        this.state.saving = true; this.state.error = "";
        const payload = this.state.pendingCapture || {
            task_id: this.state.session.current_task.id, product_id: this.state.selectedProduct.id,
            request_key: requestKey("count"), bodega: this.state.bodega, mostrador: this.state.mostrador,
            bodega_packages: this.state.bodegaPackages, bodega_loose: this.state.bodegaLoose,
            mostrador_packages: this.state.mostradorPackages, mostrador_loose: this.state.mostradorLoose,
            incidence_type: this.state.incidence, comments: this.state.comments, observed_price: this.state.observedPrice,
            correction_mode: this.state.correctionMode || false,
            location_decision: this.state.locationDecision || false,
        };
        try {
            // Persist before sending; retries and page reloads must reuse the exact operation.
            localStorage.setItem(this.pendingCaptureKey, JSON.stringify(payload));
            this.state.pendingCapture = payload;
            const line = await this.orm.call("pos.initial.inventory.line", "capture_from_inventory", [this.state.session.id, this.token, payload]);
            localStorage.removeItem(this.pendingCaptureKey);
            this.state.pendingCapture = false;
            const product = this.state.products.find((item) => item.id === line.product_id);
            if (product) product.inventory_count_state = line.state;
            if (this.state.selectedProduct?.id === line.product_id) {
                this.state.selectedProduct.inventory_count_state = line.state;
            }
            const index = this.state.lines.findIndex((item) => item.product_id === line.product_id);
            if (index >= 0) this.state.lines.splice(index, 1, line); else this.state.lines.unshift(line);
            if (line.state === "recount") this.notification.add("Diferencia detectada: realiza un segundo conteo ciego.", { type: "warning" });
            else if (line.state === "final") this.notification.add("Los dos conteos difieren. Confirma la cantidad final.", { type: "warning" });
            else { this.notification.add(line.state === "review" ? "Conteo enviado a revisión." : "Conteo conciliado y aplicado.", { type: line.state === "review" ? "warning" : "success" }); this.clearCapture(); }
            await this.refreshSession();
        } catch (error) {
            // An explicit server exception rolls back the operation; a transport failure is uncertain.
            if (error?.data?.name) {
                localStorage.removeItem(this.pendingCaptureKey);
                this.state.pendingCapture = false;
            }
            this.state.error = this.message(error, "No se pudo registrar el conteo. Reintenta la confirmación pendiente.");
        }
        finally { this.state.saving = false; }
    }

    clearCapture() { this.state.locationDecision = false; this.state.selectedProduct = false; this.state.query = ""; this.state.correctionMode = ""; this.focusSearch(); }
    async refreshSession() {
        const current = await this.orm.call("pos.initial.inventory.session", "get_active_for_current_user", [this.token]);
        if (current) this.state.session = current;
        await this.refreshWorkspace();
    }
    async togglePause() {
        if (this.state.pendingCapture || this.state.pendingException || this.state.saving) { this.state.error = "Resuelve primero la confirmación pendiente."; return; }
        try {
            const method = this.state.session.state === "paused" ? "resume_session" : "pause_session";
            this.state.session = await this.orm.call("pos.initial.inventory.session", method, [[this.state.session.id], this.token]);
        } catch (error) { this.state.error = this.message(error, "No se pudo cambiar el estado de la sesión."); }
    }
    async finishTask() {
        if (this.state.pendingCapture || this.state.pendingException || this.state.saving) { this.state.error = "Resuelve primero la confirmación pendiente."; return; }
        this.state.saving = true;
        try {
            const result = await this.orm.call("pos.initial.inventory.session", "finish_current_task", [[this.state.session.id], this.token, this.state.session.current_task?.id || false]);
            this.state.session = result.session;
            this.state.missing = result.missing || [];
            this.state.panel = result.needs_resolution ? "missing" : "";
            if (!result.needs_resolution) { this.showLocationNotice(); this.clearCapture(); await this.refreshWorkspace(); }
        } catch (error) { this.state.error = this.message(error, "No se pudo terminar la ubicación."); }
        finally { this.state.saving = false; }
    }
    async returnToPreviousTask() {
        if (this.state.pendingCapture || this.state.pendingException || this.state.saving) { this.state.error = "Resuelve primero la confirmación pendiente."; return; }
        this.state.saving = true;
        try {
            this.state.session = await this.orm.call("pos.initial.inventory.session", "return_to_previous_task", [
                [this.state.session.id], this.token,
                this.state.session.current_task?.id || false, this.state.session.previous_employee_task?.id || false,
            ]);
            this.state.panel = ""; this.state.missing = []; this.state.closeConfirm = false;
            this.clearCapture();
            this.showLocationNotice("info");
            await this.refreshWorkspace();
        } catch (error) { this.state.error = this.message(error, "No se pudo volver al anaquel anterior."); }
        finally { this.state.saving = false; }
    }
    async checkAvailableLocation() {
        if (this.state.saving || this.state.pendingCapture || this.state.pendingException) return;
        this.state.saving = true;
        try {
            this.state.session = await this.orm.call("pos.initial.inventory.session", "claim_next_location", [[this.state.session.id], this.token]);
            this.showLocationNotice("info");
            await this.refreshWorkspace();
        } catch (error) { this.state.error = this.message(error, "No se pudo consultar la siguiente ubicación."); }
        finally { this.state.saving = false; }
    }
    async resolveMissing(item, resolution) {
        if (this.state.pendingCapture || this.state.pendingException || this.state.saving) { this.state.error = "Resuelve primero la confirmación pendiente."; return; }
        try {
            const destination = resolution === "relocated" ? Number(this.state.missingDestinationId) || false : false;
            if (resolution === "relocated" && !destination) { this.state.error = "Selecciona la nueva ubicación del producto."; return; }
            await this.orm.call("pos.initial.inventory.missing", "resolve_missing", [this.state.session.id, this.token, item.id, resolution, requestKey("missing"), "", destination]);
            this.state.missing = this.state.missing.filter((record) => record.id !== item.id);
            if (resolution === "missing_count") { this.state.query = item.barcode || item.default_code; await this.refreshWorkspace(); const product = this.state.products.find((entry) => entry.id === item.product_id); if (product) this.selectProduct(product); }
            if (!this.state.missing.length) this.state.panel = "";
        } catch (error) { this.state.error = this.message(error, "No se pudo resolver el producto."); }
    }
    async reportUnregistered() {
        if (this.state.saving || this.state.pendingCapture || this.state.pendingException) return;
        const item = this.state.unregistered;
        try {
            await this.orm.call("pos.initial.inventory.unregistered", "report_from_inventory", [this.state.session.id, this.token, item.description, item.barcode, item.quantity, item.comments, requestKey("unregistered")]);
            this.state.unregistered = { description: "", barcode: "", quantity: "1", comments: "" }; this.state.panel = "";
            this.notification.add("Producto reportado para alta, sin afectar existencias.", { type: "success" });
        } catch (error) { this.state.error = this.message(error, "No se pudo reportar el producto."); }
    }
    async relocateSelected() {
        if (this.state.saving || this.state.pendingCapture || this.state.pendingException) return;
        if (!this.state.relocation.destinationId) return;
        const productIds = this.state.relocation.productIds.length
            ? [...this.state.relocation.productIds]
            : (this.state.selectedProduct ? [this.state.selectedProduct.id] : []);
        if (!productIds.length && !this.state.relocation.categoryId) { this.state.error = "Selecciona productos o una categoría."; return; }
        if (!this.state.relocation.confirm) { this.state.relocation.confirm = true; return; }
        try {
            const result = await this.orm.call("pos.initial.inventory.session", "relocate_products", [[this.state.session.id], this.token, productIds, Number(this.state.relocation.destinationId), requestKey("relocate"), this.state.relocation.replaceExisting, Number(this.state.relocation.categoryId) || false]);
            this.state.panel = ""; this.state.relocation = { destinationId: "", categoryId: "", productIds: [], replaceExisting: false, confirm: false };
            this.notification.add(`${result.count} productos reubicados en ${result.location}.`, { type: "success" }); await this.refreshWorkspace();
        } catch (error) { this.state.error = this.message(error, "No se pudo reubicar el producto."); }
    }
    toggleRelocationProduct(productId) {
        const index = this.state.relocation.productIds.indexOf(productId);
        if (index >= 0) this.state.relocation.productIds.splice(index, 1);
        else this.state.relocation.productIds.push(productId);
        this.state.relocation.confirm = false;
    }
    async closeSession() {
        if (this.state.pendingCapture || this.state.pendingException || this.state.saving) { this.state.error = "Resuelve primero la confirmación pendiente."; return; }
        if (!this.state.closeConfirm) { this.state.closeConfirm = true; this.state.panel = ""; return; }
        try {
            await this.orm.call("pos.initial.inventory.session", "close_session", [[this.state.session.id], this.token]);
            this.dismissLocationNotice();
            this.state.session = false; this.state.products = []; this.state.lines = []; this.state.missing = []; this.state.closeConfirm = false; this.clearCapture();
            this.notification.add("Sesión cerrada.", { type: "success" });
        } catch (error) { this.state.error = this.message(error, "No se pudo cerrar la sesión."); }
    }
}

registry.category("actions").add("pos_inventario_inicial.capture", InitialInventoryClientAction);
