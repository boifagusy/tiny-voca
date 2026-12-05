"""Pure-Python rule-based Nigerian G2P frontend (pcm, yo, ha, ig, en-ng)."""
from __future__ import annotations
import os
import re
import unicodedata

_DIGITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
_TEENS = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
          "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_SCALES = ["", "thousand", "million", "billion", "trillion"]


def _below_1000(n: int) -> list[str]:
    out: list[str] = []
    h, r = divmod(n, 100)
    if h:
        out += [_DIGITS[h], "hundred"]
    if r:
        if r < 10:
            out.append(_DIGITS[r])
        elif r < 20:
            out.append(_TEENS[r - 10])
        else:
            t, u = divmod(r, 10)
            out.append(_TENS[t])
            if u:
                out.append(_DIGITS[u])
    return out


def _int_to_words(n: int) -> list[str]:
    if n == 0:
        return ["zero"]
    groups: list[list[str]] = []
    idx = 0
    while n > 0:
        n, chunk = divmod(n, 1000)
        if chunk:
            part = _below_1000(chunk)
            if _SCALES[idx]:
                part = part + [_SCALES[idx]]
            groups.insert(0, part)
        idx += 1
    return [w for g in groups for w in g]


def _numeral_to_words(num_str: str) -> list[str]:
    clean = num_str.replace(",", "").replace(" ", "")
    if "." in clean:
        whole, frac = clean.split(".", 1)
        return _int_to_words(int(whole or "0")) + ["point"] + [_DIGITS[int(d)] for d in frac]
    return _int_to_words(int(clean or "0"))


_NAIRA_RE = re.compile(r"₦\s*([0-9][0-9,\.]*)")
_NUM_RE = re.compile(r"\d[\d,\.]*")


def _normalize_currency_and_numbers(text: str) -> str:
    text = _NAIRA_RE.sub(lambda m: " ".join(_numeral_to_words(m.group(1)) + ["naira"]), text)
    return _NUM_RE.sub(lambda m: " ".join(_numeral_to_words(m.group(0))), text)


_CHAR_MAP = {
    "g": "ɡ", "G": "ɡ",
    "ẹ": "ɛ", "Ẹ": "ɛ",
    "ọ": "ɔ", "Ọ": "ɔ",
    "ṣ": "ʃ", "Ṣ": "ʃ",
    "ɓ": "ɓ", "ɗ": "ɗ", "ƙ": "ƙ",
    "c": "tʃ",
}


def _decompose_tone(ch: str) -> tuple[str, int]:
    nfd = unicodedata.normalize("NFD", ch)
    base = nfd[0]
    tone = 0
    has_dot_below = False
    for mark in nfd[1:]:
        if mark == "\u0301":
            tone = 1
        elif mark == "\u0300":
            tone = 2
        elif mark == "\u0323":  # combining dot below (ẹ, ọ, ṣ)
            has_dot_below = True
    if has_dot_below:
        base = unicodedata.normalize("NFC", base + "\u0323")
    return base, tone


def _apply_orthography(word: str) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    i, n = 0, len(word)
    while i < n:
        ch = word[i]
        base, tone = _decompose_tone(ch)
        if ch in ("´", "`"):
            if out:
                p, _ = out[-1]
                out[-1] = (p, 1 if ch == "´" else 2)
            i += 1
            continue
        next_base = _decompose_tone(word[i + 1])[0] if i + 1 < n else ""
        two = (base + next_base).lower()
        if two in ("gb", "kp", "ny"):
            out.append(("ɲ" if two == "ny" else two, tone))
            i += 2
            continue
        out.append((_CHAR_MAP.get(base, base.lower()), tone))
        i += 1
    return out


