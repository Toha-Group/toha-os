/* The Store is out of sight while TOHA OS has no pack server (dashboard/store-switch.js, 2026-12-25), and the Auto card
   of the Settings page redraws once the dictionary is in.

       node tests/js/test_store_switch.js

   1. The switch runs before the console, sets the flag and the class the CSS hides by.
   2. Every Store button the code draws is covered by the CSS, except "Manage in the Store" of an installed pack.
   3. The menu, the mascot's list, the companion offer and the texts follow the flag; both dictionaries have the texts.
   4. resonance-agent.js, run for real with the answer arriving before the dictionary, ends with real words. */
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const ROOT = path.join(__dirname, "../..");
const fails = [];
function check(name, cond, detail) {
  console.log((cond ? "ok   " : "FAIL ") + name + (cond || detail === undefined ? "" : "  -> " + JSON.stringify(detail)));
  if (!cond) fails.push(name);
}
const read = f => fs.readFileSync(path.join(ROOT, "dashboard", f), "utf8");
const html = read("index.html"), css = read("console.css"), cons = read("console.js"), apps = read("console-apps.js"),
      ws = read("workspace.js"), pet = read("pet-menu.js");

// 1. The switch.
const added = [];
const box = { document: { documentElement: { classList: { add: c => added.push(c) } } } };
box.window = box;
vm.runInNewContext(read("store-switch.js"), box);
check("the shipped switch hides the Store", box.TohaStoreOff === true && added.join() === "store-off", added);
const at = f => html.indexOf('<script src="/static/' + f);
check("it runs before the console", at("store-switch.js") > 0 && at("store-switch.js") < at("console.js") && at("store-switch.js") < at("pet-menu.js"));

// 2. The buttons.
const rule = (css.match(/((?:html\.store-off [^{},]+,?\s*)+)\{ display: none !important; \}/) || [])[1] || "";
const hides = s => rule.split(",").map(x => x.trim()).includes("html.store-off " + s);
["[data-mo-kho]", "#mcpDiKho", "#wsStore", "#wsObStore", ".pl-sfoot", ".pl-opt[data-store]", ".pl-empty > [data-store]"]
  .forEach(s => check("the CSS hides " + s, hides(s), rule));
const stores = cons.split("\n").filter(l => /<button[^>]*\bdata-store\b/.test(l));
check("the Tools page draws four Store buttons, each one known here", stores.length === 4
  && stores.filter(l => /class="pl-sfoot"/.test(l)).length === 1 && stores.filter(l => /class="pl-opt first" data-store/.test(l)).length === 1
  && stores.filter(l => /class="pl-empty">[^`]*<br><button/.test(l)).length === 1
  && stores.filter(l => /p\.source === "pack"/.test(l)).length === 1, stores.length);
check("an installed pack's own tool keeps its way to manage it", !/store-off (?:\.pl-btn|\[data-store\])/.test(rule));

// 3. What follows the flag.
check("the menu item goes", /const RAIL_AN = new Set\([^)]*\);\n\s*if \([^\n]*window\.TohaStoreOff\) RAIL_AN\.add\("packs"\);/.test(cons));
check("the page itself stays", /if \(id === "packs"\) \{/.test(cons));
check("a page without tabs of its own draws no lone tab", /if \(window\.TohaStoreOff && !\(cucBo && cucBo\.length\)\) return null;/.test(cons));
check("the Tools page has no empty \"From the Store\" filter", /!\(v\.k === "pack" && window\.TohaStoreOff && !count\(v\.k\)\)/.test(cons));
check("the mascot does not offer it", /c\.id === "packs" && root\.TohaStoreOff\) return false;/.test(pet));
check("no companion pack is offered", /async function offerCompanionPack\(el, pack\) \{\n\s*if \(window\.TohaStoreOff\) return "";/.test(apps));
const both = [["ws.empty", ws], ["ws.start_desc", ws], ["cs.cn_more_services", apps]];
["vi", "en"].forEach(l => {
  const d = JSON.parse(read("i18n/" + l + ".json"));
  both.forEach(([k, src]) => {
    const n = k + "_no_store";
    check(l + ": " + n + " is used and names no store", src.includes('"' + n + '"') && !!d[n] && !/store|kho\b/i.test(d[n]), d[n]);
  });
});

// 4. The Auto card: the answer first, the dictionary after it.
(async () => {
  const dict = JSON.parse(read("i18n/vi.json"));
  let words = {};
  const on = {};
  const host = { innerHTML: "", addEventListener() {}, contains: () => false };
  const block = { addEventListener() {} };
  const w = {
    t: (k, v) => String(words[k] || k).replace(/\{(\w+)\}/g, (m, n) => (v && v[n] != null ? v[n] : m)),
    addEventListener: (n, f) => { (on[n] = on[n] || []).push(f); },
    fetch: async () => ({ status: 200, ok: true, json: async () => ({ agents: [], unassigned: 0 }) }),
    document: { readyState: "complete", addEventListener() {},
                getElementById: id => (id === "resonanceBlock" ? block : id === "resonanceAgents" ? host : null) },
    console, setTimeout, clearTimeout, Promise,
  };
  w.window = w;
  vm.runInNewContext(read("resonance-agent.js"), w);
  const settle = () => new Promise(r => setTimeout(r, 20));
  await settle();
  check("before the dictionary the card can only show keys (the case being fixed)", /resonance\.[a-z0-9_]+/.test(host.innerHTML), host.innerHTML);
  words = dict;
  (on["toha:i18n"] || []).forEach(f => f());
  await settle();
  check("once the dictionary is in, the card shows words", host.innerHTML.length > 20 && !/resonance\.[a-z0-9_]+/.test(host.innerHTML), host.innerHTML);

  if (fails.length) { console.log("FAILED: " + fails.length); process.exit(1); }
  console.log("ALL PASSED");
})();
