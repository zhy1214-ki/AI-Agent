import socket
import pytest


def test_external_and_database_sockets_stay_blocked():
    for address in [("127.0.0.1",3306),("example.invalid",443)]:
        with socket.socket() as sock, pytest.raises(AssertionError):
            sock.connect(address)


def test_internal_asyncio_socketpair_is_allowed():
    one,two=socket.socketpair()
    try:
        one.sendall(b"x")
        assert two.recv(1)==b"x"
    finally:
        one.close()
        two.close()
