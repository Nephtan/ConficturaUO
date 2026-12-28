"""Prove the host can observe its own loopback listener before staging a lab."""
import os
import socket

import lab


def check(host):
    # The same pinned PID filter and endpoint rules must see exactly one listener.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as owned:
        owned.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        owned.bind(("127.0.0.1", host.port))
        owned.listen(1)
        host.require(owned.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN) == 1,
                     "Preflight socket not listening")
        rows = host.audit(os.getpid(), host.port, True)
        host.require(len(rows) == 1, "Unexpected connection during listener preflight")
    host.available(host.port)
    return dict(exclusive=True, observed=len(rows), released=True)


if __name__ == "__main__":
    lab.preflight()
    with lab.exclusive():
        print(check(lab))
