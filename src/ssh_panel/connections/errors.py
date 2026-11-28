"""Connection errors the UI can explain to the user.

``retryable`` tells the reconnect loop whether waiting and trying again can help.
Host-key and authentication problems cannot be fixed by retrying, so they stop
the loop until the user acts.
"""

from __future__ import annotations


class SSHPanelConnectionError(Exception):
    retryable = True


class ConnectionFailed(SSHPanelConnectionError):
    """Network-level failure: unreachable, refused, timed out, connection lost."""


class AuthenticationFailed(SSHPanelConnectionError):
    """The server rejected every key we offered (agent, configured key, default keys)."""

    retryable = False


class PassphraseRequired(SSHPanelConnectionError):
    """The configured key is encrypted and no passphrase was supplied (or it was wrong)."""

    retryable = False

    def __init__(self, message: str, key_path: str = "") -> None:
        super().__init__(message)
        self.key_path = key_path


class _HostKeyError(SSHPanelConnectionError):
    retryable = False

    def __init__(self, message: str, host: str, port: int, key_type: str, fingerprint: str):
        super().__init__(message)
        self.host = host
        self.port = port
        self.key_type = key_type
        self.fingerprint = fingerprint


class HostKeyUnknown(_HostKeyError):
    """No key is recorded for this host. The user may accept the shown fingerprint."""


class HostKeyChanged(_HostKeyError):
    """A different key is recorded for this host. Refused; no in-app override (TD-016)."""
