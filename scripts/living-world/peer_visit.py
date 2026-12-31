"""Three disposable Player seats, fixed to the audited LivingWorld lab.
No client files, saved accounts, player names, arbitrary actions or packet captures.
Latency starts at send and ends on receipt of the matching response, before parsing.
"""
import ctypes
from functools import cache
from pathlib import Path
import re
import secrets
import select
import socket
import struct
import threading

ADDRESS = ("127.0.0.1", 39274)
ROLES = ("player", "player2", "owner")  # Only the names of the existing three admission slots.
BODIES = ("Orin", "Hettie", "Corwin")
VERSION = (7, 0, 15, 1)
SOURCE = Path(__file__).resolve().parents[2] / "Data/System/Source/Network/Compression.cs"


class InvalidWave(ValueError):
    pass


def check(ok, code):
    if not ok:
        raise InvalidWave(code)


def qpc():
    value = ctypes.c_int64()
    check(ctypes.windll.kernel32.QueryPerformanceCounter(ctypes.byref(value)), "clock")
    return value.value


def frequency():
    value = ctypes.c_int64()
    check(ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(value)), "frequency")
    return value.value


def provision(env):
    checks = {key for key in env if key.upper().startswith(("SF_NAME_", "LW_SEAT_"))}
    check(not checks and env.get("LW_LOCKED") == env.get("LW_PROJECTED") == "1", "seat-scope")
    for role in ROLES:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)


def clear(env):
    for key in ROLES:
        env.pop("SF_NAME_" + key, None)
        env.pop("LW_SEAT_" + key, None)


@cache
def table():
    raw = SOURCE.read_text("utf-8-sig").split("int[] _huffmanTable = new int[514]", 1)[1]
    fields = [int(v, 16) for v in re.findall(r"0x[0-9a-fA-F]+", raw.split("}", 1)[0])]
    check(len(fields) == 514 and fields[-2:] == [4, 13], "codebook")
    return list(zip(fields[::2], fields[1::2]))


@cache
def tree():
    nodes = [[None, None]]
    for symbol, (width, code) in enumerate(table()):
        node = 0
        check(0 < width <= 16 and code < (1 << width), "code width")
        for shift in range(width - 1, -1, -1):
            bit = (code >> shift) & 1
            nxt = nodes[node][bit]
            if not shift:
                check(nxt is None, "reused code")
                nodes[node][bit] = ~symbol
            elif nxt is None:
                nodes[node][bit] = len(nodes)
                node = len(nodes)
                nodes.append([None, None])
            else:
                check(nxt > 0, "duplicate prefix")
                node = nxt
    check(all(None not in n for n in nodes), "prefix tree")
    return nodes


class Reader:
    """One terminal symbol per native packet. The next packet starts at the next byte."""
    def __init__(self):
        self.node, self.frame = 0, bytearray()

    def read(self, data):
        nodes = tree()
        node, frame = self.node, self.frame
        for b in data:
            for bit in range(7, -1, -1):
                node = nodes[node][(b >> bit) & 1]
                if node >= 0:
                    continue
                octet = ~node
                node = 0
                if octet == 256:
                    check(len(frame) and b & ((1 << bit) - 1) == 0, "packet end")
                    yield bytes(frame)
                    frame.clear()
                    break
                frame.append(octet)
                check(len(frame) <= 65535, "packet length")
        self.node = node


def recv(s, n):
    result = bytearray()
    while len(result) < n:
        data = s.recv(n - len(result))
        check(data, "early eof")
        result.extend(data)
    return bytes(result)


def open_links(lab, proc, seats=(0, 1, 2)):
    sockets = []
    try:
        check(lab.port == ADDRESS[1] and proc.poll() is None and
              proc.args == [str(lab.safe(lab.stage / "ConficturaServer.exe")), "-service", "-nocache"],
              "service")
        lab.audit(proc.pid, lab.port, True)
        check(seats in ((0, 1, 2), (1, 2)), "seats")
        for _ in seats:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sockets.append(s)
            s.settimeout(15)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.connect(ADDRESS)
        # Check every accepted tuple on the actual child before the first login byte.
        rows = lab.audit(proc.pid, lab.port, True)
        check(proc.poll() is None, "child exit")
        for s in sockets:
            host, port = s.getsockname()
            check(host == ADDRESS[0] and s.getpeername() == ADDRESS, "own endpoint")
            check(rows.count(["TCP", "%s:%d" % ADDRESS, "%s:%d" % (host, port), "ESTABLISHED"]) == 1,
                  "accepted peer")
        return sockets
    except BaseException:
        for s in sockets:
            s.close()
        raise


def login_packets(env, role):
    user, key = env["SF_NAME_" + role], env["LW_SEAT_" + role]
    check(re.fullmatch("lw-[a-f0-9]{16}", user) and re.fullmatch("[a-f0-9]{24}", key), "synthetic")
    return struct.pack(">30s30s", user.encode("ascii"), key.encode("ascii"))


def choose(body):
    check(body in BODIES, "body")
    return struct.pack(">BI30s2xI24xII", 0x5D, 0xEDEDEDED, body.encode("ascii"), 0, 0, 0x7F000001)


