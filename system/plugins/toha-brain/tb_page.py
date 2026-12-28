"""The Group Brain page (/ext/toha-brain/). Names of groups, brains and errors come from other people: the script puts
every one of them on the page as text, never as HTML."""
from __future__ import annotations

import json

import localefmt


def _strings() -> dict:
    t = localefmt.chu
    return {
        "locale": t("vi-VN", "en-US"),
        "title": t("Bộ não nhóm", "Group Brain"),
        "subtitle": t("Tự lưu nhóm Zalo và Telegram bạn chọn thành ghi chú Obsidian, có dẫn nguồn về tin gốc.",
                      "Archives the Zalo and Telegram groups you pick into Obsidian notes, linked back to the messages."),
        "distill": t("Chưng cất ngay", "Distill now"),
        "working": t("Đang chưng cất...", "Distilling..."),
        "ready_title": t("Các bước sau khi cài", "Steps after installing"),
        "groups_title": t("Nhóm chat", "Group chats"),
        "notice_title": t("Mẫu thông báo gửi vào nhóm", "Notice to post in the group"),
        "copy": t("Chép thông báo", "Copy notice"),
        "copied": t("Đã chép", "Copied"),
        "loading": t("Đang tải...", "Loading..."),
        "done": t("Xong", "Done"),
        "todo": t("Chưa", "To do"),
        "empty": t("Chưa có nhóm nào. Nhóm Zalo hiện ở đây sau khi bạn tích nhóm đó ở trang Chatbot (nút Chọn nhóm của "
                   "tài khoản Zalo) và nhóm có tin mới. Nhóm Telegram hiện sau khi bot nhận tin đầu tiên.",
                   "No groups yet. A Zalo group shows here once you tick it on the Chatbot page (Choose groups on the "
                   "Zalo account) and it gets a new message. A Telegram group shows after the bot receives a message."),
        "col_group": t("Nhóm", "Group"),
        "col_channel": t("Kênh", "Channel"),
        "col_brain": t("Bộ não đích", "Target brain"),
        "col_status": t("Đã ghi", "Archived"),
        "col_on": t("Bật", "On"),
        "messages": t("{n} tin", "{n} messages"),
        "waiting": t("{n} tin chờ chưng cất", "{n} waiting to be distilled"),
        "failed_batch": t("{n} tin AI trả lời hỏng, vẫn được giữ. Bấm Chưng cất ngay để thử lại. Lý do: {e}",
                          "{n} messages the AI answered badly, all kept. Press Distill now to try again. Reason: {e}"),
        "old_secrets": t("Đã che mật khẩu hoặc mã trong {n} dòng ghi chú cũ. Chúng có thể đã được gửi cho AI hoặc sao lưu từ "
                         "trước: mật khẩu nào còn dùng thì nên đổi.",
                         "Passwords or codes were hidden in {n} older note lines. They may already have been sent to the AI or "
                         "backed up before: change any password still in use."),
        "secrets_left": t("Còn {n} chỗ cần bạn tự xem: chữ bạn viết, hoặc tin không rõ có phải mật khẩu không.",
                          "{n} places need your own look: lines you wrote, or messages that may hold a password."),
        "last": t("Chưng cất lúc {t}", "Distilled at {t}"),
        "retry": t("Thử lại lúc {t}", "Next try at {t}"),
        "zalo_confirm": t("Zalo cá nhân dùng đường kết nối không chính thức, tài khoản có thể bị hạn chế, nên dùng số phụ.\n\n"
                          "Bật thì TOHA cũng bật Ghi hội thoại cho nhóm này. Tiếp tục?",
                          "Personal Zalo uses an unofficial connection and the account may be limited, so use a secondary "
                          "one.\n\nThis also turns on conversation recording for this group. Continue?"),
        "off_note": t("Tắt ở đây thì ngừng ghi vào Obsidian. Muốn TOHA ngừng lưu tin Zalo của nhóm thì bỏ tích nhóm ở trang "
                      "Chatbot.",
                      "Turning a group off here stops the notes. To stop saving its Zalo messages at all, untick it on the "
                      "Chatbot page."),
        "failed": t("Không lưu được", "Could not save"),
        "profile": t("Hồ sơ nhóm và lời dặn", "Group profile and your instructions"),
        "profile_none": t("Chưa có hồ sơ. TOHA viết dần khi chưng cất tin mới của nhóm.",
                          "No profile yet. TOHA writes it as it distills new messages of the group."),
        "guess": t(" (đoán)", " (a guess)"),
        "ask": t("TOHA cần bạn cho biết", "TOHA needs you to say"),
        "own": t("Lời dặn của bạn về nhóm này", "Your instructions for this group"),
        "own_hint": t("Mỗi dòng một ý. Lời dặn đúng hơn mọi phần TOHA tự viết. Bot trả lời trong nhóm cũng làm theo, nên đừng "
                      "ghi điều nhóm không được biết.",
                      "One point per line. This ranks above what TOHA works out. The bot answering in the group follows it "
                      "too, so leave out what the group must not know."),
        "own_ph": t("Ví dụ: Chị Lan là kế toán. Giá sỉ phải hỏi tôi trước.", "Example: Lan is the accountant. Ask me before giving wholesale prices."),
        "files": t("Đọc cả tệp Word, Excel, PDF gửi vào nhóm (chỉ Zalo cá nhân). Nội dung tệp được gửi cho AI. Tệp có nhắc tới "
                   "mật khẩu hay mã thì TOHA bỏ qua.",
                   "Also read Word, Excel and PDF files sent to the group (personal Zalo only). Their text goes to the AI. "
                   "TOHA skips a file that speaks of passwords or codes."),
        "voice": t("Nghe tin thoại gửi vào nhóm từ lúc bật và ghi thành chữ (chỉ Zalo cá nhân). Tin thoại được gửi cho bộ nghe "
                   "bạn đang dùng (Groq, OpenAI, Gemini hoặc ChatGPT), có thể tính phí theo gói của bạn; Bộ nghe offline thì nghe "
                   "ngay trên máy. Tin có thể chứa mật khẩu hay mã thì TOHA không ghi.",
                   "Listen to voice messages sent to the group from now on and write them down (personal Zalo only). They go to "
                   "the listening service you use (Groq, OpenAI, Gemini or ChatGPT), which may charge your plan; the offline "
                   "listener works on this machine. TOHA does not write down one that may hold a password or code."),
        "no_ear": t("Chưa nghe được vì TOHA chưa có bộ nghe. Cài Bộ nghe offline ở trang Công cụ, hoặc thêm khóa Groq, OpenAI "
                    "hay Gemini ở trang Models. Tin thoại gửi sau đó sẽ được ghi.",
                    "Nothing was heard because TOHA has no listener yet. Install the offline listener on the Tools page, or add "
                    "a Groq, OpenAI or Gemini key on the Models page. Voice messages sent after that are written down."),
        "gaps_title": t("Nhóm Zalo có thể thiếu tin", "Zalo groups may miss messages"),
        "gaps_why": t("TOHA mất kết nối Zalo trong lúc này (máy tắt, mất mạng hoặc Zalo ngắt) và Zalo không gửi lại đủ tin cũ. "
                      "Bạn mở nhóm trên điện thoại xem lại, có gì quan trọng thì nhắn lại vào nhóm để TOHA ghi.",
                      "TOHA was not connected to Zalo then (machine off, no network, or cut by Zalo) and Zalo did not send all the "
                      "old messages again. Check the groups on your phone, and post anything important again so TOHA records it."),
        "gap": t("Từ {a} đến {b}: {g}", "From {a} to {b}: {g}"),
        "gaps_seen": t("Đã xem", "Seen"),
        "remind": t("Nhắc tôi việc trong nhóm sắp tới hạn (vào chuông TOHA, không nhắn vào nhóm)",
                    "Remind me of group tasks that are nearly due (in the TOHA bell, never in the group)"),
        "save": t("Lưu lời dặn", "Save instructions"),
        "saved": t("Đã lưu", "Saved"),
        "offline": t("Không đọc được trạng thái, đang thử lại...", "Cannot read the status, trying again..."),
    }


