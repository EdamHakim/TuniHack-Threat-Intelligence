"""F7 emerging-trend alarms: EWMA + CUSUM on daily CVE births."""

from tunihack_ti.trends.alarms import alarms_as_of
from tunihack_ti.trends.backtest import BacktestResult, backtest_alarms
from tunihack_ti.trends.detect import detect_alarms
from tunihack_ti.trends.schema import DailySeries
from tunihack_ti.trends.series import build_series

__all__ = [
    "BacktestResult",
    "DailySeries",
    "alarms_as_of",
    "backtest_alarms",
    "build_series",
    "detect_alarms",
]
