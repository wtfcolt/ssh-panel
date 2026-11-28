"""Connection management for remote machines (FND-05, TD-012, TD-016)."""

from ssh_panel.connections.backoff import Backoff
from ssh_panel.connections.errors import (
    AuthenticationFailed,
    ConnectionFailed,
    HostKeyChanged,
    HostKeyUnknown,
    PassphraseRequired,
    SSHPanelConnectionError,
)
from ssh_panel.connections.hostkeys import HostKeyStore
from ssh_panel.connections.ssh import (
    CommandResult,
    ConnectionState,
    SSHConnection,
    keep_connected,
)

__all__ = [
    "AuthenticationFailed",
    "Backoff",
    "CommandResult",
    "ConnectionFailed",
    "ConnectionState",
    "HostKeyChanged",
    "HostKeyStore",
    "HostKeyUnknown",
    "PassphraseRequired",
    "SSHConnection",
    "SSHPanelConnectionError",
    "keep_connected",
]
