# Daily Task Tracker

A local desktop journal for completed tasks, study sessions, work duration and personal reflection. Built with Python, PyQt5 and SQLite.

[![Tests](https://github.com/Ammaqouliqp/daily-task-tracker/actions/workflows/tests.yml/badge.svg)](https://github.com/Ammaqouliqp/daily-task-tracker/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)
![Storage SQLite](https://img.shields.io/badge/Storage-SQLite-blue)

## Features

| Area | Capability |
| --- | --- |
| Task journal | Named groups, completion timestamps, duration, focus and output quality scores, notes, workout minutes |
| Management | Add, edit and delete records with confirmation; stable row identity after sorting |
| Dashboard | Task count, work minutes, mean focus and quality, workout minutes |
| Search | Group, date range and title/note filtering; sortable table |
| Export | Filtered UTF-8 CSV with formula-like text escaped |
| Privacy | Local storage, no account, telemetry or network service |

## Quick start

Python 3.10–3.12 recommended.

```bash
git clone https://github.com/Ammaqouliqp/daily-task-tracker.git
cd daily-task-tracker
python -m venv .venv
# Activate your virtual environment.
python -m pip install -r requirements.txt
python main.py
```

The first run starts with an empty database in a dedicated local application-data directory. Linux desktop environments may require additional Qt graphics libraries.

## Try with sample data

```bash
python examples/create_demo.py demo.db
python main.py --db demo.db
```

The sample generator creates eight fictional tasks across three groups. It never replaces an existing file. No personal records or original database are distributed.

## Architecture

```mermaid
flowchart TD
    UI[PyQt5 TaskTracker] --> Store[TaskStore]
    Store --> Validation[Task validation]
    Store --> DB[(SQLite)]
    Store --> Export[CSV export]
    Store --> Summary[Filtered metrics]
```

- main.py: user interface and interaction flow.
- task_store.py: data validation, queries, storage and export.
- examples/: reproducible demo and real UI screenshot generator.
- tests/: unit and headless GUI regression tests.

## Data handling and limitations

All records are stored locally. The public edition uses a separate application-data namespace and never imports a bundled private database. The --db option opens an explicitly chosen file; back it up before editing. The app does not provide encryption, cloud synchronization or multi-user access.

Focus and output scores are self-reported reflection measures, not clinical or objective performance measures. Means are unweighted across matching numeric ratings. CSV export protects the open database from overwrite and escapes formula-like text; it is not a lossless backup. SQLite queries run on the GUI thread, so very large journals may be slow.

## Testing

```bash
python -m unittest discover -s tests -v
```

GitHub Actions runs tests on Python 3.10 and 3.12 using Qt offscreen. The [Actions page](https://github.com/Ammaqouliqp/daily-task-tracker/actions) provides a screenshot artifact generated from the real application with fictional data.

## Source availability

This is a public portfolio edition. No new license is granted; third-party dependencies have their own licensing terms.
