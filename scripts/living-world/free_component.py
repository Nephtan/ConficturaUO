"""Reproducible companion for the synthetic-only Free integration.

No imported service, credential or network in this builder. The released server
will never start a worker from a path provided by an account or by a save.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent
FOLDER = "LivingWorldFree"
PRIOR = "63a77c266106b5a713eff2a29118700d5ac27d752e322281ca16d2c500db335b"
WORKER = "ee7957d11f47ae4460c810fa0e1fe333511167c5cf8b68bfae8a17f5e4c6705e"


def digest(data):
    return sha256(data).hexdigest()


def build(research):
    src = research/"Dialogue"/"worker.py"
    raw = src.read_bytes()
    if digest(raw) != PRIOR or src.resolve() != src or src.stat().st_nlink != 1:
        raise ValueError("Provider source changed")
    declarations = (ROOT/"word_choices.py.txt").read_text("utf-8").strip()
    code = raw.decode("utf-8").replace("\r\n", "\n")
    # Keep the original codec, vault, transport, meter and timeouts. Only the
    # fixed self-location and instructions entering the named model differ.
    for before, after in (
            ("ROOT/'Dialogue/worker.py'", "ROOT/'LivingWorldFree/worker.py'"),
            ("def call(connection, route, key, body):", declarations+"\n\n\ndef call(connection, route, key, body):"),
            ("    body = prompt(line)\n", "    body = guided_prompt(line)\n")):
        if code.count(before) != 1:
            raise ValueError("Unexpected provider template")
        code = code.replace(before, after)
    payload = code.encode('utf-8')
    compile(payload, "worker.py", "exec")
    return payload


def verify(research, safe):
    path = safe(research/FOLDER/"worker.py")
    if set(path.parent.iterdir()) != {path} or digest(path.read_bytes()) != WORKER:
        raise ValueError("Supplemental Free component changed")
    return path


@contextmanager
def stage(research, safe):
    folder = safe(research/FOLDER)
    payload = build(research)
    if not WORKER or digest(payload) != WORKER or os.path.lexists(folder):
        raise ValueError("Need an unoccupied slot and a verified release worker")
    folder.mkdir()
    path = safe(folder/"worker.py")
    with path.open("xb") as stream:
        stream.write(payload)
    verify(research, safe)
    try:
        yield
    finally:
        verify(research, safe).unlink()
        safe(folder).rmdir()
