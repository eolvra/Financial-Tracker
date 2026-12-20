import datetime as dt

from sqlalchemy import select

from app.analytics.series import load_series
from app.connectors.base import ConnectorError, FetchResult, RawObservation, SeriesMetadata
from app.models import OPEN_END, DataQualityIssue, Indicator, Observation, QualityStatus
from tests.conftest import FakeConnector, monthly

NOW1 = dt.datetime(2024, 11, 5, 12, tzinfo=dt.UTC)
NOW2 = dt.datetime(2024, 12, 6, 12, tzinfo=dt.UTC)


def run(db, data, keys, now, vintages=False):
    from app.pipeline.ingest import run_refresh

    fake = FakeConnector(data)
    return run_refresh(db, keys=keys, vintages=vintages, connector_factory=lambda code: fake, now=now), fake


def test_initial_load_and_metadata(db):
    r, _ = run(db, {"UNRATE": monthly("2024-01-01", [3.7, 3.9, 3.8, 3.9, 4.0, 4.1, 4.3, 4.2, 4.1, 4.1])},
               ["unemployment_rate"], NOW1)
    assert r.status == "success"
    ind = db.scalar(select(Indicator).where(Indicator.key == "unemployment_rate"))
    assert ind.last_observation_date == dt.date(2024, 10, 1)
    assert ind.frequency == "Monthly"
    assert ind.seasonal_adjustment == "Seasonally Adjusted"
    assert ind.quality_status == QualityStatus.current
    assert ind.last_successful_update == NOW1


def test_revision_preserves_history(db):
    run(db, {"UNRATE": monthly("2024-01-01", [3.7, 3.9, 3.8] + [4.0] * 7)}, ["unemployment_rate"], NOW1)
    # Source revises March (3.8 -> 3.85) and adds November.
    r, _ = run(db, {"UNRATE": monthly("2024-01-01", [3.7, 3.9, 3.85] + [4.0] * 8)}, ["unemployment_rate"], NOW2)
    log = r.logs[0]
    assert (log.rows_inserted, log.rows_revised, log.rows_unchanged) == (1, 1, 9)
    ind = db.scalar(select(Indicator).where(Indicator.key == "unemployment_rate"))
    rows = db.scalars(select(Observation).where(Observation.indicator_id == ind.id, Observation.date == dt.date(2024, 3, 1))
                      .order_by(Observation.realtime_start)).all()
    assert [(o.value, o.realtime_end) for o in rows] == [(3.8, NOW2.date() - dt.timedelta(days=1)), (3.85, OPEN_END)]
    # Point-in-time query returns what was known then.
    then = load_series(db, ind.id, as_of=NOW1.date())
    now = load_series(db, ind.id)
    assert then[dt.datetime(2024, 3, 1)] == 3.8 and now[dt.datetime(2024, 3, 1)] == 3.85
    assert len(then) == 10 and len(now) == 11
    assert ind.quality_status == QualityStatus.under_revision


def test_history_no_longer_served_is_retained(db):
    run(db, {"UNRATE": monthly("2024-01-01", [3.7, 3.9, 3.8])}, ["unemployment_rate"], NOW1)
    run(db, {"UNRATE": monthly("2024-02-01", [3.9, 3.8, 3.9])}, ["unemployment_rate"], NOW2)
    ind = db.scalar(select(Indicator).where(Indicator.key == "unemployment_rate"))
    s = load_series(db, ind.id)
    assert s.index[0].date() == dt.date(2024, 1, 1) and len(s) == 4


def test_missing_values_are_gaps_not_interpolated(db):
    run(db, {"UNRATE": monthly("2024-01-01", [3.7, None, 3.8])}, ["unemployment_rate"], NOW1)
    ind = db.scalar(select(Indicator).where(Indicator.key == "unemployment_rate"))
    s = load_series(db, ind.id)
    assert s.isna().sum() == 1 and len(s) == 3
    checks = {i.check for i in db.scalars(select(DataQualityIssue).where(DataQualityIssue.indicator_id == ind.id))}
    assert "missing_value" in checks


