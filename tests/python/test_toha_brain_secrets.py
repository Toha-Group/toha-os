"""Group Brain: a password or code sent apart from its name never reaches the AI, the notes or the plugin's own files
(Codex on 1.0.2: H1.1, H1.2, H1.3, and the spare copy of the state).

Fake people and values, the real inbox database and worker; only the AI is a fake.

    python tests/run.py toha_brain_secrets
"""
from _paths import ROOT  # noqa: E402,F401
import json
import os
import re
import tempfile
import time
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-brain-secrets-"))
os.environ["TOHA_STATE_DIR"] = str(_TMP / "state")
os.environ["BRAINS_DIR"] = str(_TMP / "brains")
VAULT = _TMP / "brains" / "Brain Default"
VAULT.mkdir(parents=True)

import conversations  # noqa: E402
import localefmt  # noqa: E402
import plugins_host  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:400]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
plugins_host.ensure_shared_loaded()
import tb_engine  # noqa: E402
import tb_runtime  # noqa: E402
import tb_store  # noqa: E402
import tb_text  # noqa: E402
import tb_vault  # noqa: E402

rt = tb_runtime.shared()
rt.stop()
rt.store.config["batch_size"] = 100
asked, answer, _seq = [], ['{"summary":""}'], [0]


def ai(_system, prompt):
    asked.append(prompt)
    if isinstance(answer[0], Exception):
        raise answer[0]
    return answer[0]


rt.engine.complete_fn = ai


def say(chat, text, who="u1", acc="a", name="", at=None, **more):
    _seq[0] += 1
    conversations.ghi_su_kien({
        "channel": "telegram", "account_id": acc, "account_name": acc, "external_chat_id": chat, "chat_type": "group",
        "chat_title": "T" + chat, "external_message_id": f"m{_seq[0]}", "sender_type": "customer", "sender_id": who,
        "sender_name": name or "N" + who, "text": text, "created_at": START + (_seq[0] if at is None else at), **more})
    return f"m{_seq[0]}"


START = time.time() - 80000


def on(chat, acc="a"):
    rt.store.set_group_config("telegram", acc, chat, enabled=True, brain="Brain Default", name="T" + chat + acc)


def tick():
    """One round of the worker; the texts of the messages it sent to the AI."""
    start = len(asked)
    rt.engine.tick(force_distill=True)
    return [json.loads(ln)["text"] for p in asked[start:] for ln in p.splitlines() if ln.startswith('{"num"')]


def notes():
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(VAULT.rglob("*.md")))


# A clock reading (1798356618.640127) or a block id (^m-640127ae5f) holds a made-up code by chance about once in 30 runs.
NOT_WORDS = re.compile(r"(?<!\d)1\d{9}\.\d+|\^m-[0-9a-f]{10}(?![0-9a-f])")


def places(value):
    """Everywhere `value` can be read outside the inbox itself."""
    files = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in rt.store.dir.rglob("*") if p.is_file()}
    return [n for n, t in {"AI": "\n".join(asked), "notes": notes(), **files}.items() if value in NOT_WORDS.sub("", t)]


kept = NOT_WORDS.sub("", '"at": 1798356618.640127, "text": "640128 ^m-640129ae5f 1798356618 640130"')
check("the search skips a clock reading and a block id, and nothing else",
      [n for n in range(640127, 640131) if str(n) in kept] == [640128, 640130], kept)


def state(chat, acc="a"):
    return rt.store.state["groups"][f"telegram:{acc}:{chat}"]


def restart():
    rt.store.state = None
    rt.store.reload_state()


HIDDEN = "[redacted]"

