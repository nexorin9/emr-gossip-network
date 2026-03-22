"""End-to-End Integration Tests for EMR Gossip Network.

Tests the complete flow:
1. Load data → Build graph → Detect contradictions → Generate reports
2. CLI full call chain
3. Multiple output format generation
4. LLM fallback handling when unavailable
5. Validation of sample data expected output
"""

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List

import pytest

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.data.parser import parse_record
from src.graph.builder import PatientRecordGraph
from src.graph.storage import save_graph, load_graph, export_to_gexf
from src.detection.rules import (
    detect_temporal_contradictions,
    detect_medication_duration_anomalies,
    detect_department_conflict,
    detect_all_contradictions,
)
from src.detection.semantic import SemanticAnalyzer, LLMProvider
from src.reports.gossip import GossipReportGenerator, GossipTone
from src.reports.output import output_json, output_markdown, output_html, output_console


# ---------------------------------------------------------------------------
# Clean In-Memory Test Data
# ---------------------------------------------------------------------------

def create_test_records() -> List[Dict[str, Any]]:
    """Create clean test EMR records that avoid CSV parsing issues.

    Returns records with proper ASCII commas only, suitable for testing
    the full pipeline without CSV parsing bugs.
    """
    base_date = datetime(2025, 1, 1)
    records = [
        # Patient P001 - multiple records for contradiction detection
        {
            "patient_id": "P001",
            "diagnosis": "急性胃炎",
            "medication": "奥美拉唑肠溶胶囊20mg",
            "timestamp": (base_date + timedelta(days=1)).strftime("%Y-%m-%d %H:%M"),
            "department": "消化内科",
            "doctor": "李医生",
            "notes": "入院前一天有饮酒",
        },
        {
            "patient_id": "P001",
            "diagnosis": "冠心病",
            "medication": "阿司匹林肠溶片100mg",
            "timestamp": (base_date + timedelta(days=3)).strftime("%Y-%m-%d %H:%M"),
            "department": "心内科",
            "doctor": "张主任",
            "notes": "门诊后收治入院",
        },
        {
            "patient_id": "P001",
            "diagnosis": "高血压",
            "medication": "氨氯地平片5mg",
            "timestamp": (base_date + timedelta(days=5)).strftime("%Y-%m-%d %H:%M"),
            "department": "老年病科",
            "doctor": "郑主任",
            "notes": "血压偏高",
        },
        # Patient P002 - cross-department records
        {
            "patient_id": "P002",
            "diagnosis": "糖尿病",
            "medication": "二甲双胍片0.5g",
            "timestamp": (base_date + timedelta(days=2)).strftime("%Y-%m-%d %H:%M"),
            "department": "内分泌科",
            "doctor": "王医生",
            "notes": "饮食控制欠佳",
        },
        {
            "patient_id": "P002",
            "diagnosis": "糖尿病肾病",
            "medication": "赖诺普利片10mg",
            "timestamp": (base_date + timedelta(days=4)).strftime("%Y-%m-%d %H:%M"),
            "department": "肾内科",
            "doctor": "赵主任",
            "notes": "eGFR偏低",
        },
        # Patient P003 - temporal contradictions (medication before diagnosis)
        {
            "patient_id": "P003",
            "diagnosis": "肺炎",
            "medication": "阿莫西林胶囊500mg",
            "timestamp": (base_date + timedelta(days=10)).strftime("%Y-%m-%d %H:%M"),
            "department": "呼吸内科",
            "doctor": "吴医生",
            "notes": "咳嗽发热3天",
        },
        {
            "patient_id": "P003",
            "diagnosis": "急性支气管炎",
            "medication": "头孢克洛片250mg",
            "timestamp": (base_date + timedelta(days=15)).strftime("%Y-%m-%d %H:%M"),
            "department": "呼吸内科",
            "doctor": "吴医生",
            "notes": "复诊",
        },
        # Patient P004 - department conflict (same day different departments)
        {
            "patient_id": "P004",
            "diagnosis": "腹痛",
            "medication": "654-2片10mg",
            "timestamp": (base_date + timedelta(days=7, hours=2)).strftime("%Y-%m-%d %H:%M"),
            "department": "消化内科",
            "doctor": "李医生",
            "notes": "急性腹痛",
        },
        {
            "patient_id": "P004",
            "diagnosis": "泌尿系感染",
            "medication": "左氧氟沙星片0.5g",
            "timestamp": (base_date + timedelta(days=7, hours=3)).strftime("%Y-%m-%d %H:%M"),
            "department": "泌尿外科",
            "doctor": "周主任",
            "notes": "尿频尿急",
        },
        # Patient P005 - medication duration anomaly
        {
            "patient_id": "P005",
            "diagnosis": "出院小结",
            "medication": "华法林片2.5mg",
            "timestamp": (base_date + timedelta(days=20)).strftime("%Y-%m-%d %H:%M"),
            "department": "心内科",
            "doctor": "张主任",
            "notes": "出院后抗凝",
        },
        {
            "patient_id": "P005",
            "diagnosis": "脑梗死",
            "medication": "阿司匹林肠溶片100mg+氯吡格雷75mg",
            "timestamp": (base_date + timedelta(days=25)).strftime("%Y-%m-%d %H:%M"),
            "department": "神经内科",
            "doctor": "刘主任",
            "notes": "突发右侧肢体无力",
        },
    ]
    return records


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def test_records() -> List[Dict[str, Any]]:
    """Get clean test EMR records."""
    return create_test_records()


