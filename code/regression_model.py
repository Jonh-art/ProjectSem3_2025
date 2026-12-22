"""regression_model.py - 12-hour-ahead forecast with linear regression.

Method
------
The regressor predicts the *change* of the soil moisture over the next
12 hours from lagged levels, lagged differences, the soil temperature and a
diurnal encoding.  Predicting the increment instead of the absolute level keeps
the forecast anchored on the last measurement, which matters for a slowly
drying signal.

Evaluation
----------
Rolling-origin (walk-forward) validation: the model is re-fitted every 24 hours
on all data available at that moment and then predicts the following 24 hours.
This mirrors how the model would be used on the Raspberry Pi, and it avoids
training once on the steep part of the dry-down and testing on the flat tail,
where a fixed model would systematically over-predict the drying rate.

Reference: the persistence forecast (last measured value), the standard
baseline for short-horizon sensor prediction.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

import config as cfg
from preprocessing import build_tabular

cfg.use_plot_style()

# Deliberately kept small: the lagged levels are exact linear combinations of
# the current level and the differences (delta_k = level_now - level_lag_k), so
# keeping both would make the design matrix singular.
FEATURES = [
    "moisture_now",
    "delta_1", "delta_3", "delta_6", "delta_12", "delta_24",
    "temp_now", "temp_lag_12", "hour_sin", "hour_cos",
]


def metrics(y_true, y_pred, baseline=None) -> dict:
    out = {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 3),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 3),
        "r2": round(float(r2_score(y_true, y_pred)), 3),
    }
    if baseline is not None:
        mse_model = mean_squared_error(y_true, y_pred)
        mse_base = mean_squared_error(y_true, baseline)
        out["skill_vs_persistence_pct"] = round(float((1 - mse_model / mse_base) * 100), 1)
    return out


def walk_forward(table: pd.DataFrame, frame: pd.DataFrame, horizon: int = cfg.HORIZON):
    """Re-fit every RETRAIN_EVERY_H hours over the last TEST_RATIO of the data."""
    n = len(frame)
    test_start = int(n * (1 - cfg.TEST_RATIO))

    predictions, measured, anchors = [], [], []
    for origin in range(test_start, n - horizon, cfg.RETRAIN_EVERY_H):
        train_rows = table[table["origin_index"] + horizon < origin]
        test_rows = table[(table["origin_index"] >= origin) &
                          (table["origin_index"] < origin + cfg.RETRAIN_EVERY_H)]
        if len(test_rows) == 0 or len(train_rows) < 100:
            continue

        model = LinearRegression().fit(train_rows[FEATURES], train_rows["target_delta"])
        pred = test_rows["moisture_now"].to_numpy() + model.predict(test_rows[FEATURES])

        predictions.append(pred)
        measured.append(test_rows["target_level"].to_numpy())
        anchors.append(test_rows["origin_index"].to_numpy())

    return (np.concatenate(predictions), np.concatenate(measured),
            np.concatenate(anchors))


def run(frame: pd.DataFrame):
    table = build_tabular(frame)
    predicted, measured, anchors = walk_forward(table, frame)

    baseline = frame[f"{cfg.MOISTURE}_clean"].to_numpy()[anchors]
    timestamps = frame["timestamp"].iloc[anchors + cfg.HORIZON].to_numpy()

    horizon = cfg.HORIZON
    test_start = int(len(frame) * (1 - cfg.TEST_RATIO))
    full_train = table[table["origin_index"] + horizon < test_start]
    coef_model = LinearRegression().fit(full_train[FEATURES], full_train["target_delta"])

    result = {
        "model": metrics(measured, predicted, baseline),
        "persistence": metrics(measured, baseline),
        "n_test": int(len(measured)),
        "n_refits": int(len(measured) // cfg.RETRAIN_EVERY_H),
        "train_r2": round(float(coef_model.score(full_train[FEATURES],
                                                 full_train["target_delta"])), 3),
        "coefficients": {name: round(float(c), 4)
                         for name, c in zip(FEATURES, coef_model.coef_)},
        "intercept": round(float(coef_model.intercept_), 4),
    }

    plot_result(timestamps, measured, predicted, baseline, result)
    save_predictions(timestamps, measured, predicted, baseline)
    return result


def plot_result(timestamps, y_true, y_pred, y_base, result, path=None) -> str:
    path = path or cfg.FIG_DIR / "fig4_regression.png"
    order = np.argsort(timestamps)
    timestamps, y_true = timestamps[order], y_true[order]
    y_pred, y_base = y_pred[order], y_base[order]

    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.9),
                             gridspec_kw={"width_ratios": [2.2, 1]})

    axes[0].plot(timestamps, y_true, color="0.15", lw=1.6, label="Measured")
    axes[0].plot(timestamps, y_base, color="0.6", lw=1.0, ls=":",
                 label="Persistence baseline")
    axes[0].plot(timestamps, y_pred, color="#1f6fb4", lw=1.3,
                 label="Linear regression")
    axes[0].set_title("12-hour forecast, linear regression (walk-forward test)")
    axes[0].set_ylabel("Soil moisture (%)")
    axes[0].tick_params(axis="x", rotation=30)
    axes[0].legend(loc="best")

    axes[1].scatter(y_true, y_pred, s=9, color="#1f6fb4", alpha=0.75)
    limits = [min(y_true.min(), y_pred.min()) - 0.15,
              max(y_true.max(), y_pred.max()) + 0.15]
    axes[1].plot(limits, limits, color="0.45", lw=0.8, ls="--")
    axes[1].set_xlim(limits)
    axes[1].set_ylim(limits)
    axes[1].set_xlabel("Measured (%)")
    axes[1].set_ylabel("Predicted (%)")
    axes[1].set_title(f"R² = {result['model']['r2']:.3f}")

    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def save_predictions(timestamps, y_true, y_pred, y_base) -> str:
    path = cfg.OUT_DIR / "regression_predictions.csv"
    order = np.argsort(timestamps)
    pd.DataFrame({
        "timestamp": pd.to_datetime(timestamps[order]),
        "measured_pct": np.round(y_true[order], 3),
        "regression_pct": np.round(y_pred[order], 3),
        "persistence_pct": np.round(y_base[order], 3),
    }).to_csv(path, index=False)
    return str(path)


def horizon_sweep(frame: pd.DataFrame, horizons=(1, 3, 6, 12, 24, 48)) -> dict:
    """Same walk-forward protocol for several forecast horizons."""
    sweep = {}
    for horizon in horizons:
        table = build_tabular(frame, horizon=horizon)
        predicted, measured, anchors = walk_forward(table, frame, horizon)
        baseline = frame[f"{cfg.MOISTURE}_clean"].to_numpy()[anchors]
        sweep[str(horizon)] = {"model": metrics(measured, predicted, baseline),
                               "persistence": metrics(measured, baseline)}
    plot_horizon_sweep(sweep)
    return sweep


def plot_horizon_sweep(sweep: dict, path=None) -> str:
    path = path or cfg.FIG_DIR / "fig8_horizon.png"
    horizons = [int(h) for h in sweep]
    model_mae = [sweep[str(h)]["model"]["mae"] for h in horizons]
    base_mae = [sweep[str(h)]["persistence"]["mae"] for h in horizons]

    fig, ax = plt.subplots(figsize=(3.6, 2.6))
    ax.plot(horizons, base_mae, "o--", color="0.5", lw=1.0, ms=4,
            label="Persistence")
    ax.plot(horizons, model_mae, "o-", color="#1f6fb4", lw=1.4, ms=4,
            label="Linear regression")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(horizons)
    ax.set_xticklabels([str(h) for h in horizons])
    ax.set_xlabel("Forecast horizon (h)")
    ax.set_ylabel("MAE (percentage points)")
    ax.set_title("Error against horizon")
    ax.legend(loc="upper left", fontsize=7)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def main() -> None:
    from preprocessing import load_series, denoise

    frame = denoise(load_series())
    result = run(frame)
    (cfg.OUT_DIR / "regression_metrics.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