# ---- H1.1 several people send a secret at the same time ----
rounds = {
    "two codes": [("OTP", "u1"), ("OTP", "u2"), ("468193", "u1"), ("731942", "u2")],
    "two codes, the second person first": [("OTP", "u1"), ("OTP", "u2"), ("731943", "u2"), ("468194", "u1")],
    "three codes": [("OTP", "u1"), ("Mã OTP", "u2"), ("mã xác nhận", "u3"), ("468195", "u3"), ("468196", "u1"), ("468197", "u2")],
    "two passwords": [("Mật khẩu", "u1"), ("mk", "u2"), ("QApass111!", "u1"), ("QApass222!", "u2")],
    "a password and a code": [("Mật khẩu", "u1"), ("OTP", "u2"), ("QApass333!", "u1"), ("468198", "u2")],
    "a wrong code, then the right one": [("OTP", "u1"), ("468201", "u1"), ("nhầm, 468202 mới đúng", "u1")],
    "a second code with no word about it": [("OTP", "u1"), ("468203", "u1"), ("468204", "u1")],
    "named twice, then two codes": [("OTP", "u1"), ("OTP", "u1"), ("468205", "u1"), ("468206", "u1")],
    "a wrong password, then the right one": [("Mật khẩu", "u1"), ("QApass555!", "u1"), ("gõ sai, QApass666! nhé", "u1")],
    "an answer corrected by the one who gave it": [("cho em xin mã OTP", "u1"), ("468207", "u2"), ("gửi lại nè 468208", "u2")],
    "one person names both": [("Mật khẩu", "u1"), ("OTP", "u1"), ("QApass444!", "u1"), ("468199", "u1")],
}
for n, (name, talk) in enumerate(rounds.items()):
    for text, who in talk:
        say(f"-1{n}", text, who)
    on(f"-1{n}")
tick()
for name, talk in rounds.items():
    for text, _who in talk:
        if any(c.isdigit() for c in text):
            check(f"H1.1 {name}: {text} is nowhere", places(text) == [], places(text))
for who, chat, acc in (("u8", "-20", "a"), ("u9", "-20", "a"), ("u8", "-20", "b"), ("u8", "-21", "a")):
    say(chat, "OTP", who, acc, name="Lan")
for value, who, chat, acc in (("561001", "u8", "-20", "a"), ("561002", "u9", "-20", "a"), ("561003", "u8", "-20", "b"), ("561004", "u8", "-21", "a")):
    say(chat, value, who, acc, name="Lan")
say("-22", "OTP", "u8", "a")
say("-22", "561005", "u8", "b")
for chat, acc in (("-20", "a"), ("-20", "b"), ("-21", "a"), ("-22", "a"), ("-22", "b")):
    on(chat, acc)
sent = tick()
for value, what in (("561001", "one name, first person"), ("561002", "one name, second person"), ("561003", "one id under another account"),
                    ("561004", "one id in another group")):
    check(f"H1.1 {what}: hidden", places(value) == [], places(value))
check("H1.1 what one account waits for says nothing about another account's chat", "561005" in sent, sent[-4:])

after = ["Đơn 552213 đã giao", "250000", "SP12345", "Đơn mới 552214 nhé", "Lấy lại 20 thùng"]
for n, text in enumerate(after):
    for t in ("OTP", f"46830{n}", text):
        say(f"-24{n}", t)
    on(f"-24{n}")
for t in ("OTP", "468311", "468312", "468313", "552215"):
    say("-25", t)
on("-25")
sent = []
while more := tick():
    sent += more
check("H1.1 what somebody writes after their code stays", all(t in sent for t in after), [t for t in after if t not in sent])
check("H1.1 ...and a list of numbers is not hidden without end", "552215" in sent and places("468313") == [], sent[-5:])

on("-30")
say("-30", "OTP")
tick()
waiting = json.dumps(state("-30")["secret_named"])
restart()
say("-30", "Đơn 552211 đã giao", "u2")
say("-30", "562001")
sent = tick()
check("H1.1 name and value in two rounds, with a restart in between: hidden", places("562001") == [], places("562001"))
check("H1.1 ...somebody else's order in between stays", "Đơn 552211 đã giao" in sent, sent)
check("H1.1 ...what waits on disk is who and when, no value", "u1" in waiting and "552211" not in waiting and "562001" not in waiting, waiting)
say("-31", "OTP", at=0)
say("-31", "Số 562002 gửi sau", at=5000)
on("-31")
check("H1.1 the wait ends: a number much later is an ordinary one", "Số 562002 gửi sau" in tick())
say("-32", "562003", at=100)
say("-32", "mã OTP đó nhé", at=101)
say("-33", "562004", at=101)
say("-33", "OTP", at=100)
for chat in ("-32", "-33"):
    on(chat)
tick()
check("H1.1 the value first, then its name: hidden", places("562003") == [], places("562003"))
check("H1.1 the name reaches the inbox after the value: hidden", places("562004") == [], places("562004"))
on("-34")
say("-34", "562005", at=100)
answer[0] = RuntimeError("no connection")
tick()
asked.clear()
say("-34", "mã OTP đó nhé", at=101)
answer[0] = '{"summary":""}'
state("-34")["retry_at"] = 0
tick()
check("H1.1 ...also when the value was archived a round earlier", places("562005") == [], places("562005"))

