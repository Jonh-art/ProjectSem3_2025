"""Project configuration: paths, constants and plotting style.

Project: Project Semester 3
         Using Agile with Raspberry Pi and Sensors for Humidity Trend
         Modeling and Prediction
"""
from pathlib import Path

# ---------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
FIG_DIR = ROOT / "figures"
OUT_DIR = ROOT / "outputs"

RAW_SITE_FILE = DATA_DIR / "raw_CAF308_hourly.txt"
SERIES_FILE = DATA_DIR / "soil_sensor_CAF308_2015.csv"

FIG_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- data
# Station CAF308 of the WSU field-scale soil sensor network (CC0).
STATION = "CAF308"
WINDOW_START = "2015-05-19 00:00"
WINDOW_END = "2015-06-17 23:00"      # 30 days, 720 hourly samples

MOISTURE = "soil_moisture_pct"        # volumetric water content * 100
TEMP = "soil_temp_c"                  # soil temperature at 30 cm

# ---------------------------------------------------------------- processing
MEDIAN_KERNEL = 5                     # median filter width (hours)
MA_WINDOW = 6                         # moving-average width (hours)
SEQ_LEN = 24                          # LSTM look-back window (hours)
HORIZON = 12                          # forecast horizon (hours)
TRAIN_RATIO = 0.60
VAL_RATIO = 0.15                      # inner validation share of each training block
TEST_RATIO = 0.30                     # rolling-origin test period
RETRAIN_EVERY_H = 24                  # walk-forward re-training step

# ---------------------------------------------------------------- models
RANDOM_SEED = 42
LSTM_HIDDEN = 16
LSTM_LAYERS = 1
LSTM_EPOCHS = 400
LSTM_LR = 0.01
LSTM_BATCH = 32
EARLY_STOP_PATIENCE = 60


def use_plot_style():
    """Consistent, report-friendly matplotlib style."""
    import matplotlib as mpl

    mpl.rcParams.update({
        "figure.dpi": 160,
        "savefig.dpi": 200,
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "grid.linewidth": 0.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.fontsize": 8,
        "legend.frameon": False,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "figure.autolayout": True,
    })
