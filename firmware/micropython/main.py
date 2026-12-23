"""Breathe Kit ESP32 MicroPython starter.

Reads PMS5003, SCD4x, and BME280, POSTs JSON telemetry, then deep-sleeps.
Copy config.py.example to config.py before deploying to a board.
"""

import json
import time

from machine import I2C, Pin, UART, deepsleep
import network

try:
    import urequests as requests
except ImportError:
    import requests

try:
    from config import (
        DEVICE_ID,
        DEVICE_LOCATION,
        DEVICE_ROOM,
        PMS_WARMUP_S,
        SLEEP_SECONDS,
        TELEMETRY_URL,
        WIFI_PASSWORD,
        WIFI_SSID,
        WIFI_TIMEOUT_S,
    )
except ImportError:
    from config_fallback import *  # noqa: F401,F403 — editor hint only

from bme280 import BME280

LED = Pin(4, Pin.OUT)
PMS_UART = UART(2, baudrate=9600, rx=16, tx=17, timeout=200)
I2C_BUS = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)


def blink(times):
    for _ in range(times):
        LED.value(1)
        time.sleep_ms(80)
        LED.value(0)
        time.sleep_ms(80)


def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        deadline = time.time() + WIFI_TIMEOUT_S
        while not wlan.isconnected() and time.time() < deadline:
            time.sleep_ms(250)
    return wlan


def read_pms():
    time.sleep(PMS_WARMUP_S)
    deadline = time.ticks_add(time.ticks_ms(), 3000)
    while time.ticks_diff(deadline, time.ticks_ms()) > 0:
        if PMs_available():
            frame = PMS_UART.read(32)
            if frame and len(frame) == 32 and frame[0] == 0x42 and frame[1] == 0x4D:
                checksum = sum(frame[0:30])
                reported = (frame[30] << 8) | frame[31]
                if checksum != reported:
                    continue
                pm25 = (frame[12] << 8) | frame[13]
                pm10 = (frame[14] << 8) | frame[15]
                return pm25, pm10
        time.sleep_ms(20)
    return None, None


def PMs_available():
    return PMS_UART.any() >= 32


def read_scd4x():
    # Start periodic measurement (0x21B1) then read (0xEC05).
    try:
        I2C_BUS.writeto(0x62, b"\x21\xb1")
        time.sleep(5)
        I2C_BUS.writeto(0x62, b"\xec\x05")
        time.sleep_ms(1)
        raw = I2C_BUS.readfrom(0x62, 9)
        co2 = (raw[0] << 8) | raw[1]
        return co2
    except OSError:
        return None


def collect():
    pm25, pm10 = read_pms()
    co2 = read_scd4x()
    temperature = None
    humidity = None
    try:
        sensor = BME280(I2C_BUS)
        temperature, humidity = sensor.read()
    except OSError:
        pass
    ok = None not in (pm25, pm10, co2, temperature, humidity)
    return {
        "pm25": pm25,
        "pm10": pm10,
        "co2": co2,
        "temperature": None if temperature is None else round(temperature, 1),
        "humidity": None if humidity is None else round(humidity, 1),
        "ok": ok,
    }


def post(sample, rssi):
    payload = {
        "device_id": DEVICE_ID,
        "location": DEVICE_LOCATION,
        "room": DEVICE_ROOM,
        "pm25": sample["pm25"],
        "pm10": sample["pm10"],
        "co2": sample["co2"],
        "temperature": sample["temperature"],
        "humidity": sample["humidity"],
        "rssi": rssi,
        "firmware": "micropython-0.1.0",
        "synthetic": False,
    }
    response = requests.post(
        TELEMETRY_URL,
        data=json.dumps(payload),
        headers={"Content-Type": "application/json"},
    )
    code = response.status_code
    response.close()
    return 200 <= code < 300


def sleep_now():
    deepsleep(int(SLEEP_SECONDS * 1000))


def main():
    blink(1)
    sample = collect()
    wlan = connect_wifi()
    posted = False
    if sample["ok"] and wlan.isconnected():
        try:
            posted = post(sample, wlan.status("rssi"))
        except Exception as exc:
            print("post failed", exc)
    print("sample", sample, "posted", posted)
    blink(2 if posted else 5)
    wlan.active(False)
    sleep_now()


main()
