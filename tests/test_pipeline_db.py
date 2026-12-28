"""
The V2 pipeline loads the dummy data into a fresh PostgreSQL database, and the
dashboard queries read it back. Needs a PostgreSQL server (see conftest.py).
"""

import datetime as dt
import os

import pandas as pd
import pytest
from sqlalchemy import text

from conftest import DAYS, START, TEST_DB, generate_dummy_data, working_dir

pytestmark = pytest.mark.db

STUDER, ENPHASE, KAATRU, OPEN_WEATHER = 1, 2, 3, 4  # artefacttype ids

ROWS_PER_DAY = {STUDER: 1440, ENPHASE: 96, KAATRU: 288, OPEN_WEATHER: 24}

KEY_ATTRIBUTES = {
    STUDER: {"grid_input_voltage_l1", "grid_input_frequency_l2", "grid_status_l3",
             "battery_state_of_charge", "solar_power", "studer_grid_imp_exp_l1"},
    ENPHASE: {"energy_produced", "energy_consumed", "grid_exported", "grid_imported"},
    KAATRU: {"temperature", "relative_humidity", "wind_speed", "rain", "pm2", "npm_10"},
    OPEN_WEATHER: {"temperature", "humidity", "visibility", "dew_point", "clouds_all", "wind_speed"},
}


def scalar(engine, sql, **params):
    with engine.connect() as conn:
        return conn.execute(text(sql), params).scalar()


def frame(engine, sql, **params):
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def source_counts(engine, type_id):
    """(log instances, attribute values, distinct attributes) for one device type."""
    df = frame(engine, """
        SELECT COUNT(DISTINCT ali.id) AS instances,
               COUNT(alav.id) AS vals,
               COUNT(DISTINCT alav.artefact_type_attribute_id) AS attrs
        FROM artefactloginstance ali
        JOIN artefact a ON a.id = ali.artefact_id
        LEFT JOIN artefactlogattributevalue alav ON alav.artefact_log_instance_id = ali.id
        WHERE a.artefact_type_id = :t
    """, t=type_id)
    return tuple(int(x) for x in df.iloc[0])


def attribute_values(engine, type_id, name):
    return frame(engine, """
        SELECT ali.ts, alav.numeric_value
        FROM artefactlogattributevalue alav
        JOIN artefactloginstance ali ON ali.id = alav.artefact_log_instance_id
        JOIN artefacttypeattribute ata ON ata.id = alav.artefact_type_attribute_id
        WHERE ata.artefact_type_id = :t AND ata.attribute_name = :n
        ORDER BY ali.ts
    """, t=type_id, n=name)


# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------
def test_reference_data_keeps_the_ids_the_code_uses(loaded_db):
    types = frame(loaded_db, "SELECT id FROM artefacttype ORDER BY id")["id"].tolist()
    assert {1, 2, 3, 4} <= set(types)
    devices = dict(frame(loaded_db, "SELECT id, artefact_type_id FROM artefact").values.tolist())
    # backfill_data_v2.py writes Studer to artefact 1, Enphase to 2, Open Weather to 3
    assert devices[1] == STUDER and devices[2] == ENPHASE and devices[3] == OPEN_WEATHER
    assert list(devices.values()).count(KAATRU) == 1  # seeded once
    # v_enphase reads attribute ids 1, 2, 33 and 44
    names = dict(frame(loaded_db, """
        SELECT id, attribute_name FROM artefacttypeattribute WHERE id IN (1, 2, 33, 44)
    """).values.tolist())
    assert names == {1: "energy_produced", 2: "energy_consumed",
                     33: "grid_exported", 44: "grid_imported"}


# ---------------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("type_id", [STUDER, ENPHASE, KAATRU, OPEN_WEATHER])
def test_every_source_is_loaded_completely(loaded_db, type_id):
    instances, values, attrs = source_counts(loaded_db, type_id)
    assert instances == DAYS * ROWS_PER_DAY[type_id]
    assert values == instances * attrs  # every timestamp has every attribute
    stored = set(frame(loaded_db, """
        SELECT DISTINCT ata.attribute_name
        FROM artefactlogattributevalue alav
        JOIN artefacttypeattribute ata ON ata.id = alav.artefact_type_attribute_id
        WHERE ata.artefact_type_id = :t
    """, t=type_id)["attribute_name"])
    assert KEY_ATTRIBUTES[type_id] <= stored


