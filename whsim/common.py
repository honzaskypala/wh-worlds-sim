"""Shared helpers: paths, the rate-limited HTTP client, JSON files, name keys."""
import contextlib
import fcntl
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
INPUT = os.path.join(ROOT, "input")
LOGS = os.path.join(ROOT, "logs")
USER_AGENT = "wh-worlds-sim/1.0"
DELAY = 2.0                                     # the user's limit: at most one request every 2 s
# The rate-limit file and the locks are shared by every checkout on one machine (production and development copy on
# the NAS: WH_WORLDS_SIM_SHARED), so all our processes together keep the limits
SHARED = os.environ.get("WH_WORLDS_SIM_SHARED") or DATA
_RATE_FILE = os.path.join(SHARED, ".last_request")


class ServerError(Exception):
    """The server keeps failing (after retries)."""


@contextlib.contextmanager
def exclusive(name):
    """One holder at a time across all our processes (events updated in parallel, manual runs): used for the
    simulation ("sim", it takes all cores but one) and the FTP upload ("ftp"). BCP requests take turns in request()."""
    os.makedirs(SHARED, exist_ok=True)
    with open(os.path.join(SHARED, "." + name + ".lock"), "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _wait_turn():
    """At most one request every DELAY seconds across all our processes (the updater and manual runs)."""
    os.makedirs(SHARED, exist_ok=True)
    with open(_RATE_FILE, "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0)
        try:
            last = float(fh.read().strip() or 0)
        except ValueError:
            last = 0.0
        wait = last + DELAY - time.time()
        if wait > 0:
            time.sleep(wait)
        fh.seek(0)
        fh.truncate()
        fh.write(repr(time.time()))
        fh.flush()


def request(url, *, query=None, body=None, headers=None, raw=False, tries=4, timeout=40):
    """GET (or POST with a JSON body) → parsed JSON (or text with raw=True); None on 404.
    Retries 429/5xx and network errors with a back-off, then raises ServerError."""
    query = {k: v for k, v in (query or {}).items() if v is not None}
    if query:
        url += "?" + urllib.parse.urlencode(query, doseq=True)
    data = json.dumps(body).encode() if body is not None else None
    hdrs = {"User-Agent": USER_AGENT}
    hdrs.update(headers or {})
    if data is not None:
        hdrs["Content-Type"] = "application/json"
    err = None
    for attempt in range(tries):
        _wait_turn()
        req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                payload = r.read().decode("utf-8", "replace")
            return payload if raw else json.loads(payload)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code not in (429, 500, 502, 503, 504) and not 520 <= e.code <= 526:
                raise
            err = e
        except (urllib.error.URLError, OSError, ValueError) as e:
            err = e
        if attempt < tries - 1:
            time.sleep(DELAY * 2 ** (attempt + 1))
    raise ServerError(f"{url}: {err}")


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(path, obj, compact=False):
    """Atomic write (temp file + rename), so a reader never sees half a file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        if compact:
            json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        else:
            json.dump(obj, fh, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)


def strip_accents(s):
    s = s.replace("ł", "l").replace("Ł", "L").replace("ø", "o").replace("Ø", "O").replace("ß", "ss")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def name_key(name):
    """Comparable key of a person's name: no accents, case, punctuation or decoration ("silvestrepl ." = "Silvestrepl")."""
    s = strip_accents(name or "").lower()
    s = re.sub(r"[\"'’`.,☆*()\[\]_-]+", " ", s)
    return " ".join(s.split())


# spellings seen in the sources → the official name's key; None = no warband
WARBAND_ALIASES = {
    "skittershanks's clawpack": "skittershank's clawpack", "ironsoul's condemners": "ironsoul's condemnors",
    "da kunnin' krew": "da kunnin krew", "hedkrakka's madmob": "hedrakka's madmob",
    "unknown": None, "grand alliance order": None, "grand alliance chaos": None,
    "grand alliance death": None, "grand alliance destruction": None, "none": None,
}


def warband_key(name):
    """Comparable key of a warband name: curly/straight apostrophes, "The", case, known misspellings."""
    s = strip_accents(name or "").lower().replace("’", "'").replace("‘", "'")
    s = re.sub(r"[^a-z0-9' ]+", " ", s)
    s = re.sub(r"^the ", "", " ".join(s.split()))
    s = WARBAND_ALIASES.get(s, s)
    return s or None


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, file=sys.stderr, flush=True)
