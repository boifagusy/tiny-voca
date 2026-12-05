"""Pure-Python rule-based Nigerian G2P frontend (pcm, yo, ha, ig, en-ng).

Handles:
1. Naira currency & number normalization (₦165,000 -> spoken words).
2. Unmarked Yoruba & Igbo lexical tone restoration (0=Mid, 1=High, 2=Low).
3. Yoruba/Igbo/Hausa orthography & diacritic extraction.
4. Syllable-timed Nigerian English & Pidgin lexicon (zero schwa reduction).
5. Sentence-level question/confirmation intonation (abi?, shey?, ko?, ba?).
"""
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


# --- Unmarked Yoruba & Igbo Lexical Tone Restoration ---
# Restores authentic diacritics/tones when users type plain ASCII text.
_TONE_RESTORE_YO: dict[str, str] = {
    "ekaaro": "ẹ káàárọ̀", "kaaro": "káàárọ̀", "ekaasan": "ẹ káàsán", "kaasan": "káàsán",
    "ekaaale": "ẹ káalẹ́", "kaaale": "káalẹ́", "ese": "ẹ ṣé", "se": "ṣé",
    "omo": "ọmọ", "owo": "owó", "eni": "ẹni", "enia": "ènìyàn",
    "bawo": "báwo", "nibo": "níbo", "kini": "kí ni", "kilode": "kí ló dé",
    "wa": "wà", "ti": "ti", "wole": "wọlé", "jade": "jáde",
    "ra": "rà", "ta": "tà", "san": "san", "sanwo": "sanwó",
    "naira": "náírà", "kobo": "kọ́bọ̀", "egberun": "ẹgbẹ̀rún", "egbaa": "ẹgbàá",
    "okan": "ọ̀kan", "meji": "méjì", "meta": "mẹ́ta", "merin": "mẹ́rin",
    "marun": "márùn-ún", "mefa": "mẹ́fà", "meje": "méje", "mejo": "mẹ́jọ",
    "mesan": "mẹ́sàn-án", "mewa": "mẹ́wàá", "ogbon": "ọgbọ̀n", "ogorun": "ọgọ́rùn-ún",
    "beeni": "bẹ́ẹ̀ ni", "rara": "rárá", "jowo": "jọ̀wọ́", "dara": "dára",
    "pupo": "púpọ̀", "gan": "gan-an", "ni": "ni", "ko": "kọ́",
}

_TONE_RESTORE_IG: dict[str, str] = {
    "kedu": "kèdú", "daalu": "dáàlụ́", "imela": "ìmélà", "biko": "bíkó",
    "ego": "égó", "ahia": "áhị́a", "ndewo": "ńdéwó", "nnọọ": "ńnọ̀ọ́",
    "nnoo": "ńnọ̀ọ́", "ee": "éè", "mba": "ḿbà", "otu": "òtù",
    "abuo": "àbụ́ọ́", "ato": "àtọ́", "ano": "ànọ́", "ise": "ìsé",
    "isii": "ìsíì", "asaa": "àsáà", "asato": "àsátọ́", "itoolu": "ìtólú",
    "iri": "ìrí", "nari": "nárị̀", "puku": "púkù",
}

