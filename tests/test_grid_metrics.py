"""Grid metric helpers used by the Grid Metrics dashboard. Small hand-made inputs, no database."""

import pandas as pd
import pytest

import utils.grid_metrics as gm


def rows(attribute, values, start="2024-10-01 00:00", freq="1min"):
    ts = pd.date_range(start, periods=len(values), freq=freq)
    return pd.DataFrame({"date": ts, "attribute_name": attribute, "numeric_value": values})


def by_phase(df, column):
    return dict(zip(df["Phase"], df[column]))


def test_load_shedding_instances_count_readings_below_190v():
    df = pd.concat([
        rows("grid_input_voltage_l1", [230, 180, 0, 231]),
        rows("grid_input_voltage_l2", [229, 230, 189.9, 232]),
    ])
    result = gm.calculate_total_load_shedding_instances(df)
    assert by_phase(result, "Load Shedding Instance Count") == {"Phase 1": 2, "Phase 2": 1}


def test_load_shedding_days_counts_days_not_readings():
    day1 = rows("grid_input_voltage_l1", [0, 0, 0, 230], start="2024-10-01")
    day2 = rows("grid_input_voltage_l1", [230, 231], start="2024-10-02")
    df = pd.concat([day1, day2])
    df["date"] = df["date"].dt.date  # the dashboard passes the date column
    result = gm.calculate_total_load_shedding_days(df)
    row = result.iloc[0]
    assert row["Phase"] == "Phase 1"
    assert row["Load Shedding Days"] == 1
    assert row["Total Days"] == 2
    assert row["Downtime Percentage"] == 50.0


def test_long_duration_voltage_variation_uses_10_minute_means():
    # 20 minutes: first 10 average 150 V (violation), next 10 average 230 V
    values = [150] * 10 + [230] * 10
    result = gm.calculate_long_duration_voltage_variation(rows("grid_input_voltage_l1", values))
    assert by_phase(result, "Long Duration Voltage Variation Instances") == {"Phase 1": 1}


def test_wrong_frequency_instances():
    df = rows("grid_input_frequency_l3", [50.0, 48.9, 51.1, 49.0, 51.0])
    result = gm.calculate_total_wrong_frequency_instances(df)
    assert by_phase(result, "Wrong Frequency Instances") == {"Phase 3": 2}


def test_frequency_stats():
    result = gm.calculate_frequency_stats(rows("grid_input_frequency_l1", [49.0, 50.0, 51.0]))
    row = result.iloc[0]
    assert (row["Phase"], row["Min"], row["Max"], row["Average"], row["Total Instances"]) == (
        "Phase 1", 49.0, 51.0, 50.0, 3,
    )


def test_grid_disconnected_instances_and_days():
    df = pd.concat([
        rows("grid_status_l2", [1, 0, 0, 1], start="2024-10-01"),
        rows("grid_status_l2", [1, 1], start="2024-10-02"),
    ])
    inst = gm.calculate_total_grid_disconnected_instances(df.copy())
    assert by_phase(inst, "Grid Disconnected Instances") == {"Phase 2": 2}

    df["date"] = df["date"].dt.date
    days = gm.calculate_total_grid_disconnected_days(df)
    row = days.iloc[0]
    assert (row["Disconnected Days"], row["Connected Days"], row["Grid Availability %"]) == (1, 1, 50.0)


def test_battery_drain_days():
    df = pd.concat([
        rows("battery_state_of_charge", [50, 9, 40], start="2024-10-01"),
        rows("battery_state_of_charge", [60, 70], start="2024-10-02"),
        rows("battery_state_of_charge", [5, 80], start="2024-10-03"),
    ])
    df["date"] = df["date"].dt.date
    drain, charged, efficiency = gm.calculate_total_battery_drain_days(df)
    assert (drain, charged) == (2, 1)
    assert efficiency == pytest.approx(1 / 3)


def test_battery_drain_days_with_no_data():
    empty = pd.DataFrame({"date": [], "attribute_name": [], "numeric_value": []})
    assert gm.calculate_total_battery_drain_days(empty) == (0, 0, 0)


def test_average_battery_soc():
    assert gm.calculate_average_battery_soc(rows("battery_state_of_charge", [20, 40, 60])) == 40


def test_import_export_totals_sum_negative_values_per_phase():
    df = pd.concat([
        rows("studer_grid_imp_exp_l1", [-100, 50, -20]),
        rows("studer_grid_imp_exp_l2", [10, 20]),
        rows("studer_grid_imp_exp_l3", [-5]),
    ])
    total, l1, l2, l3 = gm.calculate_total_import_export_grid(df)
    assert (total, l1, l2, l3) == (-125, -120, 0, -5)


def test_import_export_efficiency():
    df = rows("studer_grid_imp_exp_l1", [-1, -2, 3, 0])
    exports, imports, share = gm.calculate_total_import_export_efficiency(df)
    assert (exports, imports, share) == (2, 1, 0.5)