# ---- H1.2 the value inside a sentence ----
# nothing but the customer, the number and courtesies
CUSTOMER_ALONE = ["Khách {} nhé", "Khách {}", "khach {} nhe", "KHÁCH {} NHÉ", "Khách: {}", "Dạ khách {} ạ", "Khách {} nha anh",
                  "Khách {} nhé e", "Khách nè {}", "Khách là {}", "Khách hàng {} nhé", "KH {} nha", "Anh khách {} nhé",
                  "Khách {} nhé, nhập đi anh", "Khách {} nhé, hết hạn sau 30 giây", "Khách {}, đừng gửi cho ai", "Khách {} nhé 🙏",
                  "Ngân hàng gửi nè, khách {} nhé"]
CODES = ["Mã là {}", "Mã của em là {}", "Đây nhé {}", "{} nhé anh", "{}, đừng gửi cho ai nhé", "Mã xác nhận vừa gửi về là {}",
         "Dùng mã {} để đăng nhập", "Em gửi anh mã {} nha", "Ma la {}", "Ma cua em la {}", "Day nhe, {}", "{} dung gui cho ai",
         "My code is {}", "Here is the code: {}", "Use {} to sign in", "{}, please keep it private", "{}.", "({})", "{}", "G-{}",
         # words of a trading group ("hàng", "tổng", "khách") that do not speak of goods here
         "Bên ngân hàng nhắn {}", "Ngân hàng gửi về {} nhé", "Ben ngan hang nhan {}", "Tổng đài gửi {}", "Tổng đài ngân hàng báo {}",
         "Tong dai gui {}", "Của khách {}", "Của khách hàng {} nha", "Cua khach {}, đừng gửi cho ai",
         # Codex, second round: who it was sent to is not whose order it is
         "Tổng đài gửi cho khách {}", "Bên ngân hàng nhắn cho khách {}", "Ngân hàng vừa gửi cho khách {}",
         "Tổng đài gửi cho khách: {}, nhập để đăng nhập", "Tổng đài gửi lại cho khách {} để đăng nhập",
         "Bên ngân hàng nhắn cho khách {}, hết hạn sau 30 giây", "TONG DAI GUI CHO KHACH {}", "Ngan hang vua nhan cho khach hang {}",
         "Tổng đài gửi tới khách hàng {}", "Tổng đài báo đến khách {} rồi nhé", "Ngân hàng gửi khách {}", "Tổng đài nhắn cho anh khách {}",
         "Em gửi cho khách {}", "Hệ thống gửi cho khách {}", "App vừa nhắn cho khách {} xong", "Bên em báo khách {}", "Khách nhận được {}",
         "Khách vừa đọc {}", "Khách hàng báo {}", "Khách hàng của ngân hàng nhận {}", "Khách bên tổng đài {}", "KH vừa gửi {}",
         "Mã cho khách {}", "Mã của khách {}", "Tổng đài gửi cho khách {} để nhận hàng", "Ngân hàng chuyển cho khách {}",
         "Đơn vị vận chuyển nhắn {}", "Cửa hàng nhắn {}", "Khách sạn gửi {}", "Hotline gửi cho khách {}", "Giá trị là {}", "Khách kêu {}", "Cho khách nhập {}", "Tổng công ty gửi cho khách {}",
         "Đăng nhập tài khoản {}", "Nhập vào tài khoản {}", "Tài khoản đăng nhập của khách {}", "Tài khoản ngân hàng gửi về {}",
         "Tài khoản 552976 thì tổng đài gửi {}", "Đơn 552977 nhập {}", "Tài khoản 552978 mã {}",
         *CUSTOMER_ALONE,
         # Codex, third round: an account or a phone is where the code went, or what it opens
         "Bên ngân hàng gửi về tài khoản của khách {} để xác thực", "Tổng đài gửi về tài khoản của khách {} để đăng nhập",
         "Ngân hàng gửi đến số điện thoại của khách {} để đăng nhập", "Vừa gửi vào tài khoản của khách {}, nhập trong 2 phút",
         "Ngân hàng gửi về tài khoản của khách {}", "Ngan hang gui ve tai khoan cua khach {} de xac thuc",
         "Tài khoản của khách {} để xác thực", "Tổng đài gửi về số tài khoản của khách {} để xác thực",
         "Tài khoản khách {}, đừng chia sẻ cho ai", "VCB nhắn về số điện thoại khách {}", "SĐT của khách {} để nhập mã"]
