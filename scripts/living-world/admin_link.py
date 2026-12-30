"""One-use Admin connection proofs. No new network endpoint or login data."""
import base64
import hmac
import os
import struct

from observer_records import need
import observer_win as win


def pair(visit, ordinal, server, client, port, remote, nonce):
    return (f"{visit}|{ordinal}|{server[0]}|{server[1]}|{client[0]}|{client[1]}|127.0.0.1|{port}|"
            f"127.0.0.1|{remote}|").encode("ascii") + base64.b64encode(nonce)


def reciprocal(rows, remote):
    return (rows.count(("server", 2, 0)) == 1 and
            sorted((role, state) for role, state, p in rows if p == remote)
            == [("client", 5), ("server", 5)])


class Witness:
    def __init__(self, visit):
        self.visit = visit
        self.key = os.urandom(32)
        self.count = 0

    def bind(self, environment):
        need("LW_LOCAL_LINK" not in environment, "link-key")
        environment["LW_LOCAL_LINK"] = base64.b64encode(self.key).decode("ascii")

    def service(self, page, port, job, server, client, box):
        if self.count >= 2:
            return
        ordinal = self.count + 1
        start = 128 * ordinal
        if not page[start]:
            return
        request = page[start:start+89]
        need(request[0] == ordinal and not any(request[56:]), "link-order")
        remote, = struct.unpack_from("<i", request, 4)
        need(0 < remote < 65536 and remote != port, "link-port")
        payload = pair(self.visit, ordinal, server.key, client.key, port, remote, request[8:24])
        need(hmac.compare_digest(request[24:56], hmac.digest(self.key, b"request|"+payload, "sha256")),
             "link-request")
        job.audit()
        need(server.poll() is None and client.poll() is None and
             job.members() == {server.pid, client.pid}, "link-owners")
        box.verify(server._handle)
        box.verify(client._handle)
        rows = win.peers({server.pid: "server", client.pid: "client"}, port)
        need(reciprocal(rows, remote), "link-no-pair")
        job.audit()
        need(server.poll() is None and client.poll() is None and page[start:start+89] == request,
             "link-changed")
        page[start+56:start+88] = hmac.digest(self.key, b"verified|"+payload, "sha256")
        page[start+88] = ordinal
        self.count = ordinal