def test_failure_is_logged_and_others_continue(db):
    r, _ = run(db, {"UNRATE": monthly("2024-01-01", [3.7]), "DGS10": ConnectorError("FRED HTTP 500")},
               ["unemployment_rate", "ust_10y"], NOW1)
    assert r.status == "partial"
    bad = db.scalar(select(Indicator).where(Indicator.key == "ust_10y"))
    assert bad.quality_status == QualityStatus.unavailable
    assert "500" in bad.last_error
    errs = db.scalars(select(DataQualityIssue).where(DataQualityIssue.check == "source_error")).all()
    assert len(errs) == 1


def test_vintage_mode_stores_alfred_windows(db):
    rows = [
        RawObservation(dt.date(2024, 7, 1), 2.8, dt.date(2024, 7, 30), dt.date(2024, 8, 28)),
        RawObservation(dt.date(2024, 7, 1), 3.0, dt.date(2024, 8, 29), dt.date(2024, 9, 25)),
        RawObservation(dt.date(2024, 7, 1), 3.1, dt.date(2024, 9, 26), OPEN_END),
    ]
    res = FetchResult(SeriesMetadata(units="Percent Change from Preceding Period", frequency="Quarterly", frequency_short="Q"),
                      rows, is_vintage_history=True)
    run(db, {"A191RL1Q225SBEA": res}, ["real_gdp_growth"], NOW1, vintages=True)
    ind = db.scalar(select(Indicator).where(Indicator.key == "real_gdp_growth"))
    assert load_series(db, ind.id, as_of=dt.date(2024, 8, 1)).iloc[0] == 2.8   # advance estimate
    assert load_series(db, ind.id, as_of=dt.date(2024, 9, 1)).iloc[0] == 3.0   # second estimate
    assert load_series(db, ind.id).iloc[0] == 3.1                               # latest


def test_outlier_flagged_but_kept(db):
    vals = [100 + (i % 3) * 0.1 for i in range(60)] + [160.0]
    run(db, {"UNRATE": monthly("2019-01-01", vals)}, ["unemployment_rate"], NOW1)
    ind = db.scalar(select(Indicator).where(Indicator.key == "unemployment_rate"))
    assert load_series(db, ind.id).iloc[-1] == 160.0
    assert any(i.check == "outlier" for i in db.scalars(select(DataQualityIssue).where(DataQualityIssue.indicator_id == ind.id)))


def test_api_keys_are_redacted():
    from app.logging_setup import redact
    s = "GET https://api.stlouisfed.org/fred/series?series_id=X&api_key=abc123def&file_type=json"
    assert "abc123def" not in redact(s) and "api_key=***" in redact(s)


def test_incremental_window_is_not_flagged_as_retained_history_and_prefetch_is_called(db):
    first = monthly("2023-01-01", [float(i) for i in range(20)])
    run(db, {"UNRATE": first}, ["unemployment_rate"], NOW1)
    recent = monthly("2024-06-01", [float(i) for i in range(17, 22)])
    recent.window_start = dt.date(2024, 6, 1)

    class Batching(FakeConnector):
        prefetched = None

        def prefetch(self, requests, vintages=False):
            Batching.prefetched = requests

    from app.pipeline.ingest import run_refresh

    conn = Batching({"UNRATE": recent})
    run_refresh(db, keys=["unemployment_rate"], connector_factory=lambda code: conn, now=NOW2)
    assert Batching.prefetched == [("UNRATE", dt.date(2024, 8, 1))]
    ind = db.scalar(select(Indicator).where(Indicator.key == "unemployment_rate"))
    checks = {i.check for i in db.scalars(select(DataQualityIssue).where(
        DataQualityIssue.indicator_id == ind.id, DataQualityIssue.resolved.is_(False)))}
    assert "retained_history" not in checks
    assert ind.last_observation_date == dt.date(2024, 10, 1)


def test_bls_style_key_echo_is_redacted():
    from app.logging_setup import redact
    s = "BLS REQUEST_NOT_PROCESSED: The key:0123456789abcdef0123 provided by the User is invalid."
    assert "0123456789abcdef" not in redact(s)
