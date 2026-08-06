from __future__ import annotations

from abc import ABC, abstractmethod

from scry.models import Evidence, Target, TargetType


class Scanner(ABC):
    name: str
    supported_types: frozenset[TargetType]

    def supports(self, target: Target) -> bool:
        return target.type in self.supported_types

    @abstractmethod
    async def scan(self, target: Target) -> list[Evidence]:
        raise NotImplementedError
