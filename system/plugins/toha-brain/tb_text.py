"""Text normalization, Obsidian Markdown escaping, secret redaction, and local time formatting."""
from __future__ import annotations

import datetime
import hashlib
import re
import unicodedata
from zoneinfo import ZoneInfo

_CONTROL_RE = re.compile(r"[\u0000-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")
_UNSAFE_NAME_RE = re.compile(r'[\\/:*?"<>|#^[\]%`]')
_WS_RE = re.compile(r"\s+")
_WIN_RESERVED_RE = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)$", re.IGNORECASE)
_HASHTAG_RE = re.compile(r"(^|\s)#(?=\S)")
_BLOCK_ID_RE = re.compile(r"(^|\s)\^(?=[\w-]+\s*$)")

_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|$)"
)
_KEY_PREFIX_RE = re.compile(r"\b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{16,}")
_GOOGLE_KEY_RE = re.compile(r"\bAIza[0-9A-Za-z_-]{30,}")
_GITHUB_KEY_RE = re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}")
_SLACK_KEY_RE = re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")
_AWS_KEY_RE = re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")
_TG_TOKEN_RE = re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]+")
# A chat writes secrets many ways: "mk: abc", "mật khẩu là hoa hồng 99", "pass wifi abc12345", "482910 là mã OTP".
# "mk" is also "mình" (I, me) and "pass" is also "sang lại" (sell on): `_is_weak`, they need more than being there.
_WEAK_WORD = r"(?:pass|pas|mk|m\.k)"
_PASSWORD_WORD = rf"(?:mật\s*khẩu|mat\s*khau|password|passwd|passcode|passwork|p@ss(?:word)?|pwd|{_WEAK_WORD})"
_CODE_WORD = (r"(?:(?:mã|ma|code)\s*(?:giao\s*dịch\s*|giao\s*dich\s*)?(?:otp|pin|xác\s*(?:nhận|thực|minh)|xac\s*(?:nhan|thuc|minh))|otp|"
              r"verification\s+code|security\s+code)")
_KEY_WORD = (r"(?:api[\s_-]?key|(?:client|app)?[\s_-]?secret(?:[\s_-]*key)?|access[\s_-]?key|"
             r"(?:access|refresh|auth|bot|id)?[\s_-]?token)")
_NOT_A_VALUE = r"(?!(?:gì|gi|sao|nào|nao|bao\s*nhiêu|bao\s*nhieu|what)\b)"
# Said with ":", "=" or "là": everything up to the end of the clause is the secret (it may hold spaces).
_ASSIGN_SECRET_RE = re.compile(
    rf"(?<![^\W_])({_PASSWORD_WORD}|{_CODE_WORD})(?!\w)([^:=\n,;.]{{0,30}}?\s*[:=]\s*|[^:=\n,;.]{{0,30}}?\s(?:là|la|is)\s+)"
    rf"{_NOT_A_VALUE}([^\n]+?)(?=[,;.!?]+(?:\s|$)|\n|$)",
    re.IGNORECASE,
)
_ASSIGN_KEY_RE = re.compile(rf"(?<![^\W_])({_KEY_WORD})(?!\w)([\x22']?\s*[:=]\s*|\s+(?:là|la|is)\s+){_NOT_A_VALUE}(\S+)", re.IGNORECASE)
# Said with nothing in between: a nearby word that looks like a password (letters or symbols mixed with digits).
_LOOSE_PASSWORD_RE = re.compile(
    rf"(?<![^\W_])({_PASSWORD_WORD})(?!\w)((?:\s+[^\s\d]+){{0,4}}?\s+)"
    r"((?=\S*\d)(?=\S*[^\W\d_]|\S*[@#$%&*!_])[^\s/]{6,}|\d{6,12}(?!\w))",
    re.IGNORECASE,
)
_LOOSE_CODE_RE = re.compile(rf"(?<![^\W_])({_CODE_WORD})(?!\w)([^\d]{{1,30}})(\d(?:[ -]?\d){{3,7}})(?!\d)", re.IGNORECASE)
_CODE_FIRST_RE = re.compile(
    rf"(?<!\d)(\d(?:[ -]?\d){{3,7}})(?!\d)((?:\s+\w+){{0,2}}?\s+(?:là|la|is)\s+(?:\w+\s+){{0,3}}?({_CODE_WORD}|{_PASSWORD_WORD}))(?!\w)",
    re.IGNORECASE,
)
# "476128 nhé, mã otp đó"
_CODE_THEN_NAME_RE = re.compile(
    rf"(?<!\d)\d(?:[ -]?\d){{3,7}}(?!\d)(\s*(?:nhé|nhe|nha|nè|đó|ạ)?\s*[,.-]?\s*(?:đây\s+)?{_CODE_WORD}(?=\s*(?:đó|do|nè|đây|nhé|nhe|nha|ạ|của|[,.!]|$)))",
    re.IGNORECASE,
)
# "tk admin / mk hoahong", "password hoahong": one plain word right after, ending the clause.
_PLAIN_PASSWORD_RE = re.compile(
    rf"(?<![^\W_])({_PASSWORD_WORD})(?!\w)(\s+)([A-Za-z]{{6,}})(?=\s*(?:[,;.!?/\n]|$))", re.IGNORECASE)
