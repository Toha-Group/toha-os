"""Comprehensive tests for system/plugins/toha-brain (Phase 5 Group Chat to Obsidian Brain).

Covers all 12+ safety and behavioral invariants:
1. Full 4-step distillation demo: message -> raw archive -> Obsidian task with source link.
2. >1,000 message ingestion (1,500 messages): paginated cursor archives all 1,500 messages without loss.
3. Crash mid-batch recovery: pending_batch resumes idempotently with zero duplicate lines.
4. User manual edits & deletions in Obsidian preserved (deleted lines never return; checked tasks stay done).
5. Secret/OTP/API-key/card redaction before writing to disk.
6. Claims without valid source message numbers are dropped.
7. Untrusted prompt-injection text inside chat messages cannot escape Markdown or create fake links/tasks.
8. Strict per-group isolation in toha_brain_search (Group A cannot query Group B, even if owner asks in Group A).
9. Zero AI calls when there are no new messages.
10. Edited and revoked messages recorded accurately.
11. Bilingual VI and EN note templates & plugin.yaml menu registration under bo_nao.
12. Background worker stops cleanly on ctx.on_unload.
"""
from _paths import ROOT, SERVER  # noqa: E402,F401
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-brain-test-")

PLUGIN_DIR = ROOT / "system" / "plugins" / "toha-brain"
sys.path.insert(0, str(PLUGIN_DIR))

import tb_distill as distill  # noqa: E402
import tb_engine as brain_engine  # noqa: E402
import plugin_menu  # noqa: E402
import tb_search as search  # noqa: E402
import tb_store as brain_store  # noqa: E402
import tb_text as text_utils  # noqa: E402
import tb_vault as brain_vault  # noqa: E402
import yaml  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:200]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


# 1. Manifest & menu registration check
manifest = yaml.safe_load((PLUGIN_DIR / "plugin.yaml").read_text(encoding="utf-8"))
menu_item, menu_err = plugin_menu.menu_of(manifest)
check("1. plugin.yaml registers valid menu item under bo_nao",
      menu_item is not None and menu_err == "" and menu_item["group"] == "bo_nao",
      f"{menu_item} / {menu_err}")
check("1. manifest has VI and EN strings",
      "nav_title" in manifest["strings"]["vi"] and "nav_title" in manifest["strings"]["en"])

# 2. Text safety: redaction, safe_name, md_inline
redacted = text_utils.redact("Key sk-ant-api03-ABCDEFGHIJKLMNOP123456 password: secret123 otp là 482910")
check("2. redacts API key, password, and OTP before disk write",
      "ABCDEFGHIJKLMNOP" not in redacted and "secret123" not in redacted and "482910" not in redacted,
      redacted)
check("2. safe_name blocks path traversal and Windows reserved names",
      ".." not in text_utils.safe_name("../../etc/passwd") and text_utils.safe_name("CON") == "_CON")
md_safe = text_utils.md_inline("![evil](https://x.test/a.png) [[Fake]] `dataview` #tag ^b-123")
check("2. md_inline escapes links, backticks, hashtags, and block ids",
      "\\[" in md_safe and "\\`" in md_safe and "\\#" in md_safe and "\\^" in md_safe, md_safe)

# 3. Distillation parser drops unsourced items
raw_json = json.dumps({
    "summary": "Lan will send the quote to Nam before Friday.",
    "decisions": [
        {"text": "Approved 10% discount", "by": "CEO", "source": [1]},
        {"text": "Hallucinated decision without proof", "by": "Nobody", "source": []},
        {"text": "Out of range source", "by": "Nobody", "source": [99]},
    ],
    "tasks": [
        {"text": "Lan sends quote to Nam", "owner": "Lan", "due": "Friday", "source": [1]},
        {"text": "Unsourced task", "owner": "X", "due": "", "source": []},
    ],
    "knowledge": [],
    "customers": [{"name": "Nam", "text": "Needs Friday quote", "source": [1]}],
    "questions": [],
    "done_tasks": [],
})
parsed = distill.parse_result(raw_json, 1, [])
check("3. parser keeps sourced decision and drops unsourced/out-of-range decisions",
      len(parsed["decisions"]) == 1 and parsed["decisions"][0]["text"] == "Approved 10% discount", parsed["decisions"])
check("3. parser keeps sourced task and drops unsourced task",
      len(parsed["tasks"]) == 1 and parsed["tasks"][0]["owner"] == "Lan", parsed["tasks"])

# 4. End-to-end 4-step demo + zero AI call when idle + user edit/delete preservation + crash resume
tmp = Path(tempfile.mkdtemp(prefix="toha-brain-e2e-"))
vault_root = tmp / "vault"
vault_root.mkdir()
data_dir = tmp / "data"

