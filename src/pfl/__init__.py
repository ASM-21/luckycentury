"""personal-finance-lab: stress-testing personal-investing rules of thumb.

Track 1 (this package's current scope) builds and validates the shared
historical return panel that every other track consumes.
"""

__version__ = "1.0.0"

from .panel import build_panel, load_panel, save_panel, series, wide  # noqa: F401
from .schema import AssetClass, Frequency, coverage_frame, validate_panel  # noqa: F401

__all__ = [
    "__version__",
    "AssetClass",
    "Frequency",
    "build_panel",
    "load_panel",
    "save_panel",
    "series",
    "wide",
    "coverage_frame",
    "validate_panel",
]
