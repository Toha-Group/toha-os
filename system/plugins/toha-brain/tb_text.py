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
    rf"(?<![^\W_])({_PASSWORD_WORD})(?!\w)((?:\s+(?!\[redacted)[^\s\d]+){{0,4}}?\s+)"
    r"((?=\S*\d)(?=\S*[^\W\d_]|\S*[@#$%&*!_])[^\s/]{6,}|\d{6,12}(?!\w))",
    re.IGNORECASE,
)
_LOOSE_CODE_RE = re.compile(rf"(?<![^\W_])({_CODE_WORD})(?!\w)((?:(?!\[redacted)[^\d]){{1,30}})(\d(?:[ -]?\d){{3,7}})(?!\d)", re.IGNORECASE)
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


def _is_next_number(gap: str, after: str) -> bool:
    """"OTP 583261, mã đơn 764953": do the words between the name and this number say that it is another one?"""
    return _belongs("", re.split(r"[,;.!?\n\]]|\d{4}", gap)[-1], after)


def _hide_loose_code(m: re.Match) -> str:
    word, gap, _value = m.groups()
    if re.search(r"[,;.!?\n]", gap) and _is_next_number(gap, m.string[m.end():]):
        return m[0]
    return f"{word}{gap}[redacted]"


def _hide_code_before(m: re.Match) -> str:
    """"583261, mã otp đó". In "mã đơn 764953, otp của em 583261" the name goes with the number after it."""
    rest = m.string[m.end():]
    if re.match(r"[^\d\[\n]{0,30}(?:\[redacted|\d(?:[ -]?\d){3,7}(?!\d))", rest):
        lead = re.split(r"(?<=[,;.!?\n])", m.string[:m.start()])
        if _belongs("".join(lead[:-1]), lead[-1], m[1] + rest):
            return m[0]
    return "[redacted]" + m[1]


def _hide_assigned(m: re.Match) -> str:
    word, sep, value = m.groups()
    if re.search(r"\d{4}|\[redacted", sep) and _is_next_number(sep, value):
        return word + _ASSIGN_SECRET_RE.sub(_hide_assigned, sep + value)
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
        two = re.match(r"(\d(?:[ -]?\d){3,7}(?!\d)|\[redacted\])(\D+)(\d{4}.*)", value, re.DOTALL)
        if two and _is_next_number("," + two[2], two[3]):      # "mã otp là 583261 mã đơn 764953"
            return f"{word}{sep}[redacted]" + _ASSIGN_SECRET_RE.sub(_hide_assigned, two[2] + two[3])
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
    text = _CODE_THEN_NAME_RE.sub(_hide_code_before, text)
    text = _ASSIGN_KEY_RE.sub(_hide_key, text)
    text = _ASSIGN_SECRET_RE.sub(_hide_assigned, text)
    text = _LOOSE_PASSWORD_RE.sub(_hide_loose, text)
    text = _PLAIN_PASSWORD_RE.sub(_hide_plain, text)
    text = _LOOSE_CODE_RE.sub(_hide_loose_code, text)

    def _mask_card(match: re.Match) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return "[redacted-card]" if _luhn_valid(digits) else match.group(0)

    return _CARD_CANDIDATE_RE.sub(_mask_card, text)


_STRONG_SECRET_RE = re.compile(
    rf"(?<![^\W_])(?:mật\s*khẩu|mat\s*khau|password|passwd|passcode|pwd|{_CODE_WORD}|{_KEY_WORD}|private\s*key|recovery\s*(?:code|phrase))(?![^\W_])",
    re.IGNORECASE)


def speaks_of_secrets(text: object) -> bool:
    """Does a document speak of passwords, codes or keys anywhere? In a table the word stands in the heading and the
    values far below it, where `redact` cannot tell them from other cells: such a document is not read at all."""
    return bool(_STRONG_SECRET_RE.search(unicodedata.normalize("NFC", str(text or ""))))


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


# ---- the value inside a sentence ("Dùng mã 731942 để đăng nhập"), read only after a secret was named ----
_DIGITS_RE = re.compile(r"(?<![\w@#+])(?<!\d[.,/:-])\d+(?:[ -]\d+)*(?![\w@%]|[.,/:-]\d)")
_DATE_LIKE_RE = re.compile(r"^(?:\d{4}-\d\d?-\d\d?|\d\d?-\d\d?(?:-\d{4})?)$")
# What a number belongs to in a trading group, without accents. The first list may stand a word or two before it.
_GOODS = (r"(?:don|hoa\s*don|hang|sp|san\s*pham|van\s*don|kho|lo|gia(?!\s*tri)|so\s*luong|sl|sdt|so\s*dien\s*thoai|hotline|stk|so\s*tai\s*khoan|"
          r"tong|kh|khach|so\s*thue|order|invoice|price|qty|total|phone|sku)")