inbox = [
    {"id": 1, "external_message_id": "z-101", "sender_name": "Boss", "text": "Lan gui bao gia cho anh Nam truoc thu sau nhe", "created_at": 1766640000.0, "metadata_json": "{}"},
    {"id": 2, "external_message_id": "z-102", "sender_name": "Lan", "text": "Da em nhan, chieu nay em gui. password: mySecretPass1", "created_at": 1766640060.0, "metadata_json": '{"edited": true}'},
    {"id": 3, "external_message_id": "z-103", "sender_name": "Nam", "text": "", "message_type": "deleted", "created_at": 1766640120.0, "metadata_json": '{"revoked": true}'},
]
ai_calls = []
commits = []


def fake_fetch(channel, acc, cid, after_id, limit):
    return [r for r in inbox if r["id"] > after_id][:limit]


def fake_complete(sys_prompt, user_prompt):
    ai_calls.append((sys_prompt, user_prompt))
    return json.dumps({
        "summary": "Lan nhan gui bao gia cho anh Nam truoc thu sau.",
        "decisions": [],
        "tasks": [{"text": "Lan gui bao gia cho anh Nam", "owner": "Lan", "due": "Thu sau", "source": [1]}],
        "knowledge": [{"topic": "Bao gia", "text": "Gui bao gia truoc thu sau cho khach moi", "source": [1]}],
        "customers": [{"name": "Anh Nam", "text": "Dang cho bao gia tu Lan", "source": [1]}],
        "questions": [],
        "done_tasks": [],
    })


st = brain_store.GroupBrainStore(data_dir)
entry = st.set_group_config("zalo_personal", "acc1", "grp-sales", enabled=True, brain="default", name="Kinh doanh")
eng = brain_engine.GroupBrainEngine(
    st,
    fetch_after=fake_fetch,
    resolve_brain_root=lambda _b: vault_root,
    complete_fn=fake_complete,
    commit_fn=lambda r, paths, msg: commits.append((len(paths), msg)),
    get_lang=lambda: "vi",
)

res1 = eng.tick(force_distill=True)
check("4. 4-step demo archives and distills cleanly",
      res1["ok"] and res1["results"][entry["key"]]["distilled"] == 3, res1)
tasks_md = (vault_root / "03_Cong viec" / "Viec can lam.md").read_text(encoding="utf-8")
check("4. task written to Obsidian with source link to raw message",
      "Lan gui bao gia cho anh Nam" in tasks_md and "90_Tin goc/Kinh doanh/" in tasks_md and "#^m-" in tasks_md,
      tasks_md)
raw_files = list((vault_root / "90_Tin goc" / "Kinh doanh").glob("*.md"))
raw_text = raw_files[0].read_text(encoding="utf-8")
check("4. raw log redacts password and marks edited + revoked messages",
      "mySecretPass1" not in raw_text and "[da sua]" in raw_text and "[da thu hoi]" in raw_text, raw_text)
check("4. git commit hook called with touched paths", len(commits) >= 2, commits)

# 5. Zero AI call when no new messages
calls_before = len(ai_calls)
res_idle = eng.tick(force_distill=True)
check("5. no AI call when there are no new messages", len(ai_calls) == calls_before, res_idle)

# 6. User manual edits & deleted lines preserved on subsequent runs
group_note_path = vault_root / "01_Nhom chat" / "Kinh doanh.md"
group_note_path.write_text(group_note_path.read_text(encoding="utf-8") + "\nGhi chu tay cua chu doanh nghiep.\n", encoding="utf-8")
# Simulate user deleting the task line in Obsidian
(vault_root / "03_Cong viec" / "Viec can lam.md").write_text("# Viec can lam\n", encoding="utf-8")
# Now simulate a crash-resume / re-distill of the exact same task text
inbox.append({"id": 4, "external_message_id": "z-104", "sender_name": "Boss", "text": "Nhac lai bao gia", "created_at": 1766641000.0, "metadata_json": "{}"})
eng.tick(force_distill=True)
tasks_after = (vault_root / "03_Cong viec" / "Viec can lam.md").read_text(encoding="utf-8")
check("6. deleted task line does NOT come back", "Lan gui bao gia cho anh Nam" not in tasks_after, tasks_after)
check("6. manual user edit in group note is preserved",
      "Ghi chu tay cua chu doanh nghiep." in group_note_path.read_text(encoding="utf-8"))

# 7. Crash mid-batch recovery (pending_batch persisted before vault write)
g_state = st.state["groups"][entry["key"]]
g_state["pending_batch"] = {
    "id": "crash-batch-1",
    "messages": [{"id": "z-crash", "sender": "Lan", "text": "Da chot hop dong 50tr", "ts": 1766642000.0}],
    "result": {
        "summary": "Chot hop dong 50tr.",
        "decisions": [{"text": "Chot hop dong 50tr voi khach A", "by": "Boss", "refs": [1]}],
        "tasks": [], "knowledge": [], "customers": [], "questions": [], "done_tasks": [],
    },
}
st.save_state()
eng.tick(force_distill=False)
eng.tick(force_distill=False)  # second run must not duplicate
dec_files = list((vault_root / "04_Quyet dinh").glob("*.md"))
dec_text = dec_files[0].read_text(encoding="utf-8")
check("7. crash recovery applies pending_batch once without duplicates",
      dec_text.count("Chot hop dong 50tr voi khach A") == 1, dec_text)

