"""Push synthetic telemetry to the local Breathe Kit API."""

from __future__ import annotations

import argparse
import sys
import time

import httpx

from simulator.generate import generate_now


def post_batch(base_url: str, readings: list[dict]) -> None:
    with httpx.Client(timeout=10.0) as client:
        for reading in readings:
            response = client.post(f"{base_url.rstrip('/')}/api/telemetry", json=reading)
            response.raise_for_status()
            body = response.json()
            print(
                f"{reading['recorded_at']} {reading['device_id']} "
                f"PM2.5={reading['pm25']} CO2={reading['co2']} AQI={body['aqi']['aqi']} "
                f"[synthetic]"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Breathe Kit synthetic sensor simulator")
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="Backend base URL")
    parser.add_argument("--interval", type=float, default=5.0, help="Seconds between batches")
    parser.add_argument("--once", action="store_true", help="Send a single batch and exit")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args(argv)

    while True:
        try:
            post_batch(args.url, generate_now(args.seed))
        except httpx.HTTPError as exc:
            print(f"simulator: backend not ready ({exc})", file=sys.stderr)
            if args.once:
                return 1
        if args.once:
            return 0
        time.sleep(max(1.0, args.interval))


if __name__ == "__main__":
    raise SystemExit(main())
