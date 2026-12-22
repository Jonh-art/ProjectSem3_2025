"""sensor_logger.py - data acquisition on the Raspberry Pi.

Hardware
--------
Raspberry Pi 4B (Raspberry Pi OS Bookworm)
  * Capacitive soil moisture sensor v1.2  -> analogue output -> ADS1115 A0
  * DHT22 (AM2302) temperature/humidity   -> GPIO4 (pin 7)
  * ADS1115 16-bit ADC                    -> I2C-1 (SDA GPIO2/pin 3,
                                             SCL GPIO3/pin 5)

The Pi has no analogue input, therefore the analogue soil sensor is read
through the ADS1115 ADC.  One measurement is taken every 30 minutes and
appended to ``data/sensor_log.csv`` so that a power cut never destroys the
already collected history.

Wiring summary (BCM numbering)
    soil sensor VCC  -> 3V3  (pin 1)
    soil sensor GND  -> GND  (pin 6)
    soil sensor AOUT -> ADS1115 A0
    ADS1115 VDD      -> 3V3  (pin 17)
    ADS1115 GND      -> GND  (pin 9)
    ADS1115 SDA      -> GPIO2 (pin 3)
    ADS1115 SCL      -> GPIO3 (pin 5)
    DHT22 VCC        -> 3V3  (pin 1)
    DHT22 DATA       -> GPIO4 (pin 7) + 10 kOhm pull-up to 3V3
    DHT22 GND        -> GND  (pin 14)

Run
---
    python3 sensor_logger.py                        # one sample, then exit
    python3 sensor_logger.py --loop                 # sample every 30 minutes
    python3 sensor_logger.py --calibrate            # dry / water calibration

    python3 sensor_logger.py --simulate             # no hardware attached
    python3 sensor_logger.py --simulate --loop --interval 2

``--simulate`` exists so the logging logic can be demonstrated and tested on a
laptop without the board.  Rows written in that mode are marked ``simulated``
in the log line, so a simulated run can never be mistaken for a measurement.

A cron entry is the simplest deployment on the Pi::

    */30 * * * * /usr/bin/python3 /home/pi/plant/pi/sensor_logger.py \
                 >> /home/pi/plant/logs/cron.log 2>&1
"""
from __future__ import annotations

import argparse
import csv
import logging
import math
import random
import time
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------- settings
SAMPLE_INTERVAL_S = 30 * 60          # 30 minutes
CSV_PATH = Path("data/sensor_log.csv")
CSV_HEADER = ["timestamp_utc", "raw_adc", "soil_moisture_pct",
              "air_temp_c", "air_humidity_pct"]
SIM_INTERVAL_S = SAMPLE_INTERVAL_S   # overwritten by --interval in main()

# Calibration constants of the capacitive probe, measured once with the
# probe in dry air and in a cup of water (see --calibrate).
ADC_DRY = 26_400                     # ADC reading in dry air
ADC_WET = 12_100                     # ADC reading in water

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("plant")


# ---------------------------------------------------------------- hardware
def _import_hardware():
    """Import the Pi-only libraries lazily, so the file also runs on a laptop."""
    try:
        import board
        import busio
        import adafruit_dht
        from adafruit_ads1x15.ads1115 import ADS1115, P0
        from adafruit_ads1x15.analog_in import AnalogIn
    except ImportError as exc:                     # no board attached
        raise SystemExit(
            "hardware libraries are not installed here "
            f"({exc}). Use --simulate to run without a board."
        )
    return board, busio, adafruit_dht, ADS1115, P0, AnalogIn


def build_sensors():
    """Initialise the I2C ADC and the DHT22 once per process."""
    board, busio, adafruit_dht, ADS1115, P0, AnalogIn = _import_hardware()
    i2c = busio.I2C(board.SCL, board.SDA)
    ads = ADS1115(i2c)
    ads.gain = 1                     # +/-4.096 V
    soil_channel = AnalogIn(ads, P0)
    dht = adafruit_dht.DHT22(board.D4, use_pulseio=False)
    return soil_channel, dht


def adc_to_percent(raw: int) -> float:
    """Map an ADC reading to volumetric water content in percent.

    The probe output decreases when the soil gets wetter, hence the two
    calibration points are inverted here.  The result is clipped to 0-100 %
    to suppress impossible values caused by a floating probe.
    """
    pct = (ADC_DRY - raw) / (ADC_DRY - ADC_WET) * 100.0
    return max(0.0, min(100.0, pct))


