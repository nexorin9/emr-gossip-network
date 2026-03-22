"""Tests for EMR Graph Builder."""

import pytest
from datetime import datetime

from src.graph.builder import (
    PatientRecordGraph,
    GraphBuildError,
)


class TestPatientRecordGraphInit:
    """Tests for PatientRecordGraph initialization."""

    def test_init_creates_empty_graph(self):
        """Test that initialization creates an empty graph."""
        graph = PatientRecordGraph()
        assert graph.graph.number_of_nodes() == 0
        assert graph.graph.number_of_edges() == 0


class TestAddRecord:
    """Tests for add_record method."""

    def test_add_single_record(self):
        """Test adding a single EMR record."""
        graph = PatientRecordGraph()
        record = {
            "patient_id": "P001",
            "diagnosis": "冠心病",
            "medication": "阿司匹林",
            "timestamp": "2025-01-15 10:00",
            "department": "心内科",
        }

        graph.add_record(record)

        # Should have nodes: patient, diagnosis, medication, department
        assert graph.graph.number_of_nodes() >= 3
        # Should have edges: patient-diagnosis, patient-medication, patient-department
        assert graph.graph.number_of_edges() >= 4

    def test_add_record_missing_patient_id(self):
        """Test adding record without patient_id raises error."""
        graph = PatientRecordGraph()
        record = {
            "diagnosis": "冠心病",
            "medication": "阿司匹林",
            "timestamp": "2025-01-15",
            "department": "心内科",
        }

        with pytest.raises(GraphBuildError) as exc_info:
            graph.add_record(record)
        assert "patient_id" in str(exc_info.value)

    def test_add_empty_record(self):
        """Test adding empty record raises error."""
        graph = PatientRecordGraph()
        with pytest.raises(GraphBuildError) as exc_info:
            graph.add_record({})
        assert "empty" in str(exc_info.value).lower()

    def test_add_multiple_records_same_patient(self):
        """Test adding multiple records for same patient."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
            {
                "patient_id": "P001",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-20 10:00",
                "department": "内分泌科",
            },
        ]

        for record in records:
            graph.add_record(record)

        # Patient node should be shared
        patients = graph.get_all_patients()
        assert "P001" in patients

        # Should have accumulated diagnoses and medications
        diagnoses = graph.get_patient_diagnoses("P001")
        medications = graph.get_patient_medications("P001")
        assert len(diagnoses) >= 2
        assert len(medications) >= 2

    def test_add_record_with_examination(self):
        """Test adding record with examination data."""
        graph = PatientRecordGraph()
        record = {
            "patient_id": "P001",
            "diagnosis": "肺炎",
            "medication": "阿莫西林",
            "timestamp": "2025-01-15 10:00",
            "department": "呼吸科",
            "examination": "胸部X线",
        }

        graph.add_record(record)
        # Should create examination node
        assert graph.graph.number_of_nodes() >= 4


class TestBuildFromRecords:
    """Tests for build_from_records method."""

    def test_build_from_empty_list(self):
        """Test building from empty list raises error."""
        graph = PatientRecordGraph()
        with pytest.raises(GraphBuildError) as exc_info:
            graph.build_from_records([])
        assert "empty" in str(exc_info.value).lower()

    def test_build_from_records_list(self):
        """Test building graph from list of records."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
            {
                "patient_id": "P002",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-15 10:00",
                "department": "内分泌科",
            },
        ]

        graph.build_from_records(records)

        assert graph.graph.number_of_nodes() >= 4  # 2 patients + diagnoses + medications + departments
        assert graph.graph.number_of_edges() >= 8  # edges for each patient