_GOODS_BEFORE_RE = re.compile(rf"(?<!\w){_GOODS}(?:\W+\w+){{0,2}}\W*$")
# Who sent the code, who it was for or who has it, spelled with a word of `_GOODS`: "ngân hàng nhắn", "gửi cho khách",
# "khách vừa đọc". They say nothing of what the number is; "khách hàng 731999" does.
_TELLS = r"(?:gui|nhan|bao|nhac|doc|dua|noi|goi|nhap|keu)"
_SENDER_RE = re.compile(rf"(?<!\w)(?:(?:ngan|nha)\s*hang|(?:cua\s*hang|hotline)(?=(?:\s+\w+)?\s+{_TELLS}(?!\w))|tong\s*(?:dai|cong\s*ty)|don\s*vi|khach\s*san)(?!\w)")
_CUSTOMER = r"(?:khach(?:\s+hang)?|kh)(?!\w)"
_NOT_GOODS = rf"(?:\s+(?!(?:{_GOODS}|chuyen|tra|dat)(?!\w))\w+)?"
_TO_CUSTOMER_RE = re.compile(rf"(?<!\w)(?:cua|cho|toi|den|voi|{_TELLS}){_NOT_GOODS}\s+{_CUSTOMER}|(?<!\w){_CUSTOMER}(?={_NOT_GOODS}\s+{_TELLS}(?!\w))")
_CUSTOMER_RE = re.compile(rf"(?<!\w){_CUSTOMER}")
_TRADE_RE = re.compile(rf"(?<!\w)(?:{_GOODS}|chuyen(?!\s+(?:tiep|lai|cho|toi|den)(?!\w))|ck|coc|tien)(?!\w)")
# "tài khoản của khách 731976" is an account number; "đăng nhập tài khoản 731976", "tài khoản nhận được 731976" is not.
_ACCOUNT_NO_RE = re.compile(r"(?<!\w)(?:tai\s*khoan|tk|stk)(?!\w)(?!.*(?<!\w)(?:gui|bao|hien|ve|nhan(?!\s+(?:tien|luong|coc|ck|chuyen)(?!\w)))(?!\w))")
_LOGIN_RE = re.compile(r"(?<!\w)(?:dang\s*nhap|nhap|xac\s*(?:thuc|nhan|minh)|kich\s*hoat|log\s*in|sign\s*in)(?!\w)")
# "Khách 731942 nhé": nothing but the customer, the number and courtesies. "Khách hàng 731999" alone is a customer number.
_COURTESY = r"(?:nhe|nha|ne|nay|a|da|vang|ok|oke|oi|do|day|la|roi|nua|voi|em|e|anh|chi|c|co|chu|ban|minh|nhoa|nhen|mn|moi\s+nguoi|ca\s+nha)(?!\w)"
_ONLY_CUSTOMER_RE = re.compile(rf"^\W*(?:{_COURTESY}\W+)*(?:khach(?P<formal>\W+hang)?|(?P<short>kh))(?P<more>(?:\W+{_COURTESY})*)\W*$")
_COURTESY_AFTER_RE = re.compile(rf"^(?P<said>(?:\s+{_COURTESY})*)[^\w,;.!?\n]*(?:[,;.!?\n]|$)")
_BUSINESS_RE = re.compile(rf"{_TRADE_RE.pattern}|(?<!\w)(?:tai\s*khoan|tk|giao|ship|xuat|lay|tra|huy|mua|dat)(?!\w)")
# "gửi về tài khoản của khách 583261 để xác thực": an account or a phone is where the code went, or what it opens.
_ACCOUNT_OR_PHONE = r"(?:(?:so\s*)?(?:dien\s*thoai|sdt|phone)|(?<!so )tai\s*khoan|tk)(?!\w)"
_SENT_THERE_RE = re.compile(
    rf"(?:{_SENDER_RE.pattern}|(?<!\w)(?:he\s*thong|app|ung\s*dung|sms|tin\s*nhan|zalo|google|facebook|\w*bank|vcb|mb|bidv|acb|tcb)(?!\w))"
    rf"(?:\W+\w+){{0,3}}?\W+(?:gui|nhan|bao)(?:\W+\w+){{0,2}}?\W+(?:ve|toi|den|vao|qua|sang)\W+{_ACCOUNT_OR_PHONE}")
