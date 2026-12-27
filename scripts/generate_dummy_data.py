"""
Generate DUMMY source files so the V2 pipeline and the dashboards can be tested
before the real data is available.

The files follow the exact layouts that src/utils/data_reader_csv.py and
scripts/backfill_data_v2.py read (file names, column names, timestamp formats).
The VALUES are invented: plausible daily patterns and typical ranges (230 V /
50 Hz grid, 48 V battery, daytime solar curve, tropical weather), not the real
site's measurements. Never mix these files with real data.

Writes into data/sample/ (git-ignored):
    studer/Studer_Oct2024_Aug_2025/<date>.csv           one file per day, 1-min rows
    enphase/15mins_Oct_2024_Aug_2025.csv                 gateway, 15-min rows
    enphase/enphase_daily_Feb23_Sep24_module.csv         37 panels, daily rows
    weather/open_weather/FormulaHouse-dummy.csv          hourly rows
    weather/kaatru/kaatru_dummy.csv                      5-min rows

Usage:
    python scripts/generate_dummy_data.py                 # 7 days from 2024-10-01
    python scripts/generate_dummy_data.py --days 30 --start 2025-01-01
    python scripts/generate_dummy_data.py --force         # overwrite existing files
"""

import argparse
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.append(os.path.join(ROOT, "src"))

from config.studer_constants import studer_names  # noqa: E402

# Panel layout from the dashboards: 8 panels in group C, 20 in S, 9 in SE.
PANEL_GROUPS = {"C": 8, "S": 20, "SE": 9}


def daylight(hours):
    """0 at night, 1 at solar noon; a simple sine between 06:00 and 18:00."""
    x = np.clip((hours - 6.0) / 12.0, 0, 1)
    return np.where((hours > 6) & (hours < 18), np.sin(np.pi * x), 0.0)


