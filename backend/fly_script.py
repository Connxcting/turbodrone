"""
Fly a short, gentle routine through the running turbodrone server.

Start turbodrone first (fly.sh), CLOSE the browser control tab (it sends
sticks 30x a second and would fight this script), then:

    venv/bin/python fly_script.py            # runs the routine
    venv/bin/python fly_script.py --dry-run  # prints the steps, sends nothing

Ctrl+C at any point sends Land.
"""
import argparse
import asyncio
import json
import sys

import websockets

URL = "ws://localhost:8000/ws"
POWER = 0.3  # stick strength for moves, 0..1; keep it low indoors

# (label, seconds, throttle, yaw, pitch, roll)
ROUTINE = [
    ("hover", 3, 0, 0, 0, 0),
    ("forward", 1, 0, 0, POWER, 0),
    ("hover", 1.5, 0, 0, 0, 0),
    ("back", 1, 0, 0, -POWER, 0),
    ("hover", 1.5, 0, 0, 0, 0),
    ("turn right", 1.5, 0, POWER, 0, 0),
    ("hover", 1.5, 0, 0, 0, 0),
    ("turn left", 1.5, 0, -POWER, 0, 0),
    ("hover", 2, 0, 0, 0, 0),
]


def axes(throttle=0.0, yaw=0.0, pitch=0.0, roll=0.0) -> str:
    return json.dumps({"type": "axes", "mode": "abs", "throttle": throttle, "yaw": yaw, "pitch": pitch, "roll": roll})


async def hold(ws, seconds, *sticks):
    # Send at 30 Hz like the web page, so the server always has a fresh value.
    for _ in range(max(1, int(seconds * 30))):
        await ws.send(axes(*sticks))
        await asyncio.sleep(1 / 30)


async def fly(dry_run: bool) -> None:
    assert all(abs(v) <= 1 for step in ROUTINE for v in step[2:]), "stick values must be -1..1"
    if dry_run:
        print("takeoff, wait 4 s")
        for label, secs, *_ in ROUTINE:
            print(f"{label} for {secs} s")
        print("land")
        return

    async with websockets.connect(URL) as ws:
        try:
            await hold(ws, 0.5)
            print("takeoff")
            await ws.send(json.dumps({"type": "takeoff"}))
            await hold(ws, 4)  # let it climb and settle
            for label, secs, *sticks in ROUTINE:
                print(f"{label} for {secs} s")
                await hold(ws, secs, *sticks)
        finally:
            # Runs on success, error or Ctrl+C: center sticks, then land.
            print("land")
            await ws.send(axes())
            await ws.send(json.dumps({"type": "land"}))
            await hold(ws, 3)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dry-run", action="store_true")
    try:
        asyncio.run(fly(p.parse_args().dry_run))
    except KeyboardInterrupt:
        sys.exit(0)
    except OSError as e:
        sys.exit(f"Can't reach turbodrone at {URL}: {e}. Is fly.sh running?")