WORDS = [("Mật khẩu", "{}"), ("Password", "Here it is: {}"), ("Token", "{}"), ("Xin chào", "access_token={}"), ("Mật khẩu wifi", "Đây anh nhé: {}")]
KEEP = ["Mã đơn hàng 731942", "Đơn giá 731942 đồng", "Hẹn gặp lúc 15 giờ", "Ngày giao hàng 26/12", "Số lượng 123456 sản phẩm",
        "Đơn DH-552211 đã giao", "Tổng 1500000đ", "Gọi 0912000111 giúp em", "Họp ngày 26-12-2026", "https://hop.example.com/j/123456",
        "Lấy thêm 123456 cái nhé", "Bên em nhận 250000 đồng", "Giao 26-12-2026 nhé anh",
        "Số tài khoản ngân hàng 73194255", "Stk của em ở ngân hàng 73194266", "Chuyển khoản qua ngân hàng 731955", "Tổng đài 19001234",
        "Gọi tổng đài ngân hàng 19001235", "Tổng đài báo đơn 731966", "Đơn hàng mới của khách 731977", "Của khách 731988 đã giao",
        "Khách hàng 731999", "Hàng về 732011", "Tổng cộng 732022",
        # Codex, second round: account numbers without "số"
        "Tài khoản của khách 731976", "Tài khoản của khách 731976 ở VCB", "Tài khoản của khách ở VCB 731976", "Số tài khoản của khách 731976",
        "Tai khoan cua khach 731976", "STK của khách 731976", "Số tiền 731942 đồng", "Mã đơn 731942", "Tổng đài 18001234",
        "Tài khoản 731976", "Tài khoản: 731976", "TK của khách 731976", "tk khách 731976 VCB", "TÀI KHOẢN CỦA KHÁCH HÀNG 731976",
        "Tài khoản của em là 731976", "Tài khoản Vietcombank của chị Lan là 731976", "Số tài khoản VCB của anh Nam là 731976",
        "Tài khoản nhận tiền 731976", "Chuyển vào tài khoản khách 731976", "Khách chuyển khoản 731942", "Số tiền khách trả 731942",
        "Mã khách hàng 731942", "Mã khách 731943", "Đơn của khách 731944", "Báo khách đơn 731945", "Gửi cho khách đơn 731946",
        "Gửi cho khách hàng mã đơn 731947", "Tổng đài báo khách đơn 731948", "Ngân hàng báo số tài khoản của khách 731949",
        "Hoá đơn gửi cho khách 731950", "Giao cho khách đơn hàng 731951",
        "KH 731957", "Khách 731958 đã giao", "Khách 731959 đặt 2 cái", "Khách 731960 lấy hàng mai nhé", "Đơn khách 731961 nhé",
        "Khách 731962 nhé, giao mai", "Đơn mới nè, khách 731963 nhé", "Mã khách 731964 nhé", "SĐT khách 731965 nhé", "Tài khoản khách 731967 nhé",
        "Khách nợ 731968 nhé", "Khách 731969 đồng nhé", "Khách 731970 chuyển tiền rồi nhé", "Khách 731971, khách 731972 nhé",
        "Khách 731973 huỷ nhé", "Khách 0912000222 nhé", "Khách Lan 731974 nhé",
        "Gửi hàng cho khách 731952", "Khách đặt cọc 731953", "Giá trị đơn 731954", "Tài khoản nhận lương 731956",
        # Codex, third round: the same words around a real account, phone or order number
        "Số tài khoản của khách 731981 để xác minh", "STK khách 731982 để xác thực chủ tài khoản", "Khách gửi tiền về tài khoản 731983",
        "Chuyển tiền vào tài khoản của khách 731984 để kích hoạt đơn", "Anh gửi về tài khoản 731985 nhé", "Gửi khách đơn 731986 để xác nhận",
        "Gọi đến số điện thoại 731987 để kích hoạt", "Tài khoản của khách 731989. Lát em đăng nhập xem", "Đơn hàng 731990 để kích hoạt bảo hành",
        "Ngân hàng báo tiền về tài khoản của khách 731991"]
