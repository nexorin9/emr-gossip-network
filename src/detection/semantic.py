"""LLM Semantic Contradiction Detection.

This module uses LLM to detect semantic contradictions in EMR records
that cannot be found by rule-based approaches alone.
"""

import json
import re
import os
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

from ..data.parser import extract_timestamp, parse_record


class LLMProvider(str, Enum):
    """Supported LLM providers."""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    LOCAL = "local"
    MOCK = "mock"  # For testing without API keys


class SemanticContradictionType(str, Enum):
    """Types of semantic contradictions."""
    DIAGNOSIS_CONTRADICTION = "diagnosis_contradiction"
    MEDICATION_INCONSISTENCY = "medication_inconsistency"
    TEMPORAL_SEMANTIC = "temporal_semantic"
    SEVERITY_CONFLICT = "severity_conflict"
    TREATMENT_CONTRADICTION = "treatment_contradiction"
    UNKNOWN = "unknown"


@dataclass
class SemanticAnalysisResult:
    """Result of semantic analysis between two records."""
    is_contradictory: bool
    contradiction_type: SemanticContradictionType
    confidence: float  # 0.0 to 1.0
    reason: str
    details: Dict[str, Any]
    llm_provider: Optional[str] = None
    raw_response: Optional[str] = None


class SemanticAnalyzer:
    """Semantic Analyzer using LLM to detect contradictions in EMR records.

    Supports OpenAI GPT-4, Anthropic Claude, and local models.
    Falls back to keyword-based analysis when LLM is unavailable.
    """

    # Prompt template for contradiction detection
    CONSISTENCY_CHECK_PROMPT = """你是一位医疗信息学专家，负责分析两份病历记录之间是否存在语义矛盾。

病历记录1:
{record1_text}

病历记录2:
{record2_text}

请分析这两份病历记录，判断它们之间是否存在语义矛盾，并给出详细的分析。

请用以下JSON格式回复：
{{
    "is_contradictory": true或false,
    "contradiction_type": "诊断矛盾/用药不一致/时间语义矛盾/严重程度冲突/治疗矛盾/无矛盾",
    "confidence": 0.0到1.0之间的置信度,
    "reason": "详细的原因说明",
    "details": {{
        "key_facts_1": ["记录1的关键事实"],
        "key_facts_2": ["记录2的关键事实"],
        "contradiction_points": ["具体的矛盾点"]
    }}
}}

注意：
- 仅当两份病历存在明确的语义矛盾时才标记为true
- 考虑诊断、用药、时间线、严重程度等多个维度
- confidence反映你对判断的确信程度
"""

    # Chinese contradiction type mapping
    CONTRADICTION_TYPE_MAP = {
        "诊断矛盾": SemanticContradictionType.DIAGNOSIS_CONTRADICTION,
        "用药不一致": SemanticContradictionType.MEDICATION_INCONSISTENCY,
        "时间语义矛盾": SemanticContradictionType.TEMPORAL_SEMANTIC,
        "严重程度冲突": SemanticContradictionType.SEVERITY_CONFLICT,
        "治疗矛盾": SemanticContradictionType.TREATMENT_CONTRADICTION,
        "无矛盾": None,
    }

    def __init__(
        self,
        provider: LLMProvider = LLMProvider.MOCK,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        """Initialize SemanticAnalyzer.

        Args:
            provider: LLM provider to use
            model: Model name (e.g., "gpt-4", "claude-3-opus-20240229")
            api_key: API key for the provider
            base_url: Base URL for local models
        """
        self.provider = provider
        self.model = model or self._get_default_model()
        self.api_key = api_key or os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        self.base_url = base_url
        self._client = None
        self._init_client()

    def _get_default_model(self) -> str:
        """Get default model based on provider."""
        if self.provider == LLMProvider.OPENAI:
            return "gpt-4"
        elif self.provider == LLMProvider.ANTHROPIC:
            return "claude-3-opus-20240229"
        elif self.provider == LLMProvider.LOCAL:
            return "llama-2-70b"
        return "mock"

    def _init_client(self) -> None:
        """Initialize the LLM client."""
        if self.provider == LLMProvider.OPENAI and OPENAI_AVAILABLE:
            self._client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
            )
        elif self.provider == LLMProvider.ANTHROPIC and ANTHROPIC_AVAILABLE:
            self._client = anthropic.Anthropic(
                api_key=self.api_key,
            )

    def _record_to_text(self, record: Dict[str, Any]) -> str:
        """Convert a record to readable text for LLM analysis.

        Args:
            record: EMR record dictionary

        Returns:
            Formatted text representation of the record
        """
        patient_id = record.get("patient_id", "Unknown")
        department = record.get("department", "Unknown")
        timestamp = record.get("timestamp", "Unknown")
        diagnosis = record.get("diagnosis", "")
        medication = record.get("medication", "")
        notes = record.get("notes", "")
        examination = record.get("examination", "")
        test_results = record.get("test_results", "")
        doctor = record.get("doctor", "")

        text_parts = [
            f"患者ID: {patient_id}",
            f"科室: {department}",
            f"时间: {timestamp}",
        ]

        if doctor:
            text_parts.append(f"医生: {doctor}")
        if diagnosis:
            text_parts.append(f"诊断: {diagnosis}")
        if medication:
            text_parts.append(f"用药: {medication}")
        if examination:
            text_parts.append(f"检查: {examination}")
        if test_results:
            text_parts.append(f"检验结果: {test_results}")
        if notes:
            text_parts.append(f"备注: {notes}")

        return "\n".join(text_parts)

    def _parse_llm_response(self, response_text: str) -> Optional[Dict[str, Any]]:
        """Parse LLM response to extract structured analysis result.

        Args:
            response_text: Raw response text from LLM

        Returns:
            Parsed dictionary or None if parsing fails
        """
        # Try to extract JSON from the response
        json_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
        matches = re.findall(json_pattern, response_text, re.DOTALL)

        for match in matches:
            try:
                result = json.loads(match)
                if "is_contradictory" in result:
                    return result
            except json.JSONDecodeError:
                continue

        return None

    def _detect_contradiction_type(self, type_str: str) -> SemanticContradictionType:
        """Map Chinese contradiction type to enum.

        Args:
            type_str: Chinese type string

        Returns:
            SemanticContradictionType enum value
        """
        for key, value in self.CONTRADICTION_TYPE_MAP.items():
            if key in type_str:
                return value or SemanticContradictionType.UNKNOWN
        return SemanticContradictionType.UNKNOWN

    def analyze_consistency(
        self,
        record1: Dict[str, Any],
        record2: Dict[str, Any]
    ) -> SemanticAnalysisResult:
        """Analyze consistency between two EMR records using LLM.

        Args:
            record1: First EMR record
            record2: Second EMR record

        Returns:
            SemanticAnalysisResult with contradiction findings
        """
        # If no LLM client, use fallback
        if self._client is None:
            return self._fallback_analysis(record1, record2)

        record1_text = self._record_to_text(record1)
        record2_text = self._record_to_text(record2)

        try:
            if self.provider == LLMProvider.OPENAI:
                return self._analyze_with_openai(record1_text, record2_text)
            elif self.provider == LLMProvider.ANTHROPIC:
                return self._analyze_with_anthropic(record1_text, record2_text)
            else:
                return self._fallback_analysis(record1, record2)
        except Exception as e:
            # Fallback on any error
            return self._fallback_analysis(record1, record2, error=str(e))

    def _analyze_with_openai(
        self,
        record1_text: str,
        record2_text: str
    ) -> SemanticAnalysisResult:
        """Analyze using OpenAI API.

        Args:
            record1_text: First record as text
            record2_text: Second record as text

        Returns:
            SemanticAnalysisResult
        """
        prompt = self.CONSISTENCY_CHECK_PROMPT.format(
            record1_text=record1_text,
            record2_text=record2_text
        )

        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "你是一位医疗信息学专家，专注于病历语义分析。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=2000,
        )

        response_text = response.choices[0].message.content
        parsed = self._parse_llm_response(response_text)

        if parsed:
            return SemanticAnalysisResult(
                is_contradictory=parsed.get("is_contradictory", False),
                contradiction_type=self._detect_contradiction_type(
                    parsed.get("contradiction_type", "")
                ),
                confidence=parsed.get("confidence", 0.0),
                reason=parsed.get("reason", ""),
                details=parsed.get("details", {}),
                llm_provider="openai",
                raw_response=response_text,
            )

        # If parsing fails, use fallback
        return self._fallback_analysis({}, {}, error="Failed to parse LLM response")

    def _analyze_with_anthropic(
        self,
        record1_text: str,
        record2_text: str
    ) -> SemanticAnalysisResult:
        """Analyze using Anthropic Claude API.

        Args:
            record1_text: First record as text
            record2_text: Second record as text

        Returns:
            SemanticAnalysisResult
        """
        prompt = self.CONSISTENCY_CHECK_PROMPT.format(
            record1_text=record1_text,
            record2_text=record2_text
        )

        response = self._client.messages.create(
            model=self.model,
            max_tokens=2000,
            messages=[
                {"role": "user", "content": prompt}
            ],
        )

        response_text = response.content[0].text
        parsed = self._parse_llm_response(response_text)

        if parsed:
            return SemanticAnalysisResult(
                is_contradictory=parsed.get("is_contradictory", False),
                contradiction_type=self._detect_contradiction_type(
                    parsed.get("contradiction_type", "")
                ),
                confidence=parsed.get("confidence", 0.0),
                reason=parsed.get("reason", ""),
                details=parsed.get("details", {}),
                llm_provider="anthropic",
                raw_response=response_text,
            )

        return self._fallback_analysis({}, {}, error="Failed to parse LLM response")

    def _fallback_analysis(
        self,
        record1: Dict[str, Any],
        record2: Dict[str, Any],
        error: Optional[str] = None
    ) -> SemanticAnalysisResult:
        """Fallback keyword-based analysis when LLM is unavailable.

        Args:
            record1: First EMR record
            record2: Second EMR record
            error: Optional error message

        Returns:
            SemanticAnalysisResult with keyword-based detection
        """
        # Extract key fields for comparison
        diag1 = (record1.get("diagnosis", "") or "").lower()
        diag2 = (record2.get("diagnosis", "") or "").lower()
        med1 = (record1.get("medication", "") or "").lower()
        med2 = (record2.get("medication", "") or "").lower()
        dept1 = (record1.get("department", "") or "").lower()
        dept2 = (record2.get("department", "") or "").lower()
        notes1 = (record1.get("notes", "") or "").lower()
        notes2 = (record2.get("notes", "") or "").lower()

        contradictions = []
        contradiction_type = SemanticContradictionType.UNKNOWN

        # Check for diagnosis contradictions
        contradictory_diagnoses = [
            ("怀孕", "不孕"), ("妊娠", "未妊娠"),
            ("存活", "死亡"), ("治愈", "未愈"),
            ("好转", "恶化"), ("稳定", "进展"),
            ("阳性", "阴性"),
        ]

        for pos, neg in contradictory_diagnoses:
            if (pos in diag1 and neg in diag2) or (neg in diag1 and pos in diag2):
                contradictions.append(f"诊断矛盾: '{pos}' vs '{neg}'")
                contradiction_type = SemanticContradictionType.DIAGNOSIS_CONTRADICTION
            if (pos in notes1 and neg in notes2) or (neg in notes1 and pos in notes2):
                contradictions.append(f"备注矛盾: '{pos}' vs '{neg}'")
                contradiction_type = SemanticContradictionType.DIAGNOSIS_CONTRADICTION

        # Check for severity conflicts
        severity_keywords_positive = ["严重", "危重", "紧急", "急性", "恶化"]
        severity_keywords_negative = ["稳定", "好转", "恢复", "轻度", "慢性"]

        pos_severity = any(kw in diag1 or kw in notes1 for kw in severity_keywords_positive)
        neg_severity = any(kw in diag2 or kw in notes2 for kw in severity_keywords_negative)
        if pos_severity and neg_severity:
            contradictions.append("严重程度冲突")
            contradiction_type = SemanticContradictionType.SEVERITY_CONFLICT

        # Check medication conflicts
        discharge_keywords = ["出院", "门诊", "居家"]
        inpatient_keywords = ["住院", "静滴", "输液", "注射"]

        if dept1 != dept2 and dept1 and dept2:
            # Check if medications are inconsistent with department
            if any(kw in med1 for kw in discharge_keywords):
                if any(kw in med2 for kw in inpatient_keywords):
                    contradictions.append("用药与科室不一致")
                    contradiction_type = SemanticContradictionType.MEDICATION_INCONSISTENCY

        is_contradictory = len(contradictions) > 0

        return SemanticAnalysisResult(
            is_contradictory=is_contradictory,
            contradiction_type=contradiction_type if is_contradictory else SemanticContradictionType.UNKNOWN,
            confidence=0.5 if is_contradictory else 0.9,
            reason="; ".join(contradictions) if contradictions else "未发现明显矛盾（基于关键词检测）",
            details={
                "method": "fallback_keyword",
                "error": error,
                "contradictions_found": contradictions,
                "record1_summary": {
                    "diagnosis": record1.get("diagnosis", "")[:100],
                    "medication": record1.get("medication", "")[:100],
                    "department": record1.get("department", ""),
                },
                "record2_summary": {
                    "diagnosis": record2.get("diagnosis", "")[:100],
                    "medication": record2.get("medication", "")[:100],
                    "department": record2.get("department", ""),
                },
            },
            llm_provider=None,
        )

    def fallback_to_rules(
        self,
        patient_records: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Fallback to rule-based detection when LLM is unavailable.

        This method integrates with the existing rules.py module.

        Args:
            patient_records: List of EMR records for a patient

        Returns:
            List of contradictions detected by rules
        """
        from .rules import detect_all_contradictions

        # Use the existing rule-based detection
        rule_results = detect_all_contradictions(patient_records)

        # Flatten and format results
        all_contradictions = []
        for category, contradictions in rule_results.items():
            for contradiction in contradictions:
                contradiction["detection_method"] = "rule_based"
                contradiction["semantic_category"] = category
                all_contradictions.append(contradiction)

        return all_contradictions

    def batch_analyze_pairs(
        self,
        record_pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]],
        show_progress: bool = False
    ) -> List[SemanticAnalysisResult]:
        """Batch analyze multiple record pairs.

        Args:
            record_pairs: List of (record1, record2) tuples
            show_progress: Whether to show progress (requires rich)

        Returns:
            List of SemanticAnalysisResult for each pair
        """
        results = []

        if show_progress:
            try:
                from rich.progress import track
                pairs_iter = track(record_pairs, description="Analyzing...")
            except ImportError:
                pairs_iter = record_pairs
        else:
            pairs_iter = record_pairs

        for record1, record2 in pairs_iter:
            result = self.analyze_consistency(record1, record2)
            results.append(result)

        return results

    def build_semantic_graph(
        self,
        records: List[Dict[str, Any]]
    ) -> Dict[str, List[SemanticAnalysisResult]]:
        """Build semantic relationship graph between records.

        Analyzes all pairs of records for the same patient
        and builds a graph of semantic relationships.

        Args:
            records: List of EMR records

        Returns:
            Dictionary mapping patient_id to list of SemanticAnalysisResults
        """
        import networkx as nx
        from collections import defaultdict

        # Group records by patient
        patient_records: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for record in records:
            patient_id = record.get("patient_id", "unknown")
            patient_records[patient_id].append(record)

        # Analyze all pairs for each patient
        patient_analyses: Dict[str, List[SemanticAnalysisResult]] = defaultdict(list)

        for patient_id, patient_recs in patient_records.items():
            # Sort by timestamp
            sorted_recs = sorted(
                patient_recs,
                key=lambda r: extract_timestamp(r) or "",
            )

            # Analyze all pairs
            for i in range(len(sorted_recs)):
                for j in range(i + 1, len(sorted_recs)):
                    result = self.analyze_consistency(sorted_recs[i], sorted_recs[j])
                    if result.is_contradictory or result.confidence > 0.5:
                        patient_analyses[patient_id].append(result)

        return dict(patient_analyses)

    def extract_contradiction_reasons(
        self,
        llm_response: str
    ) -> Dict[str, Any]:
        """Extract contradiction reasons from raw LLM response.

        Args:
            llm_response: Raw response text from LLM

        Returns:
            Dictionary with extracted reasons and details
        """
        parsed = self._parse_llm_response(llm_response)

        if not parsed:
            return {
                "success": False,
                "reason": "Failed to parse LLM response",
                "raw": llm_response[:500],
            }

        return {
            "success": True,
            "is_contradictory": parsed.get("is_contradictory", False),
            "contradiction_type": parsed.get("contradiction_type", "unknown"),
            "confidence": parsed.get("confidence", 0.0),
            "reason": parsed.get("reason", ""),
            "key_facts_1": parsed.get("details", {}).get("key_facts_1", []),
            "key_facts_2": parsed.get("details", {}).get("key_facts_2", []),
            "contradiction_points": parsed.get("details", {}).get("contradiction_points", []),
        }


def create_semantic_analyzer(
    provider: str = "mock",
    model: Optional[str] = None,
    api_key: Optional[str] = None,
) -> SemanticAnalyzer:
    """Factory function to create a SemanticAnalyzer.

    Args:
        provider: LLM provider ("openai", "anthropic", "local", "mock")
        model: Model name
        api_key: API key

    Returns:
        Configured SemanticAnalyzer instance
    """
    provider_map = {
        "openai": LLMProvider.OPENAI,
        "anthropic": LLMProvider.ANTHROPIC,
        "local": LLMProvider.LOCAL,
        "mock": LLMProvider.MOCK,
    }

    return SemanticAnalyzer(
        provider=provider_map.get(provider.lower(), LLMProvider.MOCK),
        model=model,
        api_key=api_key,
    )
