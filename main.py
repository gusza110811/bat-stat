#!/usr/bin/env python3
"""
Battery → Discord webhook reporter.

Usage:
    python battery_webhook.py <discord_webhook_url>
"""

import sys
import time
import random

import psutil
import requests

INTERVAL_DISCHARGING = 60
INTERVAL_CHARGING = 3600

DYING_THRESHOLD = 10
CRITICAL_THRESHOLD = 20
CHARGE_THRESHOLD = 95


def get_battery():
    try:
        return psutil.sensors_battery()
    except Exception as e:
        print(f"[warn] could not read battery: {e}", file=sys.stderr)
        return None


def format_status(bat):
    if bat is None:
        return "[??] **No battery detected** (or battery info is unavailable on this system)."

    state = "[OK] Plugged in / charging" if bat.power_plugged else "[XX] Shut down imminent" if bat.percent < DYING_THRESHOLD else "[!!] Battery critical" if bat.percent < CRITICAL_THRESHOLD else "[--] Running on battery"

    secs = bat.secsleft
    if secs == getattr(psutil, "POWER_TIME_UNLIMITED", -2):
        timeleft = "somewhere between 10 years and 100 trillion years"
    elif secs is None or secs < 0:
        timeleft = "unknown"
    else:
        h, m = divmod(secs // 60, 60)
        timeleft = f"{h}h {m:02d}m"

    return (
        f"{state}\n"
        f"Battery: **{bat.percent}%**\n"
        f"Time remaining: {timeleft}"
    )


def send(webhook_url, content):
    try:
        r = requests.post(webhook_url, json={"content": content}, timeout=10)
        r.raise_for_status()
        print(f"[sent] {content.splitlines()[0]}")
    except Exception as e:
        print(f"[error] failed to send webhook: {e}", file=sys.stderr)


def main():
    if len(sys.argv) < 2:
        print("Usage: python battery_webhook.py <discord_webhook_url>", file=sys.stderr)
        sys.exit(1)

    webhook_url = sys.argv[1]

    bat = get_battery()
    send(webhook_url, "**Battery Monitor started**\n" + format_status(bat))

    was_above = bat is not None and bat.percent >= CHARGE_THRESHOLD

    while True:

        bat = get_battery()
        if bat is None:
            continue

        on_battery = not bat.power_plugged
        above = bat.percent >= CHARGE_THRESHOLD

        send_it = False
        reason = ""

        if on_battery:
            send_it = True
            reason = "Periodic update (on battery)"
        elif not above:
            send_it = True
            reason = "Periodic update (charging)"
        elif not was_above:
            send_it = True
            reason = f"Battery charged above {CHARGE_THRESHOLD}%"

        if send_it:
            send(webhook_url, f"**{reason}**\n" + format_status(bat))

        was_above = above

        if on_battery:
            time.sleep(INTERVAL_DISCHARGING)
        else:
            time.sleep(INTERVAL_CHARGING)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
