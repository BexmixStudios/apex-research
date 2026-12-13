"""NYSE trading-session calendar (rules-based, no network). Used by calendar strategies so
'last trading day of the month' means an exchange session, not a weekday (AUD-016).
Covers regular holidays since 2000 and unscheduled full-day closures; early-close half days are
treated as full sessions (daily data cannot distinguish them)."""
from __future__ import annotations

from functools import lru_cache

import pandas as pd
from pandas.tseries.holiday import (AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay,
                                    USMartinLutherKingJr, USMemorialDay, USPresidentsDay,
                                    USThanksgivingDay, nearest_workday, sunday_to_monday)

SPECIAL_CLOSURES = ["2001-09-11", "2001-09-12", "2001-09-13", "2001-09-14", "2004-06-11", "2007-01-02",
                    "2012-10-29", "2012-10-30", "2018-12-05", "2025-01-09"]


class NYSEHolidays(AbstractHolidayCalendar):
    rules = [
        Holiday("NewYearsDay", month=1, day=1, observance=sunday_to_monday),  # NYSE does not close Fri Dec 31
        USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
        Holiday("IndependenceDay", month=7, day=4, observance=nearest_workday),
        USLaborDay, USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]


@lru_cache(maxsize=8)
def _sessions(start: str, end: str) -> pd.DatetimeIndex:
    hol = NYSEHolidays().holidays(start, end).union(pd.DatetimeIndex(SPECIAL_CLOSURES))
    return pd.bdate_range(start, end).difference(hol)


def sessions(start, end) -> pd.DatetimeIndex:
    return _sessions(str(pd.Timestamp(start).date()), str(pd.Timestamp(end).date()))


def next_session(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """For each date, the first NYSE session strictly after it (known in advance)."""
    idx = pd.DatetimeIndex(idx).normalize()
    s = sessions(idx.min() - pd.Timedelta(days=10), idx.max() + pd.Timedelta(days=60))
    pos = s.searchsorted(idx, side="right")
    return s[pos]


def session_position_in_month(days: pd.DatetimeIndex) -> tuple[pd.Series, pd.Series]:
    """(position from month start, position from month end), both 1-based, in NYSE sessions."""
    days = pd.DatetimeIndex(days)
    s = sessions(days.min() - pd.Timedelta(days=40), days.max() + pd.Timedelta(days=40))
    ser = pd.Series(1, index=s)
    per = s.to_period("M")
    from_start = ser.groupby(per).cumsum()
    from_end = ser.iloc[::-1].groupby(per[::-1]).cumsum().iloc[::-1]
    return from_start.reindex(days).values, from_end.reindex(days).values
