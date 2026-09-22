"""Research tracks. Each consumes the shared panel from worstcohort.panel and nothing else."""

from . import falsification, rebalancing, swr  # noqa: F401

__all__ = ["swr", "rebalancing", "falsification"]