_PIDGIN_LEXICON: dict[str, list[tuple[str, int]]] = {
    "abeg":   [("a", 0), ("b", 1), ("ɛ", 1), ("ɡ", 0)],
    "wahala": [("w", 0), ("a", 0), ("h", 0), ("a", 1), ("l", 0), ("a", 0)],
    "kobo":   [("k", 0), ("o", 1), ("b", 0), ("o", 0)],
    "naira":  [("n", 0), ("a", 1), ("i", 0), ("r", 0), ("a", 0)],
    "oya":    [("o", 1), ("y", 0), ("a", 0)],
    "wetin":  [("w", 0), ("ɛ", 1), ("t", 0), ("i", 0), ("n", 0)],
    "abi":    [("a", 0), ("b", 0), ("i", 1)],
    "sha":    [("ʃ", 0), ("a", 1)],
    "jare":   [("dʒ", 0), ("a", 1), ("r", 0), ("e", 0)],
    "dey":    [("d", 0), ("e", 1)],
    "na":     [("n", 0), ("a", 0)],
    "chop":   [("tʃ", 0), ("ɔ", 1), ("p", 0)],
    "sabi":   [("s", 0), ("a", 1), ("b", 0), ("i", 0)],
}

_EN_DIGRAPHS = [
    ("tch", "tʃ"), ("dge", "dʒ"), ("igh", "aɪ"), ("th", "θ"),
    ("sh", "ʃ"), ("ch", "tʃ"), ("ph", "f"), ("wh", "w"),
    ("ck", "k"), ("ng", "ŋ"), ("qu", "k w"), ("oo", "u"),
    ("ee", "i"), ("ea", "i"), ("ai", "eɪ"), ("ou", "aʊ"),
    ("oi", "ɔɪ"), ("aw", "ɔ"),
]
_EN_SINGLE = {
    "a": "a", "b": "b", "c": "k", "d": "d", "e": "e", "f": "f",
    "ɡ": "ɡ", "h": "h", "i": "i", "j": "dʒ", "k": "k", "l": "l",
    "m": "m", "n": "n", "o": "o", "p": "p", "q": "k", "r": "r",
    "s": "s", "t": "t", "u": "u", "v": "v", "w": "w", "x": "k s",
    "y": "j", "z": "z",
}


def _en_phonemize(word: str) -> list[tuple[str, int]]:
    w = word.lower()
    if w in _PIDGIN_LEXICON:
        return list(_PIDGIN_LEXICON[w])
    w_body = w[:-1] if (w.endswith("e") and len(w) > 2) else w
    out: list[tuple[str, int]] = []
    i, n = 0, len(w_body)
    while i < n:
        matched = False
        for grapheme, phones in _EN_DIGRAPHS:
            if w_body.startswith(grapheme, i):
                out.extend((p, 0) for p in phones.split())
                i += len(grapheme)
                matched = True
                break
        if matched:
            continue
        ch = w_body[i]
        if ch in _EN_SINGLE:
            out.extend((p, 0) for p in _EN_SINGLE[ch].split())
        else:
            out.append((ch, 0))
        i += 1
    if out and not any(t for _, t in out):
        for k, (p, _) in enumerate(out):
            if p in {"a", "e", "i", "o", "u", "ɛ", "ɔ", "eɪ", "aɪ", "aʊ", "ɔɪ"}:
                out[k] = (p, 1)
                break
    return out


_TOKEN_RE = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*|[.,?!;:\"'()—…]+", re.UNICODE)


def pieces(text: str, lang: str | None = None) -> list[tuple[bool, object]]:
    lang = (lang or os.environ.get("TINY_VOCA_LANG", "pcm")).lower()
    norm = _normalize_currency_and_numbers(text)
    out: list[tuple[bool, object]] = []
    for m in _TOKEN_RE.finditer(norm):
        tok = m.group(0)
        if tok[0].isalpha():
            phones = _apply_orthography(tok) if lang in ("yo", "ig", "ha") else _en_phonemize(tok)
            out.append((False, [phones]))
        else:
            for ch in tok:
                out.append((True, ch))
    return out


def runtime_info() -> dict:
    return {
        "phonemizer": "ng_frontend_v1",
        "language": os.environ.get("TINY_VOCA_LANG", "pcm").lower(),
    }