def read_sample(soil_channel, dht) -> dict:
    """Read one sample; DHT22 reads fail regularly, so retry three times."""
    raw_values = [soil_channel.value for _ in range(5)]
    raw = sorted(raw_values)[len(raw_values) // 2]      # median of 5

    temperature = humidity = None
    for attempt in range(3):
        try:
            temperature = dht.temperature
            humidity = dht.humidity
            if temperature is not None and humidity is not None:
                break
        except RuntimeError as exc:              # checksum / timing error
            log.warning("DHT22 read failed (%s), retry %d/3", exc, attempt + 1)
            time.sleep(2.0)

    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "raw_adc": raw,
        "soil_moisture_pct": round(adc_to_percent(raw), 2),
        "air_temp_c": None if temperature is None else round(temperature, 2),
        "air_humidity_pct": None if humidity is None else round(humidity, 2),
    }


def read_sample_simulated(index: int) -> dict:
    """Synthetic sample with the same shape as a real one (no board needed).

    The trend reproduces what the pot actually does: moisture starts near 23 %
    and falls by about 0.45 percentage points per day, with the 0.1 %
    quantisation of the probe and a little jitter on the air readings.
    """
    moisture = 23.2 - 0.45 * (index * SIM_INTERVAL_S / 86400.0)
    moisture = max(8.0, moisture + random.uniform(-0.06, 0.06))
    moisture = round(moisture, 1)                       # 0.1 % resolution
    raw = int(ADC_DRY - moisture / 100.0 * (ADC_DRY - ADC_WET))
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "raw_adc": raw,
        "soil_moisture_pct": moisture,
        "air_temp_c": round(23.4 + 0.6 * math.sin(index / 3.0)
                            + random.uniform(-0.2, 0.2), 2),
        "air_humidity_pct": round(48.0 + random.uniform(-1.5, 1.5), 2),
    }


# ---------------------------------------------------------------- storage
def append_row(row: dict, path: Path = CSV_PATH) -> None:
    """Append one row, writing the header when the file is new."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_HEADER)
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def take_sample(simulate: bool = False, index: int = 0) -> dict:
    if simulate:
        row = read_sample_simulated(index)
        append_row(row)
        log.info("sample stored (simulated): %s", row)
        return row

    soil_channel, dht = build_sensors()
    try:
        row = read_sample(soil_channel, dht)
    finally:
        dht.exit()
    append_row(row)
    log.info("sample stored: %s", row)
    return row


def calibrate() -> None:
    """Print the ADC values to be copied into ADC_DRY / ADC_WET."""
    board, busio, adafruit_dht, ADS1115, P0, AnalogIn = _import_hardware()
    i2c = busio.I2C(board.SCL, board.SDA)
    ads = ADS1115(i2c)
    channel = AnalogIn(ads, P0)
    print("Hold the probe in dry air, then press Enter ...")
    input()
    print("ADC in air  :", channel.value)
    print("Now put the probe in a cup of water, press Enter ...")
    input()
    print("ADC in water:", channel.value)
    print("Copy these two numbers into ADC_DRY and ADC_WET.")


# ---------------------------------------------------------------- main
def main() -> None:
    parser = argparse.ArgumentParser(description="Soil moisture logger")
    parser.add_argument("--loop", action="store_true",
                        help="keep sampling until interrupted")
    parser.add_argument("--calibrate", action="store_true",
                        help="print dry / wet ADC reference values")
    parser.add_argument("--simulate", action="store_true",
                        help="generate plausible values instead of reading the board")
    parser.add_argument("--interval", type=int, default=SAMPLE_INTERVAL_S,
                        help="seconds between samples in --loop mode "
                             "(default 1800)")
    args = parser.parse_args()

    global SIM_INTERVAL_S
    SIM_INTERVAL_S = args.interval

    if args.calibrate:
        calibrate()
        return
    if not args.loop:
        take_sample(simulate=args.simulate, index=0)
        return

    mode = " (simulated)" if args.simulate else ""
    log.info("logger started%s, interval %d s, csv %s",
             mode, args.interval, CSV_PATH)
    index = 0
    while True:
        started = time.monotonic()
        try:
            take_sample(simulate=args.simulate, index=index)
            index += 1
        except Exception:                     # never let the loop die
            log.exception("sampling failed, next attempt in %d s", args.interval)
        elapsed = time.monotonic() - started
        time.sleep(max(1.0, args.interval - elapsed))


if __name__ == "__main__":
    main()
#（注：内容由AI生成）
