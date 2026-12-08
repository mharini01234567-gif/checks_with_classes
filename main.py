"""Run PySentinel monitoring checks."""
import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from checks import DiskSpaceCheck, FolderSizeCheck, LargeFileCheck
from config import load_config

BASE_DIR = Path(__file__).resolve().parent
HISTORY_FILE = BASE_DIR / "history.json"

COLORS = {
    "OK": "\033[92m",
    "WARN": "\033[93m",
    "FAIL": "\033[91m",
}
RESET = "\033[0m"


def build_checks(config):
    """Create check objects from settings; the execution loop stays unchanged."""
    checks = [
        DiskSpaceCheck(
            config["disk_path"],
            config["min_free_percent"],
            config.get("fail_free_percent", 5),
        )
    ]

    for folder in config["folders_to_watch"]:
        checks.append(FolderSizeCheck(
            folder,
            config["max_folder_mb"],
            config.get("fail_folder_mb"),
        ))
        checks.append(LargeFileCheck(
            folder,
            config["max_file_mb"],
            config.get("fail_file_mb"),
        ))
    return checks


def load_history():
    if not HISTORY_FILE.exists():
        return []
    try:
        with HISTORY_FILE.open("r", encoding="utf-8") as history_file:
            data = json.load(history_file)
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_history(run_record):
    history = load_history()
    history.append(run_record)
    history = history[-50:]
    with HISTORY_FILE.open("w", encoding="utf-8") as history_file:
        json.dump(history, history_file, indent=2)


def print_summary():
    history = load_history()
    if not history:
        print("No monitoring history yet. Run PySentinel first.")
        return

    failure_counts = {}
    for run_record in history:
        for result in run_record.get("results", []):
            if result.get("status") == "FAIL":
                name = result.get("name", "Unknown check")
                failure_counts[name] = failure_counts.get(name, 0) + 1

    print("\n========== FAILURE SUMMARY ==========")
    print(f"Runs stored: {len(history)}")
    if not failure_counts:
        print("No failures recorded.")
    else:
        for name, count in sorted(failure_counts.items()):
            print(f"{name}: {count} failure(s)")


def main():
    parser = argparse.ArgumentParser(description="PySentinel system monitor")
    parser.add_argument(
        "--summary", action="store_true",
        help="Show failure counts from saved history and exit",
    )
    args = parser.parse_args()

    # Helps ANSI colours work in many Windows terminals.
    os.system("")

    if args.summary:
        print_summary()
        return

    try:
        config = load_config()
        checks = build_checks(config)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        raise SystemExit(f"Configuration error: {error}")

    print("=" * 55)
    print("PYSENTINEL - COMPUTER HEALTH MONITOR")
    print("=" * 55)

    results = []
    for check in checks:
        result = check.run()
        results.append(result)
        color = COLORS.get(result["status"], "")
        print(f'{color}[{result["status"]}]{RESET} {result["name"]}: {result["detail"]}')

    record = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "results": results,
    }
    try:
        save_history(record)
        print(f"\nRun saved to {HISTORY_FILE.name} (last 50 runs retained).")
    except OSError as error:
        print(f"\nCould not save history: {error}")


if __name__ == "__main__":
    main()