# One message with the code and another number: only the code goes.
MIXED = [("{}, tài khoản của khách 551976", "551976"), ("Mã {} tài khoản 551977", "551977"), ("Mã {} cho đơn 551978", "551978"),
         ("Tổng đài gửi cho khách {}, số tiền 551979 đồng", "551979"), ("Tài khoản của khách 551980, tổng đài gửi {}", "551980"),
         ("Đơn 551981 của khách, mã {}", "551981"), ("STK 551982 nhé, ngân hàng nhắn cho khách {}", "551982")]
want = []
for n, form in enumerate(CODES):
    value = str(640100 + n)
    want.append((f"-4{n:02d}", "OTP", form, value))
for n, (form, _kept) in enumerate(MIXED):
    want.append((f"-3{n:02d}", "OTP", form, str(640300 + n)))
for n, value in enumerate(("731 942", "731-942")):
    want.append((f"-5{n:02d}", "OTP", "{}", value))
for n, (label, form) in enumerate(WORDS):
    want.append((f"-6{n:02d}", label, form, f"QApass{n}23!x9"))
for chat, label, form, value in want:
    say(chat, label)
    say(chat, form.format(value))
    on(chat)
for n, text in enumerate(KEEP):
    say(f"-7{n:02d}", text)
    say(f"-8{n:02d}", "OTP", "u5")
    say(f"-8{n:02d}", text, "u6")
    say(f"-9{n:02d}", "OTP", "u5")
    say(f"-9{n:02d}", text, "u5")
    for block in "789":
        on(f"-{block}{n:02d}")
sent = []
while more := tick():
    sent += more
codes_sent = sent
for chat, label, form, value in want:
    check(f"H1.2 {label} / {form}: the value is nowhere", places(value) == [], places(value))
    if form.startswith("access_token"):
        continue
    check(f"H1.2 {label} / {form}: the rest of the sentence stays", form.replace("G-{}", "{}").format(HIDDEN) in [s.replace("G-[", "[") for s in sent],
          [s for s in sent if HIDDEN in s][:40])
for text in KEEP:
    check(f"H1.2 {text}: stays, also while a code is awaited", sent.count(text) == 3 and text.split()[-1] in notes(), sent.count(text))
for n, form in enumerate(CUSTOMER_ALONE):
    say("-44", form.format(660100 + n))
    say("-45", "OTP", "u5")
    say("-45", form.format(660200 + n), "u6")
on("-44")
on("-45")
sent = []
while more := tick():
    sent += more
check("a customer's number stays when nobody spoke of a code, or somebody else did",
      all(form.format(first + n) in sent for first in (660100, 660200) for n, form in enumerate(CUSTOMER_ALONE)), [s for s in sent if HIDDEN in s])
sent = codes_sent
for form, kept in MIXED:
    check(f"D2 {form}: the other number stays", any(kept in s and HIDDEN in s for s in sent) and kept in notes(), [s for s in sent if kept in s])

# N2 A code and another number in one message, in either order. Every text is hidden more than once on its way (as it comes
# in, for the AI, in the notes), so the second time must change nothing.
named = ["OTP {}", "Mã xác thực {}", "mã otp là {}", "Mã xác nhận: {}", "otp của em {}", "Mã PIN {}"]
other = ["mã đơn {}", "chuyển {} đồng", "đơn hàng {} đã giao", "số tài khoản là {}", "Tài khoản của khách {}", "mã đơn: {}", "cọc {}"]
pairs = [sep.join(two) for a in named for b in other for sep in (", ", ". ", "\n", " ")
         for two in ((a.format("583261"), b.format("764953")), (b.format("764953"), a.format("583261")))]
bad = [(text, once) for text in pairs for once in [tb_text.redact(text)]
       if "583261" in once or "764953" not in once or tb_text.redact(once) != once]
check(f"N2 {len(pairs)} messages with a code and a business number: only the code goes, and twice is like once", bad == [], bad[:5])
every = [f.format("583261") for f in CODES] + [f.format("583261") for f, _kept in MIXED] + KEEP + [f"{a} {f.format('QApass123!x9')}" for a, f in WORDS]
bad = [text for text in every for once in [tb_text.redact(text)] if tb_text.redact(once) != once]
check("N2 ...and so with every other sentence here", bad == [], bad[:5])
for n, text in enumerate(("OTP 650021, mã đơn 764921", "Mã xác thực 650022, chuyển 764922 đồng", "Mã đơn 764923, OTP 650023")):
    say(f"-46{n}", text)
    on(f"-46{n}")