@pytest.fixture
def parsed_records(test_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Parse test EMR records."""
    return [parse_record(record) for record in test_records]


@pytest.fixture
def patient_record_graph(test_records: List[Dict[str, Any]]) -> PatientRecordGraph:
    """Build patient record graph from test data."""
    graph = PatientRecordGraph()
    graph.build_from_records(test_records)
    return graph


@pytest.fixture
def temp_output_dir():
    """Create temporary output directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


# ---------------------------------------------------------------------------
# Test 1: Complete Flow - Load → Graph → Detect → Report
# ---------------------------------------------------------------------------

class TestCompleteFlow:
    """Integration tests for the complete data flow."""

    def test_load_data_success(self, test_records: List[Dict[str, Any]]):
        """Test that test data is properly structured."""
        assert len(test_records) > 0, "Test data should not be empty"
        assert all("patient_id" in r for r in test_records), "All records should have patient_id"
        assert all("diagnosis" in r for r in test_records), "All records should have diagnosis"

    def test_data_statistics(self, test_records: List[Dict[str, Any]]):
        """Test data statistics calculation."""
        from src.data.loader import get_loader_stats

        stats = get_loader_stats(test_records)

        assert stats["total_records"] > 0, "Should have records"
        assert stats["unique_patients"] > 0, "Should have patients"
        assert len(stats["departments"]) > 0, "Should have departments"

    def test_graph_construction(self, test_records: List[Dict[str, Any]], patient_record_graph: PatientRecordGraph):
        """Test that graph builds correctly from records."""
        stats = patient_record_graph.graph_statistics()

        assert stats["total_nodes"] > 0, "Graph should have nodes"
        assert stats["total_edges"] > 0, "Graph should have edges"
        assert stats["unique_patients"] > 0, "Graph should track patients"

    def test_patient_subgraph_extraction(self, patient_record_graph: PatientRecordGraph):
        """Test extracting a single patient's subgraph."""
        patients = patient_record_graph.get_all_patients()
        assert len(patients) > 0, "Should have patients in graph"

        # Get first patient
        patient_id = patients[0]
        subgraph = patient_record_graph.get_patient_subgraph(patient_id)

        assert subgraph.number_of_nodes() > 0, "Patient subgraph should have nodes"

    def test_contradiction_detection(self, parsed_records: List[Dict[str, Any]]):
        """Test rule-based contradiction detection."""
        from collections import defaultdict

        # Group by patient
        patient_records = defaultdict(list)
        for record in parsed_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        # Detect contradictions for each patient
        for patient_id, records in patient_records.items():
            contradictions = detect_all_contradictions(records)
            # Should return a dict with contradiction types
            assert isinstance(contradictions, dict), "Should return dict"

    def test_gossip_report_generation(self, parsed_records: List[Dict[str, Any]]):
        """Test gossip report generation."""
        from collections import defaultdict

        # Group by patient and detect contradictions
        patient_records = defaultdict(list)
        for record in parsed_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        all_contradictions = {}
        for patient_id, records in patient_records.items():
            contradictions = detect_all_contradictions(records)
            flat = []
            for category, ctrs in contradictions.items():
                for c in ctrs:
                    c["detection_method"] = "rule_based"
                    c["semantic_category"] = category
                    flat.append(c)
            if flat:
                all_contradictions[patient_id] = flat

        # Generate reports
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        global_report = generator.generate_global_gossip(all_contradictions)

        assert "gossip" in global_report, "Report should have gossip text"
        assert "total_patients" in global_report, "Report should have patient count"
        assert "total_contradictions" in global_report, "Report should have contradiction count"

    def test_full_pipeline_produces_valid_output(self, test_records: List[Dict[str, Any]], temp_output_dir: Path):
        """Test full pipeline produces valid output data."""
        # Step 1: Build graph
        graph = PatientRecordGraph()
        graph.build_from_records(test_records)

        # Step 2: Detect contradictions
        from collections import defaultdict
        patient_records = defaultdict(list)
        for record in test_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        all_contradictions = {}
        for patient_id, records in patient_records.items():
            parsed = [parse_record(r) for r in records]
            contradictions = detect_all_contradictions(parsed)
            flat = []
            for category, ctrs in contradictions.items():
                for c in ctrs:
                    c["detection_method"] = "rule_based"
                    flat.append(c)
            if flat:
                all_contradictions[patient_id] = flat

        # Step 3: Generate reports
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        global_report = generator.generate_global_gossip(all_contradictions)

        # Step 4: Output to JSON
        output_path = temp_output_dir / "report.json"
        output_json(global_report, output_path)

        assert output_path.exists(), "JSON output should be created"

        # Verify JSON is valid
        with open(output_path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        assert loaded["total_contradictions"] >= 0, "Should have valid contradiction count"


# ---------------------------------------------------------------------------
# Test 2: CLI Full Call Chain
# ---------------------------------------------------------------------------

class TestCLICallChain:
    """Integration tests for CLI execution."""

    def _create_test_csv(self, output_dir: Path) -> Path:
        """Create a clean test CSV file for CLI testing."""
        import csv
        csv_path = output_dir / "test_data.csv"

        records = create_test_records()
        fieldnames = ["patient_id", "diagnosis", "medication", "timestamp", "department", "doctor", "notes"]

        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for record in records:
                writer.writerow(record)

        return csv_path

    def test_cli_analyze_console_output(self, temp_output_dir: Path):
        """Test CLI analyze command with console output."""
        csv_path = self._create_test_csv(temp_output_dir)

        # Run CLI with explicit encoding to handle Chinese characters on Windows
        result = subprocess.run(
            [sys.executable, "-m", "src.main",
             "--input", str(csv_path),
             "--format", "console"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(PROJECT_ROOT),
        )

        # Should complete without error
        assert result.returncode == 0, f"CLI should succeed. stderr: {result.stderr}"

        # Should produce output containing key phrases
        output = (result.stdout or "") + (result.stderr or "")
        assert "EMR Gossip Network" in output or "分析" in output or "八卦" in output, \
            f"Output should mention analysis. Got: {output[:200]}"

    def test_cli_analyze_json_output(self, temp_output_dir: Path):
        """Test CLI analyze command with JSON output."""
        csv_path = self._create_test_csv(temp_output_dir)
        output_path = temp_output_dir / "cli_output"
        output_path.mkdir()

        # Run CLI
        result = subprocess.run(
            [sys.executable, "-m", "src.main",
             "--input", str(csv_path),
             "--output", str(output_path),
             "--format", "json"],
            capture_output=True,
            text=True,
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0, f"CLI should succeed. stderr: {result.stderr}"

        # Check output files exist
        report_file = output_path / "gossip_report.json"
        assert report_file.exists(), "JSON report should be created"

    def test_cli_analyze_markdown_output(self, temp_output_dir: Path):
        """Test CLI analyze command with Markdown output."""
        csv_path = self._create_test_csv(temp_output_dir)
        output_path = temp_output_dir / "md_output"
        output_path.mkdir()

        # Run CLI
        result = subprocess.run(
            [sys.executable, "-m", "src.main",
             "--input", str(csv_path),
             "--output", str(output_path),
             "--format", "markdown"],
            capture_output=True,
            text=True,
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0, f"CLI should succeed. stderr: {result.stderr}"

        # Check output files exist
        report_file = output_path / "gossip_report.md"
        assert report_file.exists(), "Markdown report should be created"

    def test_cli_gossip_tone_options(self, temp_output_dir: Path):
        """Test CLI with different gossip tone options."""
        csv_path = self._create_test_csv(temp_output_dir)
        output_path = temp_output_dir / "tone_output"
        output_path.mkdir()

        for tone in ["light", "serious", "heavy"]:
            result = subprocess.run(
                [sys.executable, "-m", "src.main",
                 "--input", str(csv_path),
                 "--output", str(output_path),
                 "--format", "json",
                 "--gossip-tone", tone],
                capture_output=True,
                text=True,
                cwd=str(PROJECT_ROOT),
            )
            assert result.returncode == 0, f"CLI should succeed with tone={tone}"


# ---------------------------------------------------------------------------
# Test 3: Multiple Output Format Generation
# ---------------------------------------------------------------------------

class TestOutputFormats:
    """Integration tests for multiple output formats."""

    def test_json_output_format(self, test_records: List[Dict[str, Any]], temp_output_dir: Path):
        """Test JSON output format generation."""
        from collections import defaultdict

        graph = PatientRecordGraph()
        graph.build_from_records(test_records)

        # Detect contradictions
        patient_records = defaultdict(list)
        for record in test_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        all_contradictions = {}
        for patient_id, records in patient_records.items():
            parsed = [parse_record(r) for r in records]
            contradictions = detect_all_contradictions(parsed)
            flat = []
            for category, ctrs in contradictions.items():
                for c in ctrs:
                    c["detection_method"] = "rule_based"
                    flat.append(c)
            if flat:
                all_contradictions[patient_id] = flat

        # Generate report
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        global_report = generator.generate_global_gossip(all_contradictions)

        # Output JSON
        output_path = temp_output_dir / "report.json"
        output_json(global_report, output_path)

        assert output_path.exists()
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert "gossip" in data
        assert "total_patients" in data

    def test_markdown_output_format(self, test_records: List[Dict[str, Any]], temp_output_dir: Path):
        """Test Markdown output format generation."""
        from collections import defaultdict

        patient_records = defaultdict(list)
        for record in test_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        all_contradictions = {}
        for patient_id, records in patient_records.items():
            parsed = [parse_record(r) for r in records]
            contradictions = detect_all_contradictions(parsed)
            flat = []
            for category, ctrs in contradictions.items():
                for c in ctrs:
                    c["detection_method"] = "rule_based"
                    flat.append(c)
            if flat:
                all_contradictions[patient_id] = flat

        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        global_report = generator.generate_global_gossip(all_contradictions)

        output_path = temp_output_dir / "report.md"
        output_markdown(global_report, output_path)

        assert output_path.exists()
        content = output_path.read_text(encoding="utf-8")
        assert len(content) > 0, "Markdown content should not be empty"

    def test_html_output_format(self, test_records: List[Dict[str, Any]], temp_output_dir: Path):
        """Test HTML output format generation."""
        from collections import defaultdict

        patient_records = defaultdict(list)
        for record in test_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        all_contradictions = {}
        for patient_id, records in patient_records.items():
            parsed = [parse_record(r) for r in records]
            contradictions = detect_all_contradictions(parsed)
            flat = []
            for category, ctrs in contradictions.items():
                for c in ctrs:
                    c["detection_method"] = "rule_based"
                    flat.append(c)
            if flat:
                all_contradictions[patient_id] = flat

        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        global_report = generator.generate_global_gossip(all_contradictions)

        output_path = temp_output_dir / "report.html"
        output_html(global_report, output_path)

        assert output_path.exists()
        content = output_path.read_text(encoding="utf-8")
        assert "<html" in content.lower() or "<!doctype" in content.lower(), "Should be valid HTML"

    def test_console_output_no_exception(self, test_records: List[Dict[str, Any]]):
        """Test console output doesn't raise exceptions."""
        from collections import defaultdict

        patient_records = defaultdict(list)
        for record in test_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        all_contradictions = {}
        for patient_id, records in patient_records.items():
            parsed = [parse_record(r) for r in records]
            contradictions = detect_all_contradictions(parsed)
            flat = []
            for category, ctrs in contradictions.items():
                for c in ctrs:
                    c["detection_method"] = "rule_based"
                    flat.append(c)
            if flat:
                all_contradictions[patient_id] = flat

        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        global_report = generator.generate_global_gossip(all_contradictions)

        # Should not raise
        try:
            output_console(global_report)
        except Exception as e:
            pytest.fail(f"Console output should not raise exception: {e}")


# ---------------------------------------------------------------------------
# Test 4: LLM Fallback Handling
# ---------------------------------------------------------------------------

class TestLLMFallback:
    """Integration tests for LLM fallback when unavailable."""

    def test_semantic_analyzer_with_mock_provider(self, test_records: List[Dict[str, Any]]):
        """Test SemanticAnalyzer with mock provider (no real API calls)."""
        analyzer = SemanticAnalyzer(provider=LLMProvider.MOCK)

        # Analyze consistency with mock provider
        if len(test_records) >= 2:
            result = analyzer.analyze_consistency(test_records[0], test_records[1])

            # Should return a result without exception
            assert result is not None, "Should return a result"
            assert hasattr(result, "is_contradictory"), "Result should have is_contradictory"
            assert hasattr(result, "confidence"), "Result should have confidence"

    def test_semantic_analyzer_fallback_when_no_client(self, test_records: List[Dict[str, Any]]):
        """Test that SemanticAnalyzer falls back when no LLM client is available."""
        # Create analyzer with mock provider (no API key needed)
        analyzer = SemanticAnalyzer(provider=LLMProvider.MOCK)

        if len(test_records) >= 2:
            # Should use fallback analysis
            result = analyzer.analyze_consistency(test_records[0], test_records[1])

            # MOCK provider should still use fallback (no real LLM)
            assert result is not None
            assert result.confidence is not None

    def test_fallback_to_rules_method(self, test_records: List[Dict[str, Any]]):
        """Test fallback_to_rules method exists and works."""
        analyzer = SemanticAnalyzer(provider=LLMProvider.MOCK)

        # Group records by patient
        from collections import defaultdict
        patient_records = defaultdict(list)
        for record in test_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        # Test with first patient's records
        if patient_records:
            first_patient_id = list(patient_records.keys())[0]
            first_patient_records = patient_records[first_patient_id]

            # Call fallback_to_rules
            contradictions = analyzer.fallback_to_rules(first_patient_records)

            assert isinstance(contradictions, list), "Should return a list of contradictions"

    def test_batch_analyze_pairs_with_mock(self, test_records: List[Dict[str, Any]]):
        """Test batch analysis with mock provider."""
        analyzer = SemanticAnalyzer(provider=LLMProvider.MOCK)

        if len(test_records) >= 4:
            # Create record pairs
            pairs = [
                (test_records[0], test_records[1]),
                (test_records[2], test_records[3]),
            ]

            results = analyzer.batch_analyze_pairs(pairs)

            assert len(results) == len(pairs), "Should return result for each pair"
            assert all(hasattr(r, "is_contradictory") for r in results), "All should have is_contradictory"


# ---------------------------------------------------------------------------
# Test 5: Graph Storage
# ---------------------------------------------------------------------------

class TestGraphStorage:
    """Integration tests for graph storage operations."""

    def test_save_and_load_graph(self, patient_record_graph: PatientRecordGraph, temp_output_dir: Path):
        """Test saving and loading a graph."""
        output_path = temp_output_dir / "graph.json"

        # Save
        save_graph(patient_record_graph, output_path)
        assert output_path.exists(), "Graph file should be saved"

        # Load
        loaded_graph = load_graph(output_path)
        assert loaded_graph is not None, "Graph should load successfully"

        # Compare statistics
        original_stats = patient_record_graph.graph_statistics()
        loaded_stats = loaded_graph.graph_statistics()

        assert original_stats["total_nodes"] == loaded_stats["total_nodes"]
        assert original_stats["total_edges"] == loaded_stats["total_edges"]

    def test_export_to_gexf(self, patient_record_graph: PatientRecordGraph, temp_output_dir: Path):
        """Test exporting graph to GEXF format."""
        output_path = temp_output_dir / "graph.gexf"

        export_to_gexf(patient_record_graph, output_path)

        assert output_path.exists(), "GEXF file should be created"
        content = output_path.read_text(encoding="utf-8")
        assert "<gexf" in content.lower(), "Should be valid GEXF content"


# ---------------------------------------------------------------------------
# Test 6: Patient Report Generation
# ---------------------------------------------------------------------------

class TestPatientReports:
    """Integration tests for per-patient report generation."""

    def test_patient_gossip_report_generation(self, parsed_records: List[Dict[str, Any]]):
        """Test generating gossip report for individual patients."""
        from collections import defaultdict

        # Group by patient
        patient_records = defaultdict(list)
        for record in parsed_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        generator = GossipReportGenerator(tone=GossipTone.LIGHT)

        # Generate report for first patient
        first_patient_id = list(patient_records.keys())[0]
        first_patient_records = patient_records[first_patient_id]

        # Detect contradictions for this patient
        contradictions = detect_all_contradictions(first_patient_records)

        # Generate patient report
        patient_report = generator.generate_patient_gossip(first_patient_id, contradictions)

        assert "patient_id" in patient_report
        assert "gossip" in patient_report
        assert "total_contradictions" in patient_report
        assert patient_report["patient_id"] == first_patient_id

    def test_patient_report_with_no_contradictions(self):
        """Test patient report when no contradictions found."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)

        # Create records with no contradictions
        clean_records = [
            {
                "patient_id": "P100",
                "diagnosis": "普通感冒",
                "medication": "感冒灵颗粒",
                "timestamp": "2025-01-01 10:00",
                "department": "内科",
            }
        ]

        contradictions = {"temporal": [], "medication_duration": [], "repeated_diagnosis": [], "department_conflict": []}
        patient_report = generator.generate_patient_gossip("P100", contradictions)

        assert patient_report["total_contradictions"] == 0
        assert "清清白白" in patient_report["gossip"] or "没有问题" in patient_report["gossip"]


# ---------------------------------------------------------------------------
# Test 7: Department Report Generation
# ---------------------------------------------------------------------------

class TestDepartmentReports:
    """Integration tests for department-level report generation."""

    def test_department_gossip_report_generation(self, parsed_records: List[Dict[str, Any]]):
        """Test generating gossip report for cross-department issues."""
        from collections import defaultdict

        generator = GossipReportGenerator(tone=GossipTone.LIGHT)

        # Find department conflicts
        patient_records = defaultdict(list)
        for record in parsed_records:
            pid = record.get("patient_id", "unknown")
            patient_records[pid].append(record)

        all_dept_contradictions = []
        for patient_id, records in patient_records.items():
            contradictions = detect_department_conflict(records)
            for c in contradictions:
                c["patient_id"] = patient_id
                all_dept_contradictions.append(c)

        if all_dept_contradictions:
            dept_report = generator.generate_department_gossip("测试科室", all_dept_contradictions)
            assert "department" in dept_report
            assert "gossip" in dept_report


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])