"""run_pipeline.py - one command that reproduces every artefact.

Usage
-----
    python code/run_pipeline.py            # everything
    python code/run_pipeline.py --fast     # skip the LSTM ablation study

Steps
-----
data preparation -> denoising / normalisation -> descriptive analysis ->
linear regression (+ horizon sweep) -> LSTM (+ temperature ablation) ->
Scrum artefacts.  Every figure lands in figures/, every number in outputs/.
"""
from __future__ import annotations

import argparse
import json

import config as cfg
from analysis import summarise, plot_raw_vs_clean, plot_normalized, plot_analysis, save_stats
from data_preparation import load_station_window, quality_report
from preprocessing import load_series, denoise, normalise
import regression_model
import lstm_model
import project_management

cfg.use_plot_style()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true",
                        help="skip the LSTM temperature ablation")
    args = parser.parse_args()

    # ---------------------------------------------------------- 1 - data
    print("[1/5] data preparation")
    frame = load_station_window()
    frame.to_csv(cfg.SERIES_FILE, index=False, date_format="%Y-%m-%d %H:%M:%S")
    quality = quality_report(frame)

    # ---------------------------------------------------------- 2 - preprocessing
    print("[2/5] preprocessing")
    series = load_series()
    clean = denoise(series)
    train_end = int(len(clean) * cfg.TRAIN_RATIO)
    clean, norm_params = normalise(clean, train_end)

    # ---------------------------------------------------------- 3 - analysis
    print("[3/5] descriptive analysis")
    stats_dict = summarise(series)
    stats_dict["normalisation"] = norm_params
    stats_dict["quality"] = quality
    plot_raw_vs_clean(clean)
    plot_normalized(clean, train_end)
    plot_analysis(clean, stats_dict)
    save_stats(stats_dict)

    # ---------------------------------------------------------- 4 - models
    print("[4/5] regression")
    regression_result = regression_model.run(clean)
    (cfg.OUT_DIR / "regression_metrics.json").write_text(
        json.dumps(regression_result, indent=2), encoding="utf-8")

    print("      horizon sweep")
    sweep = regression_model.horizon_sweep(clean)
    (cfg.OUT_DIR / "horizon_metrics.json").write_text(
        json.dumps(sweep, indent=2), encoding="utf-8")

    print("[5/5] LSTM")
    lstm_result = lstm_model.run(clean)
    (cfg.OUT_DIR / "lstm_metrics.json").write_text(
        json.dumps(lstm_result, indent=2), encoding="utf-8")

    ablation = {}
    if not args.fast:
        print("      LSTM ablation (with temperature channel)")
        pred, true, anchors, _, epochs = lstm_model.walk_forward(clean, use_temperature=True)
        low = float(clean[f"{cfg.MOISTURE}_clean"].iloc[:train_end].min())
        high = float(clean[f"{cfg.MOISTURE}_clean"].iloc[:train_end].max())
        predicted = pred * (high - low) + low
        measured = true * (high - low) + low
        persistence = clean[f"{cfg.MOISTURE}_clean"].to_numpy()[anchors]
        ablation["with_temperature"] = {
            "model": lstm_model._metrics(measured, predicted, persistence),
            "epochs_total": int(epochs),
        }
        ablation["rate_only"] = {"model": lstm_result["model"]}
        (cfg.OUT_DIR / "ablation_lstm.json").write_text(
            json.dumps(ablation, indent=2), encoding="utf-8")

    # ---------------------------------------------------------- Scrum artefacts
    print("[extra] Scrum artefacts")
    project_management.main()

    summary = {
        "quality": quality,
        "descriptive": stats_dict,
        "regression": regression_result,
        "lstm": lstm_result,
        "horizon_sweep": sweep,
        "lstm_ablation": ablation,
    }
    (cfg.OUT_DIR / "metrics.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    print("\n=== summary ===")
    print(json.dumps({
        "regression": regression_result["model"],
        "lstm": lstm_result["model"],
        "persistence": regression_result["persistence"],
        "ablation": {k: v["model"] for k, v in ablation.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
