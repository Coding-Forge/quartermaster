"""Subprocess-only external DNS/network guard, including spawned Python workers.

Activated solely by the lifecycle test's explicit environment marker. No real
resolver is called. The deliberate DNS stall outlives the allowed process exit.
"""

import os
import socket
import time


if os.environ.get("ONTOLOGY_TEST_DNS_LIFECYCLE") == "stalled-dns-exit-v1":
    def stalled_dns(*args, **kwargs):
        os.write(1, b"test-dns-entered\n")
        time.sleep(30)
        raise OSError("test-only stalled resolver completed too late")

    def forbidden_network(*args, **kwargs):
        raise AssertionError("real network forbidden by DNS lifecycle fixture")

    for name in (
        "getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr", "getnameinfo",
    ):
        setattr(socket, name, stalled_dns)
    socket.socket.connect = forbidden_network
    socket.socket.connect_ex = forbidden_network
    socket.create_connection = forbidden_network