sent = tick()
check("N2 the business number reaches the AI and the notes, the code neither",
      all(any(f"76492{n}" in s for s in sent) and f"76492{n}" in notes() and places(f"65002{n}") == [] for n in (1, 2, 3)), sent)

# Two and three people at once, a second code after the first, and a restart between the name and the value.
people = {"u1": ("Tổng đài gửi cho khách {}", "650001"), "u2": ("Bên ngân hàng nhắn cho khách {}", "650002"), "u3": ("Khách vừa đọc {}", "650003")}
for who in people:
    say("-42", "OTP", who)
on("-42")
tick()
restart()
for who in ("u3", "u1", "u2"):
    say("-42", people[who][0].format(people[who][1]), who)
    say("-42", "Tài khoản của khách 731976", "u4")
sent = tick()
check("D1 three people at once and a restart in between: every code hidden, the account kept", all(places(v) == [] for _f, v in people.values())
      and sum(HIDDEN in s for s in sent) == 3 and sent.count("Tài khoản của khách 731976") == 3, sent)
say("-43", "OTP")
say("-43", "Tổng đài gửi cho khách 650011")
say("-43", "Tổng đài gửi lại cho khách 650012 để đăng nhập")
on("-43")
sent = tick()
check("D1 sent again: both hidden", places("650011") == [] and places("650012") == [] and sum(HIDDEN in s for s in sent) == 2, sent)
say("-41", "Mật khẩu")
target = say("-41", "Của em là QAquote987!")
on("-41")
say("-41", "ok em", "u2", reply_to_external_id=target, metadata={"quote": {"id": target, "text": "Của em là QAquote987!"}})
tick()
check("H1.2 a reply that quotes it does not bring it back", places("QAquote987") == [], places("QAquote987"))

# ---- H1.3 what an older version left behind ----
engine = tb_engine.GroupBrainEngine
new_rules = engine._hide_secrets


def old_version(chat):
    """The files as 1.0.1 leaves them: nothing sent apart from its name is hidden, and no mark of a check."""
    engine._hide_secrets = lambda self, g, msg, before: None
    try:
        on(chat)
        tick()
    finally:
        engine._hide_secrets = new_rules
    for key in ("secrets_checked", "hidden_ids", "secret_named"):
        state(chat).pop(key, None)
    rt.store.save_state()


def talk(chat, value):
    say(chat, "OTP")
    say(chat, value)
    say(chat, "Đơn 552211 đã giao", "u2")


answer[0] = RuntimeError("no connection")
talk("-100", "718294")
old_version("-100")
asked.clear()
before = [m["id"] for m in state("-100")["pending_messages"]]
check("H1.3 before: the code waits for the AI and is in the notes", {"notes", "state.json"} <= set(places("718294")) and len(before) == 3, places("718294"))
page = VAULT / "01_Nhóm chat" / f"{state('-100')['note']}.md"
page.parent.mkdir(exist_ok=True)
page.write_text("Ghi chú của chủ, số 718294 tự viết\n\n%% toha:newest %%\n", encoding="utf-8")
answer[0] = '{"summary":""}'
restart()
state("-100")["retry_at"] = 0
real_save, crash = rt.store.save_state, [True]


def save_or_crash():
    if crash[0] and "secrets_checked" in state("-100"):
        crash[0] = False
        raise OSError("the machine went off")
    return real_save()


rt.store.save_state = save_or_crash
try:
    rt.engine.tick(force_distill=True)
finally:
    del rt.store.save_state
check("H1.3 cut off in the middle of the cleaning: nothing was sent", not crash[0] and not any("718294" in p for p in asked), len(asked))
restart()
state("-100")["retry_at"] = 0
sent = tick()
check("H1.3 after: every waiting message is sent once, without the code", sent == ["OTP", HIDDEN, "Đơn 552211 đã giao"], sent)
check("H1.3 ...and the code is only where the owner wrote it", places("718294") == ["notes"] and notes().count("718294") == 1, places("718294"))
check("H1.3 ...the owner's line is untouched, and the page says there is one to look at",
      page.read_text(encoding="utf-8").startswith("Ghi chú của chủ, số 718294 tự viết\n") and state("-100")["old_secrets"]["left"] == 1, state("-100").get("old_secrets"))
written = notes()
state("-100").pop("secrets_checked")
tick()
check("H1.3 cleaning twice changes nothing", notes() == written)