def speak(text):
    payload = text.encode("ascii") + b"\x00"
    return struct.pack(">BHBHH", 3, len(payload) + 8, 0, 0x3B2, 3) + payload


def arrival(p, serial, phrase):
    if len(p) < 9 or int.from_bytes(p[3:7], "big") != serial:
        return False
    return ((p[0] == 0xAE and p[48:] == (phrase + "\x00").encode("utf-16be"))
            or (p[0] == 0x1C and p[44:] == phrase.encode("ascii") + b"\x00"))


class Player:
    def __init__(self, seat, s, wave):
        self.seat, self.s, self.wave = seat, s, wave
        self.reader, self.times = Reader(), {}
        self.pending, self.rows, self.serial = {}, [], None
        self.moves, self.pings, self.utterances = 0, 0, 0
        self.seq = 0
        self.here = self.home = self.facing = None

    def send(self, kind, ident, data, planned):
        check(kind not in self.pending, "overlap")
        self.pending[kind] = (ident, planned, qpc())
        self.s.sendall(data)

    def complete(self, kind, stamp, result):
        ident, due, sent = self.pending.pop(kind)
        check(due <= sent <= stamp, "timing")
        self.rows.append([kind, due, sent, stamp, result])

    def request(self, kind, planned):
        if kind == "ping":
            tag = self.pings % 256
            self.pings += 1
            self.send(kind, tag, bytes((0x73, tag)), planned)
        elif kind == "speak":
            self.utterances += 1
            line = "Market walk %d %d %d" % (self.wave, self.seat, self.utterances)
            self.send(kind, line, speak(line), planned)
        else:
            check(kind == "move" and self.here is not None, "movement")
            # At most one square from the login point. Never override a server refusal.
            self.moves += 1
            direction = (1, 3, 5)[self.seat]
            if self.here != self.home:
                direction = (direction + 4) % 8
            self.send(kind, (self.seq, direction), bytes((2, direction, self.seq, 0, 0, 0, 0)), planned)

    def on_packet(self, packet, stamp):
        tag = packet[0]
        if tag == 0xA9:
            check("selected" not in self.times and packet[3] > 0 and
                  packet[4:34].rstrip(b"\x00") == BODIES[self.seat].encode(), "selection")
            self.times["selected"] = qpc()
            self.s.sendall(choose(BODIES[self.seat]))
        elif tag == 0xBD:
            version = b"7.0.15.1\x00"
            self.s.sendall(struct.pack(">BH", 0xBD, len(version)+3) + version)
        elif tag == 0x1B:
            check(self.serial is None and len(packet) == 37, "duplicate login")
            self.serial = int.from_bytes(packet[1:5], "big")
            self.here = self.home = struct.unpack_from(">HH", packet, 11)
            self.facing = packet[17] & 7
        elif tag == 0x55:
            check(self.serial and "selected" in self.times and "entered" not in self.times, "entry")
            self.times["entered"] = stamp
        elif tag == 0x73 and "ping" in self.pending:
            check(packet[1] == self.pending["ping"][0], "echo")
            self.complete("ping", stamp, 1)
        elif tag in (0x21, 0x22) and "move" in self.pending:
            seq, direction = self.pending["move"][0]
            check(packet[1] == seq, "move sequence")
            if tag == 0x21:
                self.here, self.facing, self.seq = struct.unpack_from(">HH", packet, 2), packet[6] & 7, 0
                self.complete("move", stamp, 0)
            else:
                moved = self.facing == direction
                if moved:
                    self.here = step(self.here, direction)
                self.seq = (seq + 1) % 256 or 1
                self.facing = direction
                self.complete("move", stamp, 2 if moved else 1)
        elif tag in (0xAE, 0x1C) and "speak" in self.pending:
            if arrival(packet, self.serial, self.pending["speak"][0]):
                self.complete("speak", stamp, 1)

    def result(self):
        return dict(seat=self.seat, wave=self.wave, times=self.times, replies=self.rows)


def step(here, facing):
    x, y = here
    return x + (1 if facing in (1, 3) else -1), y + (1 if facing in (3, 5) else -1)


def wave_login(lab, proc, env, wave, seats=(0, 1, 2)):
    check(seats in ((0, 1, 2), (1, 2)), "roles")
    tickets = [login_packets(env, ROLES[i]) for i in seats]
    gate = struct.pack(">BIIIII", 0xEF, 0x7F000001, *VERSION)
    issued = []
    logins = open_links(lab, proc, seats)
    try:
        start = qpc()
        for s, pair in zip(logins, tickets):
            s.sendall(gate + b"\x80" + pair + b"\x00")
        for s in logins:
            check(recv(s, 1) == b"\xa8", "server list")
            size = int.from_bytes(recv(s, 2), "big")
            check(46 <= size <= 4096, "list size")
            listing = recv(s, size - 3)
            check(listing[:5] == b"\x5d\x00\x01\x00\x00", "one local shard")
        listed = qpc()
        for s in logins:
            s.sendall(b"\xa0\x00\x00")
        for s in logins:
            packet = recv(s, 11)
            check(packet[0] == 0x8C and int.from_bytes(packet[5:7], "big") == ADDRESS[1], "relay")
            issued.append(packet[7:11])
        relayed = qpc()
    finally:
        for s in logins:
            s.close()
    games = open_links(lab, proc, seats)
    try:
        players = [Player(i, s, wave) for i, s in zip(seats, games, strict=True)]
        for player, pair, ticket in zip(players, tickets, issued):
            player.times.update(start=start, listed=listed, relayed=relayed, game=qpc())
            # Use the length-defined seed frame on both legs, even if the ticket itself starts with EF.
            player.s.sendall(b"\xef" + ticket + gate[5:] + b"\x91" + ticket + pair)
        return players
    except BaseException:
        for s in games:
            s.close()
        raise


