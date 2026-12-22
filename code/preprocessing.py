"""preprocessing.py - cleaning, denoising and normalisation.

Steps
-----
1. load the analysis series and repair isolated gaps (linear interpolation,
   short gaps only, then forward/backward fill at the edges);
2. denoise with a centred median filter (spike removal) followed by a centred
   moving average (high-frequency smoothing);
3. scale both channels to [0, 1] with min-max normalisation fitted on the
   training split only, so that the test data are never seen by the scaler.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as cfg


# ---------------------------------------------------------------- loading
def load_series(path=None) -> pd.DataFrame:
    path = path or cfg.SERIES_FILE
    frame = pd.read_csv(path, parse_dates=["timestamp"])
    frame = frame.sort_values("timestamp").reset_index(drop=True)
    for column in (cfg.MOISTURE, cfg.TEMP):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    # short gaps only: 3 h = about 4 % of a 30-day series
    frame[cfg.MOISTURE] = frame[cfg.MOISTURE].interpolate(limit=3, limit_direction="both")
    frame[cfg.TEMP] = frame[cfg.TEMP].interpolate(limit=3, limit_direction="both")
    return frame


# ---------------------------------------------------------------- denoising
def median_filter(values, kernel: int = cfg.MEDIAN_KERNEL) -> pd.Series:
    """Centred median filter; removes single-sample spikes."""
    series = pd.Series(values, dtype="float64")
    return series.rolling(kernel, center=True, min_periods=1).median()


def moving_average(values, window: int = cfg.MA_WINDOW) -> pd.Series:
    """Centred moving average; smooths the remaining high-frequency noise."""
    series = pd.Series(values, dtype="float64")
    return series.rolling(window, center=True, min_periods=1).mean()


def denoise(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with median-filtered and smoothed channels."""
    out = frame.copy()
    for column in (cfg.MOISTURE, cfg.TEMP):
        med = median_filter(out[column])
        out[f"{column}_median"] = med
        out[f"{column}_clean"] = moving_average(med)
    return out


# ---------------------------------------------------------------- normalisation
def minmax_params(values) -> tuple[float, float]:
    array = np.asarray(values, dtype="float64")
    return float(np.nanmin(array)), float(np.nanmax(array))


def minmax_scale(values, low: float, high: float):
    array = np.asarray(values, dtype="float64")
    span = high - low if high > low else 1.0
    return (array - low) / span


def denormalise(values, low: float, high: float):
    return np.asarray(values, dtype="float64") * (high - low) + low


def normalise(frame: pd.DataFrame, train_end: int) -> tuple[pd.DataFrame, dict]:
    """Add *_norm columns using min-max parameters of the training part."""
    out = frame.copy()
    params = {}
    for column in (cfg.MOISTURE, cfg.TEMP):
        low, high = minmax_params(out[f"{column}_clean"].iloc[:train_end])
        out[f"{column}_norm"] = minmax_scale(out[f"{column}_clean"], low, high)
        params[column] = {"min": round(low, 4), "max": round(high, 4)}
    return out, params


# ---------------------------------------------------------------- datasets
def build_sequences(frame: pd.DataFrame, seq_len: int = cfg.SEQ_LEN,
                    horizon: int = cfg.HORIZON):
    """LSTM tensors: X (n, seq_len, 2), y (n,) of the moisture at t+horizon."""
    moisture = frame[f"{cfg.MOISTURE}_norm"].to_numpy()
    temperature = frame[f"{cfg.TEMP}_norm"].to_numpy()
    features = np.column_stack([moisture, temperature])

    xs, ys, anchors = [], [], []
    for i in range(seq_len - 1, len(frame) - horizon):
        xs.append(features[i - seq_len + 1:i + 1])
        ys.append(moisture[i + horizon])
        anchors.append(i)
    return np.asarray(xs, dtype="float32"), np.asarray(ys, dtype="float32"), np.asarray(anchors)


def build_tabular(frame: pd.DataFrame, horizon: int = cfg.HORIZON) -> pd.DataFrame:
    """Lag and difference features for the linear regression baseline.

    The model predicts the *change* of the moisture over the horizon instead of
    its absolute value.  A slowly drying signal is dominated by its current
    level, and predicting the increment keeps the regression close to the
    persistence baseline while still allowing it to learn the drying rate.
    """
    data = pd.DataFrame(index=frame.index)
    data["origin_index"] = np.arange(len(frame))
    moisture = frame[f"{cfg.MOISTURE}_clean"].astype("float64")
    temperature = frame[f"{cfg.TEMP}_clean"].astype("float64")

    data["moisture_now"] = moisture
    for lag in (1, 3, 6, 12, 24):
        data[f"moisture_lag_{lag}"] = moisture.shift(lag)
        data[f"delta_{lag}"] = moisture - moisture.shift(lag)

    data["temp_now"] = temperature
    data["temp_lag_12"] = temperature.shift(12)

    hours = frame["timestamp"].dt.hour
    data["hour_sin"] = np.sin(2 * np.pi * hours / 24.0)
    data["hour_cos"] = np.cos(2 * np.pi * hours / 24.0)

    data["target_level"] = moisture.shift(-horizon)
    data["target_delta"] = data["target_level"] - moisture
    return data.dropna().reset_index(drop=True)


if __name__ == "__main__":
    frame = load_series()
    clean = denoise(frame)
    train_end = int(len(frame) * cfg.TRAIN_RATIO)
    clean, params = normalise(clean, train_end)
    print(clean.head())
    print("normalisation parameters:", params)
