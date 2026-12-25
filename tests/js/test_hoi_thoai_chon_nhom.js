/* Chọn nhóm được lưu trên thẻ Zalo cá nhân: chạy thật hai hàm của conversations.js với api giả.

       node tests/js/test_hoi_thoai_chon_nhom.js
*/
const fs = require("fs");
const path = require("path");
const ROOT = path.join(__dirname, "..", "..");
const src = (f) => fs.readFileSync(path.join(ROOT, f), "utf8");
const CV = src("dashboard/conversations.js");
const VI = JSON.parse(src("dashboard/i18n/vi.json"));
const EN = JSON.parse(src("dashboard/i18n/en.json"));
const fails = [];
const check = (name, cond) => { console.log((cond ? "ok   " : "FAIL ") + name); if (!cond) fails.push(name); };

const from = CV.indexOf("  function savingLine(a) {");
const to = CV.indexOf("  // Xoá một tài khoản kênh. Dùng chung cho nút trên thẻ");
check("tìm thấy hai hàm", from > 0 && to > from);

// Khung DOM tối thiểu: mỗi class trong hộp là một nút, ô tích đọc từ chính HTML hàm dựng ra.
function box() {
  const nodes = {};
  const node = (sel) => nodes[sel] || (nodes[sel] = {
    textContent: "", value: "", hidden: false, disabled: false, removeAttribute() {},
    set innerHTML(h) {
      this.html = h;
      this.inputs = [...h.matchAll(/<input type="checkbox" value="([^"]*)"( checked)?>/g)]
        .map((m) => ({ value: m[1], checked: !!m[2], parentNode: { hidden: false } }));
    },
    querySelectorAll() { return this.inputs; },
  });
  return { querySelector: node, parentNode: null };
}
function run(a, groups) {
  const posts = [], b = box();
  const w = { t: (k, p) => k + (p ? JSON.stringify(p) : "") };
  const api = async (url, o) => {
    if (o) { posts.push([url, o.body]); return { ok: true }; }
    if (groups instanceof Error) throw groups;
    return { ok: true, nhom: groups };
  };
  const make = new Function("window", "document", "api", "esc", "el", "fd", "taiTK", "alert", "_dauVetTK",
    CV.slice(from, to) + "\nreturn { savingLine: savingLine, openGroupPicker: openGroupPicker };");
  const f = make(w, { body: { appendChild() {} } }, api, (s) => String(s).replace(/</g, "&lt;"), (h) => { b.html = h; return b; },
    (x) => x, () => {}, () => {}, "");
  return { f, b, posts, open: (xong) => f.openGroupPicker(a, xong) };
}

(async () => {
  const { f } = run({}, []);
  check("câu trạng thái: tắt ghi", f.savingLine({ watch: false, so_nhom: 3 }) === "ht.ghi_tat");
  check("câu trạng thái: bật mà chưa tích nhóm nào", f.savingLine({ watch: true, so_nhom: 0 }) === "ht.ghi_chua_chon");
  check("câu trạng thái: đã tích", f.savingLine({ watch: true, so_nhom: 2 }) === 'ht.ghi_n_nhom{"count":2}');
  check("câu trạng thái: có bot trực thì nói lưu mọi cuộc chat", f.savingLine({ watch: false, bot_enabled: true }) === "ht.ghi_co_bot");

  const a = { id: "z 1", channel: "zalo_personal", label: "Số phụ" };
  const g = [["g1", "Nhóm Một", true], ["g2", "<b>Hai</b>", false]].map(([id, ten, chon]) => ({ id, ten, chon, so_nguoi: 3 }));
  const r = run(a, g);
  let ve = 0;
  await r.open(() => { ve++; });
  const ds = r.b.querySelector(".ht-nhom-ds"), luu = r.b.querySelector(".ht-save");
  check("chỉ nhóm đang lưu được tích sẵn", ds.inputs.map((x) => x.checked).join() === "true,false");
  check("tên nhóm được thoát ký tự", ds.html.includes("&lt;b>Hai") && !ds.html.includes("<b>Hai"));
  check("ít nhóm thì không bày ô tìm", r.b.querySelector(".ht-nhom-tim").hidden === true);
  ds.inputs[0].checked = false; ds.inputs[1].checked = true;
  await luu.onclick();
  check("lưu gửi đúng danh sách vừa tích", r.posts.length === 1 && r.posts[0][0] === "/channels/accounts/z%201/groups" &&
    r.posts[0][1].ids === "g2" && r.posts[0][1].channel === "zalo_personal");
  check("lưu xong thì câu trên thẻ đổi theo ngay", ve === 1 && a.so_nhom === 1);

  const many = run(a, Array.from({ length: 9 }, (_, i) => ({ id: "n" + i, ten: "Lớp " + i, chon: false })));
  await many.open();
  const tim = many.b.querySelector(".ht-nhom-tim");
  check("nhiều nhóm thì có ô tìm", tim.hidden === false);
  tim.value = "LỚP 4"; tim.oninput();
  check("tìm không phân biệt hoa thường", many.b.querySelector(".ht-nhom-ds").inputs.filter((x) => !x.parentNode.hidden).length === 1);

  const bad = run(a, new Error("mất phiên"));
  await bad.open();
  check("Zalo lỗi thì nói lý do và không cho lưu đè",
    bad.b.querySelector(".ht-nhom-ds").textContent.includes("mất phiên") && !bad.b.querySelector(".ht-save").onclick);

  const keys = [...new Set([...CV.slice(from, to).matchAll(/window\.t\("(ht\.[a-z_]+)"/g)].map((m) => m[1]))];
  check("mọi chữ mới có đủ tiếng Việt và tiếng Anh",
    keys.length > 10 && keys.every((k) => (VI[k] || VI[k + ".other"]) && (EN[k] || EN[k + ".other"])));
  check("bật ghi mà chưa tích nhóm nào thì mở luôn danh sách", /cb\.checked && nl\.chon_nhom && !a\.so_nhom/.test(CV));

  console.log();
  if (fails.length) { console.log("ĐỎ " + fails.length + " mục"); process.exit(1); }
  console.log("Tất cả xanh.");
})();
