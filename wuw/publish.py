"""Upload the changed files of the site to the whstats.com hosting over FTP (lftp, explicit TLS when offered).

The FTP login is in secrets/hosting.json of this project (gitignored); it is never printed.
data.json goes up under a temporary name and is renamed, so the page never reads half a file.
"""
import hashlib
import os
import subprocess
import tempfile

from . import common

HOSTING = os.path.join(common.ROOT, "secrets", "hosting.json")
REMOTE = "/www/wu-worlds-2026"
STATE = os.path.join(common.DATA, "published", "state.json")


class PublishError(Exception):
    pass


def _q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _hashes(folder):
    out = {}
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path) and not name.endswith(".tmp"):
            with open(path, "rb") as fh:
                out[name] = hashlib.sha1(fh.read()).hexdigest()
    return out


def publish(folder, remote=REMOTE, force=False):
    """Upload what changed since the last upload; returns the list of uploaded names."""
    host = common.read_json(HOSTING)
    if not host:
        raise PublishError(f"no FTP login in {HOSTING}")
    now = _hashes(folder)
    old = {} if force else (common.read_json(STATE, {}).get(remote) or {})
    changed = [n for n, h in now.items() if old.get(n) != h]
    if not changed:
        return []
    # data.json last, after the files it may need (a new app.js version)
    changed.sort(key=lambda n: (n == "data.json", n != "index.html", n))
    lines = ["set cmd:fail-exit yes", "set net:max-retries 2", "set net:timeout 30", "set net:reconnect-interval-base 5",
             "set ftp:ssl-allow yes", "set ftp:ssl-force no", "set ftp:ssl-protect-data yes"]
    if host.get("tls_fingerprint"):
        lines.append(f"set ssl:verify-certificate/{host['tls_fingerprint']} no")
    lines.append(f"open -u {_q(host['user'] + ',' + host['password'])} -p {int(host.get('port', 21))} ftp://{host['host']}")
    lines += ["set cmd:fail-exit no", f"mkdir -p -f {_q(remote)}", "set cmd:fail-exit yes", f"cd {_q(remote)}", f"lcd {_q(folder)}"]
    for n in changed:
        if n in ("data.json", "index.html"):
            lines += [f"put {_q(n)} -o {_q(n + '.new')}", "set cmd:fail-exit no", f"rm -f {_q(n + '.old')}",
                      f"mv {_q(n)} {_q(n + '.old')}", "set cmd:fail-exit yes", f"mv {_q(n + '.new')} {_q(n)}"]
        else:
            lines.append(f"put {_q(n)} -o {_q(n)}")
    lines.append("pwd")
    fd, script = tempfile.mkstemp(suffix=".lftp")         # holds the password: a private file, not the command line
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        r = subprocess.run(["lftp", "-f", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True, timeout=240)
    finally:
        os.remove(script)
    if r.returncode:
        msg = r.stdout.replace(host.get("password") or "\0", "***").strip()
        raise PublishError(f"lftp failed ({r.returncode}): {msg[-800:]}")
    st = common.read_json(STATE, {})
    st[remote] = now
    common.write_json(STATE, st)
    return changed
