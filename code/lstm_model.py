"""lstm_model.py - lightweight LSTM for 12-hour-ahead moisture forecasting.

Input
-----
A 24-hour window with two channels:

* the recent drying rate, ``level[t] - level[t-24]`` scaled by 100,
* the normalised soil temperature.

The *level* itself is deliberately not fed to the network.  On a non-stationary
dry-down the level carries the same information as time and encourages the
network to memorise "how dry it usually is" instead of learning the local
dynamics; the rate channel describes what is happening now.

Target
------
The change of the normalised moisture over the next 12 hours, multiplied by 100
to keep the loss and the gradients well conditioned.  Predicting the change
keeps the forecast anchored on the last measurement, exactly like the
regression baseline, so the comparison between the two models is fair.

Model
-----
16 hidden units, one layer, about 1.4 k parameters: a few seconds of CPU
training per fit, small enough to be exported to the Raspberry Pi.

Evaluation
----------
Rolling-origin (walk-forward): re-train every 24 hours on all data available at
that moment, then predict the following 24 hours.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import matplotlib.pyplot as plt
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

import config as cfg
from preprocessing import denoise, load_series, normalise

cfg.use_plot_style()

DELTA_SCALE = 100.0
RATE_LAG = 24


class MoistureLSTM(nn.Module):
    def __init__(self, input_size: int = 1, hidden: int = cfg.LSTM_HIDDEN,
                 layers: int = cfg.LSTM_LAYERS):
        super().__init__()
        self.lstm = nn.LSTM(input_size, hidden, num_layers=layers,
                            batch_first=True)
        self.head = nn.Linear(hidden, 1)

    def forward(self, x):
        output, _ = self.lstm(x)
        return self.head(output[:, -1, :]).squeeze(-1)


def build_sequences(frame: pd.DataFrame, use_temperature: bool = False):
    """Windows of (rate[, temperature]) plus the future change of the moisture.

    The temperature channel is optional: it is part of the sensor payload and is
    kept in an ablation study (see ``ablation.py``), but it does not improve the
    12-hour forecast on this site and therefore stays switched off.
    """
    level = frame[f"{cfg.MOISTURE}_norm"].to_numpy()
    temp = frame[f"{cfg.TEMP}_norm"].to_numpy()
    rate = np.zeros_like(level)
    rate[RATE_LAG:] = (level[RATE_LAG:] - level[:-RATE_LAG]) * DELTA_SCALE
    features = np.column_stack([rate, temp]) if use_temperature else rate.reshape(-1, 1)

    xs, deltas, anchors = [], [], []
    for i in range(cfg.SEQ_LEN - 1, len(frame) - cfg.HORIZON):
        xs.append(features[i - cfg.SEQ_LEN + 1:i + 1])
        deltas.append(level[i + cfg.HORIZON] - level[i])
        anchors.append(i)
    return (np.asarray(xs, dtype=np.float32),
            np.asarray(deltas, dtype=np.float32) * DELTA_SCALE,
            np.asarray(anchors), level)


def _metrics(y_true, y_pred, baseline=None) -> dict:
    out = {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 3),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 3),
        "r2": round(float(r2_score(y_true, y_pred)), 3),
    }
    if baseline is not None:
        mse_model = mean_squared_error(y_true, y_pred)
        mse_base = mean_squared_error(y_true, baseline)
        out["skill_vs_persistence_pct"] = (round(float((1 - mse_model / mse_base) * 100), 1)
                                           if mse_base > 0 else None)
    return out


def train_model(x_train, y_train, x_val, y_val):
    """Train one LSTM with early stopping; returns model, history, best val."""
    torch.manual_seed(cfg.RANDOM_SEED)
    model = MoistureLSTM(input_size=x_train.shape[2])
    optimiser = torch.optim.Adam(model.parameters(), lr=cfg.LSTM_LR)
    loss_fn = nn.MSELoss()

    x_train_t = torch.from_numpy(x_train)
    y_train_t = torch.from_numpy(y_train)
    x_val_t = torch.from_numpy(x_val)
    y_val_t = torch.from_numpy(y_val)

    history = {"train": [], "val": []}
    best_val, best_state, wait = float("inf"), None, 0

    for _ in range(cfg.LSTM_EPOCHS):
        model.train()
        permutation = torch.randperm(len(x_train_t))
        epoch_loss = 0.0
        for start in range(0, len(x_train_t), cfg.LSTM_BATCH):
            idx = permutation[start:start + cfg.LSTM_BATCH]
            optimiser.zero_grad()
            loss = loss_fn(model(x_train_t[idx]), y_train_t[idx])
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimiser.step()
            epoch_loss += loss.item() * len(idx)
        history["train"].append(epoch_loss / len(x_train_t))

        model.eval()
        with torch.no_grad():
            val_loss = loss_fn(model(x_val_t), y_val_t).item()
        history["val"].append(val_loss)

        if val_loss < best_val - 1e-7:
            best_val, wait = val_loss, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            wait += 1
            if wait >= cfg.EARLY_STOP_PATIENCE:
                break

    if best_state is not None:
        model.load_state_dict(best_state)
    return model, history, best_val


def walk_forward(frame: pd.DataFrame, use_temperature: bool = False):
    """Rolling-origin forecasts over the last TEST_RATIO of the series."""
    horizon = cfg.HORIZON
    n = len(frame)
    test_start = int(n * (1 - cfg.TEST_RATIO))

    x, delta, anchors, level = build_sequences(frame, use_temperature)

    predictions, measured, anchor_out = [], [], []
    history_last, epochs = None, 0
    for origin in range(test_start, n - horizon, cfg.RETRAIN_EVERY_H):
        train_mask = anchors + horizon < origin
        cut = int(train_mask.sum() * (1 - 0.15))
        train_idx = np.where(train_mask)[0][:cut]
        val_idx = np.where(train_mask)[0][cut:]
        test_idx = np.where((anchors >= origin) &
                            (anchors < origin + cfg.RETRAIN_EVERY_H))[0]
        if len(test_idx) == 0 or len(val_idx) < 20:
            continue

        model, history, _ = train_model(x[train_idx], delta[train_idx],
                                        x[val_idx], delta[val_idx])
        epochs += len(history["train"])
        history_last = history

        model.eval()
        with torch.no_grad():
            change = model(torch.from_numpy(x[test_idx])).numpy() / DELTA_SCALE

        predictions.append(level[anchors[test_idx]] + change)
        measured.append(level[anchors[test_idx] + horizon])
        anchor_out.append(anchors[test_idx])

    return (np.concatenate(predictions), np.concatenate(measured),
            np.concatenate(anchor_out), history_last, epochs)


def run(frame: pd.DataFrame):
    low = float(frame[f"{cfg.MOISTURE}_clean"].iloc[:int(len(frame) * cfg.TRAIN_RATIO)].min())
    high = float(frame[f"{cfg.MOISTURE}_clean"].iloc[:int(len(frame) * cfg.TRAIN_RATIO)].max())

    pred_scaled, true_scaled, anchors, history, epochs = walk_forward(frame)
    predicted = pred_scaled * (high - low) + low
    measured = true_scaled * (high - low) + low
    persistence = frame[f"{cfg.MOISTURE}_clean"].to_numpy()[anchors]

    result = {
        "model": _metrics(measured, predicted, persistence),
        "persistence": _metrics(measured, persistence),
        "mean_error_pct_points": round(float((predicted - measured).mean()), 3),
        "n_test": int(len(measured)),
        "n_refits": int(len(measured) // cfg.RETRAIN_EVERY_H),
        "epochs_total": int(epochs),
        "parameters": int(sum(p.numel() for p in MoistureLSTM().parameters())),
        "hidden_units": cfg.LSTM_HIDDEN,
        "lookback_h": cfg.SEQ_LEN,
        "horizon_h": cfg.HORIZON,
    }

    plot_result(history, anchors, measured, predicted, persistence, result)
    save_predictions(anchors, measured, predicted, persistence, frame)
    return result


def plot_result(history, anchors, measured, predicted, persistence, result,
                path=None) -> str:
    path = path or cfg.FIG_DIR / "fig5_lstm.png"
    index = np.argsort(anchors)
    measured, predicted = measured[index], predicted[index]
    persistence = persistence[index]

    fig, axes = plt.subplots(1, 3, figsize=(7.6, 2.7),
                             gridspec_kw={"width_ratios": [1, 2.2, 1]})

    axes[0].plot(history["train"], color="#1f6fb4", lw=1.0, label="Train")
    axes[0].plot(history["val"], color="#c8553d", lw=1.0, label="Validation")
    axes[0].set_yscale("log")
    axes[0].set_title("Training loss (last re-fit)")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("MSE (scaled change)")
    axes[0].legend(loc="best", fontsize=6)

    x_axis = np.arange(len(measured))
    axes[1].plot(x_axis, measured, color="0.15", lw=1.5, label="Measured")
    axes[1].plot(x_axis, persistence, color="0.6", lw=0.9, ls=":", label="Persistence")
    axes[1].plot(x_axis, predicted, color="#2a9d8f", lw=1.2, label="LSTM")
    axes[1].set_title("12-hour forecast, LSTM (walk-forward test)")
    axes[1].set_ylabel("Soil moisture (%)")
    axes[1].set_xlabel("Test point")
    axes[1].legend(loc="best", fontsize=6)

    axes[2].scatter(measured, predicted, s=8, color="#2a9d8f", alpha=0.7)
    limits = [min(measured.min(), predicted.min()) - 0.1,
              max(measured.max(), predicted.max()) + 0.1]
    axes[2].plot(limits, limits, color="0.45", lw=0.8, ls="--")
    axes[2].set_xlim(limits)
    axes[2].set_ylim(limits)
    axes[2].set_xlabel("Measured (%)")
    axes[2].set_ylabel("Predicted (%)")
    axes[2].set_title(f"R² = {result['model']['r2']:.3f}")

    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def save_predictions(anchors, measured, predicted, persistence, frame) -> str:
    path = cfg.OUT_DIR / "lstm_predictions.csv"
    timestamps = frame["timestamp"].iloc[anchors + cfg.HORIZON].to_numpy()
    order = np.argsort(timestamps)
    pd.DataFrame({
        "timestamp": pd.to_datetime(timestamps[order]),
        "measured_pct": np.round(measured[order], 3),
        "lstm_pct": np.round(predicted[order], 3),
        "persistence_pct": np.round(persistence[order], 3),
    }).to_csv(path, index=False)
    return str(path)


def main() -> None:
    frame = denoise(load_series())
    frame, _ = normalise(frame, int(len(frame) * cfg.TRAIN_RATIO))
    result = run(frame)
    (cfg.OUT_DIR / "lstm_metrics.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
