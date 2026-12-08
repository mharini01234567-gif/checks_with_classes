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