RATES = {"ping": 400, "move": 1300, "speak": 6100}


def dispatch(run, demands, halted, now, closing):
    """Cover the half-open request period, including unsent work on the last wakeup."""
    limit = closing if closing else now + 1
    for demand in demands:
        player, kind, due, stride = demand
        while due < limit:
            if closing or due + stride <= now or kind in player.pending or (player.seat, kind) in halted:
                run["late"].append([player.seat, kind, due, now])
            else:
                player.request(kind, due)
            due += stride
        demand[2] = due


class Wave:
    """Issue normal requests from one independent clock. Keep late and missed demands."""
    def __init__(self, lab, proc, folder, env, event):
        self.lab, self.proc, self.folder, self.env = lab, proc, folder, env
        self.evidence = event["wave"] = dict(hz=frequency(), runs=[])
        self.cancel = threading.Event()
        self.thread = threading.Thread(target=self.run, name="three-player-clock", daemon=True)
        self.thread.start()

    def observe(self):
        self.lab.require("failure" not in self.evidence, "Synthetic visit failed at " +
                         self.evidence.get("failure", "unknown"))

    def finish(self):
        self.cancel.set()
        self.thread.join(20)
        clear(self.env)
        self.lab.require(not self.thread.is_alive(), "Player thread not retired")

    def signaled(self, flag):
        path = self.folder / flag
        if not path.exists():
            return False
        # The writer may still be between opening the file and publishing its one byte.
        marker = self.lab.safe(path).read_bytes()
        check(marker in (b"", b"1"), "marker")
        return marker == b"1"

    def alive(self):
        check(not self.cancel.is_set() and self.proc.poll() is None, "service-lost")

    def run(self):
        phase = "setup"
        try:
            tree()
            for wave in (1, 2):
                phase = "await-%d" % wave
                while not self.signaled("arrival-%d" % wave):
                    self.alive()
                    self.cancel.wait(0.08)
                phase = "admit-%d" % wave
                players = wave_login(self.lab, self.proc, self.env, wave)
                run = dict(wave=wave, late=[], missing=[], people=[])
                self.evidence["runs"].append(run)
                try:
                    phase = "visit-%d" % wave
                    self.visit(run, players, wave)
                finally:
                    for player in players:
                        player.s.close()
                        run["people"].append(player.result())
                    run["closed"] = qpc()
            self.evidence["ended"] = qpc()
        except Exception as exc:
            # Only fixed checks from this module. Never export raw errors or peer data.
            self.evidence["failure"] = phase
            self.evidence["category"] = type(exc).__name__
            if isinstance(exc, InvalidWave):
                self.evidence["condition"] = exc.args[0]

    def visit(self, run, players, wave):
        hz = self.evidence["hz"]
        seats = {p.s: p for p in players}
        demands = []
        halted = set()
        run["entered"] = 0
        last_marker = closing = 0
        while True:
            self.alive()
            now = qpc()
            if not run["entered"] and all("entered" in p.times for p in players):
                run["entered"] = now
                for p in players:
                    for kind, rate in RATES.items():
                        delay = 350 + 80 * p.seat + (230 if kind == "speak" else 0)
                        demands.append([p, kind, now + hz*delay//1000, hz*rate//1000])
            if run["entered"] and not closing and now - last_marker > hz//10:
                last_marker = now
                if ((wave == 1 and now-run["entered"] >= hz*8) or
                        (wave == 2 and self.signaled("depart"))):
                    closing = now
                    run["stop"] = now
            if not closing or now == closing:
                dispatch(run, demands, halted, now, closing)
            for p in players:
                for kind, (_, due, sent) in list(p.pending.items()):
                    if now > sent + 8*hz:
                        run["missing"].append([p.seat, kind, due, sent, now])
                        # A missing reply makes the movement sequence or echo ambiguous.
                        # Do not issue further requests of that class to that seat.
                        del p.pending[kind]
                        halted.add((p.seat, kind))
            if closing and not any(p.pending for p in players):
                return
            timeout = max(0, min(0.025, (min(d[2] for d in demands)-qpc())/hz)) if (
                demands and not closing) else 0.025
            ready, _, _ = select.select(list(seats), [], [], timeout)
            for s in ready:
                received = s.recv(65536)
                stamp = qpc()
                check(received, "unexpected close")
                player = seats[s]
                for packet in player.reader.read(received):
                    player.on_packet(packet, stamp)