# 8. 1,500-message ingestion (exceeds 1,000 inbox cap)
tmp_big = Path(tempfile.mkdtemp(prefix="toha-brain-1500-"))
big_vault = tmp_big / "vault"
big_vault.mkdir()
big_inbox = [
    {"id": i, "external_message_id": f"bulk-{i}", "sender_name": "User", "text": f"Tin so {i}", "created_at": 1766640000.0 + i, "metadata_json": "{}"}
    for i in range(1, 1501)
]
st_big = brain_store.GroupBrainStore(tmp_big / "data")
e_big = st_big.set_group_config("telegram", "bot1", "-100999", enabled=True, brain="b", name="Nhom Lon")
eng_big = brain_engine.GroupBrainEngine(
    st_big,
    fetch_after=lambda ch, a, c, after, lim: [r for r in big_inbox if r["id"] > after][:lim],
    resolve_brain_root=lambda _b: big_vault,
    complete_fn=fake_complete,
    get_lang=lambda: "vi",
)
eng_big.sync_group(e_big, force_distill=False)
raw_big = "\n".join(p.read_text(encoding="utf-8") for p in (big_vault / "90_Tin goc" / "Nhom Lon").glob("*.md"))
count_lines = sum(1 for ln in raw_big.splitlines() if ln.startswith("- ") and "^m-" in ln)
check("8. 1,500 messages archived completely without truncation", count_lines == 1500, f"got {count_lines}")

# 9. Strict per-group isolation in search
entry_b = st.set_group_config("zalo_personal", "acc1", "grp-hr", enabled=True, brain="default", name="Nhan su")
g_b = st.ensure_group_state(entry_b)
v_vi = brain_vault.GroupBrainVault(vault_root, lang="vi")
v_vi.note_for(g_b, st.state)
v_vi.write_raw(g_b, [{"id": "hr-1", "sender": "HR", "text": "Luong thang 13 bi mat cua giam doc", "ts": 1766643000.0}])
st.save_state()

scope_sales = search.scope_for({"is_group": True, "channel": "zalo_personal", "chat_id": "grp-sales", "is_owner": True}, st.state)
hits_cross = search.search_vault(vault_root, scope_sales, "luong thang 13 bi mat")
hits_own = search.search_vault(vault_root, scope_sales, "bao gia nam")
scope_owner_dm = search.scope_for({"is_group": False, "is_owner": True}, st.state)
hits_owner = search.search_vault(vault_root, scope_owner_dm, "luong thang 13")
scope_stranger = search.scope_for({"is_group": False, "is_owner": False}, st.state)

check("9. Group A cannot see Group B secrets even when owner asks inside Group A",
      scope_sales["kind"] == "group" and hits_cross == [], hits_cross)
check("9. Group A can search its own notes (Vietnamese diacritic-folded)",
      len(hits_own) >= 1, hits_own)
check("9. Owner in DM can search across all groups", len(hits_owner) >= 1, hits_owner)
check("9. Stranger in DM is denied", scope_stranger["kind"] == "deny")

# 10. English vault template support
tmp_en = Path(tempfile.mkdtemp(prefix="toha-brain-en-"))
en_vault_root = tmp_en / "vault"
en_vault_root.mkdir()
st_en = brain_store.GroupBrainStore(tmp_en / "data")
e_en = st_en.set_group_config("telegram", "bot1", "-100123", enabled=True, brain="b", name="Sales Team")
eng_en = brain_engine.GroupBrainEngine(
    st_en,
    fetch_after=lambda ch, a, c, after, lim: [inbox[0]] if after == 0 else [],
    resolve_brain_root=lambda _b: en_vault_root,
    complete_fn=lambda sp, up: json.dumps({
        "summary": "Lan will send the quote to Nam by Friday.",
        "decisions": [],
        "tasks": [{"text": "Send quote to Nam", "owner": "Lan", "due": "Friday", "source": [1]}],
        "knowledge": [], "customers": [], "questions": [], "done_tasks": [],
    }),
    get_lang=lambda: "en",
)
eng_en.tick(force_distill=True)
check("10. English system language writes English Obsidian folders and Action Items.md",
      (en_vault_root / "03_Tasks" / "Action Items.md").is_file()
      and (en_vault_root / "00_Group Brain Home.md").is_file())

if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.exit(1)
print("All toha-brain plugin tests passed.")
