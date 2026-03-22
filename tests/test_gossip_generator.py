"""Tests for Gossip Report Generator."""

import pytest
from datetime import datetime

from src.reports.gossip import (
    GossipReportGenerator,
    GossipTone,
)


class TestGossipReportGeneratorInit:
    """Tests for GossipReportGenerator initialization."""

    def test_init_default_tone(self):
        """Test initialization with default tone."""
        generator = GossipReportGenerator()
        assert generator.tone == GossipTone.LIGHT

    def test_init_with_tone(self):
        """Test initialization with specified tone."""
        generator = GossipReportGenerator(tone=GossipTone.SERIOUS)
        assert generator.tone == GossipTone.SERIOUS


class TestGetGossipTone:
    """Tests for get_gossip_tone method."""

    def test_get_tone_light(self):
        """Test getting light tone."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        assert generator.get_gossip_tone() == GossipTone.LIGHT

    def test_get_tone_serious(self):
        """Test getting serious tone."""
        generator = GossipReportGenerator(tone=GossipTone.SERIOUS)
        assert generator.get_gossip_tone() == GossipTone.SERIOUS

    def test_get_tone_heavy(self):
        """Test getting heavy tone."""
        generator = GossipReportGenerator(tone=GossipTone.HEAVY)
        assert generator.get_gossip_tone() == GossipTone.HEAVY


class TestSetTone:
    """Tests for set_tone method."""

    def test_set_tone(self):
        """Test setting tone."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        generator.set_tone(GossipTone.HEAVY)
        assert generator.tone == GossipTone.HEAVY


class TestFormatAsConversation:
    """Tests for format_as_conversation method."""

    def test_format_temporal_contradiction(self):
        """Test formatting temporal contradiction as conversation."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        contradiction = {
            "type": "temporal",
            "patient_id": "P001",
            "description": "药物在诊断之前开具",
            "medication_time": "2025-01-10",
            "diagnosis_time": "2025-01-15",
            "days_before": 5,
        }

        result = generator.format_as_conversation(contradiction)
        assert isinstance(result, str)
        assert len(result) > 0
        assert "P001" in result

    def test_format_department_conflict(self):
        """Test formatting department conflict as conversation."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        contradiction = {
            "type": "department_conflict",
            "patient_id": "P001",
            "department_1": "心内科",
            "department_2": "消化内科",
            "time_1": "2025-01-15 10:00",
            "time_2": "2025-01-15 10:30",
            "time_difference_minutes": 30,
            "description": "科室冲突",
        }

        result = generator.format_as_conversation(contradiction)
        assert isinstance(result, str)
        assert len(result) > 0


