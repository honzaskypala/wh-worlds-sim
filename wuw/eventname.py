"""Short tournament names: the game's name, format words, qualifier phrases, dates and league notes are dropped
("Warhammer Underworlds: Warsaw Masters XLI · 2025-05" → "Warsaw Masters XLI"), ALL CAPS calmed.

Copied from the user's Tourney-to-GCal project (rules.py `short_name`, tested there), so nothing outside this folder
is read at run time; fix a bug in both places.
"""
import re


_MONTHS = (r"(?:jan(?:uary|uar)?|feb(?:ruary|ruar)?|mar(?:ch|zo)?|apr(?:il)?|may|jun(?:e|io)?|jul(?:y|io)?|aug(?:ust)?|"
           r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|enero|febrero|abril|mayo|agosto|"
           r"septiembre|octubre|noviembre|diciembre|dic|ene|ago|abr)\.?")
_REMOVE = [re.compile(p, re.I) for p in (
    # qualifier / golden ticket phrases (🎫 says it)
    r"\(?\s*(?:warhammer\s+)?world\s+(?:championship\s+)?qualifier\s*\)?:?", r"\bwcw\s*\d*\s+qualifier\b",
    r"[-–(]?\s*(?:\d\s+)?golden\s+tickets?(?:\s+(?:qualifier|event|4\s+\w+))?\s*\)?!?", r"clasificatori[ao]\s+world\s+championship,?",
    r"(?:world\s+)?championships?\s+triple\s+qualifier!?",
    # the game's name
    r"\bwarhammer\s*:?\s*underw\w*\b", r"\bwh\s+underworlds?\b", r"\bw:uw\b", r"\bwhu\b", r"\bwu\b:?",
    r"^\s*underworlds?\b:?", r"\bunderworlds?\b(?=\s+(?:torneo|tournament|turniej|tournoi|turnier|turnaj|nemesis|rivals|clash))",
    r"(?:(?<=torneo)|(?<=turniej)|(?<=tournoi)|(?<=turnier)|(?<=turnaj))\s+underworlds?\b(?=\s+\w)",
    r"[:\-–,]\s*underworlds?\s*$", r"(?<=night)\s+underworlds?\s*$", r"\(\s*(?:\w+\s+)?underworlds?\s*\)",       # "…: Underworlds", "(ITC Underworlds)"
    r"^\s*warhammer\s+world\b",                                                                   # GW HQ – known anyway
    # dates
    r"\(?\b\d{1,2}\s*(?:st|nd|rd|th)?\s*(?:de\s+)?" + _MONTHS + r"\s*(?:de\s+)?\d{2,4}\s*\)?",   # "11 de ENERO de 2025", "2-JUN-24" below
    r"\(?\b" + _MONTHS + r"\s*\d{1,2}(?:st|nd|rd|th)?,?\s*\d{4}\s*\)?",                           # "July 26 2025"
    r"\(?\b" + _MONTHS + r"\s+\d{4}\s*\)?",                                                       # "July 2025", "(ABRIL 2024)"
    r"\(\s*(?:\d{1,2}\.?\s*" + _MONTHS + r"|" + _MONTHS + r"\s*\d{1,2})\s*\)",                    # "(Feb. 8)", "(25. Jan)"
    r"\b\d{1,2}-" + _MONTHS + r"-\d{2,4}\b",                                                      # "2-JUN-24"
    r"\b\d{1,2}\s+de\s+" + _MONTHS + r"(?!\w)", r"\b\d{1,2}(?:st|nd|rd|th)\s+" + _MONTHS + r"(?!\w)",  # "24 de Agosto", "7th July"
    r"\b\d{1,2}[./]\d{1,2}(?:[./]\d{2,4})?\b(?![./]\d)",                                          # 23/06/24, 13.12.2025, 14/12
    r"\b\d{1,2}\.[IVX]{1,4}\.\d{2,4}\b",                                                          # 18.XI.25
    r"\(\s*q\d\s*\d{4}\s*\)",                                                                     # (Q2 2025)
    r"\([^)]*\b(?:liga|ligi|ligy|league|lokal|test\w*)\b[^)]*\)",                                 # league notes
)]
_FORMAT_NAME = re.compile(r"\b(?:n[eé]m[eé][sz]is|rivals?)(?:\s+format)?\b(?!\s+of\b)", re.I)   # not "Rivals of Embergard"
_GENERIC_WORDS = {"clash", "tournament", "torneo", "turniej", "turnier", "tournoi", "turnaj", "event", "evento",
                  "skirmish", "day", "grand", "the", "de", "w", "at", "en", "@", "-", "night"}