_ACCOUNT_NAMED_RE = re.compile(r"(?<!\w)(?:so\s*tai\s*khoan|stk)(?!\w)")
_WENT_TO_RE = re.compile(r"(?<!\w)(?:gui|nhan|bao)(?:\W+\w+){0,2}?\W+(?:ve|toi|den|vao|qua|sang)(?!\w)")
_LOGIN_PURPOSE = (r"(?:dang\s*nhap|xac\s*(?:thuc|minh)|kich\s*hoat|nhap\W+(?:(?:vao|ben|tren|o)\W+)?(?:ma|otp|app|web)|log\s*in|sign\s*in|verify)(?!\w)")
_FOR_LOGIN_RE = re.compile(
    rf"^\W*(?:\w+\W+){{0,6}}?(?:(?:de|dung|for|to)\W+(?:\w+\W+){{0,3}}?{_LOGIN_PURPOSE}"
    r"|(?:nhap|han|hieu\s*luc|expires?)\W+(?:\w+\W+){0,3}?\d{1,3}\s*(?:s|giay|p|phut|min\w*|sec\w*)(?!\w)"
    r"|(?:dung|khong|not)\W+(?:(?:\w+\W+){0,2}?(?:chia\s*se|tiet\s*lo|share)|(?:gui|dua|noi|doc)\W+(?:cho\W+)?ai)(?!\w))")
_ORDER_NO_RE = re.compile(r"(?<!\w)(?:don|hang|sp|san\s*pham|kho|lo|gia|sl|so\s*luong|tong|so\s*thue|order|invoice|price|qty|total|sku)(?:\W+(?:so|moi|la))*\W*$")
_MONEY_OR_CALL_RE = re.compile(r"(?<!\w)(?:chuyen(?!\s+(?:tiep|lai|cho|toi|den)(?!\w))|ck|coc|tien|luong|thanh\s*toan|goi|lien\s*he)(?!\w)")
_DELIVERY_AFTER_RE = re.compile(r"^(?:\W+\w+){0,2}\W+(?:giao|ship|don|hang|nhan|huy|xuat|lay|tra)(?!\w)")
_HOTLINE_RE = re.compile(r"^1[89]00\d{4}$")
_MONEY_BEFORE_RE = re.compile(r"(?<!\w)(?:chuyen|ck|tra|thu|no|coc|tien|nam|thang|ngay|luc|phong|so\s*nha)\W*$")
_NAMED_HERE_RE = re.compile(rf"(?<!\w)(?:ma|code|otp|pin|mat\s*khau|password|pass|mk)(?!\w)(?!(?:\W+\w+)?\W+{_GOODS}(?!\w))")
_UNIT_AFTER_RE = re.compile(
    r"^\s*(?:đồng|dong|vnđ|vnd|usd|triệu|trieu|nghìn|ngàn|cái|cai|chiếc|chiec|sản\s*phẩm|san\s*pham|thùng|thung|hộp|kg|cuốn|chai|lít|"
    r"bộ|mét|người|khách|(?:ngày|ngay)(?!\s+(?:mai|hôm|hom|nay|kia))|đ(?=\W*$))(?!\w)", re.IGNORECASE)
_PLAIN_AFTER_IS_RE = re.compile(r"(?:(?<!\w)(?:là|la|is)\s|:)\s*([A-Za-z]{6,})\W*$", re.IGNORECASE)
_LONG_MESSAGE = 200


def _is_goods(before: str, after: str) -> bool:
    """Does the number between these two (no accents) belong to an order, a customer or an account?"""
    if _ACCOUNT_NO_RE.search(before) and not _LOGIN_RE.search(before):
        return True
    if not _GOODS_BEFORE_RE.search(before):
        return False
    unsent = _SENDER_RE.sub(" ", before)
    rest = (_TO_CUSTOMER_RE if unsent == before else _CUSTOMER_RE).sub(" ", unsent)
    return rest == before or bool(_TRADE_RE.search(rest) or (unsent == before and _DELIVERY_AFTER_RE.match(after)))


def _only_customer(lead: str, clause: str, after: str) -> bool:
    """Is the number of "Khách 731942 nhé" said with no word of what it is, also not in the rest of the message? `lead`
    is the text before its own `clause`. All without accents."""
    who, rest = _ONLY_CUSTOMER_RE.match(clause), _COURTESY_AFTER_RE.match(after)
    if not who or not rest or ((who["formal"] or who["short"]) and not (who["more"] or rest["said"])):
        return False
    return not any(_BUSINESS_RE.search(_SENDER_RE.sub(" ", part)) for part in (lead, after))


