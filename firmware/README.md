# Breathe Kit firmware blueprint

Starter sketches for an ESP32 node that samples PM2.5/PM10, CO2, temperature, and humidity, then pushes JSON telemetry over Wi-Fi HTTP. Both sketches deep-sleep between samples to stretch battery life.

These files are a hardware blueprint. The rest of the MVP runs on labeled synthetic telemetry and does not require a flashed board.

## Sensors

| Signal | Part | Bus | Notes |
| --- | --- | --- | --- |
| PM2.5 / PM10 | Plantower PMS5003 | UART 9600 | Needs 5 V fan supply; TX/RX crossed to ESP32 |
| CO2 | Sensirion SCD40 or SCD41 | I2C 0x62 | 3.3 V; periodic measurement |
| Temperature / humidity | Bosch BME280 | I2C 0x76 | Can share the I2C bus with the SCD4x |

## Default ESP32 wiring

| ESP32 pin | Connects to |
| --- | --- |
| 3V3 | BME280 VIN, SCD4x VDD, PMS5003 VCC logic if using a 3.3 V adapter |
| 5V / VIN | PMS5003 VCC (fan) |
| GND | Common ground for every module |
| GPIO21 (SDA) | BME280 SDA and SCD4x SDA |
| GPIO22 (SCL) | BME280 SCL and SCD4x SCL |
| GPIO16 (RX2) | PMS5003 TX |
| GPIO17 (TX2) | PMS5003 RX |
| GPIO4 | Optional status LED |

Keep I2C wires short. Power the PMS5003 from 5 V. Do not feed 5 V into ESP32 GPIO.

## Low-power cycle

1. Wake from deep sleep.
2. Join Wi-Fi with a timeout.
3. Warm the PMS5003 fan for ~8 seconds and read a stable frame.
4. Read SCD4x and BME280.
5. HTTP POST `/api/telemetry`.
6. Deep-sleep for `SLEEP_SECONDS` (default 300).

USB-powered community nodes can set `SLEEP_SECONDS` to 30 and skip deep sleep.

## Files

- `arduino/breathe_kit/breathe_kit.ino` — Arduino ESP32 sketch
- `arduino/breathe_kit/config.h.example` — copy to `config.h` and fill Wi-Fi / API URL
- `micropython/main.py` — MicroPython loop
- `micropython/boot.py` — boot banner
- `micropython/config.py.example` — copy to `config.py`

Never commit real Wi-Fi passwords. The example configs use placeholders only.
