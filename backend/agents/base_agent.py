"""Shared abstractions for all SENTINEL backend agents."""

import logging
from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any


class BaseAgent(ABC):
    """Abstract base class for mock agent implementations."""

    def __init__(self) -> None:
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the human-readable agent name."""

    @abstractmethod
    async def run(self, input_data: Mapping[str, Any]) -> dict[str, Any]:
        """Execute the agent with the provided input payload."""

    async def health_check(self) -> bool:
        """Return the agent health status for monitoring endpoints."""

        return True