def epoch(ts, unit):
    """Whole units since 1970-01-01 (works whatever resolution pandas uses)."""
    return ((ts - pd.Timestamp("1970-01-01")) // pd.Timedelta(unit)).astype("int64")


def write(path, df_or_text, force, **csv_kwargs):
    if os.path.exists(path) and not force:
        raise SystemExit(f"{path} already exists. Use --force to overwrite it.")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(df_or_text, str):
        with open(path, "w", encoding="utf-8") as f:
            f.write(df_or_text)
    else:
        df_or_text.to_csv(path, index=False, **csv_kwargs)
    print(f"  wrote {os.path.relpath(path, ROOT)}")


# ---------------------------------------------------------------------------
# Studer inverter: one CSV per day, 3 header lines, 77 columns, 1440 rows
# ---------------------------------------------------------------------------
def make_studer(start, days, rng, out, force):
    folder = os.path.join(out, "studer", "Studer_Oct2024_Aug_2025")
    for d in range(days):
        day = start + pd.Timedelta(days=d)
        ts = pd.date_range(day, periods=1440, freq="min")
        h = ts.hour + ts.minute / 60.0
        sun = daylight(h)
        n = len(ts)
        cols = {}

        # Grid outages ("load shedding"): 0-2 random blocks of 30-120 min per phase
        def grid_online():
            on = np.ones(n)
            for _ in range(rng.integers(0, 3)):
                s = rng.integers(0, n - 120)
                on[s:s + rng.integers(30, 121)] = 0
            return on

        solar = 4000 * sun * rng.uniform(0.7, 1.0) + rng.normal(0, 50, n).clip(0)
        solar = np.where(sun > 0, solar, 0).round(0)
        soc = np.clip(60 + 30 * np.sin(np.pi * (h - 9) / 12) + rng.normal(0, 1, n), 5, 100).round(1)
        batt_v = (48 + soc / 100 * 6 + rng.normal(0, 0.1, n)).round(2)
        batt_i = ((solar - 1500) / batt_v + rng.normal(0, 1, n)).round(2)

        for p in (1, 2, 3):
            on = grid_online()
            v = 230 + rng.normal(0, 6, n)
            v[rng.random(n) < 0.01] -= 50              # occasional dips below 190 V
            cols[f"Grid Input Voltage - L{p}"] = (v * on).round(1)
            f = 50 + rng.normal(0, 0.15, n)
            cols[f"Grid Input Frequency - L{p}"] = (f * on).round(2)
            cols[f"Grid Input Current - L{p}"] = (rng.uniform(0, 8, n) * on).round(2)
            cols[f"Studer Grid Status - L{p}"] = on.astype(int)
            cols[f"Studer Output Frequency - L{p}"] = (50 + rng.normal(0, 0.05, n)).round(2)
            load = 600 + 400 * rng.random(n)
            cols[f"Apparent Power Output - L{p}"] = load.round(0)
            cols[f"Apparent Power Output w/ External - L{p}"] = (load * 1.05).round(0)
            cols[f"Power Output - L{p}-{p}"] = (load * 0.95).round(0)
            cols[f"Battery Voltage - L{p}"] = batt_v
            cols[f"Battery Voltage - L{p}-{p}"] = batt_v
            cols[f"Battery Current - L{p}-{p}"] = (batt_i / 3).round(2)
            cols[f"Studer Grid Net Export/Import - L{p}-{p}"] = ((solar / 3 - load) * on).round(0)
            cols[f"Studer Temperature - L{p}-{p}"] = (32 + 6 * sun + rng.normal(0, 0.5, n)).round(1)
            cols[f"XT-Phase - L{p}"] = np.full(n, p)
            cols[f"XT-Mode - L{p}"] = np.where(on > 0, 1, 2)
            for k in ("XT-RME", "XT-AUX1", "XT-AUX2"):
                cols[f"{k} - L{p}"] = np.zeros(n, dtype=int)

        cols["Battery Voltage"] = batt_v
        cols["Battery Current"] = batt_i
        cols["Battery State of Charge"] = soc
        cols["Battery Internal Temperature"] = (30 + 4 * sun + rng.normal(0, 0.3, n)).round(1)
        cols["Solar Power"] = solar

        rows = []
        for i in range(n):
            vals = [ts[i].strftime("%d.%m.%Y %H:%M")]
            for name in studer_names[1:]:
                vals.append(str(cols[name][i]) if name in cols else "0")
            vals += ["", ""]  # the 2 trailing columns the reader drops (77 total)
            rows.append(",".join(vals))
        header = (
            "DUMMY DATA - generated by scripts/generate_dummy_data.py\n"
            f"Studer export {day:%d.%m.%Y}\n"
            + ",".join(studer_names) + ",,\n"
        )
        write(os.path.join(folder, f"{day:%Y-%m-%d}.csv"), header + "\n".join(rows) + "\n", force)


# ---------------------------------------------------------------------------
# Enphase gateway (15-min) and panels (daily)
# ---------------------------------------------------------------------------
def make_enphase(start, days, rng, out, force):
    ts = pd.date_range(start, periods=days * 96, freq="15min")
    h = ts.hour + ts.minute / 60.0
    sun = daylight(h)
    produced = (900 * sun * rng.uniform(0.6, 1.0, len(ts))).round(0)
    consumed = (200 + 150 * rng.random(len(ts)) + 150 * ((h > 18) & (h < 23))).round(0)
    net = produced - consumed
    gw = pd.DataFrame({
        "Date/Time": ts.strftime("%m/%d/%Y %H:%M"),
        "Energy Produced (Wh)": produced,
        "Energy Consumed (Wh)": consumed,
        "Exported to Grid (Wh)": np.clip(net, 0, None),
        "Imported from Grid (Wh)": np.clip(-net, 0, None),
    })
    write(os.path.join(out, "enphase", "15mins_Oct_2024_Aug_2025.csv"), gw, force)

    dates = pd.date_range(start, periods=days, freq="D")
    panels = {}
    serial = 122216033700
    for group, count in PANEL_GROUPS.items():
        for _ in range(count):
            serial += 1
            panels[f"{serial}_{group}"] = (rng.uniform(800, 1500, days)).round(0).astype(int)
    df = pd.DataFrame(panels)
    df.insert(0, "Total", df.sum(axis=1))
    df.insert(0, "Day", dates.day)
    df.insert(0, "Month", dates.month)
    df.insert(0, "Year", dates.year)
    write(os.path.join(out, "enphase", "enphase_daily_Feb23_Sep24_module.csv"), df, force)


# ---------------------------------------------------------------------------
# Open Weather (hourly, OpenWeather history export columns)
# ---------------------------------------------------------------------------
def make_open_weather(start, days, rng, out, force):
    ts = pd.date_range(start, periods=days * 24, freq="h")
    n = len(ts)
    h = ts.hour.values
    temp = 27 + 4 * np.sin(np.pi * (h - 9) / 12) + rng.normal(0, 0.5, n)
    hum = np.clip(75 - 15 * np.sin(np.pi * (h - 9) / 12) + rng.normal(0, 3, n), 30, 100)
    clouds = rng.integers(0, 101, n)
    rain = np.where(rng.random(n) < 0.1, rng.uniform(0.2, 5, n), np.nan)
    conditions = np.where(~np.isnan(rain), "Rain", np.where(clouds > 50, "Clouds", "Clear"))
    ids = {"Rain": 500, "Clouds": 803, "Clear": 800}
    desc = {"Rain": "light rain", "Clouds": "broken clouds", "Clear": "sky is clear"}
    icon = {"Rain": "10d", "Clouds": "04d", "Clear": "01d"}
    df = pd.DataFrame({
        "dt": epoch(ts, "1s"),
        "dt_iso": ts.strftime("%Y-%m-%d %H:%M:%S +0000 UTC"),
        "timezone": 19800,
        "city_name": "FormulaHouse",
        "lat": 13.0,
        "lon": 80.2,
        "temp": temp.round(2),
        "visibility": rng.choice([6000, 8000, 10000], n),
        "dew_point": (temp - (100 - hum) / 5).round(2),
        "feels_like": (temp + 2).round(2),
        "temp_min": (temp - 1).round(2),
        "temp_max": (temp + 1).round(2),
        "pressure": rng.integers(1005, 1015, n),
        "sea_level": np.nan,
        "grnd_level": np.nan,
        "humidity": hum.round(0).astype(int),
        "wind_speed": rng.uniform(0.5, 6, n).round(2),
        "wind_deg": rng.integers(0, 360, n),
        "wind_gust": np.nan,
        "rain_1h": rain.round(2),
        "rain_3h": np.nan,
        "snow_1h": np.nan,
        "snow_3h": np.nan,
        "clouds_all": clouds,
        "weather_id": [ids[c] for c in conditions],
        "weather_main": conditions,
        "weather_description": [desc[c] for c in conditions],
        "weather_icon": [icon[c] for c in conditions],
    })
    write(os.path.join(out, "weather", "open_weather", "FormulaHouse-dummy.csv"), df, force)


# ---------------------------------------------------------------------------
# Kaatru IoT weather station (5-min, srvtime in ms + value.* sensor columns)
# ---------------------------------------------------------------------------
def make_kaatru(start, days, rng, out, force):
    ts = pd.date_range(start, periods=days * 288, freq="5min")
    n = len(ts)
    h = ts.hour + ts.minute / 60.0
    sun = daylight(h)
    temp = 27 + 4 * np.sin(np.pi * (h - 9) / 12) + rng.normal(0, 0.3, n)
    rh = np.clip(75 - 15 * np.sin(np.pi * (h - 9) / 12) + rng.normal(0, 2, n), 30, 100)
    pm25 = np.clip(35 + 15 * np.sin(np.pi * (h - 6) / 12) + rng.normal(0, 5, n), 2, None)
    df = pd.DataFrame({
        "srvtime": epoch(ts, "1ms"),
        "value.lat": 13.0, "value.lon": 80.2, "value.alt": 10.0,
        "value.sog": 0.0, "value.cog": 0.0, "value.hdop": rng.uniform(0.8, 1.5, n).round(2),
        "value.ax": rng.normal(0, 0.01, n).round(4), "value.ay": rng.normal(0, 0.01, n).round(4),
        "value.az": (1 + rng.normal(0, 0.01, n)).round(4),
        "value.gx": rng.normal(0, 0.1, n).round(3), "value.gy": rng.normal(0, 0.1, n).round(3),
        "value.gz": rng.normal(0, 0.1, n).round(3),
        "value.accTemp": (temp + 5).round(2),
        "value.pIDar": np.arange(n), "value.aUT": np.arange(n) * 300,
        "value.temp": temp.round(2), "value.rh": rh.round(1),
        "value.wSpeed": rng.uniform(0, 5, n).round(2),
        "value.rain": np.where(rng.random(n) < 0.03, rng.uniform(0.1, 2, n), 0).round(2),
        "value.sPM1": (pm25 * 0.7).round(1), "value.sPM2": pm25.round(1),
        "value.sPM4": (pm25 * 1.15).round(1), "value.sPM10": (pm25 * 1.3).round(1),
        "value.sNPMp5": (pm25 * 6).round(1), "value.sNPM1": (pm25 * 7).round(1),
        "value.sNPM2": (pm25 * 7.2).round(1), "value.sNPM4": (pm25 * 7.3).round(1),
        "value.sNPM10": (pm25 * 7.4).round(1),
        "value.sTPS": rng.uniform(0.4, 0.8, n).round(3),
        "value.sTemp": (temp + 1).round(2), "value.sRh": (rh - 3).round(1),
        "value.sVocI": rng.integers(80, 160, n), "value.sNoxI": rng.integers(1, 5, n),
        "value.aTd0": (60000 * sun).round(0), "value.aTd1": (30000 * sun).round(0),
        "value.aTd2": (8 * sun).round(2),
        "value.a12V": (12 + rng.normal(0, 0.05, n)).round(2),
        "value.aFanTacho": rng.integers(2800, 3200, n),
        "value.pidState": 1, "value.BuzzerState": 0, "value.setpoint": 3000,
        "value.FanPWM": rng.integers(100, 200, n), "value.minRpm": 2000, "value.maxRpm": 4000,
    })
    write(os.path.join(out, "weather", "kaatru", "kaatru_dummy.csv"), df, force)


def main():
    parser = argparse.ArgumentParser(description="Generate dummy CIRCA source files")
    parser.add_argument("--start", default="2024-10-01", help="First day (YYYY-MM-DD)")
    parser.add_argument("--days", type=int, default=7, help="Number of days")
    parser.add_argument("--out", default=os.path.join(ROOT, "data", "sample"))
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--force", action="store_true", help="Overwrite existing files")
    args = parser.parse_args()

    start = pd.Timestamp(args.start)
    rng = np.random.default_rng(args.seed)
    print(f"Generating {args.days} days of DUMMY data from {start:%Y-%m-%d} into {args.out}")
    make_studer(start, args.days, rng, args.out, args.force)
    make_enphase(start, args.days, rng, args.out, args.force)
    make_open_weather(start, args.days, rng, args.out, args.force)
    make_kaatru(start, args.days, rng, args.out, args.force)
    print("Done. Next: python scripts/run_pipeline.py --from-schema")


if __name__ == "__main__":
    main()
