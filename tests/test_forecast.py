"""forecast() must follow its fallback chain for any issue hour, not only for rows of `wide`."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from hawa import features as F
from hawa.forecast import forecast
from hawa.models import Forecaster


@pytest.fixture
def setup(synthetic_wide):
    model = Forecaster.fit(F.build(synthetic_wide.iloc[: 24 * 40]))
    at = synthetic_wide.index[24 * 50]
    return synthetic_wide.loc[:at], model, at


def _summary(fcs):
    return {f.station: (f.mode, f.next24h_mean_p50) for f in fcs}


def test_issue_time_is_floored_to_the_hour(setup):
    wide, model, at = setup
    on_hour = forecast(wide, model, at)
    off_hour = forecast(wide, model, at + pd.Timedelta(minutes=30))
    assert _summary(off_hour) == _summary(on_hour)
    assert all(f.issued_at == str(at) for f in off_hour)


def test_forecast_runs_when_the_newest_readings_have_not_arrived(setup):
    wide, model, at = setup
    later = at + pd.Timedelta(hours=2)
    fcs = forecast(wide, model, later)
    assert [f.mode for f in fcs] == ["primary", "primary"]
    assert all(f.issued_at == str(later) and len(f.hourly) == 24 for f in fcs)


def test_both_sensors_silent_for_a_day_is_stale_not_a_crash(setup):
    wide, model, at = setup
    fcs = forecast(wide, model, at + pd.Timedelta(hours=30))
    assert [f.mode for f in fcs] == ["stale", "stale"]
    assert all(f.next24h_mean_p50 is None and f.exceeds_standard == "unknown" for f in fcs)


def test_missing_rows_are_treated_like_missing_values(setup):
    wide, model, at = setup
    dropped = wide.drop(wide.index[-30:-20])
    as_nan = wide.copy()
    as_nan.iloc[-30:-20] = np.nan
    assert _summary(forecast(dropped, model, at)) == _summary(forecast(as_nan, model, at))
