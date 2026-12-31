"""Offline protocol controls. No process, listener, user input or saved account."""
from types import SimpleNamespace
import struct
import peer_visit as pv


def encoded(data):
    table = pv.table()
    chunks = []
    for symbol in [*data, 256]:
        width, value = table[symbol]
        chunks.append(format(value, "0%db" % width))
    bits = "".join(chunks)
    bits += "0" * (-len(bits) % 8)
    return int(bits, 2).to_bytes(len(bits) // 8, "big")


def expect_bad(f):
    try:
        f()
    except ValueError:
        return
    raise AssertionError("Invalid fixture accepted")


def exercises():
    head = b"\x55"
    joined = [head, bytes(range(256)), b"\x00\x00\x00\x00", head]
    stream = b"".join(map(encoded, joined))
    # The published 0x00 code has width two and value zero. The terminator is 1101.
    assert encoded(b"\x00") == b"\x34"
    for step in range(1, len(stream)+1):
        r = pv.Reader()
        actual = []
        for begin in range(0, len(stream), step):
            actual.extend(r.read(stream[begin:begin+step]))
        assert actual == joined and r.node == 0 and not r.frame
    expect_bad(lambda: list(pv.Reader().read(b"\x35")))
    expect_bad(lambda: list(pv.Reader().read(b"\xd0")))
    expect_bad(lambda: list(pv.Reader().read(bytes(16384))))
    assert pv.frequency() > 0 and pv.qpc() <= pv.qpc()
    env = {"LW_LOCKED": "1", "LW_PROJECTED": "1"}
    pv.provision(env)
    assert all(len(pv.login_packets(env, k)) == 60 for k in pv.ROLES)
    assert len({pv.login_packets(env, k) for k in pv.ROLES}) == 3
    expect_bad(lambda: pv.provision(env))
    pv.clear(env)
    assert env == {"LW_LOCKED": "1", "LW_PROJECTED": "1"}
    expect_bad(lambda: pv.provision({}))
    expect_bad(lambda: pv.provision(dict(env, SF_NAME_owner="unrelated")))
    assert len(pv.choose("Corwin")) == 73
    assert pv.speak("Hello") == b"\x03\x00\x0e\x00\x03\xb2\x00\x03Hello\x00"
    for seat, name in enumerate(pv.BODIES):
        sent = []
        p = pv.Player(seat, SimpleNamespace(sendall=sent.append), 2)
        p.on_packet(b"\xa9\x01\x00\x05" + name.encode().ljust(30, b"\0"), pv.qpc())
        assert sent.pop() == pv.choose(name)
        fixture = struct.pack(">BI4xHHHHB19x", 0x1B, 14, 400, 2975, 1015, 0, 0)
        p.on_packet(fixture, pv.qpc())
        p.on_packet(head, pv.qpc())
        assert p.here == p.home == (2975, 1015) and p.serial == 14
        for i in range(260):
            p.request("ping", pv.qpc())
            msg = sent.pop()
            assert msg == bytes([0x73, i % 256])
            p.on_packet(msg, pv.qpc())
        for i in range(260):
            p.request("move", pv.qpc())
            msg = sent.pop()
            assert msg[0] == 2 and len(msg) == 7 and msg[2] == (i if i < 256 else i-255)
            p.on_packet(bytes([0x22, msg[2], 1]), pv.qpc())
        assert p.here == p.home and [r[-1] for r in p.rows[260:]] == [1, 2]*130
        p.request("move", pv.qpc())
        expect_bad(lambda: p.request("move", pv.qpc()))
        expect_bad(lambda: p.on_packet(b"\x22\x99\x01", pv.qpc()))
        p.on_packet(struct.pack(">BBHHBb", 0x21, p.seq, 2975, 1015, 7, 0), pv.qpc())
        assert p.seq == 0 and p.rows[-1][-1] == 0 and p.facing == 7
        p.request("speak", pv.qpc())
        line = p.pending["speak"][0]
        payload = (line + "\x00").encode("utf-16be")
        def echo(actor, content):
            return struct.pack(">BHI41x", 0xAE, 48+len(content), actor) + content
        p.on_packet(echo(19, payload), pv.qpc())
        p.on_packet(echo(14, payload + b"\x00"), pv.qpc())
        assert "speak" in p.pending
        p.on_packet(echo(14, payload), pv.qpc())
        assert not p.pending and len(p.rows) == 522 and p.rows[-1][-1] == 1
    return dict(chunkSizes=len(stream), receipts=3*522, malformedFrames=3)


def demand_clock():
    sent, pending, halted = [], {}, set()
    seat = SimpleNamespace(seat=1, pending=pending, request=lambda kind,due:sent.append(due))
    run = {"late":[]}
    plan = [[seat, "ping", 100, 400]]
    for now in (90, 100, 1299):
        pv.dispatch(run, plan, halted, now, 0)
    pending["ping"] = True
    pv.dispatch(run, plan, halted, 1300, 0)
    del pending["ping"]
    halted.add((1, "ping"))
    pv.dispatch(run, plan, halted, 1700, 0)
    halted.clear()
    pv.dispatch(run, plan, halted, 2500, 2500)
    assert sent == [100,900] and [r[2] for r in run["late"]] == [500,1300,1700,2100]
    assert plan[0][2] == 2500


def local_replay():
    """Emulate wire segmentation only. Neither connect nor run an authentication attempt."""
    from unittest.mock import patch
    from pathlib import Path

    demand_clock()

    class Segment:
        def __init__(self, i):
            self.i, self.sent, self.closed = i, [], False
            self.ticket = bytes([239, 14, 7, i+1])
            self.data = (b"\xa8\x00\x2e\x5d\x00\x01" + bytes(40) + b"\x8c\x7f\x00\x00\x01"
                         + struct.pack(">H", 39274) + self.ticket)

        def recv(self, n):
            fragment, self.data = self.data[:min(n,2)], self.data[min(n,2):]
            return fragment

        def connect(self, target):
            assert target == pv.ADDRESS

        def getsockname(self):
            return ("127.0.0.1", 50000+self.i)

        def getpeername(self):
            return pv.ADDRESS

        def settimeout(self, value):
            assert value == 15

        def setsockopt(self, *args):
            assert args == (pv.socket.IPPROTO_TCP, pv.socket.TCP_NODELAY, 1)

        def close(self):
            self.closed = True

        def sendall(self, b):
            self.sent.append(b)

    audit_rows = [["TCP", "127.0.0.1:39274", "127.0.0.1:"+str(50000+i),"ESTABLISHED"] for i in range(3)]
    proc = SimpleNamespace(pid=7, poll=lambda:None,
                           args=["ConficturaServer.exe", "-service", "-nocache"])
    def audit(pid, port, listening):
        assert (pid,port,listening)==(7,39274,True)
        return audit_rows
    lab = SimpleNamespace(safe=lambda x:x, stage=Path("."), port=39274, audit=audit)
    env = dict(LW_PROJECTED="1", LW_LOCKED="1")
    pv.provision(env)
    connections = [Segment(i%3) for i in range(6)]
    with patch.object(pv.socket, "socket", side_effect=connections):
        group = pv.wave_login(lab, proc, env, 1)
    assert len(group)==3
    for i,(login,joined) in enumerate(zip(connections,connections[3:])):
        assert login.closed and not joined.closed and login.sent[1] == b"\xa0\x00\x00"
        first, game = login.sent[0], joined.sent[0]
        assert len(first)==83 and len(game)==86 and first[0]==game[0]==0xEF
        assert first[21]==0x80 and game[21]==0x91 and first[-1]==0
        assert game[1:5]==game[22:26]==login.ticket
        assert game[26:]==first[22:-1]==pv.login_packets(env,pv.ROLES[i])
    # In the synthetic staff case the visible client holds seat zero.
    # Simulate only the two bystanders and reject any repeated or overlapping seat.
    for invalid in ((0, 1), (2, 2), (), (0, 1, 2, 2)):
        with patch.object(pv.socket, "socket", side_effect=AssertionError):
            expect_bad(lambda: pv.wave_login(lab,proc,env,1,invalid))
    connections = [Segment(i%2) for i in range(4)]
    with patch.object(pv.socket, "socket", side_effect=connections):
        people = pv.wave_login(lab,proc,env,1,(1,2))
    assert [p.seat for p in people]==[1,2]
    for i in (1,2):
        login,joined = connections[i-1],connections[i+1]
        assert login.closed and not joined.closed
        assert joined.sent[0][26:]==login.sent[0][22:-1]==pv.login_packets(env,pv.ROLES[i])
    pv.clear(env)
    for bad in (audit_rows.pop(), None):
        if bad is None:
            audit_rows.extend([audit_rows[0],["TCP","127.0.0.1:39274","127.0.0.1:50002","ESTABLISHED"]])
        connections = [Segment(i) for i in range(3)]
        with patch.object(pv.socket, "socket", side_effect=connections):
            expect_bad(lambda: pv.open_links(lab,proc))
        assert all(s.closed and not s.sent for s in connections)
    return dict(localPairs=3, missingOrDuplicateEndpoint=2)


if __name__ == "__main__":
    print(exercises(),local_replay())
