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
_PASSWORD_WORD = r"(?:mật\s*khẩu|mat\s*khau|password|passwd|passcode|passwork|pass|pwd|mk)"
_CODE_WORD = (r"(?:(?:mã|ma|code)\s*(?:otp|pin|xác\s*(?:nhận|thực|minh)|xac\s*(?:nhan|thuc|minh))|otp|"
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
    rf"(?<!\d)\d(?:[ -]?\d){{3,7}}(?!\d)((?:\s+\w+){{0,2}}?\s+(?:là|la|is)\s+(?:\w+\s+){{0,3}}?(?:{_CODE_WORD}|{_PASSWORD_WORD}))(?!\w)",
    re.IGNORECASE,
)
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
    text = _CODE_FIRST_RE.sub(r"[redacted]\1", text)
    text = _ASSIGN_KEY_RE.sub(r"\1\2[redacted]", text)
    text = _ASSIGN_SECRET_RE.sub(r"\1\2[redacted]", text)
    text = _LOOSE_PASSWORD_RE.sub(r"\1\2[redacted]", text)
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
_AMOUNT_RE = re.compile(r"^\d+(?:[.,/:h-]\d+)*(?:k|tr|triệu|h|%|đ|d|vnd|usd|kg|g)?\d{0,2}\W*$", re.IGNORECASE)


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
    label = _LABEL_RE.search(text)
    if label and len(text) <= 60 and "[redacted" not in text:
        named = {"kind": "code" if label.group("code") else "word", "ts": ts, "left": FOLLOW_MESSAGES,
                 "bare": not re.search(r"\w", text[:label.start()] + text[label.end():])}
        waiting[who] = named
        if _ASKING_RE.search(text):
            waiting["*"] = dict(named, bare=False)
    return clean


def looks_like_secret(text: str) -> bool:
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
