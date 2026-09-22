"""Source parsers. Each returns a slice of the shared panel defined in worstcohort.schema."""

from . import goyal_welch, jst, rore, shiller  # noqa: F401

__all__ = ["shiller", "jst", "goyal_welch", "rore"]
