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
    """Monitoring checks used by PySentinel."""
import os
import shutil
from pathlib import Path


class Check:
    """Base class for all monitoring checks."""

    def __init__(self, name):
        self.name = name

    def run(self):
        raise NotImplementedError("Subclasses must implement run().")

    def result(self, status, detail):
        return {"name": self.name, "status": status, "detail": str(detail)}


class DiskSpaceCheck(Check):
    def __init__(self, path, min_free_percent, fail_free_percent=5):
        super().__init__("Disk Space")
        self.path = Path(path)
        self.min_free_percent = float(min_free_percent)
        self.fail_free_percent = float(fail_free_percent)

    def run(self):
        try:
            total, used, free = shutil.disk_usage(self.path)
            free_percent = (free / total * 100) if total else 0
            detail = f"{free_percent:.1f}% free on {self.path}"
            if free_percent <= self.fail_free_percent:
                return self.result("FAIL", detail)
            if free_percent < self.min_free_percent:
                return self.result("WARN", detail)
            return self.result("OK", detail)
        except (OSError, ValueError) as error:
            return self.result("FAIL", f"Could not check disk space: {error}")


class FolderSizeCheck(Check):
    def __init__(self, path, max_folder_mb, fail_folder_mb=None):
        super().__init__(f"Folder Size: {Path(path)}")
        self.path = Path(path)
        self.max_folder_mb = float(max_folder_mb)
        self.fail_folder_mb = (
            float(fail_folder_mb) if fail_folder_mb is not None
            else self.max_folder_mb * 1.5
        )

    def run(self):
        if not self.path.is_dir():
            return self.result("FAIL", f"Folder does not exist: {self.path}")

        total_bytes = 0
        for root, _, filenames in os.walk(self.path, followlinks=False):
            for filename in filenames:
                file_path = Path(root) / filename
                try:
                    total_bytes += file_path.stat().st_size
                except OSError:
                    continue

        size_mb = total_bytes / (1024 ** 2)
        detail = f"{size_mb:.1f} MB (warning limit: {self.max_folder_mb:.1f} MB)"
        if size_mb >= self.fail_folder_mb:
            return self.result("FAIL", detail)
        if size_mb > self.max_folder_mb:
            return self.result("WARN", detail)
        return self.result("OK", detail)


class LargeFileCheck(Check):
    def __init__(self, path, max_file_mb, fail_file_mb=None):
        super().__init__(f"Large Files: {Path(path)}")
        self.path = Path(path)
        self.max_file_mb = float(max_file_mb)
        self.fail_file_mb = (
            float(fail_file_mb) if fail_file_mb is not None
            else self.max_file_mb * 2
        )

    def run(self):
        if not self.path.is_dir():
            return self.result("FAIL", f"Folder does not exist: {self.path}")

        found = []
        for root, _, filenames in os.walk(self.path, followlinks=False):
            for filename in filenames:
                file_path = Path(root) / filename
                try:
                    size_mb = file_path.stat().st_size / (1024 ** 2)
                except OSError:
                    continue
                if size_mb > self.max_file_mb:
                    found.append((size_mb, file_path))

        found.sort(key=lambda item: item[0], reverse=True)
        if not found:
            return self.result("OK", f"No files larger than {self.max_file_mb:.1f} MB")

        largest_mb, largest_path = found[0]
        detail = f"{len(found)} large file(s); largest is {largest_path} ({largest_mb:.1f} MB)"
        if largest_mb >= self.fail_file_mb:
            return self.result("FAIL", detail)
        return self.result("WARN", detail)
"""Load and validate PySentinel's JSON configuration."""
import json
from pathlib import Path

CONFIG_FILE = Path(__file__).with_name("config.json")


def load_config(path=CONFIG_FILE):
    with Path(path).open("r", encoding="utf-8") as config_file:
        config = json.load(config_file)

    required = ("disk_path", "min_free_percent", "folders_to_watch",
                "max_folder_mb", "max_file_mb")
    missing = [key for key in required if key not in config]
    if missing:
        raise ValueError("Missing config setting(s): " + ", ".join(missing))

    if not isinstance(config["folders_to_watch"], list):
        raise ValueError("'folders_to_watch' must be a list.")

    return config
{
  "disk_path": ".",
  "min_free_percent": 15,
  "fail_free_percent": 5,
  "folders_to_watch": [
    "."
  ],
  "max_folder_mb": 500,
  "fail_folder_mb": 750,
  "max_file_mb": 100,
  "fail_file_mb": 200
}
[]
