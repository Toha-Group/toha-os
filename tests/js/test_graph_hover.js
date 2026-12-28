// Pointing at a dot of the brain graph (2026-12-28): the name was drawn at 27px in the system font on a small brain, the
// dot turned black, and a note without links faded every other dot.
//
//   node tests/js/test_graph_hover.js
const assert = require("node:assert/strict");
const path = require("node:path");

global.window = { addEventListener() {}, devicePixelRatio: 1 };
global.document = { documentElement: { getAttribute: () => "light" }, addEventListener() {}, createElement: () => ({ getContext: () => paper([]), width: 0, height: 0 }) };
global.performance = { now: () => 5000 };
global.getComputedStyle = () => ({ fontFamily: '"Be Vietnam Pro", sans-serif' });

// A canvas that writes down what is drawn on it. Text is half as wide as its size per character.
function paper(log) {
  const c = { globalAlpha: 1, font: "", save() {}, restore() {}, beginPath() {}, addColorStop() {} };
  const size = () => parseFloat(/([\d.]+)px/.exec(c.font)[1]);
  c.createRadialGradient = () => c;
  c.measureText = (s) => ({ width: s.length * size() / 2 });
  c.fillText = (s, x, y) => log.push({ op: "text", s, x, y, size: size(), font: c.font });
  c.strokeText = () => log.push({ op: "strokeText" });
  c.roundRect = (x, y, w, h) => log.push({ op: "box", x, y, w, h });
  c.arc = (x, y, r) => log.push({ op: "arc", r });
  c.drawImage = () => log.push({ op: "glow", alpha: c.globalAlpha });
  c.fillRect = () => {};
  c.fill = () => log.push({ op: "fill", colour: c.fillStyle });
  c.stroke = () => log.push({ op: "stroke", colour: c.strokeStyle, width: c.lineWidth });
  return c;
}
require(path.join(__dirname, "..", "..", "dashboard", "graph.js"));
const TohaGraph = window.TohaGraph;

function check(name, fn) {
  try { fn(); console.log("ok   " + name); } catch (e) { console.log("FAIL " + name + "\n     " + e.message); process.exitCode = 1; }
}
const dot = (over) => ({ id: "a", label: "AGENTS", x: 0, y: 0, __r: 5, __c: "#4a52c9", ...over });
// One frame: `nodes` drawn at `scale` with "a" pointed at. The screen is 800x600 with the graph's 0,0 in its middle.
function frame(nodes, scale, neighbours) {
  const g = Object.create(TohaGraph.prototype), log = [], c = paper(log);
  Object.assign(g, { _hoverId: "a", _nbrs: new Set(neighbours || []), level: 0, container: { clientWidth: 800, clientHeight: 600 },
    graph: { screen2GraphCoords: (x, y) => ({ x: (x - 400) / scale, y: (y - 300) / scale }) } });
  nodes.forEach((n) => g._drawNode(n, c, scale));
  const dots = log.length;
  g._drawHoverLabel(c, scale);
  return { dots: log.slice(0, dots), label: log.slice(dots), g };
}
const text = (f) => f.label.find((e) => e.op === "text");
const box = (f) => f.label.find((e) => e.op === "box");

check("the name is the same size on screen at every zoom, in the app's font", () => {
  for (const scale of [0.05, 0.7, 1, 3]) {
    const t = text(frame([dot()], scale));
    assert.ok(Math.abs(t.size * scale - 13) < 1e-6, scale + ": " + t.size * scale);
    assert.match(t.font, /Be Vietnam Pro/);
  }
});
check("the dot keeps its colour and gets a ring", () => {
  const f = frame([dot()], 3), ring = f.dots.find((e) => e.op === "stroke");
  assert.equal(f.dots.find((e) => e.op === "fill").colour, "#4a52c9");
  assert.equal(ring.colour, "#4a52c9");
  assert.ok(Math.abs(ring.width * 3 - 2) < 1e-6);
});
check("a note without links fades nothing; one with links fades only the unrelated", () => {
  const glow = (f) => f.dots.filter((e) => e.op === "glow").map((e) => e.alpha);
  const three = () => [dot(), dot({ id: "b", x: 40 }), dot({ id: "c", x: 80 })];
  assert.deepEqual(glow(frame(three(), 1)), [1, 1, 1]);
  assert.deepEqual(glow(frame(three(), 1, ["b"])), [1, 1, 0.14]);
});
check("the name is drawn after every dot, on a box that holds it", () => {
  const f = frame([dot(), dot({ id: "b", x: 5, y: 5 })], 1), b = box(f), t = text(f);
  assert.ok(!f.dots.some((e) => e.op === "text"));
  assert.ok(t.x > b.x && t.x + 6 * t.size / 2 < b.x + b.w);
});
check("the box stays on screen", () => {
  for (const scale of [0.5, 3]) for (const [x, y] of [[-399, 0], [399, 0], [0, 296], [399, 296]]) {
    const b = box(frame([dot({ x: x / scale, y: y / scale, label: "x".repeat(40) })], scale));
    assert.ok(b.x * scale >= -400 && (b.x + b.w) * scale <= 400 && (b.y + b.h) * scale <= 300, [scale, x, y].join());
  }
});
check("a long name is cut without breaking a letter", () => {
  const s = text(frame([dot({ label: "\u{1F600}".repeat(90) })], 1)).s;
  assert.equal(Array.from(s).length, 48);
  assert.ok(s.endsWith("\u2026") && !/[\ud800-\udbff](?![\udc00-\udfff])/.test(s));
});
check("nothing is left on the canvas once the pointer is gone", () => {
  const { g } = frame([dot()], 1), log = [];
  g._hoverId = null;
  g._drawNode(dot(), paper([]), 1);
  g._drawHoverLabel(paper(log), 1);
  assert.deepEqual(log, []);
});
