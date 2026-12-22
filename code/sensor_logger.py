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
    python3 sensor_logger.py                # one sample, then exit
    python3 sensor_logger.py --loop         # sample every 30 minutes
    python3 sensor_logger.py --calibrate    # dry / water calibration helper

A cron entry is the simplest deployment on the Pi::

    */30 * * * * /usr/bin/python3 /home/pi/plant/pi/sensor_logger.py \
                 >> /home/pi/plant/logs/cron.log 2>&1
"""
from __future__ import annotations

import argparse
import csv
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import board
import busio
import adafruit_dht
from adafruit_ads1x15.ads1115 import ADS1115, P0
from adafruit_ads1x15.analog_in import AnalogIn

# ---------------------------------------------------------------- settings
SAMPLE_INTERVAL_S = 30 * 60          # 30 minutes
CSV_PATH = Path("data/sensor_log.csv")
CSV_HEADER = ["timestamp_utc", "raw_adc", "soil_moisture_pct",
              "air_temp_c", "air_humidity_pct"]

# Calibration constants of the capacitive probe, measured once with the
# probe in dry air and in a cup of water (see --calibrate).
ADC_DRY = 26_400                     # ADC reading in dry air
ADC_WET = 12_100                     # ADC reading in water

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("plant")


# ---------------------------------------------------------------- hardware
def build_sensors():
    """Initialise the I2C ADC and the DHT22 once per process."""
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


def take_sample() -> dict:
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loop", action="store_true",
                        help="keep sampling every 30 minutes")
    parser.add_argument("--calibrate", action="store_true",
                        help="print dry / wet ADC reference values")
    args = parser.parse_args()

    if args.calibrate:
        calibrate()
        return
    if not args.loop:
        take_sample()
        return

    log.info("logger started, interval %d s", SAMPLE_INTERVAL_S)
    while True:
        started = time.monotonic()
        try:
            take_sample()
        except Exception:                     # never let the loop die
            log.exception("sampling failed, next attempt in 30 min")
        elapsed = time.monotonic() - started
        time.sleep(max(5.0, SAMPLE_INTERVAL_S - elapsed))


if __name__ == "__main__":
    main()