_ACCOUNT_RE = re.compile(r"(?<!\w)(?:tk|tài\s*khoản|tai\s*khoan|stk|user(?:name)?|login|đăng\s*nhập|dang\s*nhap|acc|account|id)(?!\w)",
                         re.IGNORECASE)
_BEARER_RE = re.compile(r"\b(bearer\s+)[\w.~+/=-]{12,}", re.IGNORECASE)
_URL_LOGIN_RE = re.compile(r"(\w://[^\s/:@]+:)[^\s/@]+(?=@)")
_CARD_CANDIDATE_RE = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")


def short_id(value: object, length: int = 10) -> str:
    """Stable hex digest prefix used for Obsidian block IDs and note disambiguation."""
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()[:length]


def norm_key(value: object) -> str:
    """Case-insensitive, NFC-normalized, single-space comparison key."""
    text = unicodedata.normalize("NFC", str(value if value is not None else ""))
    return _WS_RE.sub(" ", text).strip().lower()


def fold(value: object) -> str:
    """Strip Vietnamese diacritics and lowercase for search matching."""
    text = str(value if value is not None else "")
    nfd = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d").replace("Đ", "d").lower()


def safe_name(value: object, fallback: str = "Untitled") -> str:
    """Sanitize a group, customer, or topic name into a safe vault filename stem."""
    raw = unicodedata.normalize("NFC", str(value if value is not None else ""))
    name = _CONTROL_RE.sub(" ", raw)
    name = _UNSAFE_NAME_RE.sub(" ", name)
    name = _WS_RE.sub(" ", name).strip(". ")
    name = name[:80].strip()
    if not name:
        name = fallback
    if _WIN_RESERVED_RE.match(name):
        name = f"_{name}"
    return name