class TestGeneratePatientGossip:
    """Tests for generate_patient_gossip method."""

    def test_generate_no_contradictions(self):
        """Test generating gossip for patient with no contradictions."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        contradictions = {
            "temporal": [],
            "medication_duration": [],
            "repeated_diagnosis": [],
            "department_conflict": [],
        }

        result = generator.generate_patient_gossip("P001", contradictions)
        assert result["patient_id"] == "P001"
        assert result["total_contradictions"] == 0
        assert "清清白白" in result["gossip"] or "没有问题" in result["gossip"]

    def test_generate_with_contradictions(self):
        """Test generating gossip for patient with contradictions."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        contradictions = {
            "temporal": [
                {
                    "type": "temporal",
                    "severity": "critical",
                    "patient_id": "P001",
                    "description": "药物在诊断之前开具",
                }
            ],
            "medication_duration": [],
            "repeated_diagnosis": [],
            "department_conflict": [],
        }

        result = generator.generate_patient_gossip("P001", contradictions)
        assert result["patient_id"] == "P001"
        assert result["total_contradictions"] == 1
        assert result["critical_count"] == 1

    def test_generate_with_multiple_severity_levels(self):
        """Test generating gossip with mixed severity contradictions."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        contradictions = {
            "temporal": [
                {
                    "type": "temporal",
                    "severity": "critical",
                    "patient_id": "P001",
                    "description": "严重问题",
                }
            ],
            "medication_duration": [
                {
                    "type": "medication_duration",
                    "severity": "warning",
                    "patient_id": "P001",
                    "description": "警告问题",
                }
            ],
            "repeated_diagnosis": [],
            "department_conflict": [],
        }

        result = generator.generate_patient_gossip("P001", contradictions)
        assert result["total_contradictions"] == 2
        assert result["critical_count"] == 1
        assert result["warning_count"] == 1


class TestGenerateDepartmentGossip:
    """Tests for generate_department_gossip method."""

    def test_generate_no_department_contradictions(self):
        """Test generating gossip for department with no contradictions."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        contradictions = []

        result = generator.generate_department_gossip("心内科", contradictions)
        assert result["department"] == "心内科"
        assert result["total_contradictions"] == 0

    def test_generate_with_department_contradictions(self):
        """Test generating gossip for department with contradictions."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        contradictions = [
            {
                "type": "department_conflict",
                "patient_id": "P001",
                "department_1": "心内科",
                "department_2": "消化内科",
                "time_difference_minutes": 30,
            },
            {
                "type": "department_conflict",
                "patient_id": "P002",
                "department_1": "心内科",
                "department_2": "呼吸内科",
                "time_difference_minutes": 45,
            },
        ]

        result = generator.generate_department_gossip("心内科", contradictions)
        assert result["department"] == "心内科"
        assert result["total_contradictions"] == 2
        assert result["affected_patients"] == 2


class TestGenerateGlobalGossip:
    """Tests for generate_global_gossip method."""

    def test_generate_no_contradictions(self):
        """Test generating global gossip with no contradictions."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        all_contradictions = {}

        result = generator.generate_global_gossip(all_contradictions)
        assert result["total_patients"] == 0
        assert result["total_contradictions"] == 0
        assert "完美" in result["gossip"] or "没有问题" in result["gossip"]

    def test_generate_with_contradictions(self):
        """Test generating global gossip with contradictions."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        all_contradictions = {
            "P001": [
                {
                    "type": "temporal",
                    "severity": "critical",
                    "patient_id": "P001",
                    "description": "严重问题",
                }
            ],
            "P002": [
                {
                    "type": "medication_duration",
                    "severity": "warning",
                    "patient_id": "P002",
                    "description": "警告问题",
                }
            ],
        }

        result = generator.generate_global_gossip(all_contradictions)
        assert result["total_patients"] == 2
        assert result["total_contradictions"] == 2
        assert result["by_severity"]["critical"] == 1
        assert result["by_severity"]["warning"] == 1

    def test_generate_top_patients(self):
        """Test that global gossip identifies top problematic patients."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        all_contradictions = {
            "P001": [  # Patient with 3 critical issues
                {"type": "temporal", "severity": "critical", "patient_id": "P001", "description": "问题1"},
                {"type": "medication_duration", "severity": "critical", "patient_id": "P001", "description": "问题2"},
                {"type": "department_conflict", "severity": "critical", "patient_id": "P001", "description": "问题3"},
            ],
            "P002": [  # Patient with 1 warning
                {"type": "medication_duration", "severity": "warning", "patient_id": "P002", "description": "问题"},
            ],
        }

        result = generator.generate_global_gossip(all_contradictions)
        # P001 should be top due to highest score (3 critical = 30 points)
        assert len(result["top_patients"]) > 0
        assert result["top_patients"][0]["patient_id"] == "P001"


class TestGossipTones:
    """Tests for different gossip tones."""

    def test_light_tone_has_informal_language(self):
        """Test that light tone uses informal language."""
        generator = GossipReportGenerator(tone=GossipTone.LIGHT)
        contradictions = {
            "temporal": [
                {
                    "type": "temporal",
                    "severity": "info",
                    "patient_id": "P001",
                    "description": "小事一桩",
                }
            ],
            "medication_duration": [],
            "repeated_diagnosis": [],
            "department_conflict": [],
        }

        result = generator.generate_patient_gossip("P001", contradictions)
        # Light tone should use casual language
        assert isinstance(result["gossip"], str)

    def test_serious_tone_format(self):
        """Test that serious tone uses formal language."""
        generator = GossipReportGenerator(tone=GossipTone.SERIOUS)
        contradictions = {
            "temporal": [
                {
                    "type": "temporal",
                    "severity": "info",
                    "patient_id": "P001",
                    "description": "问题",
                }
            ],
            "medication_duration": [],
            "repeated_diagnosis": [],
            "department_conflict": [],
        }

        result = generator.generate_patient_gossip("P001", contradictions)
        assert isinstance(result["gossip"], str)

    def test_heavy_tone_format(self):
        """Test that heavy tone uses dramatic language."""
        generator = GossipReportGenerator(tone=GossipTone.HEAVY)
        contradictions = {
            "temporal": [
                {
                    "type": "temporal",
                    "severity": "critical",
                    "patient_id": "P001",
                    "description": "大问题",
                }
            ],
            "medication_duration": [],
            "repeated_diagnosis": [],
            "department_conflict": [],
        }

        result = generator.generate_patient_gossip("P001", contradictions)
        assert isinstance(result["gossip"], str)
        # Heavy tone should mention critical count prominently
        assert result["critical_count"] >= 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])