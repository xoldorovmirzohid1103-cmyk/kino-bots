import re
from urllib.parse import quote_plus

CYR_TO_LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "x", "ц": "s", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "",
    "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h",
}
APOSTROPHES = re.compile(r"[ʻʼ’‘`´']")
LATIN_FIX = {"ğ": "g'", "ģ": "g'", "ö": "o'", "ò": "o'", "õ": "o'", "ó": "o'",
             "ô": "o'", "ş": "sh", "ç": "ch"}
SYNONYMS = {"yok": "yoq", "yuk": "yoq"}


def normalize_key(text: str) -> str:
    t = text.lower().strip()
    t = APOSTROPHES.sub("'", t)
    t = "".join(CYR_TO_LAT.get(ch, ch) for ch in t)
    for src, dst in LATIN_FIX.items():
        t = t.replace(src, dst)
    words = [SYNONYMS.get(w, w) for w in re.sub(r"\s+", " ", t).split(" ")]
    t = " ".join(words)
    return "".join(ch for ch in t if ch.isalnum() or ch == " ").replace(" ", "")


def google_url(query: str) -> str:
    return f"https://www.google.com/search?q={quote_plus(query[:100])}"