def render() -> str:
    # "<" is escaped so no text can close the script tag.
    strings = json.dumps(_strings(), ensure_ascii=False).replace("<", "\\u003c")
    return _HTML.replace("__STRINGS__", strings)


_HTML = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TOHA</title>
<style>
  :root { --bg: #f5f9fe; --card: #fff; --text: #0f1729; --muted: #475569; --line: #d5e2f0; --tint: #e8f1fb;
          --link: #0b5cad; --bad: #c01c1c; --good: #12734a; }
  [data-theme="dark"] { --bg: #0d1520; --card: #162335; --text: #e8eef6; --muted: #a9b8ca; --line: #2a3b52;
          --tint: #1d3049; --link: #7dbcf7; --bad: #ff8f8f; --good: #6fd3a4; }
  body { font: 16px/1.5 system-ui, 'Segoe UI', sans-serif; margin: 0; padding: 20px; background: var(--bg); color: var(--text); }
  main { max-width: 960px; margin: 0 auto; }
  header { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 18px; flex-wrap: wrap; }
  h1 { margin: 0; font-size: 24px; }
  h2 { margin: 0 0 12px; font-size: 18px; }
  .muted { color: var(--muted); font-size: 14px; margin: 4px 0 0; }
  button { font: inherit; font-weight: 600; background: #0f6ac2; color: #fff; border: 0; border-radius: 10px; padding: 9px 16px; cursor: pointer; }
  button:disabled { opacity: .6; cursor: default; }
  button.ghost { background: transparent; color: var(--link); border: 1px solid var(--line); }
  section { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 18px; margin-bottom: 16px; overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
  th { font-size: 14px; color: var(--muted); }
  tr:last-child td { border-bottom: 0; }
  .step { display: flex; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--line); }
  .step:last-child { border-bottom: 0; }
  .mark { flex: 0 0 56px; font-weight: 600; color: var(--muted); }
  .mark.ok { color: var(--good); }
  .bad { color: var(--bad); font-size: 14px; }
  .notice { background: var(--tint); border-radius: 10px; padding: 12px; margin: 0 0 12px; white-space: pre-wrap; }
  select { font: inherit; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--line); background: var(--card); color: var(--text); max-width: 220px; }
  input[type=checkbox] { width: 20px; height: 20px; }
  details { margin-top: 8px; max-width: 460px; }
  summary { cursor: pointer; color: var(--link); font-size: 14px; }
  details ul { margin: 6px 0; padding-left: 20px; }
  details p { margin: 6px 0; }
  textarea { font: inherit; width: 100%; box-sizing: border-box; min-height: 84px; padding: 8px 10px; border-radius: 8px;
             border: 1px solid var(--line); background: var(--card); color: var(--text); }
  @media (max-width: 640px) {   /* a phone: one block per group, the switch beside its name */
    thead { display: none; }
    tr { display: grid; grid-template-columns: 1fr auto; padding: 10px 0; border-bottom: 1px solid var(--line); }
    tr:last-child { border-bottom: 0; }
    td { border: 0; padding: 4px 0; grid-column: 1; overflow-wrap: anywhere; }
    td:last-child { grid-column: 2; grid-row: 1; }
  }
</style>
</head>
<body>
<main>
  <header><div><h1 id="title"></h1><p class="muted" id="subtitle"></p></div><button id="distill"></button></header>
  <p class="bad" id="problem" role="alert"></p>
  <section><h2 id="readyTitle"></h2><div id="ready"></div></section>
  <section id="gaps" hidden></section>
  <section><h2 id="groupsTitle"></h2><label class="muted"><input type="checkbox" id="remind"> <span id="remindText"></span></label><div id="groups"></div><p class="muted" id="offNote"></p></section>
  <section><h2 id="noticeTitle"></h2><p class="notice" id="notice"></p><button class="ghost" id="copy"></button></section>
  <section><h2>Telegram</h2><p style="margin:0" id="telegram"></p></section>
</main>
<script>
const T = __STRINGS__;
const API = "/ext/toha-brain/api/";
const byId = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const time = (s) => new Date(s * 1000).toLocaleString(T.locale, {dateStyle: "short", timeStyle: "short"});
// The app marks only its light theme (data-theme="light"); dark, the default, has no mark. See dashboard/theme.js.
const paint = () => {
  try {
    document.documentElement.dataset.theme = parent.document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
  } catch (e) {}
};
paint();
try {
  parent.addEventListener("toha-theme-change", paint);
  addEventListener("pagehide", () => parent.removeEventListener("toha-theme-change", paint));
} catch (e) {}
for (const [id, key] of [["title", "title"], ["subtitle", "subtitle"], ["distill", "distill"], ["readyTitle", "ready_title"],
  ["groupsTitle", "groups_title"], ["noticeTitle", "notice_title"], ["copy", "copy"], ["offNote", "off_note"],
  ["ready", "loading"], ["groups", "loading"]]) byId(id).textContent = T[key];

async function post(path, body) {
  const res = await fetch(API + path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const out = await res.json().catch(() => ({}));
  if (!res.ok || !out.ok) throw new Error(out.error || T.failed);
}

let last = "", timer = 0;

function drawSteps(items) {
  byId("ready").replaceChildren(...items.map((it) => {
    const row = el("div", undefined, "step"), text = el("div");
    text.append(el("strong", it.title));
    if (!it.done) text.append(el("div", it.hint, "muted"));
    row.append(el("span", it.done ? T.done : T.todo, it.done ? "mark ok" : "mark"), text);
    return row;
  }));
}

const openProfiles = new Set(), drafts = new Map();      // a redraw keeps what is open and what is half typed

function profileBox(g) {
  const box = el("details"), p = g.profile;
  box.open = openProfiles.has(g.key);
  box.ontoggle = () => { openProfiles[box.open ? "add" : "delete"](g.key); };
  box.append(el("summary", T.profile));
  const about = [p.kind, p.about].filter(Boolean).join(". ");
  if (about) box.append(el("p", about));
  if (p.people.length) {
    const list = el("ul");
    list.append(...p.people.map((x) => el("li", x.name + ": " + x.role + (x.sure ? "" : T.guess))));
    box.append(list);
  }
  if (!about && !p.people.length) box.append(el("p", T.profile_none, "muted"));
  if (p.ask.length) {
    const list = el("ul");
    list.append(...p.ask.map((q) => el("li", q)));
    box.append(el("strong", T.ask), list);
  }
  const label = el("label"), text = el("textarea"), save = el("button", T.save, "ghost"), said = el("span", "", "muted");
  label.append(el("strong", T.own), text);
  text.placeholder = T.own_ph;
  text.value = drafts.has(g.key) ? drafts.get(g.key) : g.own_words;
  text.oninput = () => { drafts.set(g.key, text.value); said.textContent = ""; };
  save.onclick = async () => {
    save.disabled = true;
    try {
      await post("own-words", {channel: g.channel, account_id: g.account_id, chat_id: g.chat_id, text: text.value});
      drafts.delete(g.key);
      g.own_words = text.value;
      said.textContent = " " + T.saved;
    } catch (e) { said.textContent = " " + e.message; }
    save.disabled = false;
  };
  box.append(label, el("p", T.own_hint, "muted"), save, said);
  if (g.channel === "zalo_personal") {
    for (const [field, path, words] of [["read_files", "read-files", T.files], ["hear_voice", "hear-voice", T.voice]]) {
      const line = el("p"), label = el("label", "", "muted"), tick = el("input");
      tick.type = "checkbox";
      tick.checked = g[field];
      tick.onchange = async () => {
        try {
          await post(path, {key: g.key, on: tick.checked});
          g[field] = tick.checked;
        } catch (e) { tick.checked = !tick.checked; byId("problem").textContent = T.failed + ": " + e.message; }
      };
      label.append(tick, " " + words);
      line.append(label);
      box.append(line);
    }
    if (g.voice_problem) box.append(el("p", T.no_ear, "bad"));
  }
  return box;
}

function groupRow(g, data) {
  const tr = el("tr"), name = el("td"), channel = el("td", g.channel_label), brain = el("td"), status = el("td"), on = el("td");
  name.append(el("strong", g.name));
  if (g.last_error) name.append(el("div", g.last_error, "bad"));
  if (g.enabled) name.append(profileBox(g));
  const sel = el("select");
  for (const b of data.brains) {
    const o = el("option", b.label);
    o.value = b.id;
    o.selected = b.id === g.brain;
    sel.append(o);
  }
  sel.setAttribute("aria-label", T.col_brain);
  brain.append(sel);
  status.append(el("div", T.messages.replace("{n}", g.message_count)));
  if (g.pending) status.append(el("div", T.waiting.replace("{n}", g.pending), "muted"));
  if (g.failed) status.append(el("div", T.failed_batch.replace("{n}", g.failed).replace("{e}", () => g.failed_error), "bad"));
  if (g.secrets_hidden) status.append(el("div", T.old_secrets.replace("{n}", g.secrets_hidden), "muted"));
  if (g.secrets_left) status.append(el("div", T.secrets_left.replace("{n}", g.secrets_left), "bad"));
  if (g.last_distilled_at) status.append(el("div", T.last.replace("{t}", time(g.last_distilled_at)), "muted"));
  if (g.retry_at * 1000 > Date.now()) status.append(el("div", T.retry.replace("{t}", time(g.retry_at)), "muted"));
  const box = el("input");
  box.type = "checkbox";
  box.checked = g.enabled;
  box.setAttribute("aria-label", T.col_on + ": " + g.name);
  on.append(box);
  const save = async () => {
    const personal = g.channel === "zalo_personal" && box.checked && !data.zalo_risk_accepted;
    if (personal && !confirm(T.zalo_confirm)) { box.checked = false; return; }
    byId("problem").textContent = "";
    try {
      await post("group", {channel: g.channel, account_id: g.account_id, chat_id: g.chat_id, name: g.name,
        brain: sel.value, enabled: box.checked, accept_zalo_risk: personal});
    } catch (e) { byId("problem").textContent = T.failed + ": " + e.message; }
    last = "";
    load();
  };
  sel.onchange = save;
  box.onchange = save;
  tr.append(name, channel, brain, status, on);
  return tr;
}

function drawGaps(gaps) {
  const box = byId("gaps"), list = el("ul"), seen = el("button", T.gaps_seen, "ghost");
  box.hidden = !gaps.length;
  list.append(...gaps.map((g) => el("li", T.gap.replace("{a}", time(g.from)).replace("{b}", time(g.to)).replace("{g}", () => g.groups.join(", ")))));
  seen.onclick = async () => {
    try { await post("gaps-seen", {to: gaps[0].to}); } catch (e) { byId("problem").textContent = T.failed + ": " + e.message; }
    load();
  };
  box.replaceChildren(el("h2", T.gaps_title), el("p", T.gaps_why, "muted"), list, seen);
}

function drawGroups(data) {
  if (!data.groups.length) { byId("groups").textContent = T.empty; return; }
  const table = el("table"), head = el("tr"), thead = el("thead"), body = el("tbody");
  for (const k of ["col_group", "col_channel", "col_brain", "col_status", "col_on"]) head.append(el("th", T[k]));
  thead.append(head);
  body.append(...data.groups.map((g) => groupRow(g, data)));
  table.append(thead, body);
  byId("groups").replaceChildren(table);
}

async function load() {
  clearTimeout(timer);
  try {
    const data = await (await fetch(API + "status")).json();
    byId("distill").disabled = data.working;
    byId("distill").textContent = data.working ? T.working : T.distill;
    byId("notice").textContent = data.notice_template;
    byId("telegram").textContent = data.telegram_guide;
    byId("remind").checked = data.remind;
    const now = JSON.stringify([data.groups, data.brains, data.readiness, data.gaps]);
    if (now !== last) {       // redrawing only on a change keeps an open drop-down open
      last = now;
      drawSteps(data.readiness.items);
      drawGroups(data);
      drawGaps(data.gaps);
    }
    if (byId("problem").textContent === T.offline) byId("problem").textContent = "";
    timer = setTimeout(load, data.working ? 2000 : 15000);
  } catch (e) {
    byId("problem").textContent = T.offline;
    timer = setTimeout(load, 15000);
  }
}

byId("distill").onclick = async () => {
  byId("distill").disabled = true;
  try { await post("distill", {}); } catch (e) { byId("problem").textContent = e.message; }
  load();
};
byId("remindText").textContent = T.remind;
byId("remind").onchange = async () => {
  try { await post("remind", {on: byId("remind").checked}); } catch (e) { byId("problem").textContent = e.message; }
};
byId("copy").onclick = async () => {
  await navigator.clipboard.writeText(byId("notice").textContent);
  byId("copy").textContent = T.copied;
  setTimeout(() => { byId("copy").textContent = T.copy; }, 2000);
};
load();
</script>
</body>
</html>"""