_ROMAN = re.compile(r"^(?:[IVXLC]+|l?X[IVX]*)$", re.I)
_SMALL = {"a", "an", "and", "at", "de", "del", "di", "do", "du", "e", "el", "en", "et", "for", "i", "in", "la", "le",
          "na", "o", "of", "on", "or", "the", "to", "u", "und", "v", "w", "y", "z", "za", "ze", "con", "por", "da",
          "des", "los", "las", "il", "al", "per", "von", "der", "die", "das", "dla"}


def _word_case(w, first, keep_short_caps):
    letters = re.sub(r"[^\w]", "", w)
    if not any(c.isupper() for c in w):
        return w                                           # written in lower case on purpose ("vol.5")
    if _ROMAN.match(letters) and letters.upper() == letters and len(letters) > 1:
        return w                                           # XXXV, IV
    if not first and w.lower() in _SMALL:
        return w.lower()
    if keep_short_caps and letters.isupper() and (len(letters) <= 3 or not re.search(r"[AEIOUY]", letters)):
        return w                                           # FGB, LVO, GTS – acronyms
    low = w.lower()
    if not first and low in _SMALL:
        return low
    return low[:1].upper() + low[1:]


def calm_caps(name):
    """An ALL-CAPS name gets ordinary capitalisation; in mixed names only long shouting words are calmed."""
    letters = [c for c in name if c.isalpha()]
    if not letters:
        return name
    words = name.split(" ")
    if sum(c.isupper() for c in letters) / len(letters) > 0.7:
        return " ".join(_word_case(w, i == 0, True) for i, w in enumerate(words))
    return " ".join(_word_case(w, i == 0, True) if re.sub(r"\W", "", w).isupper() and len(re.sub(r"\W", "", w)) >= 6
                    else w for i, w in enumerate(words))


def _tidy(s):
    s = re.sub(r"\(\s*\)|\[\s*\]", " ", s)
    s = re.sub(r"\s+([,:!?)])", r"\1", s)
    s = re.sub(r"(?:\s*[-–—|:,/]\s*){2,}", " - ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^[\s\-–—|:,/.]+|[\s\-–—|:,/(.]+$", "", s).strip()
    return s[:1].upper() + s[1:]


def short_name(name):
    """The calendar name: without the game's name, format words (🅽/🆁 say it – unless only generic words
    would remain), qualifier phrases (🎫), dates and league notes; ALL CAPS calmed; leading emoji removed."""
    s = strip_prefix(name)[1]
    s = s.replace("’", "'")
    for rx in _REMOVE:
        s = rx.sub(" ", s)
    without_format = _tidy(_FORMAT_NAME.sub(" ", s))
    if [w for w in re.findall(r"[^\W_]+", without_format.lower()) if w not in _GENERIC_WORDS]:
        s = without_format
    s = _tidy(s)
    if not re.search(r"[^\W\d_]", s):
        s = _tidy(strip_prefix(name)[1]) or name.strip()
    return calm_caps(s)


_PREFIX_CHARS = re.compile("^[\U0001F1E6-\U0001F1FF\U0001F170-\U0001F189⭐️\U0001F3AB\U0001F30D-\U0001F310\\s]*")


def strip_prefix(title):
    """(emoji prefix, rest) of a title: "🇵🇱🅲 ⭐️🎫🎫Polish Championship" → ("🇵🇱🅲 ⭐️🎫🎫", "Polish Championship")."""
    m = _PREFIX_CHARS.match(title or "")
    return m.group(0), (title or "")[m.end():].strip()
