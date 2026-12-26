/** @odoo-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Dialog } from "@web/core/dialog/dialog";


const STEP = 25;
let mapIdSequence = 0;
// Map IDs are identifiers, not secrets. randomUUID is unavailable on HTTP origins.
function newMapId(plan) {
    const used = new Set(["entry", ...(plan.elements || []).map((item) => item.id), ...(plan.sections || []).map((section) => section.id)]);
    const source = globalThis.crypto;
    let candidate = "";
    try {
        if (typeof source?.randomUUID === "function") {
            candidate = source.randomUUID();
        } else if (typeof source?.getRandomValues === "function") {
            const bytes = source.getRandomValues(new Uint8Array(16));
            candidate = Array.from(bytes, (value) => value.toString(16).padStart(2, "0")).join("");
        }
    } catch {
        // A local identifier is sufficient if the browser cannot provide random bytes.
    }
    if (typeof candidate === "string" && candidate && !used.has(candidate) && candidate.length <= 80) return candidate;
    do {
        mapIdSequence += 1;
        candidate = `map-${Date.now().toString(36)}-${mapIdSequence.toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    } while (used.has(candidate));
    return candidate;
}
const snap = (n) => Math.round(n / STEP) * STEP;
const rotate = (x, y, angle) => { const a = angle * Math.PI / 180; return [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)]; };
export function rotatedBounds(r) {
    const a = (r.rotation || 0) * Math.PI / 180;
    const w = Math.abs(Math.cos(a)) * r.w + Math.abs(Math.sin(a)) * r.h;
    const h = Math.abs(Math.sin(a)) * r.w + Math.abs(Math.cos(a)) * r.h;
    return { x: r.x + (r.w - w) / 2, y: r.y + (r.h - h) / 2, w, h };
}
export function fitsFloor(r, width, height) {
    const b = rotatedBounds(r);
    return [r.x, r.y, r.w, r.h, r.rotation || 0].every(Number.isFinite) && r.x >= 0 && r.y >= 0 && r.w >= 25 && r.h >= 25 && b.x >= -1e-7 && b.y >= -1e-7 && b.x + b.w <= width + 1e-7 && b.y + b.h <= height + 1e-7;
}
export function shelfAccess(r) {
    const gap = r.rotation ? 35 : STEP;
    const points = { top: [0, -r.h / 2 - gap], bottom: [0, r.h / 2 + gap], left: [-r.w / 2 - gap, 0], right: [r.w / 2 + gap, 0] };
    const p = rotate(...points[r.side], r.rotation || 0);
    return [snap(r.x + r.w / 2 + p[0]), snap(r.y + r.h / 2 + p[1])];
}
export function buildWalkGrid(elements, width = 1000, height = 700) {
    const occupied = new Set();
    for (const r of elements) {
        if (r.kind === "label") continue;
        const b = rotatedBounds(r), cx = r.x + r.w / 2, cy = r.y + r.h / 2;
        for (let x = Math.max(0, Math.floor((b.x - 15) / STEP) * STEP); x <= Math.min(width, b.x + b.w + 15); x += STEP) {
            for (let y = Math.max(0, Math.floor((b.y - 15) / STEP) * STEP); y <= Math.min(height, b.y + b.h + 15); y += STEP) {
                const p = rotate(x - cx, y - cy, -(r.rotation || 0));
                if (Math.abs(p[0]) < r.w / 2 + 10 && Math.abs(p[1]) < r.h / 2 + 10) occupied.add(`${x},${y}`);
            }
        }
    }
    return occupied;
}
// Paths stay on the walkable grid, including rotated obstacles; inaccessible targets have no fallback.
export function walkingPath(start, end, elements, width = 1000, height = 700, grid = null) {
    const a = start.map(snap), b = end.map(snap), occupied = grid || buildWalkGrid(elements, width, height);
    const key = (p) => p.join(",");
    const valid = ([x, y]) => x >= 0 && y >= 0 && x <= width && y <= height && !occupied.has(`${x},${y}`);
    if (!valid(a) || !valid(b)) return null;
    const queue = [a], previous = new Map([[key(a), null]]);
    for (let i = 0; i < queue.length; i++) {
        const p = queue[i];
        if (key(p) === key(b)) {
            const path = [];
            for (let at = p; at; at = previous.get(key(at))) path.push(at);
            return path.reverse();
        }
        for (const [dx, dy] of [[STEP, 0], [0, STEP], [-STEP, 0], [0, -STEP]]) {
            const next = [p[0] + dx, p[1] + dy];
            if (valid(next) && !previous.has(key(next))) { previous.set(key(next), p); queue.push(next); }
        }
    }
    return null;
}

export class WarehouseMap extends Component {
    static template = "pos_inventario_inicial.WarehouseMap";
    static props = { plan: Object, session: { type: Object, optional: true }, tasks: { type: Array, optional: true },
        editable: { type: Boolean, optional: true }, selected: { type: String, optional: true }, onSelect: { type: Function, optional: true },
        onMove: { type: Function, optional: true }, onTransform: { type: Function, optional: true }, onEditStart: { type: Function, optional: true }, snapToGrid: { type: Boolean, optional: true }, section: { type: Object, optional: true }, onShelfOpen: { type: Function, optional: true }, highlightedShelves: { type: Array, optional: true }, compact: { type: Boolean, optional: true }, activeMarker: { type: Boolean, optional: true }, onMarkerSelect: { type: Function, optional: true }, warehouseAppearance: { type: Boolean, optional: true } };
    setup() { this.svg = useRef("mapSvg"); this.canvas = useRef("mapCanvas"); this.dialog = useService("dialog"); this.drag = null; this.pan = null; this.suppressClick = false; this.state = useState({ zoom: 1, angle: 0, panning: false }); }
    openDetails(item) {
        if (this.suppressClick || this.props.editable || item.kind !== "shelf") return;
        if (this.props.onShelfOpen) { this.props.onShelfOpen(item); return; }
        this.dialog.add(ShelfDetailsDialog, { planId: this.props.plan.id, shelf: item, session: this.props.session });
    }
    shelfKey(event, item) {
        if (!this.props.editable && item.kind === "shelf" && (event.key === "Enter" || event.key === " ")) {
            event.preventDefault(); this.openDetails(item);
        }
    }
    zoom(delta) { this.state.zoom = Math.max(100, Math.min(300, Math.round(this.state.zoom * 100 + delta * 100))) / 100; }
    setZoom(event) {
        const value = Number(event.target.value);
        if (event.target.value.trim() && Number.isFinite(value)) this.state.zoom = Math.max(100, Math.min(300, Math.round(value))) / 100;
        event.target.value = Math.round(this.state.zoom * 100);
    }
    zoomKey(event) {
        if (event.key === "Enter") { event.preventDefault(); this.setZoom(event); event.target.blur(); }
        if (event.key === "Escape") { event.target.value = Math.round(this.state.zoom * 100); event.target.blur(); }
    }
    wheelZoom(event) {
        if (event.ctrlKey || event.metaKey || !event.deltaY) return;
        const delta = event.deltaY < 0 ? 0.1 : -0.1;
        if ((delta < 0 && this.state.zoom <= 1) || (delta > 0 && this.state.zoom >= 3)) return;
        event.preventDefault(); this.zoom(delta);
    }
    rotateView() { this.state.angle = (this.state.angle + 90) % 360; }
    resetView() { this.state.zoom = 1; this.state.angle = 0; if (this.canvas.el) { this.canvas.el.scrollLeft = 0; this.canvas.el.scrollTop = 0; } }
    panStart(event) {
        if (!this.props.compact || this.props.editable || (event.pointerType === "mouse" && event.button !== 0)) return;
        this.suppressClick = false;
        this.pan = { id: event.pointerId, x: event.clientX, y: event.clientY, left: this.canvas.el.scrollLeft, top: this.canvas.el.scrollTop, moved: false };
    }
    panMove(event) {
        const p = this.pan;
        if (!p || p.id !== event.pointerId) return;
        const dx = event.clientX - p.x, dy = event.clientY - p.y;
        if (!p.moved && Math.hypot(dx, dy) < 5) return;
        if (!p.moved) { p.moved = true; this.state.panning = true; this.canvas.el.setPointerCapture(event.pointerId); }
        event.preventDefault(); this.canvas.el.scrollLeft = p.left - dx; this.canvas.el.scrollTop = p.top - dy;
    }
    panEnd(event) {
        if (!this.pan || this.pan.id !== event.pointerId) return;
        this.suppressClick = this.pan.moved; this.pan = null; this.state.panning = false;
        if (this.suppressClick) setTimeout(() => { this.suppressClick = false; }, 0);
    }
    selectSearchMarker(marker) { if (!this.suppressClick) this.props.onMarkerSelect?.(marker); }
    get width() { return this.props.plan.width || 1000; }
    get height() { return this.props.plan.height || 700; }
    get viewBounds() { const s = this.props.section; return s ? { x:s.x, y:s.y, w:s.w, h:s.h } : { x:-50, y:-50, w:this.width + 100, h:this.height + 100 }; }
    get viewBox() { const b = this.viewBounds, swap = this.state.angle % 180 !== 0, w = swap ? b.h : b.w, h = swap ? b.w : b.h; return `${b.x + (b.w - w) / 2} ${b.y + (b.h - h) / 2} ${w} ${h}`; }
    get viewRotation() { const b = this.viewBounds; return `rotate(${this.state.angle} ${b.x + b.w / 2} ${b.y + b.h / 2})`; }
    get mapStyle() {
        const bounds = this.viewBounds;
        const ratio = this.state.angle % 180 ? bounds.h / bounds.w : bounds.w / bounds.h;
        const height = this.props.compact ? 72 : 65;
        return `width:min(${this.state.zoom * 100}%, ${height * ratio * this.state.zoom}vh);height:auto;max-height:none`;
    }
    get gridX() { return Array.from({ length: Math.ceil(this.width / 100) - 1 }, (_, i) => (i + 1) * 100); }
    get gridY() { return Array.from({ length: Math.ceil(this.height / 100) - 1 }, (_, i) => (i + 1) * 100); }
    transform(item) { return `rotate(${item.rotation || 0} ${item.x + item.w / 2} ${item.y + item.h / 2})`; }
    paint(item) {
        const color = item.color || (item.kind === "obstacle" ? "#647c75" : "#e2ece9");
        const rgb = color.slice(1).match(/../g).map((v) => parseInt(v, 16));
        return `--item-color:${color};--item-ink:${rgb[0] * .299 + rgb[1] * .587 + rgb[2] * .114 > 150 ? '#173a33' : '#ffffff'}`;
    }
    handles(item) { return [[-1,-1],[1,-1],[1,1],[-1,1]].map(([sx,sy]) => ({ id: `${sx},${sy}`, sx, sy, x: item.x + (sx + 1) * item.w / 2, y: item.y + (sy + 1) * item.h / 2 })); }
    get elements() {
        const section = this.props.section;
        if (!section) return this.props.plan.elements;
        return this.props.plan.elements.filter((item) => {
            const x = item.x + item.w / 2, y = item.y + item.h / 2;
            return x >= section.x && x < section.x + section.w && y >= section.y && y < section.y + section.h;
        });
    }
    get searchMarkers() {
        const ids = new Set(this.props.highlightedShelves || []);
        return this.elements.filter((item) => item.kind === "shelf" && ids.has(item.shelf_id)).map((item) => ({
            id: item.id, shelf_id: item.shelf_id, label: item.label, x: item.x + item.w / 2, y: item.y + item.h / 2,
        }));
    }
    markerKey(event, marker) {
        if (this.props.onMarkerSelect && (event.key === "Enter" || event.key === " ")) {
            event.preventDefault(); event.stopPropagation(); this.props.onMarkerSelect(marker);
        }
    }
    get tasks() { return this.props.session?.tasks || this.props.tasks || []; }
    get currentId() { return this.props.session?.current_task?.physical_location_id; }
    get occupiedIds() { return new Set((this.props.session?.occupied_locations || []).map((s) => s.physical_location_id)); }
    status(item) {
        if (item.kind === "label") return "label";
        if (item.kind !== "shelf") return "obstacle";
        if (item.shelf_id === this.currentId) return "current";
        if (this.occupiedIds.has(item.shelf_id)) return "occupied";
        const task = this.tasks.find((s) => s.physical_location_id === item.shelf_id);
        return task?.state === "done" ? "done" : task?.state === "active" ? "occupied" : task ? "pending" : "shelf";
    }
    order(item) { const i = this.tasks.findIndex((s) => s.physical_location_id === item.shelf_id); return i < 0 ? "" : `${i + 1} · `; }
    label(item) {
        return this.order(item) + item.label;
    }
    labelWidth(item) { return this.label(item).length * 8 > item.w - 12 ? Math.max(1, item.w - 12) : undefined; }
    shelfPlateWidth(item) { return Math.min(item.w - 6, Math.max(20, this.label(item).length * 8 + 8)); }
    shelfCorners(item) { return [[item.x + 3, item.y + 3], [item.x + item.w - 3, item.y + 3], [item.x + 3, item.y + item.h - 3], [item.x + item.w - 3, item.y + item.h - 3]]; }
    shelfTiles(item) {
        const w = Math.max(1, item.w - 8), h = Math.max(1, item.h - 8);
        let cols = Math.max(1, Math.floor(w / 24)), rows = Math.max(1, Math.floor(h / 24));
        while (cols * rows > 96) { if (cols >= rows) cols--; else rows--; }
        const cw = w / cols, ch = h / rows, tiles = [];
        for (let row = 0; row < rows; row++) for (let col = 0; col < cols; col++) {
            tiles.push({ id: `${row}-${col}`, x: item.x + 4 + col * cw, y: item.y + 4 + row * ch, w: cw, h: ch });
        }
        return tiles;
    }
    get navigation() {
        const session = this.props.session;
        let stops = this.tasks;
        if (session) {
            if (!session.current_task) return { lines: [], warnings: ["No tienes un anaquel asignado. Consulta disponibilidad o reanuda tu sesión."] };
            const rest = (session.is_correcting || session.is_exception) && session.reserved_task ? [session.reserved_task] : stops.filter((s) =>
                s.state === "pending" && !this.occupiedIds.has(s.physical_location_id));
            stops = [session.current_task, ...rest];
        }
        const lines = [], warnings = [];
        const grid = buildWalkGrid(this.props.plan.elements, this.width, this.height);
        let from = [this.props.plan.entry.x, this.props.plan.entry.y];
        for (const stop of stops) {
            const shelf = this.props.plan.elements.find((e) => e.kind === "shelf" && e.shelf_id === stop.physical_location_id);
            if (!shelf) { warnings.push(`Falta colocar ${stop.name} en el plano.`); break; }
            const target = shelfAccess(shelf), path = walkingPath(from, target, this.props.plan.elements, this.width, this.height, grid);
            if (!path) { warnings.push(`No hay paso libre hacia ${stop.name}. Revisa la entrada, los obstáculos y el lado de acceso.`); break; }
            lines.push({ id: shelf.id, points: path.map((p) => p.join(",")).join(" "), target, label: stop.name });
            from = target;
        }
        return { lines, warnings };
    }
    point(event) {
        const p = this.svg.el.createSVGPoint(); p.x = event.clientX; p.y = event.clientY;
        return p.matrixTransform(this.svg.el.getScreenCTM().inverse());
    }
    down(event, item, mode = "move", corner = null) {
        if (!this.props.editable) return;
        event.preventDefault(); event.stopPropagation();
        this.props.onSelect(item.id);
        this.props.onEditStart?.();
        const p = this.point(event);
        const cx = item.x + (item.w || 0) / 2, cy = item.y + (item.h || 0) / 2;
        const offset = corner ? rotate(corner.sx * item.w / 2, corner.sy * item.h / 2, item.rotation || 0) : [0, 0];
        this.drag = { id: item.id, mode, corner, item: { ...item }, dx: p.x - item.x, dy: p.y - item.y,
            resizeDx: p.x - cx - offset[0], resizeDy: p.y - cy - offset[1], angle: Math.atan2(p.y - cy, p.x - cx) * 180 / Math.PI };
        this.svg.el.setPointerCapture(event.pointerId);
    }
    move(event) {
        if (!this.drag || !this.props.editable) return;
        const p = this.point(event), d = this.drag, r = d.item;
        const round = this.props.snapToGrid ? snap : Math.round;
        if (d.id === "entry") {
            this.props.onMove(d.id, Math.max(0, Math.min(this.width, round(p.x - d.dx))), Math.max(0, Math.min(this.height, round(p.y - d.dy))));
            return;
        }
        let next = { ...r };
        if (d.mode === "rotate") {
            let angle = (Math.atan2(p.y - r.y - r.h / 2, p.x - r.x - r.w / 2) * 180 / Math.PI - d.angle + (r.rotation || 0) + 720) % 360;
            next.rotation = (event.shiftKey ? Math.round(angle / 15) * 15 : Math.round(angle)) % 360;
        } else if (d.mode === "resize") {
            const { sx, sy } = d.corner;
            const offset = rotate(-sx * r.w / 2, -sy * r.h / 2, r.rotation || 0);
            const fixed = [r.x + r.w / 2 + offset[0], r.y + r.h / 2 + offset[1]];
            const local = rotate(p.x - d.resizeDx - fixed[0], p.y - d.resizeDy - fixed[1], -(r.rotation || 0));
            next.w = Math.max(25, round(sx * local[0])); next.h = Math.max(25, round(sy * local[1]));
            const center = rotate(sx * next.w / 2, sy * next.h / 2, r.rotation || 0);
            next.x = fixed[0] + center[0] - next.w / 2; next.y = fixed[1] + center[1] - next.h / 2;
        } else {
            next.x = round(p.x - d.dx); next.y = round(p.y - d.dy);
            const bounds = rotatedBounds(next);
            next.x += Math.max(0, -bounds.x) - Math.max(0, bounds.x + bounds.w - this.width);
            next.y += Math.max(0, -bounds.y) - Math.max(0, bounds.y + bounds.h - this.height);
        }
        if (fitsFloor(next, this.width, this.height)) this.props.onTransform?.(d.id, next);
    }
    up() { this.drag = null; }

}

class ShelfDetailsDialog extends Component {
    static template = "pos_inventario_inicial.ShelfDetailsDialog";
    static components = { Dialog };
    static props = { close: Function, planId: Number, shelf: Object, session: { type: Object, optional: true }, virtualStore: { type: Boolean, optional: true } };
    setup() {
        this.orm = useService("orm");
        this.state = useState({ loading: true, error: "", data: null, query: "" });
        onWillStart(async () => {
            try {
                const session = this.props.session;
                this.state.data = await this.orm.call("pos.inventory.map", "shelf_details", [
                    [this.props.planId], this.props.shelf.shelf_id, session?.id || false, session?.token || false,
                ]);
            } catch (error) {
                this.state.error = error?.data?.message || "No se pudo consultar el anaquel. Inténtalo de nuevo.";
            } finally { this.state.loading = false; }
        });
    }
    get filteredItems() {
        const query = this.state.query.trim().toLocaleLowerCase();
        const items = this.state.data?.items || [];
        return query ? items.filter((item) => [item.name, item.sku].some((value) => (value || "").toLocaleLowerCase().includes(query))) : items;
    }
    formatDate(value) {
        if (!value) return "—";
        const d = new Date(value.replace(" ", "T") + "Z");
        return Number.isNaN(d.getTime()) ? value : d.toLocaleString();
    }
    quantity(value) {
        return value === null || value === undefined ? "—" : new Intl.NumberFormat(undefined, { maximumFractionDigits: 4 }).format(value);
    }
}

export class WarehouseMapEditor extends Component {
    static template = "pos_inventario_inicial.WarehouseMapEditor";
    static components = { WarehouseMap };
    setup() {
        this.orm = useService("orm"); this.notification = useService("notification"); this.action = useService("action"); this.dialog = useService("dialog");
        this.history = []; this.future = []; this.gesture = null;
        this.state = useState({ loading: true, saving: false, error: "", plan: null, selected: "", shelfId: "", shelves: [], routes: [], routeId: "", tasks: [], dirty: false,
            canvasWidth: 1000, canvasHeight: 700, snap: false, canUndo: false, canRedo: false, sectionId: "", sectionName: "" });
        this.select = (id) => { this.state.selected = id; };
        this.editStart = () => { this.gesture = this.snapshot(); };
        this.transform = (id, values) => {
            if (this.state.saving) return;
            const item = id === "entry" ? this.state.plan.entry : this.state.plan.elements.find((e) => e.id === id);
            if (!item || Object.keys(values).every((key) => item[key] === values[key])) return;
            if (this.gesture) { this.checkpoint(this.gesture); this.gesture = null; }
            Object.assign(item, values); this.state.dirty = true;
        };
        this.move = (id, x, y) => this.transform(id, { x, y });
        onWillStart(async () => {
            try {
                const [plan] = await this.orm.read("pos.inventory.map", [this.props.action.params.map_id], ["name", "layout", "company_id", "stock_location_id"]);
                this.state.plan = { width: 1000, height: 700, background: "#f7faf9", sections: [], ...plan.layout, name: plan.name, id: plan.id };
                this.syncSize();
                const scope = [["company_id", "=", plan.company_id[0]], ["stock_location_id", "=", plan.stock_location_id[0]], ["active", "=", true]];
                [this.state.shelves, this.state.routes] = await Promise.all([
                    this.orm.searchRead("pos.inventory.physical.location", scope, ["name"]),
                    this.orm.searchRead("pos.inventory.route", scope, ["name"]),
                ]);
                for (const e of this.state.plan.elements) {
                    e.rotation ??= 0; e.color ||= e.kind === "obstacle" ? "#647c75" : "#e2ece9";
                    if (e.kind === "shelf") e.label = this.state.shelves.find((s) => s.id === e.shelf_id)?.name || e.label;
                }
            } catch (e) { this.state.error = e.data?.message || e.message; }
            finally { this.state.loading = false; }
        });
    }
    get selected() { return this.state.selected === "entry" ? this.state.plan.entry : this.state.plan?.elements.find((e) => e.id === this.state.selected); }
    details() {
        if (this.selected?.kind === "shelf") this.dialog.add(ShelfDetailsDialog, { planId: this.state.plan.id, shelf: this.selected });
    }
    get unusedShelves() { return this.state.shelves.filter((s) => !this.state.plan.elements.some((e) => e.shelf_id === s.id)); }
    snapshot() { const { width, height, background, entry, elements, sections } = this.state.plan; return JSON.parse(JSON.stringify({ width, height, background, entry, elements, sections })); }
    get section() { return this.state.plan?.sections.find((s) => s.id === this.state.sectionId); }
    selectSection(event) { this.state.sectionId = event.target.value; this.state.selected = ""; }
    addSection() {
        const name = this.state.sectionName.trim(); if (!name || this.state.plan.sections.length >= 30) return;
        this.checkpoint(); const p = this.state.plan;
        const section = { id: newMapId(p), name, x: 0, y: 0, w: p.width, h: p.height };
        p.sections.push(section); this.state.sectionId = section.id; this.state.sectionName = ""; this.state.dirty = true;
    }
    changeSection(field, event) {
        const s = this.section; if (!s) return; const value = field === "name" ? event.target.value.trim() : Number(event.target.value);
        const next = { ...s, [field]: value }, p = this.state.plan;
        if (!next.name || next.name.length > 80 || ![next.x,next.y,next.w,next.h].every(Number.isFinite) || next.x < 0 || next.y < 0 || next.w < 25 || next.h < 25 || next.x + next.w > p.width || next.y + next.h > p.height) { this.state.error = "Revisa el nombre y los límites de la sección dentro del plano."; event.target.value = s[field]; return; }
        this.checkpoint(); Object.assign(s, next); this.state.error = ""; this.state.dirty = true;
    }
    removeSection() { if (!this.section) return; this.checkpoint(); this.state.plan.sections = this.state.plan.sections.filter((s) => s.id !== this.state.sectionId); this.state.sectionId = ""; this.state.dirty = true; }
    syncSize() { this.state.canvasWidth = this.state.plan.width; this.state.canvasHeight = this.state.plan.height; }
    syncHistory() { this.state.canUndo = !!this.history.length; this.state.canRedo = !!this.future.length; }
    checkpoint(value = null) { this.history.push(value || this.snapshot()); if (this.history.length > 50) this.history.shift(); this.future = []; this.syncHistory(); }
    restore(value) { Object.assign(this.state.plan, value); this.syncSize(); if (!this.selected) this.state.selected = ""; this.gesture = null; this.state.dirty = true; this.state.error = ""; this.syncHistory(); }
    undo() { if (this.state.saving || !this.history.length) return; this.future.push(this.snapshot()); this.restore(this.history.pop()); }
    redo() { if (this.state.saving || !this.future.length) return; this.history.push(this.snapshot()); this.restore(this.future.pop()); }
    resizeCanvas() {
        if (this.state.saving) return;
        const w = Number(this.state.canvasWidth), h = Number(this.state.canvasHeight), p = this.state.plan;
        if (![w, h].every((n) => Number.isFinite(n) && n >= 250 && n <= 3000)) { this.state.error = "Usa dimensiones entre 250 y 3000 unidades."; return; }
        if (p.entry.x > w || p.entry.y > h || p.elements.some((r) => !fitsFloor(r, w, h)) || p.sections.some((s) => s.x + s.w > w || s.y + s.h > h)) { this.state.error = "Mueve o reduce los elementos, secciones y la entrada antes de reducir el plano."; return; }
        if (w === p.width && h === p.height) return;
        this.checkpoint(); Object.assign(p, { width: w, height: h }); this.state.dirty = true; this.state.error = "";
    }
    background(event) { if (this.state.saving || this.state.plan.background === event.target.value) return; this.checkpoint(); this.state.plan.background = event.target.value; this.state.dirty = true; }
    add(kind) {
        if (this.state.saving || this.state.plan.elements.length >= 200) return;
        const shelf = this.state.shelves.find((s) => s.id === Number(this.state.shelfId));
        if (kind === "shelf" && (!shelf || !this.unusedShelves.some((s) => s.id === shelf.id))) return;
        this.checkpoint();
        const item = { id: newMapId(this.state.plan), kind, shelf_id: kind === "shelf" ? shelf.id : false,
            label: kind === "shelf" ? shelf.name : kind === "label" ? "Texto" : "Obstáculo", x: 75, y: 75, w: 100, h: 50, side: "bottom", rotation: 0, color: kind === "shelf" ? "#c5dfd8" : kind === "label" ? "#155ca7" : "#647c75" };
        if (kind === "shelf") item.design = "boxes";
        this.state.plan.elements.push(item); if (kind === "shelf") this.state.shelfId = ""; this.state.selected = item.id; this.state.dirty = true;
    }
    change(field, event) {
        if (this.state.saving || !this.selected) return;
        let value = event.target.value;
        if (["x", "y", "w", "h", "rotation"].includes(field)) value = Number(value);
        if (field === "rotation") value = ((value % 360) + 360) % 360;
        const next = { ...this.selected, [field]: value }, p = this.state.plan;
        const valid = this.state.selected === "entry" ? Number.isFinite(next.x) && Number.isFinite(next.y) && next.x >= 0 && next.y >= 0 && next.x <= p.width && next.y <= p.height : fitsFloor(next, p.width, p.height);
        if (!valid) { this.state.error = "El elemento debe quedar dentro del plano y medir al menos 25 unidades por lado."; event.target.value = this.selected[field]; return; }
        if (this.selected[field] === value) return;
        this.checkpoint(); this.selected[field] = value; this.state.dirty = true; this.state.error = "";
    }
    remove() { if (this.state.saving) return; this.checkpoint(); this.state.plan.elements = this.state.plan.elements.filter((e) => e.id !== this.state.selected); this.state.selected = ""; this.state.dirty = true; }
    async preview(event) {
        this.state.routeId = event.target.value; this.state.tasks = [];
        if (!this.state.routeId) return;
        const id = Number(this.state.routeId);
        try {
            const lines = await this.orm.searchRead("pos.inventory.route.line", [["route_id", "=", id]], ["physical_location_id", "sequence"], { order: "sequence,id" });
            if (Number(this.state.routeId) === id) this.state.tasks = lines.map((l) => ({ physical_location_id: l.physical_location_id[0], name: l.physical_location_id[1], state: "pending" }));
        } catch (e) { this.state.error = e.data?.message || e.message; }
    }
    async save() {
        if (this.state.saving) return;
        this.state.saving = true; this.state.error = "";
        try {
            await this.orm.write("pos.inventory.map", [this.state.plan.id], { layout: this.snapshot() });
            this.state.dirty = false; this.notification.add("Plano guardado.", { type: "success" });
        } catch (e) { this.state.error = e.data?.message || e.message; }
        finally { this.state.saving = false; }
    }
    async back() {
        if (this.state.saving || (this.state.dirty && !window.confirm("Hay cambios sin guardar. ¿Salir del plano?"))) return;
        await this.action.doAction("pos_inventario_inicial.action_inventory_maps");
    }
}
registry.category("actions").add("pos_inventory_map_editor", WarehouseMapEditor);

export class InventoryVirtualStore extends Component {
    static template = "pos_inventario_inicial.InventoryVirtualStore";
    static components = { WarehouseMap };
    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.searchInput = useRef("productSearch");
        this.resultsPanel = useRef("resultsPanel");
        this.initialFocus = document.activeElement;
        this.state = useState({ maps: [], mapId: "", plan: null, loading: true, searching: false,
            query: "", results: [], truncated: false, searched: false, error: "", sectionId: "", selectedProductId: null, focusedShelfId: null });
        this.sequence = 0;
        onWillStart(async () => {
            try {
                this.state.maps = await this.orm.searchRead("pos.inventory.map", [], ["name", "company_id", "stock_location_id"], { order: "name,id" });
                if (this.state.maps.length) await this.loadMap(this.state.maps[0].id);
            } catch (error) { this.state.error = error?.data?.message || "No se pudo cargar la tienda virtual."; }
            finally { this.state.loading = false; }
        });
        onMounted(() => {
            if ((document.activeElement === this.initialFocus || document.activeElement === document.body || document.activeElement === document.documentElement) && this.searchInput.el && !this.searchInput.el.disabled) this.searchInput.el.focus();
        });
        onWillUnmount(() => { this.destroyed = true; clearTimeout(this.timer); });
    }
    async loadMap(id) {
        const seq = ++this.sequence;
        this.state.mapId = String(id); this.state.plan = null; this.state.results = []; this.state.sectionId = ""; this.state.selectedProductId = null; this.state.focusedShelfId = null;
        this.state.searched = false; this.state.error = "";
        try {
            const plan = await this.orm.call("pos.inventory.map", "virtual_store_map", [[id]]);
            if (!this.destroyed && seq === this.sequence) this.state.plan = plan;
        } catch (error) { if (!this.destroyed && seq === this.sequence) this.state.error = error?.data?.message || "No se pudo cargar el plano."; }
    }
    async changeMap(event) { await this.loadMap(Number(event.target.value)); if (this.state.query.trim().length >= 2) this.search(); }
    queryChanged(event) {
        this.state.query = event.target.value; this.state.selectedProductId = null; this.state.focusedShelfId = null; clearTimeout(this.timer);
        ++this.sequence; this.state.searching = false; this.state.results = []; this.state.searched = false;
        if (this.state.query.trim().length >= 2) this.timer = setTimeout(() => this.search(), 300);
    }
    async search() {
        const query = this.state.query.trim(), plan = this.state.plan;
        if (!plan || query.length < 2) return;
        const seq = ++this.sequence; this.state.searching = true; this.state.error = "";
        try {
            const data = await this.orm.call("pos.inventory.map", "virtual_store_search", [[plan.id], query]);
            if (!this.destroyed && seq === this.sequence) {
                this.state.results = data.items; this.state.truncated = data.truncated; this.state.searched = true;
            }
        } catch (error) { if (!this.destroyed && seq === this.sequence) this.state.error = error?.data?.message || "No se pudo buscar el producto."; }
        finally { if (!this.destroyed && seq === this.sequence) this.state.searching = false; }
    }
    details(item) {
        this.dialog.add(ShelfDetailsDialog, { planId: this.state.plan.id, shelf: { shelf_id: item.shelf_id, label: item.shelf }, virtualStore: true });
    }
    selectProduct(item) { this.state.selectedProductId = item.product_id; this.state.focusedShelfId = null; }
    showAllProducts() { this.state.selectedProductId = null; this.state.focusedShelfId = null; }
    selectMarker(marker) {
        const matches = this.visibleResults.filter((item) => item.shelf_id === marker.shelf_id && (this.state.selectedProductId === null || item.product_id === this.state.selectedProductId));
        if (!matches.length) return;
        if (new Set(matches.map((item) => item.product_id)).size === 1) this.state.selectedProductId = matches[0].product_id;
        this.state.focusedShelfId = marker.shelf_id;
        requestAnimationFrame(() => {
            const node = this.resultsPanel.el?.querySelector(`[data-result-shelf="${marker.shelf_id}"][data-result-product="${matches[0].product_id}"]`);
            if (!node || this.destroyed) return;
            const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
            node.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "nearest" });
            node.focus({ preventScroll: true });
        });
    }
    get section() { return this.state.plan?.sections?.find((s) => s.id === this.state.sectionId); }
    get matchedShelves() {
        const items = this.state.selectedProductId === null ? this.visibleResults : this.visibleResults.filter((item) => item.product_id === this.state.selectedProductId);
        return [...new Set(items.map((item) => item.shelf_id))];
    }
    get focusedShelfCount() { return new Set(this.visibleResults.filter((item) => item.shelf_id === this.state.focusedShelfId).map((item) => item.product_id)).size; }
    get visibleResults() {
        const section = this.section;
        const items = !section ? this.state.results : this.state.results.filter((item) => { const shelf = this.state.plan.elements.find((e) => e.shelf_id === item.shelf_id); if (!shelf) return false;
            const x = shelf.x + shelf.w / 2, y = shelf.y + shelf.h / 2; return x >= section.x && x < section.x + section.w && y >= section.y && y < section.y + section.h; });
        return items;
    }
    sectionChanged(event) { this.state.sectionId = event.target.value; this.state.focusedShelfId = null; }
    openShelf(item) { this.dialog.add(ShelfDetailsDialog, { planId: this.state.plan.id, shelf: item, virtualStore: true }); }
    quantity(value) { return new Intl.NumberFormat(undefined, { maximumFractionDigits: 4 }).format(value); }
    date(value) {
        if (!value) return "—";
        const d = new Date(value.replace(" ", "T") + "Z");
        return Number.isNaN(d.getTime()) ? value : d.toLocaleDateString();
    }
}
registry.category("actions").add("pos_inventory_virtual_store", InventoryVirtualStore);