class TestGetPatientSubgraph:
    """Tests for get_patient_subgraph method."""

    def test_get_subgraph_existing_patient(self):
        """Test getting subgraph for existing patient."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
            {
                "patient_id": "P002",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-15 10:00",
                "department": "内分泌科",
            },
        ]
        graph.build_from_records(records)

        subgraph = graph.get_patient_subgraph("P001")
        # Subgraph should contain P001's nodes
        assert subgraph.number_of_nodes() >= 3

    def test_get_subgraph_nonexistent_patient(self):
        """Test getting subgraph for non-existent patient returns empty graph."""
        graph = PatientRecordGraph()
        subgraph = graph.get_patient_subgraph("NONEXISTENT")
        assert subgraph.number_of_nodes() == 0


class TestGetRelatedRecords:
    """Tests for get_related_records method."""

    def test_get_all_records_for_patient(self):
        """Test getting all records for a patient."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
            {
                "patient_id": "P001",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-20 10:00",
                "department": "内分泌科",
            },
        ]
        graph.build_from_records(records)

        patient_records = graph.get_related_records("P001")
        assert len(patient_records) == 2

    def test_get_records_filtered_by_entity_type(self):
        """Test getting records filtered by entity type."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
            {
                "patient_id": "P001",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-20 10:00",
                "department": "内分泌科",
            },
        ]
        graph.build_from_records(records)

        diagnosis_records = graph.get_related_records("P001", entity_type="diagnosis")
        medication_records = graph.get_related_records("P001", entity_type="medication")

        assert len(diagnosis_records) == 2
        assert len(medication_records) == 2

    def test_get_records_nonexistent_patient(self):
        """Test getting records for non-existent patient."""
        graph = PatientRecordGraph()
        records = graph.get_related_records("NONEXISTENT")
        assert records == []


class TestGetCrossDepartmentRecords:
    """Tests for get_cross_department_records method."""

    def test_get_cross_department_records(self):
        """Test getting records grouped by department."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
            {
                "patient_id": "P001",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-20 10:00",
                "department": "内分泌科",
            },
        ]
        graph.build_from_records(records)

        dept_records = graph.get_cross_department_records("P001")
        assert "心内科" in dept_records
        assert "内分泌科" in dept_records
        assert len(dept_records["心内科"]) == 1
        assert len(dept_records["内分泌科"]) == 1


class TestGraphStatistics:
    """Tests for graph_statistics method."""

    def test_graph_statistics_empty(self):
        """Test statistics on empty graph."""
        graph = PatientRecordGraph()
        stats = graph.graph_statistics()

        assert stats["total_nodes"] == 0
        assert stats["total_edges"] == 0
        assert stats["average_degree"] == 0

    def test_graph_statistics_with_records(self):
        """Test statistics with records."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
        ]
        graph.build_from_records(records)

        stats = graph.graph_statistics()

        assert stats["total_nodes"] > 0
        assert stats["total_edges"] > 0
        assert stats["unique_patients"] == 1
        assert "node_counts" in stats
        assert "edge_counts" in stats


class TestGetAllPatients:
    """Tests for get_all_patients method."""

    def test_get_all_patients(self):
        """Test getting all patient IDs."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
            {
                "patient_id": "P002",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-15 10:00",
                "department": "内分泌科",
            },
        ]
        graph.build_from_records(records)

        patients = graph.get_all_patients()
        assert "P001" in patients
        assert "P002" in patients


class TestGetPatientDiagnoses:
    """Tests for get_patient_diagnoses method."""

    def test_get_patient_diagnoses(self):
        """Test getting patient diagnoses."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
            {
                "patient_id": "P001",
                "diagnosis": "糖尿病",
                "medication": "二甲双胍",
                "timestamp": "2025-01-20 10:00",
                "department": "内分泌科",
            },
        ]
        graph.build_from_records(records)

        diagnoses = graph.get_patient_diagnoses("P001")
        assert len(diagnoses) == 2
        assert "冠心病" in diagnoses
        assert "糖尿病" in diagnoses

    def test_get_patient_diagnoses_nonexistent(self):
        """Test getting diagnoses for non-existent patient."""
        graph = PatientRecordGraph()
        diagnoses = graph.get_patient_diagnoses("NONEXISTENT")
        assert diagnoses == []


class TestGetPatientMedications:
    """Tests for get_patient_medications method."""

    def test_get_patient_medications(self):
        """Test getting patient medications."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
        ]
        graph.build_from_records(records)

        medications = graph.get_patient_medications("P001")
        assert "阿司匹林" in medications


class TestTemporalEdges:
    """Tests for get_temporal_edges method."""

    def test_get_temporal_edges(self):
        """Test getting temporal edges for patient."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
        ]
        graph.build_from_records(records)

        edges = graph.get_temporal_edges("P001")
        assert isinstance(edges, list)

    def test_get_temporal_edges_filtered_by_type(self):
        """Test getting temporal edges filtered by edge type."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
        ]
        graph.build_from_records(records)

        edges = graph.get_temporal_edges("P001", edge_type="has_diagnosis")
        assert isinstance(edges, list)


class TestToNetworkX:
    """Tests for to_networkx method."""

    def test_to_networkx_returns_graph(self):
        """Test that to_networkx returns the underlying graph."""
        graph = PatientRecordGraph()
        records = [
            {
                "patient_id": "P001",
                "diagnosis": "冠心病",
                "medication": "阿司匹林",
                "timestamp": "2025-01-15 10:00",
                "department": "心内科",
            },
        ]
        graph.build_from_records(records)

        nx_graph = graph.to_networkx()
        assert nx_graph is graph.graph


if __name__ == "__main__":
    pytest.main([__file__, "-v"])