# An answer that was saved but not written yet, a set-aside batch, an open task and a topic, all with the secret in them.
answer[0] = RuntimeError("no connection")
talk("-101", "718295")
old_version("-101")
g = state("-101")
chunk = g["pending_messages"]
g["pending_messages"] = []
g["pending_batch"] = {"id": "qa1", "messages": json.loads(json.dumps(chunk)), "result": {
    "summary": "Mã 718295 đã gửi", "decisions": [], "tasks": [{"text": "Nhập 718295 vào máy", "owner": "", "due": "", "refs": [2]}],
    "knowledge": [], "customers": [], "questions": [], "done_tasks": []}}
g["failed_batches"] = [{"messages": json.loads(json.dumps(chunk)), "error": "x", "at": 0, "tries": 1}]
g["tasks"] = [{"id": "v-0000000001", "text": "Kiểm tra 718295", "owner": "", "due": "", "done": False, "at": 1}]
g["topics"] = ["Mã 718295", "Giao hàng"]
g["retry_at"] = 0
rt.store.save_state()
asked.clear()
answer[0] = '{"summary":""}'
restart()
tick()
check("H1.3 a saved answer, a set-aside batch, a task and a topic are cleaned too", places("718295") == [], places("718295"))
check("H1.3 ...the rest of them stays", "Nhập [redacted] vào máy" in notes().replace("\\", "") and "Giao hàng" in state("-101")["topics"], state("-101")["topics"])

# Notes the older version already made from it.
talk("-102", "718296")
answer[0] = json.dumps({"summary": "Lan gửi mã 718296", "knowledge": [{"topic": "Đăng nhập", "text": "Mã là 718296", "source": [2]}],
                        "tasks": [{"text": "Dùng 718296 để vào", "source": [2]}]}, ensure_ascii=False)
old_version("-102")
check("H1.3 before: the notes repeat the code", notes().count("718296") >= 5, notes().count("718296"))
asked.clear()
answer[0] = '{"summary":""}'
restart()
tick()
check("H1.3 after: gone from every note, the notes themselves stay",
      places("718296") == [] and "Đăng nhập" in notes(), places("718296"))

# ---- D1, N1 what earlier rules (HIDING_RULES 2 and 3) left behind: marked as checked, so only a new number reads it again ----
answer[0] = RuntimeError("no connection")
scans, all_rows = [], engine._all_rows
engine._all_rows = lambda self, entry: (scans.append(entry["chat_id"]), all_rows(self, entry))[1]


for n in range(3):
    say(f"-11{n}", "OTP")
    say(f"-11{n}", f"Tổng đài gửi cho khách 71831{n}")
    say(f"-11{n}", "Tài khoản của khách 731976")
    on(f"-11{n}")
old_version("-110")
for n in range(3):
    g = state(f"-11{n}")
    g.pop("secret_named", None)
    g["secrets_checked"], g["retry_at"] = [2, g["cursor_id"]], 0
g = state("-111")
g["failed_batches"], g["pending_messages"] = [{"messages": g["pending_messages"], "error": "x", "at": time.time(), "tries": 1}], []
g = state("-112")
g["pending_batch"] = {"id": "qa3", "messages": g["pending_messages"], "result": {
    "summary": "Mã 718312 đã gửi", "decisions": [], "tasks": [{"text": "Nhập 718312 vào máy", "owner": "", "due": "", "refs": [2]}],
    "knowledge": [], "customers": [], "questions": [], "done_tasks": []}}
g["pending_messages"] = []
rt.store.save_state()
check("D1 before: waiting, set aside, answered, in the spare copy and in the notes",
      all({"notes", "state.json", "state.json.bak"} <= set(places(f"71831{n}")) for n in range(3)), [places(f"71831{n}") for n in range(3)])
own = VAULT / "Ghi chú riêng.md"
own.write_text("Chủ tự ghi 718310\n", encoding="utf-8")
asked.clear()
scans.clear()
answer[0] = '{"summary":""}'
restart()
tick()
check("D1 data of rules 2 is cleaned everywhere, the owner's own note is not touched",
      places("718310") == ["notes"] and notes().count("718310") == 1 and places("718311") == [] and places("718312") == [],
      [places(f"71831{n}") for n in range(3)])
check("D1 ...the rest stays", not any(f"71831{n}" in p for p in asked for n in range(3)) and "Tổng đài gửi cho khách [redacted]" in notes().replace("\\", "")
      and notes().count("Tài khoản của khách 731976") >= 3)
