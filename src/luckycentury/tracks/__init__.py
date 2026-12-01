"""Research tracks. Each consumes the shared panel from luckycentury.panel. Tracks 6 and 8
also read series that are not returns (a mortgage rate; exchange rates and GDP) from
luckycentury.sources, which is why those are not in the panel."""

from . import (  # noqa: F401
    dca,
    dip,
    falsification,
    international,
    mortgage,
    rebalancing,
    sequence,
    swr,
)

__all__ = [
    "swr",
    "dca",
    "sequence",
    "rebalancing",
    "mortgage",
    "dip",
    "international",
    "falsification",
]