def _is_sent_code(before: str, after: str) -> bool:
    """Does the number between these two (no accents) open an account rather than name it? What follows counts up to the
    next sentence or number: "tài khoản của khách 583261 để xác thực"."""
    unsent = _SENDER_RE.sub(" ", before)
    if _ORDER_NO_RE.search(unsent) or _MONEY_OR_CALL_RE.search(unsent):
        return False
    if _SENT_THERE_RE.search(before):
        return True
    if _ACCOUNT_NAMED_RE.search(before) and not _WENT_TO_RE.search(before):
        return False
    return bool(_FOR_LOGIN_RE.match(re.split(r"[.!?\n\[]|\d{4}", after[:90])[0]))


def _belongs(lead: str, clause: str, after: str, own: str = "") -> bool:
    """Is the number between `clause` and `after` that of an order, a customer, an account or a sum of money, and no code?
    `lead` is the message before that clause, `own` the words of the clause that speak of this number."""
    clause, after = fold(clause), fold(after)
    own = own or clause
    if _is_sent_code(own, after) or _only_customer(fold(lead), clause, after):
        return False
    return _is_goods(own, after[:40]) or bool(_MONEY_BEFORE_RE.search(own))


def _own_words(before: str) -> str:
    """The words that speak of the number after `before`: those since the number ahead of it, when they say what it is
    ("mã 731942 tài khoản" ...), else all of them."""
    last = re.split(r"\d[\d -]*", before)[-1]
    return last if any(rx.search(last) for rx in (_NAMED_HERE_RE, _GOODS_BEFORE_RE, _SENDER_RE, _ACCOUNT_NO_RE, _LOGIN_RE)) else before


def _codes_inside(text: str, least: int) -> list[tuple[int, int]]:
    """Where a one-time code or a password of digits stands in `text`. Order numbers, prices and dates are left out."""
    spans = []
    for m in _DIGITS_RE.finditer(text):
        lead = text[max(0, m.start() - _LONG_MESSAGE):m.start()]
        if "://" in lead.split(" ")[-1]:
            continue
        clause = re.split(r"[,;.!?\n]", lead)[-1]
        before = _own_words(fold(clause))
        prefix = re.search(r"([A-Za-z]{1,5})[-_]$", lead)
        if prefix and prefix[1] != "G":         # "DH-552211" is an order, "G-552211" is what Google sends
            continue
        named = bool(_NAMED_HERE_RE.search(before))
        if not named and (len(text) > _LONG_MESSAGE or _belongs(lead[:len(lead) - len(clause)], clause, text[m.end():], before)):
            continue
        if _UNIT_AFTER_RE.match(text[m.end():m.end() + 40]) or _DATE_LIKE_RE.match(m[0]):
            continue
        digits = re.sub(r"\D", "", m[0])
        if _PHONE_RE.match(digits) or (not named and _HOTLINE_RE.match(digits)):
            continue
        if len(digits) <= 8:
            spans += [m.span()] if len(digits) >= (least if digits == m[0] else 6) and (named or not _is_business(digits)) else []
        else:                                   # "731942 5 phút": the code, then another number
            spans += [(m.start() + part.start(), m.start() + part.end()) for part in re.finditer(r"\d+", m[0])
                      if max(least, 6) <= len(part[0]) <= 8 and not _is_business(part[0])]
    return spans


def _hide_named(text: str, kind: str, bare: bool) -> str:
    """`text` without the value of the secret that a message before named."""
    clean = _hidden_value(text, kind, bare)
    if clean != text:
        return clean
    spans = _codes_inside(text, 4 if kind == "code" else 6)
    if kind == "word":
        for m in re.finditer(r"\S+", text):
            token = m[0].strip("\"'`,;:()[]{}<>").rstrip(".")
            if len(token) >= 6 and "://" not in token and not re.search(r"\w@\w+\.\w", token) and _looks_like_password(token):
                start = m.start() + m[0].index(token)
                spans.append((start, start + len(token)))
        plain = _PLAIN_AFTER_IS_RE.search(text)
        if plain and _odd_word(plain[1]):
            spans.append(plain.span(1))
    end = len(text) + 1
    for start, stop in sorted(set(spans), reverse=True):
        if stop <= end:
            text, end = text[:start] + "[redacted]" + text[stop:], start
    return text


def _labels(text: str) -> list[re.Match]:
    """The names of secrets in a message that gives no value. "mk" and "pass" count only when nothing but which one, a
    question or a courtesy follows: "cho em xin pass wifi nhé", not "mk cần báo giá"."""
    found = []
    for m in _LABEL_RE.finditer(text):
        word = m.group("word") or ""
        if _is_weak(word):
            after = _words(text[m.end():])
            before = _words(text[:m.start()])[-1:]
            to_me = _is_mk(word) and before and before[0] in _ME_AFTER - {"gui", "dua", "lay"} and all(w in _PARTICLES for w in after)
            if to_me or not all(w in _WHICH or w in _PARTICLES or w.isdigit() for w in after):
                continue
        found.append(m)
    return found