def md_inline(value: object, max_len: int = 20000) -> str:
    """Escape untrusted text into a single safe Markdown line (no links, images, or Dataview)."""
    text = str(value if value is not None else "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(text) > max_len:
        text = text[:max_len] + " ... (truncated)"
    text = text.replace("\\", "\\\\")
    text = text.replace("<", "&lt;")
    text = text.replace("`", "\\`")
    text = text.replace("[", "\\[")
    text = text.replace("%%", "%\\%")
    text = _HASHTAG_RE.sub(r"\1\\#", text)
    text = _BLOCK_ID_RE.sub(r"\1\\^", text)
    text = re.sub(r"\n+", " <br>", text)
    return text


def _luhn_valid(digits: str) -> bool:
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        num = int(ch)
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


# ---- telling a password from ordinary words ----
_AMOUNT_RE = re.compile(r"^\d+(?:[.,/:h-]\d+)*(?:k|tr|triệu|h|%|đ|d|vnd|usd|kg|g)?\d{0,2}\W*$", re.IGNORECASE)
_PRODUCT_RE = re.compile(r"^[A-Z]{1,5}[-_]?\d[\d-]*$")                       # SP12345, BG2024-15
_PHONE_RE = re.compile(r"^(?:0|84)\d{9}$")
_DATE_RE = re.compile(r"^20\d\d(?:0[1-9]|1[0-2])(?:[0-2]\d|3[01])$")
_SYLLABLE_RE = re.compile(r"^(?:ngh|ng|nh|gh|gi|kh|ph|th|tr|ch|qu|[bcdghklmnprstvx])?[aeiouy]{1,3}(?:ng|nh|ch|[cmnpt])?$")
# Words that say WHOSE or WHICH password it is, without accents ("pass wifi nhà mới: ...").
_WHICH = frozenset(("wifi wi fi mang nha cu moi cua anh em chi ban tk tai khoan admin mail gmail email fb facebook zalo web app "
                    "may tinh server he thong dang nhap vao kho shop van phong cong ty la ne day nhe a oi nay root router "
                    "camera cam tang quan hang page shopee tiktok lazada id user login laptop pc vps database tam thoi hien "
                    "tai cong khach phong hop").split())
_PARTICLES = frozenset("voi nhe nha a di gi nao bao nhieu giup nua ha vay the sao please ko khong chua dau duoc".split())
_ME_AFTER = frozenset(("chuyen gui tra cho dua ck no bao nhan giup voi ho de lay thieu bot giam tinh ban cua ship").split())
_COMMON_WORDS = frozenset(("facebook gmail shopee tiktok lazada google windows macbook laptop router camera server website "
                           "telegram messenger instagram icloud iphone android samsung online offline manager please update "
                           "change reset policy").split())
# How a sentence ABOUT a password goes on after "là": "đổi mật khẩu là vào Cài đặt rồi bấm Đổi".
_PROSE = frozenset(("vào bấm nhấn phải cần để do việc một điều rất không chưa đổi nhập liên hỏi chỗ ở trong cái thứ bắt "
                    "xong được").split())
_EDGE = "\"'`.,;:!?()[]{}<>"


def _is_weak(word: str) -> bool:
    return word.lower() in ("pass", "pas", "mk", "m.k")


def _words(text: str) -> list[str]:
    return [fold(w) for w in re.findall(r"\w+", text)]


def _only_which(text: str) -> bool:
    return all(w in _WHICH or w.isdigit() for w in _words(text))


def _is_business(token: str) -> bool:
    """Prices, product and order codes, phone numbers, dates: what a trading group writes all day."""
    token = token.strip(_EDGE)
    head = token.split("/")[0]
    if head.isdigit():
        return (len(head) >= 5 and head.endswith("000")) or bool(_PHONE_RE.match(head) or _DATE_RE.match(head))
    return bool(_AMOUNT_RE.match(head) or _PRODUCT_RE.match(token))


def _odd_word(token: str) -> bool:
    """One plain word that is no Vietnamese syllable and no everyday English one ("hoahong")."""
    low = token.lower()
    return token.isascii() and token.isalpha() and len(token) >= 6 and not _SYLLABLE_RE.match(low) and low not in _COMMON_WORDS


def _looks_like_password(token: str) -> bool:
    token = token.strip(_EDGE)
    if _is_business(token):
        return False
    mixed = any(c.isdigit() for c in token) and any(not c.isdigit() for c in token)
    return len(token) >= 4 and (mixed or bool(re.search(r"\w[@#$&*_!]\w", token)))


def _hide_assigned(m: re.Match) -> str:
    word, sep, value = m.groups()
    first = value.split()[0]
    named_by_sign = sep.rstrip()[-1:] in (":", "=")
    if _is_weak(word):
        which = _only_which(sep)
        if named_by_sign:
            hide = _looks_like_password(first) or (which and not _is_business(first))
        else:
            alone = first == value.strip()
            hide = which and (_looks_like_password(first) or (alone and _odd_word(first))
                              or (first.isdigit() and len(first) >= 4 and not _is_business(first)))
    else:
        # A sentence about passwords, unless a digit in it says it may hold one.
        hide = named_by_sign or first.lower() not in _PROSE or value == first or any(c.isdigit() for c in value)
    if hide:
        return f"{word}{sep}[redacted]"
    return word + _ASSIGN_SECRET_RE.sub(_hide_assigned, sep + value)      # a second name may stand in the rest


def _hide_key(m: re.Match) -> str:
    word, sep, value = m.groups()
    token = value.strip(_EDGE)
    plain = not token.isascii() or (token.isalpha() and bool(_SYLLABLE_RE.match(token.lower())))
    return m.group(0) if plain and "=" not in sep else f"{word}{sep}[redacted]"


def _hide_loose(m: re.Match) -> str:
    word, gap, token = m.groups()
    if _is_weak(word):
        before = _words(m.string[:m.start()])[-1:]
        to_me = _is_mk(word) and bool(before) and before[0] in _ME_AFTER
        if not _only_which(gap) or _is_business(token) or (to_me and token.isdigit()):
            return word + _LOOSE_PASSWORD_RE.sub(_hide_loose, gap + token)
    return f"{word}{gap}[redacted]"


def _is_mk(word: str) -> bool:
    return word.lower() in ("mk", "m.k")


def _hide_code_first(m: re.Match) -> str:
    value, rest, word = m.groups()
    if _is_weak(word):
        after = _words(m.string[m.end():])[:1]
        if _is_business(value) or (after and after[0] not in _WHICH and after[0] not in _PARTICLES):
            return m.group(0)
    return "[redacted]" + rest


def _hide_plain(m: re.Match) -> str:
    word, gap, token = m.groups()
    before = m.string[:m.start()]
    told = _ACCOUNT_RE.search(before) or (not _is_weak(word) and not before.strip())
    return f"{word}{gap}[redacted]" if told and _odd_word(token) else m.group(0)


def redact(value: object) -> str:
    """Redact API keys, passwords, OTPs, private keys, and Luhn-valid card numbers before disk writes."""
    text = unicodedata.normalize("NFC", str(value if value is not None else ""))
    text = _PRIVATE_KEY_RE.sub("[redacted-key]", text)
    text = _KEY_PREFIX_RE.sub("[redacted-key]", text)
    text = _GOOGLE_KEY_RE.sub("[redacted-key]", text)
    text = _GITHUB_KEY_RE.sub("[redacted-key]", text)
    text = _SLACK_KEY_RE.sub("[redacted-key]", text)
    text = _AWS_KEY_RE.sub("[redacted-key]", text)
    text = _TG_TOKEN_RE.sub("[redacted-key]", text)
    text = _JWT_RE.sub("[redacted-key]", text)
    text = _BEARER_RE.sub(r"\1[redacted]", text)
    text = _URL_LOGIN_RE.sub(r"\1[redacted]", text)
    text = _CODE_FIRST_RE.sub(_hide_code_first, text)
    text = _CODE_THEN_NAME_RE.sub(r"[redacted]\1", text)
    text = _ASSIGN_KEY_RE.sub(_hide_key, text)
    text = _ASSIGN_SECRET_RE.sub(_hide_assigned, text)
    text = _LOOSE_PASSWORD_RE.sub(_hide_loose, text)
    text = _PLAIN_PASSWORD_RE.sub(_hide_plain, text)
    text = _LOOSE_CODE_RE.sub(r"\1\2[redacted]", text)

    def _mask_card(match: re.Match) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return "[redacted-card]" if _luhn_valid(digits) else match.group(0)

    return _CARD_CANDIDATE_RE.sub(_mask_card, text)


# ---- a secret named in one message and sent in the next ("OTP", then "476128") ----
FOLLOW_SECONDS = 600.0
FOLLOW_MESSAGES = 3
_LABEL_RE = re.compile(rf"(?<![^\W_])(?:(?P<code>{_CODE_WORD})|(?P<word>{_PASSWORD_WORD}|{_KEY_WORD}))(?!\w)", re.IGNORECASE)
_ASKING_RE = re.compile(r"\?|(?<!\w)(?:xin|cho|gửi|gui|gì|gi|bao\s*nhiêu|bao\s*nhieu|send|what|need)(?!\w)", re.IGNORECASE)
_LEAD_IN = r"^\W*(?:(?:là|la|đây|day|nè|ne|is|it's)\W+)?"
_TAIL = r"\W*(?:\s+[^\W\d]+\W*){0,3}$"
_CODE_ALONE_RE = re.compile(rf"{_LEAD_IN}(\d(?:[ -]?\d){{3,7}}){_TAIL}", re.IGNORECASE)
_WORD_ALONE_RE = re.compile(r"^\W*(?:(?:là|la|đây|day|nè|ne|is|it's)[\s:]+)?(\S{4,})" + r"(?:\s+[^\W\d]+\W*){0,3}$", re.IGNORECASE)


def _hidden_value(text: str, kind: str, bare: bool) -> str:
    """`text` with the secret hidden when it is hardly anything but one, else unchanged."""
    if kind == "code":
        found = _CODE_ALONE_RE.match(text)
    else:
        found = _WORD_ALONE_RE.match(text)
        if found:
            token = found.group(1)
            if "://" in token:
                return text
            digits_only = token.isdigit()
            mixed = any(c.isdigit() for c in token) and not _AMOUNT_RE.match(token)
            symbols = bool(re.search(r"\w[@#$&*_!]\w", token))
            # After nothing but "password", one plain word is the password too ("hoahongdo").
            plain = bare and len(token) >= 6 and token.isascii() and token.isalpha() and text.strip() == token
            if not (mixed or symbols or plain or (digits_only and len(token) >= (4 if bare else 6))):
                return text
    if not found:
        return text
    return text[:found.start(1)] + "[redacted]" + text[found.end(1):]


def _label(text: str):
    """The name of a secret in a message that gives no value, None when there is none. "mk" and "pass" count only when
    nothing but which one, a question or a courtesy follows: "cho em xin pass wifi nhé", not "mk cần báo giá"."""
    for m in _LABEL_RE.finditer(text):
        word = m.group("word") or ""
        if not _is_weak(word):
            return m
        after = _words(text[m.end():])
        before = _words(text[:m.start()])[-1:]
        to_me = _is_mk(word) and before and before[0] in _ME_AFTER - {"gui", "dua", "lay"} and all(w in _PARTICLES for w in after)
        if not to_me and all(w in _WHICH or w in _PARTICLES or w.isdigit() for w in after):
            return m
    return None


def hide_follow_up(waiting: dict, who: str, text: str, ts: float) -> str:
    """Hide the value of a secret that the message before only named. `waiting` lives in the group's saved state: per
    sender, what was named and when, never a value. Somebody else's message counts only after a question ("cho em xin
    mật khẩu"), so an order number from another person stays readable."""
    for key in [k for k, w in waiting.items() if not 0 <= ts - float(w.get("ts") or 0) + 60 <= FOLLOW_SECONDS + 60 or w.get("left", 0) <= 0]:
        del waiting[key]
    clean = text
    for key in (who, "*"):
        named = waiting.get(key)
        if named and clean == text:
            clean = _hidden_value(text, named["kind"], bool(named.get("bare")))
            named["left"] -= 1
            if clean != text:
                waiting.clear()
                return clean
    label = _label(text)
    if label and len(text) <= 60 and "[redacted" not in text:
        named = {"kind": "code" if label.group("code") else "word", "ts": ts, "left": FOLLOW_MESSAGES,
                 "bare": not re.search(r"\w", text[:label.start()] + text[label.end():])}
        waiting[who] = named
        if _ASKING_RE.search(text):
            waiting["*"] = dict(named, bare=False)
    return clean


def hide_alone(text: str) -> str:
    """The new words of an edited message whose old words were hidden."""
    for kind in ("code", "word"):
        clean = _hidden_value(text, kind, True)
        if clean != text:
            return clean
    return text


def looks_like_secret(text: str) -> bool:
    """For a quote whose message is not known as hidden: hardly anything but a value, and no price or order code."""
    found = _WORD_ALONE_RE.match(text)
    if found and _is_business(found.group(1)):
        return False
    return any(_hidden_value(text, kind, False) != text for kind in ("code", "word"))


def local_time(ts_seconds: float, tz_name: str = "Asia/Ho_Chi_Minh") -> dict:
    """Convert Unix seconds (or milliseconds if > 1e11) into date, month, and HH:MM strings."""
    sec = float(ts_seconds or 0.0)
    if sec > 1e11:
        sec /= 1000.0
    try:
        tz = ZoneInfo(tz_name or "Asia/Ho_Chi_Minh")
    except Exception:
        tz = ZoneInfo("Asia/Ho_Chi_Minh")
    dt = datetime.datetime.fromtimestamp(sec, tz=tz)
    return {
        "date": dt.strftime("%Y-%m-%d"),
        "month": dt.strftime("%Y-%m"),
        "time": dt.strftime("%H:%M"),
    }