def test_first_and_last_timestamps(loaded_db):
    first, last = frame(loaded_db, """
        SELECT MIN(ts), MAX(ts) FROM artefactloginstance WHERE artefact_id = 1
    """).iloc[0]
    assert first == pd.Timestamp(START)
    assert last == pd.Timestamp(START) + pd.Timedelta(days=DAYS) - pd.Timedelta("1min")


def test_values_match_the_source_files(loaded_db, dummy_data):
    import utils.data_reader_csv as reader

    sample = dummy_data / "data" / "sample"
    gw = reader.read_enphase_15min_data_file(
        str(sample / "enphase"), "15mins_Oct_2024_Aug_2025.csv", format="%m/%d/%Y %H:%M")
    db = attribute_values(loaded_db, ENPHASE, "energy_produced")
    assert list(db["ts"]) == list(gw.index)
    assert db["numeric_value"].tolist() == pytest.approx(gw["Energy Produced (Wh)"].tolist())

    studer = reader.read_studer_data_directory(
        str(sample / "studer" / "Studer_Oct2024_Aug_2025"), return_raw_data=True)
    soc = attribute_values(loaded_db, STUDER, "battery_state_of_charge")["numeric_value"]
    assert soc.tolist() == pytest.approx(pd.to_numeric(studer["Battery State of Charge"]).tolist())

    kaatru = reader.read_weather_kaatru_data_directory(str(sample / "weather" / "kaatru"))
    temp = attribute_values(loaded_db, KAATRU, "temperature")["numeric_value"]
    assert temp.tolist() == pytest.approx(kaatru["value.temp"].tolist())


def test_panel_production(loaded_db, dummy_data):
    assert scalar(loaded_db, "SELECT COUNT(*) FROM panel") == 37
    assert scalar(loaded_db, "SELECT COUNT(*) FROM panelgroup") == 3
    assert scalar(loaded_db, "SELECT COUNT(*) FROM panelproduction") == 37 * DAYS
    csv = pd.read_csv(dummy_data / "data" / "sample" / "enphase" / "enphase_daily_Feb23_Sep24_module.csv")
    assert scalar(loaded_db, "SELECT SUM(production_wh) FROM panelproduction") == csv["Total"].sum()


@pytest.mark.parametrize("view, type_id", [
    ("v_enphase", ENPHASE), ("v_open_weather", OPEN_WEATHER), ("v_studer", STUDER),
])
def test_views_return_one_row_per_timestamp(loaded_db, view, type_id):
    assert scalar(loaded_db, f"SELECT COUNT(*) FROM {view}") == DAYS * ROWS_PER_DAY[type_id]


def test_v_enphase_columns_are_filled(loaded_db):
    nulls = scalar(loaded_db, """
        SELECT COUNT(*) FROM v_enphase
        WHERE energy_produced IS NULL OR energy_consumed IS NULL
           OR grid_exported IS NULL OR grid_imported IS NULL
    """)
    assert nulls == 0


# ---------------------------------------------------------------------------
# Dashboard queries (src/utils/data_reader.py)
# ---------------------------------------------------------------------------
def test_data_stats(loaded_db):
    import utils.data_reader as dr

    for type_id in (STUDER, ENPHASE, KAATRU, OPEN_WEATHER):
        stats = dr.get_artefact_data_stats(type_id)
        assert int(stats["num_days"].iloc[0]) == DAYS
        assert stats["min_ts"].iloc[0] == pd.Timestamp(START)


