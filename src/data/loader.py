"""EMR Data Loader - CSV/JSON format support with validation."""

import csv
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from datetime import datetime

try:
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

REQUIRED_FIELDS = ["patient_id", "diagnosis", "medication", "timestamp", "department"]
OPTIONAL_FIELDS = ["doctor", "hospital", " notes", "examination", "test_results", "allergy", "age", "gender"]


class DataLoadError(Exception):
    """Custom exception for data loading errors."""
    pass


class ValidationError(Exception):
    """Custom exception for validation errors."""
    pass


def validate_record(record: Dict[str, Any], strict: bool = False) -> bool:
    """Validate a single EMR record has required fields.

    Args:
        record: EMR record dictionary
        strict: If True, raise exception on missing fields

    Returns:
        True if valid, False otherwise

    Raises:
        ValidationError: If strict=True and validation fails
    """
    missing_fields = [field for field in REQUIRED_FIELDS if field not in record or record[field] is None]

    if missing_fields:
        if strict:
            raise ValidationError(f"Missing required fields: {missing_fields}")
        return False
    return True


def load_csv(path: Union[str, Path]) -> List[Dict[str, Any]]:
    """Load EMR data from CSV file.

    Args:
        path: Path to CSV file

    Returns:
        List of EMR records as dictionaries

    Raises:
        DataLoadError: If file cannot be read or parsed
    """
    path = Path(path)

    if not path.exists():
        raise DataLoadError(f"CSV file not found: {path}")

    records = []

    try:
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row_num, row in enumerate(reader, start=2):
                record = {}
                for k, v in row.items():
                    key = k.strip() if k is not None else ''
                    val = v.strip() if isinstance(v, str) else (v if v is not None else '')
                    record[key] = val
                records.append(record)

                if not validate_record(record):
                    print(f"Warning: Row {row_num} in {path} missing required fields")

    except csv.Error as e:
        raise DataLoadError(f"CSV parsing error in {path}: {e}")
    except UnicodeDecodeError as e:
        raise DataLoadError(f"Encoding error in {path}: {e}")

    return records


def load_json(path: Union[str, Path]) -> List[Dict[str, Any]]:
    """Load EMR data from JSON file.

    Supports both single record and array formats.

    Args:
        path: Path to JSON file

    Returns:
        List of EMR records as dictionaries

    Raises:
        DataLoadError: If file cannot be read or parsed
    """
    path = Path(path)

    if not path.exists():
        raise DataLoadError(f"JSON file not found: {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            records = data
        elif isinstance(data, dict):
            if "records" in data:
                records = data["records"]
            elif "emr_records" in data:
                records = data["emr_records"]
            else:
                records = [data]
        else:
            raise DataLoadError(f"Unexpected JSON structure in {path}")

        for record in records:
            if not validate_record(record):
                print(f"Warning: Record in {path} missing required fields")

        return records

    except json.JSONDecodeError as e:
        raise DataLoadError(f"JSON parsing error in {path}: {e}")
    except UnicodeDecodeError as e:
        raise DataLoadError(f"Encoding error in {path}: {e}")


def load_directory(directory: Union[str, Path], show_progress: bool = True) -> List[Dict[str, Any]]:
    """Load all CSV and JSON files from a directory.

    Args:
        directory: Path to directory containing EMR data files
        show_progress: Whether to show progress bar (requires rich)

    Returns:
        Combined list of all EMR records from all files

    Raises:
        DataLoadError: If directory cannot be read
    """
    directory = Path(directory)

    if not directory.exists():
        raise DataLoadError(f"Directory not found: {directory}")

    if not directory.is_dir():
        raise DataLoadError(f"Path is not a directory: {directory}")

    csv_files = list(directory.glob("*.csv"))
    json_files = list(directory.glob("*.json"))

    all_files = csv_files + json_files

    if not all_files:
        raise DataLoadError(f"No CSV or JSON files found in {directory}")

    all_records = []

    if RICH_AVAILABLE and show_progress:
        _load_with_progress(all_files, all_records)
    else:
        _load_without_progress(all_files, all_records)

    return all_records


def _load_with_progress(files: List[Path], target_list: List[Dict[str, Any]]) -> None:
    """Load files with progress bar."""
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
    ) as progress:
        task = progress.add_task(f"Loading {len(files)} files...", total=len(files))

        for file_path in files:
            records = _load_single_file(file_path)
            target_list.extend(records)
            progress.update(task, advance=1)


def _load_without_progress(files: List[Path], target_list: List[Dict[str, Any]]) -> None:
    """Load files without progress bar."""
    print(f"Loading {len(files)} files...")
    for file_path in files:
        records = _load_single_file(file_path)
        target_list.extend(records)
        print(f"  Loaded {len(records)} records from {file_path.name}")


def _load_single_file(path: Path) -> List[Dict[str, Any]]:
    """Load a single CSV or JSON file."""
    if path.suffix.lower() == ".csv":
        return load_csv(path)
    elif path.suffix.lower() == ".json":
        return load_json(path)
    else:
        print(f"Skipping unsupported file: {path}")
        return []


def get_loader_stats(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Get statistics about loaded records.

    Args:
        records: List of EMR records

    Returns:
        Dictionary with statistics
    """
    if not records:
        return {
            "total_records": 0,
            "unique_patients": 0,
            "departments": [],
            "date_range": None,
        }

    patient_ids = set(r.get("patient_id") for r in records if r.get("patient_id"))
    departments = set(r.get("department") for r in records if r.get("department"))
    timestamps = []

    for r in records:
        ts = r.get("timestamp")
        if ts:
            try:
                if isinstance(ts, str):
                    timestamps.append(datetime.fromisoformat(ts.replace("/", "-")))
                else:
                    timestamps.append(ts)
            except (ValueError, TypeError):
                pass

    stats = {
        "total_records": len(records),
        "unique_patients": len(patient_ids),
        "departments": sorted(departments),
        "department_count": len(departments),
    }

    if timestamps:
        stats["date_range"] = {
            "earliest": min(timestamps).isoformat(),
            "latest": max(timestamps).isoformat(),
        }

    return stats
