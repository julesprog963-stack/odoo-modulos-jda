const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const test = require("node:test");

const sourcePath = path.join(__dirname, "../static/src/js/warehouse_map.js");
const source = fs.readFileSync(sourcePath, "utf8");
const componentStart = source.indexOf("export class WarehouseMap ");
if (componentStart < 0) throw new Error("WarehouseMap component marker was not found");

const helpersSource = source
    .slice(0, componentStart)
    .replace(/^import .*;\s*$/gm, "")
    .replace(/\bexport function\b/g, "function");
const context = vm.createContext({});
new vm.Script(
    `${helpersSource}\nglobalThis.__helpers = { rotatedBounds, fitsFloor, shelfAccess, buildWalkGrid, walkingPath };`,
    { filename: sourcePath }
).runInContext(context);

const { rotatedBounds, fitsFloor, shelfAccess, buildWalkGrid, walkingPath } = context.__helpers;
test("text labels do not obstruct walking routes", () => {
    const label = { kind: "label", x: 100, y: 0, w: 100, h: 250, rotation: 0 };
    const grid = buildWalkGrid([label], 300, 250);
    assert.equal(grid.size, 0);
    assert.ok(walkingPath([25, 125], [275, 125], [label], 300, 250, grid));
});
const plain = (value) => JSON.parse(JSON.stringify(value));
const closeTo = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-7, `${actual} should be close to ${expected}`);

test("shelf access ports are centered on the selected side", () => {
    const shelf = { x: 100, y: 200, w: 50, h: 100 };
    const expected = {
        top: [125, 175],
        bottom: [125, 325],
        left: [75, 250],
        right: [175, 250],
    };

    for (const [side, point] of Object.entries(expected)) {
        assert.deepEqual(plain(shelfAccess({ ...shelf, side })), point, side);
    }
});

test("entry reaches the selected shelf access port by an orthogonal detour around obstacles", () => {
    const wall = { kind: "obstacle", x: 150, y: 100, w: 100, h: 100 };
    const shelf = { kind: "shelf", x: 350, y: 125, w: 75, h: 75, side: "left" };
    const target = plain(shelfAccess(shelf));
    const path = plain(walkingPath([50, 150], target, [wall, shelf]));

    assert.ok(path, "a walkable route should exist");
    assert.deepEqual(path[0], [50, 150]);
    assert.deepEqual(path.at(-1), target);
    assert.ok(path.length > 2, "the direct aisle is blocked, so the route must detour");
    assert.ok(
        path.some(([x, y]) => x > 140 && x < 260 && (y < 90 || y > 210)),
        "the route should pass around the wall before reaching the shelf access side"
    );

    for (let i = 1; i < path.length; i++) {
        const [x1, y1] = path[i - 1];
        const [x2, y2] = path[i];
        assert.equal(Math.abs(x2 - x1) + Math.abs(y2 - y1), 25, "each step should follow one grid edge");
    }
});

test("a complete wall across the floor has no route around it", () => {
    const wall = { kind: "obstacle", x: 475, y: 0, w: 25, h: 700 };
    assert.equal(walkingPath([250, 350], [750, 350], [wall]), null);
});

test("blocked or out-of-bounds endpoints are rejected", () => {
    const shelf = { kind: "shelf", x: 200, y: 75, w: 50, h: 50 };

    assert.equal(walkingPath([200, 100], [100, 100], [shelf]), null, "blocked start");
    assert.equal(walkingPath([100, 100], [200, 100], [shelf]), null, "blocked end");
    assert.equal(walkingPath([-25, 100], [100, 100], []), null, "out-of-bounds start");
    assert.equal(walkingPath([100, 100], [1025, 100], []), null, "out-of-bounds end");
});

test("a valid start equal to the destination returns one point", () => {
    assert.deepEqual(plain(walkingPath([125, 175], [125, 175], [])), [[125, 175]]);
});

