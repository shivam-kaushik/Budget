import socket

import pytest
import pytest_socket

import budget


def test_package_has_version() -> None:
    assert budget.__version__ == "0.1.0"


@pytest.mark.filterwarnings("ignore:A test tried to use socket")
def test_network_is_blocked() -> None:
    with pytest.raises(pytest_socket.SocketBlockedError):
        socket.socket()
