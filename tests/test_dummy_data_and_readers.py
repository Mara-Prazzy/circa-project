"""The dummy data generator writes files that the CSV readers can read. No database needed."""

import subprocess
import sys

import pandas as pd

from conftest import DAYS, GENERATOR, START

import utils.data_reader_csv as reader
from config.studer_constants import studer_names

SAMPLE = ("data", "sample")


def sample(root, *parts):
    return str(root.joinpath(*SAMPLE, *parts))


def test_generator_writes_every_source(dummy_data):
    base = dummy_data.joinpath(*SAMPLE)
    studer_days = sorted((base / "studer" / "Studer_Oct2024_Aug_2025").glob("*.csv"))
    assert len(studer_days) == DAYS
    for rel in (
        "enphase/15mins_Oct_2024_Aug_2025.csv",
        "enphase/enphase_daily_Feb23_Sep24_module.csv",
        "weather/open_weather/FormulaHouse-dummy.csv",
        "weather/kaatru/kaatru_dummy.csv",
    ):
        assert (base / rel).is_file(), rel


def test_generator_refuses_to_overwrite(dummy_data):
    result = subprocess.run(
        [sys.executable, str(GENERATOR), "--days", "1", "--out", str(dummy_data.joinpath(*SAMPLE))],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "already exists" in (result.stdout + result.stderr)


def test_generator_is_repeatable(tmp_path):
    from conftest import generate_dummy_data

    a = generate_dummy_data(tmp_path / "a", days=1)
    b = generate_dummy_data(tmp_path / "b", days=1)
    f = "enphase/15mins_Oct_2024_Aug_2025.csv"
    assert (a / f).read_text() == (b / f).read_text()


def test_studer_reader(dummy_data):
    df = reader.read_studer_data_directory(
        sample(dummy_data, "studer", "Studer_Oct2024_Aug_2025"), return_raw_data=True
    )
    assert len(df) == DAYS * 1440
    assert list(df.columns) == studer_names[1:]  # Timestamp became the index
    assert df.index.min() == pd.Timestamp(START)
    assert df.index.is_monotonic_increasing
    assert df.index.notna().all()
    soc = pd.to_numeric(df["Battery State of Charge"])
    assert soc.between(0, 100).all()


def test_studer_reader_required_columns_only(dummy_data):
    from config.studer_constants import required_studer_columns

    df = reader.read_studer_data_directory(sample(dummy_data, "studer", "Studer_Oct2024_Aug_2025"))
    assert list(df.columns) == [c for c in required_studer_columns if c != "Timestamp"]


def test_enphase_15min_reader(dummy_data):
    df = reader.read_enphase_15min_data_file(
        sample(dummy_data, "enphase"), "15mins_Oct_2024_Aug_2025.csv", format="%m/%d/%Y %H:%M"
    )
    assert len(df) == DAYS * 96
    assert df.index[1] - df.index[0] == pd.Timedelta("15min")
    assert set(df.columns) == {
        "Energy Produced (Wh)", "Energy Consumed (Wh)",
        "Exported to Grid (Wh)", "Imported from Grid (Wh)",
    }
    # Energy can't be exported and imported in the same interval
    assert not ((df["Exported to Grid (Wh)"] > 0) & (df["Imported from Grid (Wh)"] > 0)).any()


def test_enphase_panel_reader(dummy_data):
    df = reader.read_enphase_panel_data_file(
        sample(dummy_data, "enphase"), "enphase_daily_Feb23_Sep24_module.csv"
    )
    panels = [c for c in df.columns if c != "Total"]
    assert len(df) == DAYS
    assert len(panels) == 37
    assert {c.split("_")[-1] for c in panels} == {"C", "S", "SE"}
    assert (df[panels].sum(axis=1) == df["Total"]).all()


def test_open_weather_reader(dummy_data):
    df = reader.read_open_weather_data_file(
        sample(dummy_data, "weather", "open_weather"), "FormulaHouse-dummy.csv"
    )
    assert len(df) == DAYS * 24
    assert df.index.min() == pd.Timestamp(START)
    assert set(df["weather_main"]) <= {"Rain", "Clouds", "Clear"}


def test_kaatru_reader(dummy_data):
    from config.kaatru_weather_constants import kaatru_v2_attribute_names

    df = reader.read_weather_kaatru_data_directory(sample(dummy_data, "weather", "kaatru"))
    assert len(df) == DAYS * 288
    assert df.index.min() == pd.Timestamp(START)
    # Every column the pipeline maps is in the file
    missing = set(kaatru_v2_attribute_names) - set(df.columns)
    assert not missing
