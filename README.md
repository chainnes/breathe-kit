# Breathe Kit

Open-architecture IoT air-quality and environmental sensor kit for home and community health monitoring.

This repository is a working English MVP. It runs out of the box with **labeled synthetic telemetry**, so you can explore the full pipeline with zero spend and no physical hardware.

Breathe Kit is an awareness tool. It is not a medical device.

## What you get

1. **Firmware blueprint** — ESP32 Arduino and MicroPython starters for PM2.5/PM10, CO2, temperature, and humidity, with Wi-Fi HTTP telemetry and deep sleep.
2. **Simulator + FastAPI backend** — synthetic indoor/outdoor nodes, SQLite storage, Supabase-ready schema, EPA-style AQI, ventilation and filter advice, threshold alerts, and an air-quality advisor with a deterministic offline fallback.
3. **Web dashboard** — responsive HTML and vanilla JS, light/dark mode, Cloudflare Pages compatible. Shows room and outdoor readings, AQI trends, alerts, advisor guidance, and a kit setup guide.

## Architecture

```
ESP32 node  --HTTP POST /api/telemetry-->  FastAPI backend  -->  SQLite
     ^                                         |                  |
     |                                         v                  v
 firmware/                               AQI + alerts         dashboard
                                         advisor              (also static)

Python simulator  -- same POST path -->  FastAPI backend
Dashboard demo    -- synthetic.js ---->  works without the API (Cloudflare Pages)
```

- `firmware/` — hardware starters and wiring notes
- `simulator/` — labeled synthetic PMS5003 / SCD4x / BME280-style readings
- `backend/` — ingestion API, AQI, alerts, advisor, SQLite, Supabase SQL
- `dashboard/` — static UI
- `tests/` — automated checks for AQI, alerts, advisor, simulator, and API

When the dashboard is served by FastAPI it talks to `/api/*`. When it is hosted as static files, it switches to the built-in synthetic generator and stays fully usable.

## Bill of materials

| Qty | Part | Role |
| --- | --- | --- |
| 1 | ESP32 DevKit (USB-C) | Wi-Fi MCU |
| 1 | Plantower PMS5003 | PM2.5 and PM10 |
| 1 | Sensirion SCD40 or SCD41 | CO2 |
| 1 | Bosch BME280 breakout | Temperature and humidity |
| 1 | 5 V supply or USB power bank | PMS5003 fan needs 5 V |
| 1 | Jumper wires, 4.7 kΩ I2C pull-ups if the breakouts omit them | Wiring |
| 1 | Weather-shaded enclosure for the outdoor node | Community placement |
| optional | 0.96" I2C OLED | Local status |

Approximate hobby cost is a single board plus three sensors. The software demo costs nothing.

## Wiring overview

| ESP32 | Connects to |
| --- | --- |
| 3V3 | BME280 VIN, SCD4x VDD |
| 5V / VIN | PMS5003 VCC |
| GND | Common ground |
| GPIO21 SDA | BME280 SDA, SCD4x SDA |
| GPIO22 SCL | BME280 SCL, SCD4x SCL |
| GPIO16 RX2 | PMS5003 TX |
| GPIO17 TX2 | PMS5003 RX |
| GPIO4 | Optional status LED |

Keep GPIO at 3.3 V. Power the particle sensor fan from 5 V. Full notes live in [`firmware/README.md`](firmware/README.md).

Default low-power cycle: wake, join Wi-Fi, warm the PMS5003, sample, POST JSON, deep-sleep for 5 minutes.

## Quickstart

Requires Python 3.11+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# API + dashboard (seeds 24 hours of synthetic history on first start)
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

In a second terminal, push fresh synthetic samples:

```bash
source .venv/bin/activate
python -m simulator.run --url http://127.0.0.1:8000 --interval 5
```

Run the test suite:

```bash
source .venv/bin/activate
pytest
```

### Static dashboard only

```bash
python3 -m http.server 4173 --directory dashboard
```

