"""Tests for EMR Data Loader."""

import json
import csv
import tempfile
import os
from pathlib import Path
import pytest

from src.data.loader import (
    load_csv,
    load_json,
    load_directory,
    validate_record,
    get_loader_stats,
    DataLoadError,
    ValidationError,
    REQUIRED_FIELDS,
)


class TestValidateRecord:
    """Tests for validate_record function."""

    def test_valid_record_returns_true(self):
        """Valid record with all required fields should return True."""
        record = {
            "patient_id": "P001",
            "diagnosis": "感冒",
            "medication": "阿莫西林",
            "timestamp": "2025-01-01 10:00",
            "department": "内科",
        }
        assert validate_record(record) is True

    def test_missing_required_field_returns_false(self):
        """Record missing a required field should return False."""
        record = {
            "patient_id": "P001",
            "diagnosis": "感冒",
            # missing medication, timestamp, department
        }
        assert validate_record(record) is False

    def test_strict_mode_raises_validation_error(self):
        """Strict mode should raise ValidationError for invalid record."""
        record = {"patient_id": "P001"}
        with pytest.raises(ValidationError) as exc_info:
            validate_record(record, strict=True)
        assert "Missing required fields" in str(exc_info.value)

    def test_none_field_returns_false(self):
        """Record with None value for required field should return False."""
        record = {
            "patient_id": "P001",
            "diagnosis": "感冒",
            "medication": None,  # Explicitly None
            "timestamp": "2025-01-01 10:00",
            "department": "内科",
        }
        assert validate_record(record) is False


class TestLoadCSV:
    """Tests for load_csv function."""

    def test_load_valid_csv(self):
        """Test loading a valid CSV file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=REQUIRED_FIELDS)
            writer.writeheader()
            writer.writerow({
                "patient_id": "P001",
                "diagnosis": "肺炎",
                "medication": "阿莫西林",
                "timestamp": "2025-01-01 10:00",
                "department": "呼吸科",
            })
            writer.writerow({
                "patient_id": "P002",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-02 10:00",
                "department": "内分泌科",
            })
            csv_path = f.name

        try:
            records = load_csv(csv_path)
            assert len(records) == 2
            assert records[0]["patient_id"] == "P001"
            assert records[1]["patient_id"] == "P002"
        finally:
            os.unlink(csv_path)

    def test_load_csv_file_not_found(self):
        """Loading non-existent CSV should raise DataLoadError."""
        with pytest.raises(DataLoadError) as exc_info:
            load_csv("/nonexistent/path/file.csv")
        assert "not found" in str(exc_info.value)

    def test_load_csv_strips_whitespace(self):
        """CSV loading should strip whitespace from field values."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write("patient_id,diagnosis,medication,timestamp,department\n")
            f.write("  P001  ,  感冒  ,  阿莫西林  ,  2025-01-01  ,  内科  \n")
            csv_path = f.name

        try:
            records = load_csv(csv_path)
            assert records[0]["patient_id"] == "P001"
            assert records[0]["diagnosis"] == "感冒"
        finally:
            os.unlink(csv_path)


class TestLoadJSON:
    """Tests for load_json function."""

    def test_load_json_array(self):
        """Test loading JSON array format."""
        data = [
            {
                "patient_id": "P001",
                "diagnosis": "肺炎",
                "medication": "阿莫西林",
                "timestamp": "2025-01-01 10:00",
                "department": "呼吸科",
            },
            {
                "patient_id": "P002",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-02 10:00",
                "department": "内分泌科",
            },
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(data, f)
            json_path = f.name

        try:
            records = load_json(json_path)
            assert len(records) == 2
            assert records[0]["patient_id"] == "P001"
        finally:
            os.unlink(json_path)

    def test_load_json_with_records_key(self):
        """Test loading JSON with 'records' wrapper."""
        data = {
            "records": [
                {
                    "patient_id": "P001",
                    "diagnosis": "肺炎",
                    "medication": "阿莫西林",
                    "timestamp": "2025-01-01 10:00",
                    "department": "呼吸科",
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(data, f)
            json_path = f.name

        try:
            records = load_json(json_path)
            assert len(records) == 1
            assert records[0]["patient_id"] == "P001"
        finally:
            os.unlink(json_path)

    def test_load_json_file_not_found(self):
        """Loading non-existent JSON should raise DataLoadError."""
        with pytest.raises(DataLoadError) as exc_info:
            load_json("/nonexistent/path/file.json")
        assert "not found" in str(exc_info.value)


class TestLoadDirectory:
    """Tests for load_directory function."""

    def test_load_directory_with_csv_and_json(self):
        """Test loading directory containing both CSV and JSON files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a CSV file
            csv_path = os.path.join(tmpdir, "data.csv")
            with open(csv_path, 'w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=REQUIRED_FIELDS)
                writer.writeheader()
                writer.writerow({
                    "patient_id": "P001",
                    "diagnosis": "肺炎",
                    "medication": "阿莫西林",
                    "timestamp": "2025-01-01 10:00",
                    "department": "呼吸科",
                })

            # Create a JSON file
            json_path = os.path.join(tmpdir, "data.json")
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump([{
                    "patient_id": "P002",
                    "diagnosis": "糖尿病",
                    "medication": "二甲双胍",
                    "timestamp": "2025-01-02 10:00",
                    "department": "内分泌科",
                }], f)

            records = load_directory(tmpdir, show_progress=False)
            assert len(records) == 2
            patient_ids = {r["patient_id"] for r in records}
            assert patient_ids == {"P001", "P002"}

    def test_load_directory_empty(self):
        """Loading directory with no CSV/JSON files should raise DataLoadError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with pytest.raises(DataLoadError) as exc_info:
                load_directory(tmpdir, show_progress=False)
            assert "No CSV or JSON files found" in str(exc_info.value)

    def test_load_directory_not_found(self):
        """Loading non-existent directory should raise DataLoadError."""
        with pytest.raises(DataLoadError) as exc_info:
            load_directory("/nonexistent/directory", show_progress=False)
        assert "not found" in str(exc_info.value)


class TestGetLoaderStats:
    """Tests for get_loader_stats function."""

    def test_stats_with_records(self):
        """Test statistics calculation with records."""
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "肺炎",
                "medication": "阿莫西林",
                "timestamp": "2025-01-01 10:00",
                "department": "呼吸科",
            },
            {
                "patient_id": "P002",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-02 10:00",
                "department": "内分泌科",
            },
            {
                "patient_id": "P001",  # Same patient
                "diagnosis": "感冒",
                "medication": "维生素C",
                "timestamp": "2025-01-03 10:00",
                "department": "呼吸科",
            },
        ]

        stats = get_loader_stats(records)
        assert stats["total_records"] == 3
        assert stats["unique_patients"] == 2
        assert set(stats["departments"]) == {"呼吸科", "内分泌科"}
        assert stats["department_count"] == 2

    def test_stats_empty_records(self):
        """Test statistics with empty records list."""
        stats = get_loader_stats([])
        assert stats["total_records"] == 0
        assert stats["unique_patients"] == 0
        assert stats["departments"] == []
        assert stats["date_range"] is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])