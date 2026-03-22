"""EMR Contradiction Detection Module."""

from .rules import (
    detect_temporal_contradictions,
    detect_medication_duration_anomalies,
    detect_repeated_diagnosis_contradictions,
    detect_department_conflict,
    get_contradiction_severity,
    ContradictionType,
    ContradictionSeverity,
)
from .medication import (
    detect_drug_contraindications,
    detect_dosage_accumulation,
    detect_allergy_medication_conflict,
    detect_prescription_discharge_conflict,
    load_drug_interaction_knowledge,
    MedicationContradictionType,
    detect_all_medication_contradictions,
)
from .semantic import (
    SemanticAnalyzer,
    SemanticAnalysisResult,
    SemanticContradictionType,
    LLMProvider,
    create_semantic_analyzer,
)

__all__ = [
    # Rules module
    'detect_temporal_contradictions',
    'detect_medication_duration_anomalies',
    'detect_repeated_diagnosis_contradictions',
    'detect_department_conflict',
    'get_contradiction_severity',
    'ContradictionType',
    'ContradictionSeverity',
    # Medication module
    'detect_drug_contraindications',
    'detect_dosage_accumulation',
    'detect_allergy_medication_conflict',
    'detect_prescription_discharge_conflict',
    'load_drug_interaction_knowledge',
    'MedicationContradictionType',
    'detect_all_medication_contradictions',
    # Semantic module
    'SemanticAnalyzer',
    'SemanticAnalysisResult',
    'SemanticContradictionType',
    'LLMProvider',
    'create_semantic_analyzer',
]