def names_secret(text: str) -> str:
    """"code" or "word" when `text` says that the message before it was one ("mã OTP đó nhé"), else ""."""
    labels = _labels(text)
    if not labels or len(text) > 60 or "[redacted" in text or re.search(r"\d", text):
        return ""
    return "code" if labels[0].group("code") else "word"


_POINTS_BACK_RE = re.compile(r"(?<!\w)(?:đó|đấy|này|nãy|trên|vừa|that|above)(?!\w)", re.IGNORECASE)


def points_back(text: str) -> bool:
    return bool(_POINTS_BACK_RE.search(text))


_CORRECTION_RE = re.compile(r"(?<!\w)(?:nham|lai|moi|sai|dung|het\s*han|wrong|again|new|correct|sorry)(?!\w)")
SENT_AGAIN_MAX = 2


def _hide_sent_again(text: str, kind: str) -> str:
    """`text` without a second value from somebody who just sent one: "nhầm, 731942", or a value and nothing else."""
    if _CORRECTION_RE.search(fold(text)):
        return _hide_named(text, kind, False)
    clean = _hidden_value(text, kind, False)
    values = hidden_values(text, clean)
    return text if any(_is_business(v) or len(re.sub(r"\W", "", v)) < 6 for v in values) else clean


def hide_follow_up(waiting: dict, who: str, text: str, ts: float) -> str:
    """Hide the value of a secret that a message before only named. `waiting` lives in the group's saved state, never
    with a value: per person and kind of secret ("<sender>|code"), when it was named. A question ("cho em xin mật khẩu")
    also waits for an answer from somebody else ("*<sender>|word"). Finding one value ends that one only: two people may
    be sending their codes at the same time. The same person may still send another one, a wrong code and then the right
    one, so the wait goes on for them, more strictly (`_hide_sent_again`) and twice at most. An order number from a person nobody asked stays readable."""
    for key in [k for k, w in waiting.items() if "|" not in k or ts - float(w.get("ts") or 0) > FOLLOW_SECONDS or w.get("left", 0) <= 0]:
        del waiting[key]
    own = [f"{who}|code", f"{who}|word"]
    asked = [k for k in waiting if k.startswith("*") and k[1:] not in own]
    labels = _labels(text)
    for key in [k for k in own if k in waiting] + asked:
        named = waiting[key]
        if ts - float(named["ts"]) < -60:       # written before the name was: not its value
            continue
        again = int(named.get("again") or 0)
        clean = _hide_sent_again(text, named["kind"]) if again else _hide_named(text, named["kind"], bool(named.get("bare")))
        if clean != text:
            for k in (key, key[1:] if key in asked else "*" + key):
                waiting.pop(k, None)
            if again < SENT_AGAIN_MAX:
                waiting[f"{who}|{named['kind']}"] = {"kind": named["kind"], "ts": ts, "left": FOLLOW_MESSAGES, "again": again + 1}
            return clean
        if key in own or not labels:            # a second question in between is no answer
            named["left"] -= 1
    if labels and len(text) <= 60 and "[redacted" not in text:
        for label in labels:
            kind = "code" if label.group("code") else "word"
            named = {"kind": kind, "ts": ts, "left": FOLLOW_MESSAGES,
                     "bare": not re.search(r"\w", text[:label.start()] + text[label.end():])}
            waiting[f"{who}|{kind}"] = named
            if _ASKING_RE.search(text):
                waiting[f"*{who}|{kind}"] = dict(named, bare=False)
    return text


def hide_alone(text: str, bare: bool = True) -> str:
    """`text` as the value of a secret named elsewhere: the new words of an edited message whose old words were hidden."""
    for kind in ("code", "word"):
        clean = _hide_named(text, kind, bare)
        if clean != text:
            return clean
    return text


def hidden_values(before: str, after: str) -> list[str]:
    """What `after` hides of `before`: the texts that stood where the "[redacted]" marks are now."""
    parts = re.split(r"\[redacted(?:-key|-card)?\]", after)
    if len(parts) < 2:
        return []
    found = re.fullmatch("(.+?)".join(re.escape(part) for part in parts), unicodedata.normalize("NFC", before), re.DOTALL)
    return [v.strip() for v in found.groups() if v.strip() and not v.startswith("[redacted")] if found else []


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
