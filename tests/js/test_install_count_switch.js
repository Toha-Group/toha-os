/* The foot of the Settings page: the version, and no install count switch (TOHA OS counts no installs, 2026-12-25).

       node tests/js/test_install_count_switch.js  */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const ROOT = path.join(__dirname, "..", "..");
const read = (p) => fs.readFileSync(path.join(ROOT, p), "utf8");
let fails = 0;
const check = (name, ok, detail) => { console.log((ok ? "ok   " : "FAIL ") + name + (ok || detail === undefined ? "" : "  " + JSON.stringify(detail))); if (!ok) fails++; };

const src = read("dashboard/console-settings.js");
function fn(name) {
  const start = src.search(new RegExp("\\n  function " + name + "\\("));
  if (start < 0) throw new Error("missing " + name);
  return src.slice(start, src.indexOf("\n  }\n", start) + 4);
}

let fresh = '{"version":"1.0.0"}';
const ctx = { esc: (s) => String(s), document: { getElementById: () => ({ textContent: fresh }) } };
vm.createContext(ctx);
vm.runInContext(fn("appVersion") + fn("versionFoot") + "\nglobalThis.foot = versionFoot;", ctx);

check("the foot shows the version", ctx.foot().includes("TOHA OS v1.0.0"));
check("it belongs to the General tab only", /class="settings-foot" data-settings-section="general"/.test(ctx.foot()));
check("it holds no switch", !/role="switch"|<button/.test(ctx.foot()));
fresh = "{}";
check("no version known: no empty foot", ctx.foot() === "");

const page = src.slice(src.indexOf("  async function renderSettings(el"), src.indexOf("  window.TohaConsoleSettings ="));
const at = page.indexOf("${versionFoot()}");
check("it is the last thing on the General page",
  at > page.indexOf('id="setAutoStartSec"') && page.slice(at).replace("${versionFoot()}", "").trim().startsWith("</div>`;"));
check("the page never saves or draws an install count", !/install_ping:|install_count|InstallCount/.test(src));

if (fails) { console.error(fails + " FAILED"); process.exit(1); }
console.log("All settings foot tests passed.");
