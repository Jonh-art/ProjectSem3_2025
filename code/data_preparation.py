"""data_preparation.py - build the analysis series from the public dataset.

Source
------
Field-scale soil sensor network of the Department of Crop and Soil Sciences,
Washington State University (Caley Gasch and David Brown), distributed as the
Kaggle dataset "Soil Moisture data from field scale sensor network" (CC0).
Every station file contains hourly volumetric water content (VW) and soil
temperature (T) at 30, 60, 90, 120 and 150 cm from 2007 to 2016.

The project uses station CAF308 and a 30-day window of the 2015 dry-down
(19 May - 17 Jun 2015, 720 hourly records).  The two channels correspond to
the two channels of the device described in Part 2: soil moisture (the
"humidity" of the plant pot) and temperature.
"""
from __future__ import annotations

import pandas as pd

import config as cfg


def load_station_window(station: str = cfg.STATION,
                        start: str = cfg.WINDOW_START,
                        end: str = cfg.WINDOW_END) -> pd.DataFrame:
    """Extract one clean hourly window from the raw station file."""
    raw = pd.read_csv(cfg.RAW_SITE_FILE, sep="\t", na_values="NA")
    raw = raw[raw["Location"] == station].copy()

    raw["timestamp"] = pd.to_datetime(raw["Date"] + " " + raw["Time"].astype(str),
                                      format="%m/%d/%Y %H:%M", errors="coerce")
    raw = raw.dropna(subset=["timestamp"]).set_index("timestamp").sort_index()

    hourly = (raw[["VW_30cm", "T_30cm"]]
              .apply(pd.to_numeric, errors="coerce")
              .resample("h").mean())

    window = hourly.loc[start:end]
    frame = pd.DataFrame({
        "timestamp": window.index,
        cfg.MOISTURE: (window["VW_30cm"] * 100.0).round(3),   # m3/m3 -> %
        cfg.TEMP: window["T_30cm"].round(2),
    })
    return frame.reset_index(drop=True)


def quality_report(frame: pd.DataFrame) -> dict:
    """Basic completeness information used in the report."""
    span_h = (pd.to_datetime(frame["timestamp"].iloc[-1])
              - pd.to_datetime(frame["timestamp"].iloc[0])).total_seconds() / 3600 + 1
    return {
        "station": cfg.STATION,
        "start": str(frame["timestamp"].iloc[0]),
        "end": str(frame["timestamp"].iloc[-1]),
        "records": int(len(frame)),
        "expected_hourly_records": int(span_h),
        "missing_moisture": int(frame[cfg.MOISTURE].isna().sum()),
        "missing_temperature": int(frame[cfg.TEMP].isna().sum()),
        "sampling_interval_h": 1,
        "days_without_irrigation": round(len(frame) / 24.0, 1),
    }


def main() -> None:
    frame = load_station_window()
    cfg.SERIES_FILE.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(cfg.SERIES_FILE, index=False,
                 date_format="%Y-%m-%d %H:%M:%S")
    print(quality_report(frame))
    print(f"written: {cfg.SERIES_FILE}  ({len(frame)} rows)")


if __name__ == "__main__":
    main()
