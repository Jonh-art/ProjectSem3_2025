"""analysis.py - descriptive statistics and visualisation.

Produces
--------
figures/fig1_raw_vs_clean.png   raw signal, median filter and moving average
figures/fig2_normalized.png     min-max normalised series with train/test split
figures/fig3_analysis.png       distributions, correlation and diurnal pattern
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

import config as cfg

cfg.use_plot_style()

MOIST_COLOR = "#1f6fb4"
TEMP_COLOR = "#c8553d"


# ---------------------------------------------------------------- statistics
def descriptive(values) -> dict:
    series = pd.Series(values).dropna()
    return {
        "n": int(series.size),
        "mean": round(float(series.mean()), 3),
        "std": round(float(series.std(ddof=1)), 3),
        "min": round(float(series.min()), 3),
        "q1": round(float(series.quantile(0.25)), 3),
        "median": round(float(series.median()), 3),
        "q3": round(float(series.quantile(0.75)), 3),
        "max": round(float(series.max()), 3),
        "iqr": round(float(series.quantile(0.75) - series.quantile(0.25)), 3),
        "cv_pct": round(float(series.std(ddof=1) / series.mean() * 100), 2),
        "skew": round(float(stats.skew(series)), 3),
    }


def summarise(frame: pd.DataFrame) -> dict:
    """All numbers quoted in Section 5 of the report."""
    hours = np.arange(len(frame))
    slope_moist = np.polyfit(hours, frame[cfg.MOISTURE], 1)[0] * 24     # %/day
    slope_temp = np.polyfit(hours, frame[cfg.TEMP], 1)[0] * 24          # C/day

    pearson = stats.pearsonr(frame[cfg.MOISTURE], frame[cfg.TEMP])
    spearman = stats.spearmanr(frame[cfg.MOISTURE], frame[cfg.TEMP])

    daily = frame.assign(day=frame["timestamp"].dt.date)
    diurnal = (daily.groupby("day")[cfg.TEMP].agg(lambda s: s.max() - s.min()))

    return {
        "moisture": descriptive(frame[cfg.MOISTURE]),
        "temperature": descriptive(frame[cfg.TEMP]),
        "moisture_start": round(float(frame[cfg.MOISTURE].iloc[0]), 2),
        "moisture_end": round(float(frame[cfg.MOISTURE].iloc[-1]), 2),
        "moisture_drop": round(float(frame[cfg.MOISTURE].iloc[0]
                                     - frame[cfg.MOISTURE].iloc[-1]), 2),
        "moisture_drop_pct": round(float((frame[cfg.MOISTURE].iloc[0]
                                          - frame[cfg.MOISTURE].iloc[-1])
                                         / frame[cfg.MOISTURE].iloc[0] * 100), 1),
        "moisture_slope_per_day": round(float(slope_moist), 3),
        "temperature_slope_per_day": round(float(slope_temp), 3),
        "pearson_r": round(float(pearson[0]), 3),
        "pearson_p": float(f"{pearson[1]:.3g}"),
        "spearman_rho": round(float(spearman[0]), 3),
        "mean_diurnal_temp_range": round(float(diurnal.mean()), 2),
        "max_diurnal_temp_range": round(float(diurnal.max()), 2),
    }


# ---------------------------------------------------------------- figures
def plot_raw_vs_clean(frame: pd.DataFrame, path=None) -> str:
    path = path or cfg.FIG_DIR / "fig1_raw_vs_clean.png"
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 5.0), sharex=True)

    for ax, column, label, colour in (
            (axes[0], cfg.MOISTURE, "Soil moisture (%)", MOIST_COLOR),
            (axes[1], cfg.TEMP, "Soil temperature (°C)", TEMP_COLOR)):
        ax.plot(frame["timestamp"], frame[column], color="0.75", lw=0.8,
                label="Raw sensor reading")
        ax.plot(frame["timestamp"], frame[f"{column}_median"], color=colour,
                lw=0.9, alpha=0.55, label="Median filter (k = 5)")
        ax.plot(frame["timestamp"], frame[f"{column}_clean"], color=colour,
                lw=1.4, label="Median + moving average (w = 6)")
        ax.set_ylabel(label)
        ax.legend(loc="best")

    axes[0].set_title("Denoising of the two sensor channels (station CAF308, "
                      "19 May - 17 Jun 2015)")
    axes[1].set_xlabel("Date")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def plot_normalized(frame: pd.DataFrame, train_end: int, path=None) -> str:
    path = path or cfg.FIG_DIR / "fig2_normalized.png"
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True)

    for ax, column, label, colour in (
            (axes[0], cfg.MOISTURE, "Soil moisture (0-1)", MOIST_COLOR),
            (axes[1], cfg.TEMP, "Soil temperature (0-1)", TEMP_COLOR)):
        ax.plot(frame["timestamp"], frame[f"{column}_norm"], color=colour, lw=1.2)
        ax.axvspan(frame["timestamp"].iloc[train_end], frame["timestamp"].iloc[-1],
                   color="0.85", alpha=0.6, label="Test period")
        ax.set_ylabel(label)
        ax.set_ylim(-0.05, 1.05)
        ax.legend(loc="best")

    axes[0].set_title("Min-max normalised series (parameters fitted on the training period)")
    axes[1].set_xlabel("Date")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def plot_analysis(frame: pd.DataFrame, stats_dict: dict, path=None) -> str:
    path = path or cfg.FIG_DIR / "fig3_analysis.png"
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.6))

    axes[0].hist(frame[cfg.MOISTURE], bins=24, color=MOIST_COLOR, alpha=0.85)
    axes[0].set_title("Soil moisture distribution")
    axes[0].set_xlabel("Volumetric water content (%)")
    axes[0].set_ylabel("Hours")

    axes[1].hist(frame[cfg.TEMP], bins=24, color=TEMP_COLOR, alpha=0.85)
    axes[1].set_title("Soil temperature distribution")
    axes[1].set_xlabel("Temperature (°C)")

    axes[2].scatter(frame[cfg.TEMP], frame[cfg.MOISTURE], s=6,
                    color="0.35", alpha=0.5)
    slope, intercept = np.polyfit(frame[cfg.TEMP], frame[cfg.MOISTURE], 1)
    xs = np.linspace(frame[cfg.TEMP].min(), frame[cfg.TEMP].max(), 50)
    axes[2].plot(xs, slope * xs + intercept, color="black", lw=1.2)
    axes[2].set_title("Moisture vs temperature")
    axes[2].set_xlabel("Temperature (°C)")
    axes[2].set_ylabel("Moisture (%)")
    axes[2].text(0.04, 0.06, f"r = {stats_dict['pearson_r']:.2f}",
                 transform=axes[2].transAxes)

    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def save_stats(stats_dict: dict, path=None) -> str:
    path = path or cfg.OUT_DIR / "descriptive_stats.json"
    path.write_text(json.dumps(stats_dict, indent=2), encoding="utf-8")
    return str(path)


def main() -> None:
    from preprocessing import load_series, denoise, normalise

    frame = load_series()
    clean = denoise(frame)
    train_end = int(len(clean) * cfg.TRAIN_RATIO)
    clean, params = normalise(clean, train_end)

    stats_dict = summarise(frame)
    stats_dict["normalisation"] = params

    print(plot_raw_vs_clean(clean))
    print(plot_normalized(clean, train_end))
    print(plot_analysis(clean, stats_dict))
    print(save_stats(stats_dict))
    print(json.dumps({k: v for k, v in stats_dict.items()
                      if k != "normalisation"}, indent=2))


if __name__ == "__main__":
    main()
