"""project_management.py - Scrum artefacts of the single two-week sprint.

It writes
    outputs/sprint_backlog.csv   the sprint backlog with estimates
    outputs/burndown.csv         estimated and actual remaining work per day
    figures/fig6_burndown.png    burndown chart (estimated vs actual)
    figures/fig7_architecture.png system architecture of the device

The numbers below are the plan and the recorded progress of the sprint
(07 Dec 2026 - 20 Dec 2026).  Adjust the ACTUAL list if your own sprint
followed a different rhythm.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

import config as cfg

cfg.use_plot_style()

SPRINT_START = "2026-12-07"
SPRINT_DAYS = 14

# id, user story, task, estimate hours, status
SPRINT_BACKLOG = [
    ("T-01", "US-01", "Collect Raspberry Pi 4, capacitive probe, ADS1115, DHT22 and plant", 2, "Done"),
    ("T-02", "US-01", "Wire probe to ADS1115 and ADS1115/DHT22 to the Pi GPIO header", 3, "Done"),
    ("T-03", "US-01", "Calibrate the probe in air and in water, fix ADC_DRY / ADC_WET", 2, "Done"),
    ("T-04", "US-02", "Write sensor_logger.py (ADC read, DHT22 retry, CSV append)", 5, "Done"),
    ("T-05", "US-02", "Deploy the cron entry and verify 30-minute sampling for 48 h", 2, "Done"),
    ("T-06", "US-03", "Download the public CAF dataset and extract the CAF308 window", 2, "Done"),
    ("T-07", "US-03", "Data quality checks: gaps, duplicates, out-of-range values", 2, "Done"),
    ("T-08", "US-03", "Implement median filter and moving average denoising", 4, "Done"),
    ("T-09", "US-03", "Implement min-max normalisation fitted on the training part", 2, "Done"),
    ("T-10", "US-04", "Descriptive statistics script (mean, std, min, max, IQR)", 3, "Done"),
    ("T-11", "US-04", "Time-series, distribution and correlation figures", 3, "Done"),
    ("T-12", "US-05", "Linear regression baseline with 12-hour horizon", 4, "Done"),
    ("T-13", "US-06", "LSTM model, training loop and early stopping", 8, "Done"),
    ("T-14", "US-06", "Evaluation, comparison table and error analysis", 4, "Done"),
    ("T-15", "US-07", "Write the report and the code appendix", 8, "Done"),
    ("T-16", "US-07", "Build the slide deck and record the video", 6, "Done"),
    ("T-17", "US-08", "Git repository, commits and remote push to GitHub", 2, "Done"),
]

# hours actually completed at the end of each sprint day (14 values)
ACTUAL_DONE_PER_DAY = [2, 3, 3, 4, 2, 4, 4, 3, 4, 3, 5, 7, 8, 10]


def sprint_frame() -> pd.DataFrame:
    return pd.DataFrame(SPRINT_BACKLOG,
                        columns=["task_id", "user_story", "task",
                                 "estimate_h", "status"])


def burndown_frame() -> pd.DataFrame:
    total = sum(item[3] for item in SPRINT_BACKLOG)
    days = np.arange(0, SPRINT_DAYS + 1)
    ideal = total - total * days / SPRINT_DAYS

    actual = [total]
    remaining = total
    for done in ACTUAL_DONE_PER_DAY:
        remaining = max(0, remaining - done)
        actual.append(remaining)

    dates = pd.date_range(SPRINT_START, periods=SPRINT_DAYS + 1, freq="D")
    return pd.DataFrame({
        "day": days,
        "date": dates.strftime("%Y-%m-%d"),
        "ideal_remaining_h": np.round(ideal, 1),
        "actual_remaining_h": actual,
    })


def plot_burndown(frame: pd.DataFrame, path=None) -> str:
    path = path or cfg.FIG_DIR / "fig6_burndown.png"
    total = frame["ideal_remaining_h"].iloc[0]

    fig, ax = plt.subplots(figsize=(6.6, 3.3))
    ax.plot(frame["day"], frame["ideal_remaining_h"], color="0.45", lw=1.4,
            ls="--", label="Estimated (ideal) remaining work")
    ax.plot(frame["day"], frame["actual_remaining_h"], color="#1f6fb4",
            lw=1.8, marker="o", ms=3.5, label="Actual remaining work")
    ax.fill_between(frame["day"], frame["actual_remaining_h"],
                    frame["ideal_remaining_h"], color="#1f6fb4", alpha=0.08)

    ax.set_xlabel("Sprint day (07 Dec - 20 Dec 2026)")
    ax.set_ylabel("Remaining work (hours)")
    ax.set_title(f"Sprint burndown chart, total scope {int(total)} hours")
    ax.set_xlim(0, SPRINT_DAYS)
    ax.set_ylim(0, total * 1.05)
    ax.legend(loc="best")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def plot_architecture(path=None) -> str:
    path = path or cfg.FIG_DIR / "fig7_architecture.png"
    fig, ax = plt.subplots(figsize=(7.4, 3.0))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.2)
    ax.axis("off")

    def box(x, y, w, h, text, colour):
        patch = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.12",
                               linewidth=0.9, edgecolor="#3a3a3a", facecolor=colour)
        ax.add_patch(patch)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=8)

    def arrow(x1, y1, x2, y2):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                     mutation_scale=9, lw=0.9, color="#3a3a3a"))

    box(0.15, 2.55, 1.9, 0.95, "Capacitive soil\nmoisture sensor", "#dbe8f5")
    box(0.15, 0.9, 1.9, 0.9, "DHT22 air\ntemperature / humidity", "#f6dfd8")
    box(2.55, 1.55, 1.6, 1.9, "ADS1115\n16-bit ADC\n(I2C)", "#e8e8e8")
    box(4.6, 1.2, 1.9, 2.5, "Raspberry Pi 4B\nPython logger\ncron: every 30 min", "#dff0e6")
    box(6.95, 2.55, 1.5, 0.95, "CSV log\non SD card", "#f2ecd8")
    box(6.95, 0.7, 1.5, 0.95, "GitHub\nrepository", "#f2ecd8")
    box(8.75, 2.55, 1.1, 0.95, "Cleaning\n+ models", "#dbe8f5")
    box(8.75, 0.7, 1.1, 0.95, "Report\n+ video", "#f6dfd8")

    arrow(2.05, 3.0, 2.55, 2.9)
    arrow(2.05, 1.35, 2.55, 2.0)
    arrow(4.15, 2.5, 4.6, 2.5)
    arrow(6.5, 2.9, 6.95, 3.0)
    arrow(6.5, 2.0, 6.95, 1.25)
    arrow(8.45, 3.0, 8.75, 3.0)
    arrow(8.3, 0.9, 8.75, 1.0)

    ax.text(5.0, 0.15, "Sampling interval 30 min  |  one CSV row per sample  |  "
                       "offline-first storage", ha="center", fontsize=7.5, color="0.35")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def main() -> None:
    sprint = sprint_frame()
    burndown = burndown_frame()
    sprint.to_csv(cfg.OUT_DIR / "sprint_backlog.csv", index=False)
    burndown.to_csv(cfg.OUT_DIR / "burndown.csv", index=False)

    print(f"sprint scope: {sprint['estimate_h'].sum()} h in {len(sprint)} tasks")
    print(plot_burndown(burndown))
    print(plot_architecture())


if __name__ == "__main__":
    main()
