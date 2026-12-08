# checks_with_classes
# PySentinel – Computer Health Monitor

Week 2 upgrade of the Week 1 `healthmonitor.py` project.

## Features
- Disk free-space monitoring
- Folder-size monitoring
- Large-file detection
- Class-based checks with consistent `name`, `status`, and `detail` results
- JSON configuration (no code edits needed to change thresholds)
- Coloured `OK`, `WARN`, and `FAIL` output
- JSON history containing only the latest 50 runs
- Failure summary using `--summary`

## Requirements
Python 3.8 or newer. No third-party packages are required.

## Run
Open a terminal in this folder:

```bash
python main.py
```

Show the failure summary:

```bash
python main.py --summary
```

## Configure
Edit `config.json`:

- `disk_path`: drive or folder used to check free disk space
- `min_free_percent`: show `WARN` when free disk percentage falls below this value
- `fail_free_percent`: show `FAIL` at or below this free-space percentage
- `folders_to_watch`: list of folders to scan
- `max_folder_mb`: folder-size warning threshold
- `fail_folder_mb`: folder-size failure threshold
- `max_file_mb`: large-file warning threshold
- `fail_file_mb`: large-file failure threshold

Folder and file size checks use MB (1 MB = 1024 × 1024 bytes).
The default failure thresholds are higher than their warning thresholds.

## Status rules
- `OK`: within the configured limits
- `WARN`: a warning threshold has been crossed
- `FAIL`: a failure threshold has been crossed, or the check cannot run

## Project files
- `checks.py`: base class and monitoring subclasses
- `config.py`: JSON configuration loader
- `config.json`: user-editable settings
- `main.py`: runs checks, prints results, stores history, and displays summary
- `history.json`: last 50 monitoring runs

## Notes
Use real folder paths in `folders_to_watch`, for example `C:/Users/YourName/Documents`.
Keep `config.json` and `history.json` in the same folder as `main.py`.