first = sorted(c for c in scans if c in ("-110", "-111", "-112"))
for _ in range(3):
    restart()
    tick()
check("D1 ...read again exactly once, not at every start", first == ["-110", "-111", "-112"]
      and sorted(c for c in scans if c in ("-110", "-111", "-112")) == first, scans)
answer[0] = RuntimeError("no connection")
on("-113")
say("-113", "OTP")
say("-113", "Tổng đài gửi về tài khoản của khách 718313 để đăng nhập")
old_version("-113")
g = state("-113")
g.pop("secret_named", None)
g["secrets_checked"], g["retry_at"] = [3, g["cursor_id"]], 0
rt.store.save_state()
check("N1 before: the code waits and is in the notes", {"notes", "state.json"} <= set(places("718313")), places("718313"))
asked.clear()
scans.clear()
answer[0] = '{"summary":""}'
for _ in range(3):
    restart()
    tick()
check("N1 data of rules 3 is cleaned, and read again exactly once", places("718313") == [] and scans.count("-113") == 1, (places("718313"), scans))
engine._all_rows = all_rows
own.unlink()
import tb_page  # noqa: E402
import sys  # noqa: E402
plugin = next(m for m in list(sys.modules.values()) if str(getattr(m, "__file__", "") or "").endswith("toha-brain/plugin.py"))


def shown():
    row = next(r for r in plugin._http_status(None, None)["groups"] if r["chat_id"] == "-102")
    return row["secrets_hidden"]


check("H1.3 the page tells the owner to change what may have been sent before", "nên đổi" in tb_page.render() and shown() >= 5, shown())
state("-102")["old_secrets"]["at"] -= 15 * 86400
rt.store.save_state()
check("H1.3 ...for two weeks", shown() == 0, shown())
began = time.time()
tb_text.hide_follow_up({"a|code": {"kind": "code", "ts": 1, "left": 3}}, "a", "đơn 12-34 " * 1500, 2)
check("H1.2 a very long message is read in a moment", time.time() - began < 1.5, time.time() - began)

# The inbox no longer has the messages: what waits is judged by itself.
answer[0] = RuntimeError("no connection")
talk("-103", "718297")
old_version("-103")
conversations._conn().execute("DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE external_chat_id='-103')")
conversations._conn().commit()
asked.clear()
answer[0] = '{"summary":""}'
restart()
state("-103")["retry_at"] = 0
sent = tick()
check("H1.3 without the inbox: the code still does not go out, and nothing is lost",
      sent == ["OTP", HIDDEN, "Đơn 552211 đã giao"] and places("718297") == [], (sent, places("718297")))

# ---- the spare copy of the state keeps nothing the state let go ----
on("-110")
answer[0] = RuntimeError("no connection")
gone = say("-110", "BIMATTHUHOI giá vốn 2 triệu")
tick()
check("spare: before, the text waits in both files", {"state.json", "state.json.bak"} <= set(places("BIMATTHUHOI")), places("BIMATTHUHOI"))
conversations.empty_recalled("telegram", "a", "-110", [gone])
root = VAULT
rt.engine._take_back(rt.store.config["groups"]["telegram:a:-110"], state("-110"), rt.engine._vault(root), [gone])
rt.store.save_state()
left = [n for n in places("BIMATTHUHOI") if n != "AI"]
check("spare: recalled, one save later it is in neither", left == [], left)
check("spare: both files say the same", (rt.store.dir / "state.json").read_bytes() == (rt.store.dir / "state.json.bak").read_bytes())
(rt.store.dir / "state.json").write_text('{"groups": {', encoding="utf-8")
check("spare: and it still saves the day", set(tb_store.GroupBrainStore(rt.store.dir).state["groups"]) == set(rt.store.state["groups"]))
rt.store.save_state()
old, busy = rt.store.dir / ".state.json.1.aa.tmp", rt.store.dir / ".state.json.2.bb.tmp"
for p in (old, busy):
    p.write_text("BIMAT", encoding="utf-8")
os.utime(old, (1, 1))
tb_store.GroupBrainStore(rt.store.dir)
check("spare: a half-written file of a run that was cut off is removed, one being written now is not", not old.exists() and busy.exists())

print(f"FAILED ({len(fails)}): {fails}" if fails else "OK - test_toha_brain_secrets")
raise SystemExit(1 if fails else 0)