test("rotated bounds and floor fit use the actual extents, including 250 and 3000 unit floors", () => {
    const bounds = plain(rotatedBounds({ x: 100, y: 100, w: 100, h: 50, rotation: 90 }));
    closeTo(bounds.x, 125);
    closeTo(bounds.y, 75);
    closeTo(bounds.w, 50);
    closeTo(bounds.h, 100);

    assert.equal(fitsFloor({ x: 225, y: 225, w: 25, h: 25 }, 250, 250), true);
    assert.equal(fitsFloor({ x: 226, y: 225, w: 25, h: 25 }, 250, 250), false);
    assert.equal(fitsFloor({ x: 2975, y: 2975, w: 25, h: 25 }, 3000, 3000), true);
    assert.equal(fitsFloor({ x: 2976, y: 2975, w: 25, h: 25 }, 3000, 3000), false);
    assert.equal(fitsFloor({ x: 0, y: 0, w: 100, h: 50, rotation: 45 }, 250, 250), false);
});

test("shelf access rotates with the shelf instead of remaining axis-aligned", () => {
    const shelf = { x: 200, y: 200, w: 100, h: 50, rotation: 90 };
    const expected = {
        top: [300, 225],
        bottom: [200, 225],
        left: [250, 150],
        right: [250, 300],
    };

    for (const [side, point] of Object.entries(expected)) {
        assert.deepEqual(plain(shelfAccess({ ...shelf, side })), point, side);
    }
});

test("walk grid marks rotated geometry without filling the unused AABB corner", () => {
    const shelf = { x: 200, y: 200, w: 100, h: 50, rotation: 45 };
    const grid = buildWalkGrid([shelf], 500, 500);

    assert.ok(grid.has("250,225"), "the center is occupied");
    assert.ok(grid.has("225,225"), "a point inside the rotated rectangle is occupied");
    assert.ok(!grid.has("200,175"), "a bounding-box corner outside the rotated shelf stays walkable");
});

test("walking paths honor minimum and maximum floor dimensions", () => {
    const wideObstacle = { kind: "obstacle", x: 1450, y: 75, w: 100, h: 100, rotation: 45 };
    const wideGrid = buildWalkGrid([wideObstacle], 3000, 250);
    const widePath = plain(walkingPath([50, 125], [2950, 125], [wideObstacle], 3000, 250, wideGrid));
    assert.ok(widePath, "a 3000 by 250 floor should remain navigable");
    assert.deepEqual(widePath[0], [50, 125]);
    assert.deepEqual(widePath.at(-1), [2950, 125]);
    assert.equal(walkingPath([50, 125], [3025, 125], [], 3000, 250), null);

    const tallPath = plain(walkingPath([125, 25], [125, 2975], [], 250, 3000));
    assert.ok(tallPath, "a 250 by 3000 floor should remain navigable");
    assert.deepEqual(tallPath[0], [125, 25]);
    assert.deepEqual(tallPath.at(-1), [125, 2975]);
});

test("route avoids a rotated obstacle and returns null for an inaccessible target", () => {
    const obstacle = { kind: "obstacle", x: 350, y: 150, w: 150, h: 50, rotation: 45 };
    const grid = buildWalkGrid([obstacle], 800, 400);
    const path = plain(walkingPath([100, 175], [700, 175], [obstacle], 800, 400, grid));

    assert.ok(path, "the route should go around the rotated obstacle");
    assert.ok(path.length > 25, "the route should be longer than the direct 24-step path");
    assert.ok(path.some(([, y]) => y !== 175), "the route should leave the blocked aisle");
    for (const point of path) {
        assert.ok(!grid.has(point.join(",")), `route point ${point} must remain outside the rotated obstacle`);
    }
    for (let i = 1; i < path.length; i++) {
        const [x1, y1] = path[i - 1];
        const [x2, y2] = path[i];
        assert.equal(Math.abs(x2 - x1) + Math.abs(y2 - y1), 25, "each step should follow one grid edge");
    }

    assert.equal(walkingPath([100, 175], [425, 175], [obstacle], 800, 400, grid), null,
        "a blocked destination must not receive a direct-line fallback");
});