def test_enphase_queries(loaded_db):
    import utils.data_reader as dr

    start = dt.date.fromisoformat(START)
    assert dr.get_enphase_date_range() == (start, start + dt.timedelta(days=DAYS - 1))
    df = dr.get_enphase_15min_data()
    assert len(df) == DAYS * 96
    assert list(df.columns) == ["energy_produced", "energy_consumed", "grid_exported", "grid_imported"]
    one_day = dr.get_enphase_15min_data(start, start)
    assert len(one_day) == 96


def test_attribute_query_filters_by_device_type(loaded_db):
    import utils.data_reader as dr

    # wind_speed exists for both Kaatru and Open Weather
    both = dr.get_artefact_attributes_data(("wind_speed",))
    ow = dr.get_artefact_attributes_data(("wind_speed",), artefact_type_id=OPEN_WEATHER)
    assert len(ow) == DAYS * 24
    assert len(both) == DAYS * (24 + 288)


def test_kaatru_query_uses_raw_sensor_names(loaded_db):
    import utils.data_reader as dr

    df = dr.get_kaatru_attributes_data(["value.temp", "value.sPM2"])
    assert set(df["attribute_name"]) == {"value.temp", "value.sPM2"}
    assert len(df) == 2 * DAYS * 288


def test_open_weather_temperatures_come_from_v2_tables(loaded_db):
    import utils.data_reader as dr

    df = dr.get_open_weather_temperature_data()
    assert len(df) == DAYS * 24
    assert {"ts", "temp", "feels_like", "temp_min", "temp_max"} <= set(df.columns)
    assert (df["temp_min"] <= df["temp"]).all() and (df["temp"] <= df["temp_max"]).all()


# ---------------------------------------------------------------------------
# Running the pipeline again on files that overlap data already loaded
# ---------------------------------------------------------------------------
@pytest.fixture
def fresh_db(pg_available, monkeypatch):
    """A second empty database, so this test can't disturb the shared one."""
    from db.connection import get_sqlalchemy_engine
    from scripts.setup_test_db import setup_test_db

    name = TEST_DB + "_rerun"
    monkeypatch.setenv("TEST_DB_NAME", name)
    if os.environ.get("DB_NAME") == name:
        monkeypatch.setenv("DB_NAME", "circa")
    setup_test_db(from_schema=True)
    engine = get_sqlalchemy_engine(name)
    yield engine
    engine.dispose()


def test_reloading_overlapping_files_adds_only_new_rows(fresh_db, tmp_path):
    """
    Loading two days, then a three-day file that repeats those two days, should
    end with three days of data: rows already in the database stay as they
    are, and the new day is added.
    """
    from scripts.seed_metadata_v2 import seed_panel_metadata
    import scripts.backfill_data_v2 as pipeline

    generate_dummy_data(tmp_path / "first", days=2)
    generate_dummy_data(tmp_path / "second", days=3, seed=7)  # different values

    with working_dir(tmp_path / "first"):
        seed_panel_metadata(fresh_db)
        pipeline.process_enphase_gateway(fresh_db)
        pipeline.process_enphase_panels(fresh_db)
    before = attribute_values(fresh_db, ENPHASE, "energy_produced")
    panels_before = frame(fresh_db, "SELECT panel_id, date, production_wh FROM panelproduction")

    with working_dir(tmp_path / "second"):
        pipeline.process_enphase_gateway(fresh_db)
        pipeline.process_enphase_panels(fresh_db)

    instances, values, attrs = source_counts(fresh_db, ENPHASE)
    assert (instances, values, attrs) == (3 * 96, 3 * 96 * 4, 4)
    after = attribute_values(fresh_db, ENPHASE, "energy_produced")
    pd.testing.assert_frame_equal(after.iloc[: len(before)].reset_index(drop=True), before)

    assert scalar(fresh_db, "SELECT COUNT(*) FROM panelproduction") == 3 * 37
    panels_after = frame(fresh_db, "SELECT panel_id, date, production_wh FROM panelproduction")
    kept = panels_before.merge(panels_after, on=["panel_id", "date"], suffixes=("", "_after"))
    assert len(kept) == len(panels_before)
    assert (kept["production_wh"] == kept["production_wh_after"]).all()