_CHAR_MAP = {
    "g": "ɡ", "G": "ɡ",
    "ẹ": "ɛ", "Ẹ": "ɛ",
    "ọ": "ɔ", "Ọ": "ɔ",
    "ṣ": "ʃ", "Ṣ": "ʃ",
    "ụ": "u", "Ụ": "u",
    "ị": "i", "Ị": "i",
    "ọ": "ɔ", "Ọ": "ɔ",
    "ṅ": "ŋ", "Ṅ": "ŋ",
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
        elif mark == "\u0323":
            has_dot_below = True
    if has_dot_below:
        base = unicodedata.normalize("NFC", base + "\u0323")
    return base, tone


def _apply_orthography(word: str, lang: str) -> list[tuple[str, int]]:
    low = word.lower()
    if lang == "yo" and low in _TONE_RESTORE_YO:
        word = _TONE_RESTORE_YO[low]
    elif lang == "ig" and low in _TONE_RESTORE_IG:
        word = _TONE_RESTORE_IG[low]

    # Group each base character with all trailing combining marks (e.g. ọ + ̀)
    clusters: list[str] = []
    for ch in unicodedata.normalize("NFD", word):
        if ch in (" ", "-"):
            continue
        if unicodedata.category(ch).startswith("M") and clusters:
            clusters[-1] += ch
        else:
            clusters.append(ch)

    out: list[tuple[str, int]] = []
    i, n = 0, len(clusters)
    while i < n:
        cl = clusters[i]
        if cl in ("´", "`"):
            if out:
                p_prev, _ = out[-1]
                out[-1] = (p_prev, 1 if cl == "´" else 2)
            i += 1
            continue
        base, tone = _decompose_tone(cl)
        next_base = _decompose_tone(clusters[i + 1])[0] if i + 1 < n else ""
        two = (base + next_base).lower()
        if two in ("gb", "kp", "ny", "nw", "gw", "kw", "ch", "sh"):
            mapped_di = {"ny": "ɲ", "ch": "tʃ", "sh": "ʃ"}.get(two, two)
            out.append((mapped_di, tone))
            i += 2
            continue
        out.append((_CHAR_MAP.get(base, base.lower()), tone))
        i += 1
    return out


# --- Syllable-Timed Nigerian English & Pidgin Cadence Lexicon ---
# Uses clear vowels (zero schwa reduction) + authentic Nigerian pitch-accent stress.
_NG_EN_LEXICON: dict[str, list[tuple[str, int]]] = {
    "abeg":     [("a", 0), ("b", 0), ("ɛ", 1), ("ɡ", 0)],
    "wahala":   [("w", 0), ("a", 0), ("h", 0), ("a", 1), ("l", 0), ("a", 0)],
    "kobo":     [("k", 0), ("o", 1), ("b", 0), ("o", 0)],
    "naira":    [("n", 0), ("a", 1), ("i", 0), ("r", 0), ("a", 0)],
    "oya":      [("o", 1), ("j", 0), ("a", 0)],
    "wetin":    [("w", 0), ("ɛ", 1), ("t", 0), ("i", 0), ("n", 0)],
    "abi":      [("a", 0), ("b", 0), ("i", 1)],
    "shey":     [("ʃ", 0), ("e", 1)],
    "sha":      [("ʃ", 0), ("a", 1)],
    "jare":     [("dʒ", 0), ("a", 1), ("r", 0), ("e", 0)],
    "dey":      [("d", 0), ("e", 1)],
    "na":       [("n", 0), ("a", 0)],
    "chop":     [("tʃ", 0), ("ɔ", 1), ("p", 0)],
    "sabi":     [("s", 0), ("a", 1), ("b", 0), ("i", 0)],
    "oga":      [("ɔ", 0), ("ɡ", 0), ("a", 1)],
    "madam":    [("m", 0), ("a", 0), ("d", 0), ("a", 1), ("m", 0)],
    "brother":  [("b", 0), ("r", 0), ("ɔ", 1), ("d", 0), ("a", 0)],
    "sister":   [("s", 0), ("i", 1), ("s", 0), ("t", 0), ("a", 0)],
    "tomorrow": [("t", 0), ("u", 0), ("m", 0), ("ɔ", 1), ("r", 0), ("o", 0)],
    "confirm":  [("k", 0), ("ɔ", 0), ("n", 0), ("f", 0), ("a", 1), ("m", 0)],
    "confirmed":[("k", 0), ("ɔ", 0), ("n", 0), ("f", 0), ("a", 1), ("m", 0), ("d", 0)],
    "transfer": [("t", 0), ("r", 0), ("a", 1), ("n", 0), ("s", 0), ("f", 0), ("a", 0)],
    "alert":    [("a", 0), ("l", 0), ("a", 1), ("t", 0)],
    "receipt":  [("r", 0), ("i", 0), ("s", 0), ("i", 1), ("t", 0)],
    "balance":  [("b", 0), ("a", 1), ("l", 0), ("a", 0), ("n", 0), ("s", 0)],
    "customer": [("k", 0), ("ɔ", 1), ("s", 0), ("t", 0), ("ɔ", 0), ("m", 0), ("a", 0)],
    "network":  [("n", 0), ("ɛ", 1), ("t", 0), ("w", 0), ("ɔ", 0), ("k", 0)],
    "account":  [("a", 0), ("k", 0), ("aʊ", 1), ("n", 0), ("t", 0)],
    "payment":  [("p", 0), ("eɪ", 1), ("m", 0), ("ɛ", 0), ("n", 0), ("t", 0)],
    "received": [("r", 0), ("i", 0), ("s", 0), ("i", 1), ("v", 0), ("d", 0)],
    "sharp":    [("ʃ", 0), ("a", 1), ("p", 0)],
    "now":      [("n", 0), ("aʊ", 1)],
    "later":    [("l", 0), ("eɪ", 1), ("t", 0), ("a", 0)],
    "send":     [("s", 0), ("ɛ", 1), ("n", 0), ("d", 0)],
    "money":    [("m", 0), ("ɔ", 1), ("n", 0), ("i", 0)],
    "phone":    [("f", 0), ("o", 1), ("n", 0)],
    "market":   [("m", 0), ("a", 1), ("k", 0), ("ɛ", 0), ("t", 0)],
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
    "g": "ɡ", "h": "h", "i": "i", "j": "dʒ", "k": "k", "l": "l",
    "m": "m", "n": "n", "o": "o", "p": "p", "q": "k", "r": "r",
    "s": "s", "t": "t", "u": "u", "v": "v", "w": "w", "x": "k s",
    "y": "j", "z": "z",
}


def _en_phonemize(word: str) -> list[tuple[str, int]]:
    w = word.lower()
    if w in _NG_EN_LEXICON:
        return list(_NG_EN_LEXICON[w])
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
_VOWEL_SET = {"a", "e", "i", "o", "u", "ɛ", "ɔ", "eɪ", "aɪ", "aʊ", "ɔɪ"}


def _apply_sentence_intonation(tokens: list[tuple[bool, object]], lang: str) -> None:
    """Apply Nigerian question rise (?) and statement High-Low cadence (.)."""
    word_indices = [idx for idx, (is_p, _) in enumerate(tokens) if not is_p]
    if not word_indices:
        return
    last_word_idx = word_indices[-1]
    trailing_punct = "".join(
        val for is_p, val in tokens[last_word_idx + 1:] if is_p and isinstance(val, str)
    )
    word_phones = tokens[last_word_idx][1][0]  # list[(phone, tone)]
    if "?" in trailing_punct:
        # Lift final vowel to High tone (1) for Nigerian rising question contour
        for k in range(len(word_phones) - 1, -1, -1):
            ph, _ = word_phones[k]
            if ph in _VOWEL_SET:
                word_phones[k] = (ph, 1)
                break
    elif "." in trailing_punct and lang in ("pcm", "en-ng"):
        # Firm High -> Low cadence on final multi-syllable confirmation word
        vowel_positions = [k for k, (ph, _) in enumerate(word_phones) if ph in _VOWEL_SET]
        if len(vowel_positions) >= 2:
            word_phones[vowel_positions[-1]] = (word_phones[vowel_positions[-1]][0], 2)


def pieces(text: str, lang: str | None = None) -> list[tuple[bool, object]]:
    lang = (lang or os.environ.get("TINY_VOCA_LANG", "pcm")).lower()
    norm = _normalize_currency_and_numbers(text)
    out: list[tuple[bool, object]] = []
    for m in _TOKEN_RE.finditer(norm):
        tok = m.group(0)
        if tok[0].isalpha():
            phones = _apply_orthography(tok, lang) if lang in ("yo", "ig", "ha") else _en_phonemize(tok)
            out.append((False, [phones]))
        else:
            for ch in tok:
                out.append((True, ch))
    _apply_sentence_intonation(out, lang)
    return out


def runtime_info() -> dict:
    return {
        "phonemizer": "ng_frontend_v2_tonal",
        "language": os.environ.get("TINY_VOCA_LANG", "pcm").lower(),
    }
