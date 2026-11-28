"""Reconnect delays: 2 s doubling to a 60 s cap, reset after success (FR-MON-05)."""

from __future__ import annotations

import random
from dataclasses import dataclass, field


@dataclass
class Backoff:
    initial: float = 2.0
    maximum: float = 60.0
    factor: float = 2.0
    jitter: float = 0.1  # +/- 10 % so several machines do not retry in lockstep
    _attempt: int = field(default=0, init=False)

    def next_delay(self) -> float:
        base = min(self.maximum, self.initial * (self.factor**self._attempt))
        self._attempt += 1
        if self.jitter:
            base *= 1 + random.uniform(-self.jitter, self.jitter)
        return min(base, self.maximum)

    def reset(self) -> None:
        self._attempt = 0

    @property
    def attempts(self) -> int:
        return self._attempt