Open [http://127.0.0.1:4173](http://127.0.0.1:4173). The page detects that the API is absent and renders labeled synthetic readings in the browser.

### Cloudflare Pages

- Framework preset: none
- Build command: leave empty
- Output directory: `dashboard`

The dashboard is plain HTML, CSS, and JS. No bundler is required.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness and reading count |
| POST | `/api/telemetry` | Ingest one node sample |
| GET | `/api/latest` | Newest indoor and outdoor readings plus evaluation |
| GET | `/api/readings` | History (`device_id`, `limit`) |
| GET | `/api/summary` | Dashboard payload: latest, trend, alerts |
| GET | `/api/alerts` | Recent threshold alerts |
| GET | `/api/advisor` | Air-quality advice (`force_offline=true` skips the LLM) |
| GET | `/api/devices` | Known nodes |

Example telemetry body:

```json
{
  "device_id": "bk-indoor-01",
  "location": "indoor",
  "room": "living-room",
  "pm25": 8.4,
  "pm10": 14.1,
  "co2": 712,
  "temperature": 22.1,
  "humidity": 46.0,
  "synthetic": true
}
```

Every demo row is stored with `synthetic: true`.

## AQI, alerts, and advisor

- AQI uses EPA PM2.5 and PM10 breakpoints. The reported index is the worse of the two sub-indices.
- Indoor alerts watch PM2.5, PM10, CO2, humidity, and temperature.
- Ventilation advice compares indoor CO2 and particles with the outdoor node.
- Filter advice recommends HEPA / MERV-13 action when particles rise.
- The advisor calls an OpenAI-compatible API when `OPENAI_API_KEY` is set. If the key is missing or the request fails, a deterministic offline advisor answers from the same snapshot.

Copy `.env.example` if you want to try the optional LLM path. The MVP does not need it.

## Supabase

Local runs use SQLite at `data/breathe.db`. The hosted equivalent is [`backend/schema_supabase.sql`](backend/schema_supabase.sql). Apply that file in the Supabase SQL editor when you are ready to move off SQLite. The MVP stays fully functional without a Supabase project.

## Firmware flash notes

Arduino:

1. Install the ESP32 board package, Adafruit BME280, and Sensirion I2C SCD4x libraries.
2. Copy `firmware/arduino/breathe_kit/config.h.example` to `config.h` and fill Wi-Fi plus the API URL.
3. Flash `breathe_kit.ino`.

MicroPython:

1. Flash an ESP32 MicroPython build.
2. Copy `firmware/micropython/` onto the board.
3. Copy `config.py.example` to `config.py` and fill Wi-Fi plus the API URL.

Do not commit real credentials.

## Project status

This is an MVP for demonstration, teaching, and kit bring-up. Community deployments should add calibration, enclosure weatherproofing, authenticated ingestion, and local sensor QA before relying on the numbers for health decisions.

---

## Portfolio summary

**Breathe Kit** is listed on [charlenecordero.com/portfolio](https://charlenecordero.com/portfolio) under **Robotics & IoT**.

A low-cost IoT air-quality and environmental sensor kit.

- **Portfolio status:** Concept
- **Live demo:** None published yet
- **Portfolio tags:** IoT, Air quality, Sensors
- **Note:** The portfolio lists this project as a concept. Any code in this repository is an early prototype or related groundwork, not a finished product.

## Tech stack

- IoT
- Air quality
- Sensors

## Usage

1. Start the API and dashboard with synthetic history.
2. Review AQI, alerts, and advice.

## Project structure

Top-level files and folders:

```
.env.example
.gitignore
LICENSE
README.md
backend/
dashboard/
data/
firmware/
pyproject.toml
requirements.txt
scripts/
simulator/
tests/
```

## Roadmap

- Build and test the physical kit
- Public demo deployment

## License

No license file is included yet. Until one is added, all rights are reserved by the author. Ask before reusing the code or content.

## Author

Charlene Cordero — [charlenecordero.com](https://charlenecordero.com) · [Portfolio](https://charlenecordero.com/portfolio) · GitHub [@chainnes](https://github.com/chainnes)
