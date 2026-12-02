"""What idle cash earns. One assumption, shared by tracks 3 and 7.

Track 3's DCA arm holds uninvested money while it waits to buy in. Track 7's
dip-buyer holds a reserve while it waits for a drawdown. Both studies are
decided, more than by anything else, by what that cash is assumed to earn, and
published versions of both comparisons routinely assume zero.

Zero is wrong in a way with a known direction. Over 1871-2023 US cash earned a
real return of about 1.4% a year, so a zero assumption understates the cash arm
by roughly that rate times the average idle balance. In track 3 that flatters
the lump sum; in track 7 it overcharges the dip-buyer. The correct charge for
holding cash is the equity return foregone MINUS the bill return earned, not
the whole equity return.

This module is the single place that assumption lives. Both tracks take an
``idle_cash`` parameter, pass it here, and report their results under both
settings so the size of the assumption is measured rather than asserted.
"""

from __future__ import annotations

import numpy as np

IDLE_CASH_MODES = ("bills", "zero")
DEFAULT_IDLE_CASH = "bills"


def idle_cash_returns(bills, mode: str = DEFAULT_IDLE_CASH) -> np.ndarray:
    """Per-period real return earned by uninvested cash.

    ``mode="bills"`` (the default, and the only setting either track headlines)
    returns the bill series unchanged. ``mode="zero"`` returns a real return of
    zero: the cash keeps its purchasing power and earns nothing, which is the
    common simplification the two tracks exist partly to correct.

    Note that "zero" here is zero REAL return, which is already more generous
    than cash under a mattress (zero nominal). It is the version most published
    comparisons implicitly use, because they work in real terms and simply leave
    the cash balance untouched.
    """
    b = np.asarray(bills, dtype=float)
    if mode == "bills":
        return b.copy()
    if mode == "zero":
        return np.zeros_like(b)
    raise ValueError(f"idle_cash mode {mode!r} not in {IDLE_CASH_MODES}")


def window_matrix(values: np.ndarray, horizon: int) -> np.ndarray:
    """Every length-``horizon`` window of a series, one per row.

    Row ``i`` is ``values[i : i + horizon]``. Both cash tracks simulate every
    historical start month at once by stepping through the columns of this
    matrix, which is what makes the track 9 bootstrap affordable.
    """
    v = np.asarray(values, dtype=float)
    if horizon <= 0:
        raise ValueError("horizon must be positive")
    if len(v) < horizon:
        raise ValueError(f"need at least {horizon} periods, have {len(v)}")
    idx = np.arange(len(v) - horizon + 1)[:, None] + np.arange(horizon)[None, :]
    return v[idx]
