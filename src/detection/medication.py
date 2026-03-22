"""Medication Contradiction Detection Rules.

This module implements rule-based detection for medication-related contradictions in EMR records.
"""

import json
import os
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

from ..data.parser import extract_timestamp


class MedicationContradictionType(str, Enum):
    """Types of medication contradictions."""
    DRUG_INTERACTION = "drug_interaction"
    DOSAGE_ACCUMULATION = "dosage_accumulation"
    ALLERGY_CONFLICT = "allergy_conflict"
    PRESCRIPTION_DISCHARGE_CONFLICT = "prescription_discharge_conflict"


# Default drug interaction knowledge base (in-memory fallback)
DEFAULT_DRUG_INTERACTIONS = {
    " warfarin ": {
        "interacts_with": [" aspirin ", " ibuprofen ", " naproxen ", " 氯吡格雷 ", " 布洛芬 "],
        "severity": "critical",
        "description": "抗凝药与抗血小板药/非甾体抗炎药合用增加出血风险",
    },
    " aspirin ": {
        "interacts_with": [" warfarin ", " ibuprofen ", " naproxen "],
        "severity": "critical",
        "description": "阿司匹林与其他抗血小板药/非甾体抗炎药合用增加出血风险",
    },
    " 氯吡格雷 ": {
        "interacts_with": [" warfarin ", " aspirin ", " 奥美拉唑 ", " 兰索拉唑 "],
        "severity": "critical",
        "description": "氯吡格雷与质子泵抑制剂（尤其奥美拉唑）合用降低抗血小板效果",
    },
    " 华法林 ": {
        "interacts_with": [" 阿司匹林 ", " 布洛芬 ", " 对乙酰氨基酚 ", " 头孢 ", " 甲硝唑 "],
        "severity": "critical",
        "description": "华法林与多种药物存在相互作用，影响抗凝效果",
    },
    " 地高辛 ": {
        "interacts_with": [" 呋塞米 ", " 氢氯噻嗪 ", " 螺内酯 "],
        "severity": "warning",
        "description": "排钾利尿药加重地高辛毒性风险",
    },
    " 胺碘酮 ": {
        "interacts_with": [" 华法林 ", " 地高辛 ", " 奎尼丁 "],
        "severity": "critical",
        "description": "胺碘酮增强多种药物毒性",
    },
    " 西格列汀 ": {
        "interacts_with": [" 磺脲类 ", " 胰岛素 "],
        "severity": "warning",
        "description": "DPP-4抑制剂与胰岛素合用增加低血糖风险",
    },
    " 格列齐特 ": {
        "interacts_with": [" 二甲双胍 ", " 西格列汀 "],
        "severity": "warning",
        "description": "磺脲类与二甲双胍/DPP-4抑制剂合用增加低血糖风险",
    },
    " 硝苯地平 ": {
        "interacts_with": [" 地尔硫卓 ", " 维拉帕米 ", " 胺碘酮 "],
        "severity": "warning",
        "description": "钙通道阻滞剂与抗心律失常药合用增加心脏传导异常风险",
    },
    " 美托洛尔 ": {
        "interacts_with": [" 维拉帕米 ", " 地尔硫卓 "],
        "severity": "critical",
        "description": "β受体阻滞剂与非二氢吡啶类钙通道阻滞剂合用可引起严重心动过缓",
    },
    " 奥美拉唑 ": {
        "interacts_with": [" 氯吡格雷 ", " 华法林 ", " 甲氨蝶呤 "],
        "severity": "warning",
        "description": "奥美拉唑影响多种药物代谢",
    },
    " 甲硝唑 ": {
        "interacts_with": [" 华法林 ", " 乙醇 ", " 锂剂 "],
        "severity": "warning",
        "description": "甲硝唑与华法林合用增强抗凝作用",
    },
    " 左氧氟沙星 ": {
        "interacts_with": [" 抗凝药 ", " 茶碱 ", " 金属离子 ", " 氢氯噻嗪 "],
        "severity": "warning",
        "description": "氟喹诺酮类与多种药物存在相互作用",
    },
    " 头孢唑林 ": {
        "interacts_with": [" 氨基糖苷类 ", " 强效利尿剂 "],
        "severity": "warning",
        "description": "头孢类与氨基糖苷类/强效利尿剂合用增加肾毒性风险",
    },
    " 链霉素 ": {
        "interacts_with": [" 呋塞米 ", " 万古霉素 "],
        "severity": "critical",
        "description": "氨基糖苷类与强效利尿剂/万古霉素合用增加耳毒性和肾毒性",
    },
    " 顺铂 ": {
        "interacts_with": [" 氨基糖苷类 ", " 呋塞米 "],
        "severity": "critical",
        "description": "铂类抗肿瘤药与氨基糖苷类/利尿剂合用增加肾毒性和耳毒性",
    },
    " 甲氨蝶呤 ": {
        "interacts_with": [" NSAIDs ", " 阿司匹林 ", " 布洛芬 ", " 磺胺甲噁唑 "],
        "severity": "critical",
        "description": "甲氨蝶呤与NSAIDs/磺胺类合用增加骨髓抑制风险",
    },
    " 锂剂 ": {
        "interacts_with": [" 氢氯噻嗪 ", " 呋塞米 ", " NSAIDs ", " 布洛芬 "],
        "severity": "critical",
        "description": "利尿剂/NSAIDs升高锂剂血药浓度，引起锂中毒",
    },
    " 氨茶碱 ": {
        "interacts_with": [" 左氧氟沙星 ", " 环丙沙星 ", " 红霉素 ", " 西咪替丁 "],
        "severity": "warning",
        "description": "多种抗生素/药物影响茶碱代谢",
    },
}

# Common allergy-drug conflict pairs
ALLERGY_CONFLICTS = {
    " 青霉素 ": [" 阿莫西林 ", " 氨苄西林 ", " 哌拉西林 ", " 头孢类 "],
    " 头孢 ": [" 头孢唑林 ", " 头孢曲松 ", " 头孢氨苄 ", " 头孢克洛 "],
    " 磺胺 ": [" 磺胺甲噁唑 ", " 呋喃妥因 "],
    " 碘造影剂 ": [" 含碘药物 "],
    " 贝壳类 ": [" 氨基糖苷类 "],
    " 花粉过敏 ": [" 某些抗生素成分 "],
    " 哮喘 ": [" β受体阻滞剂 ", " 普萘洛尔 "],
    " 胃溃疡 ": [" NSAIDs ", " 阿司匹林 ", " 布洛芬 "],
}

# Inpatient-only medications (should not appear in outpatient/discharge context)
INPATIENT_ONLY_MEDICATIONS = [
    " 静滴 ", " 静脉滴注 ", " 输液 ", " 注射 ", " 静注 ",
    " 静脉推注 ", " 泵入 ", " 微量泵 ", " 输液泵 ",
]

# Discharge/outpatient medications that would conflict with acute admission diagnosis
DISCHARGE_MEDICATION_KEYWORDS = [
    " 出院带药 ", " 门诊 ", " 口服 ", " 居家 ", " continuation ",
]

# Severe condition diagnoses that conflict with discharge medications
SEVERE_DIAGNOSIS_KEYWORDS = [
    " 急性心肌梗死 ", " 急性脑梗死 ", " 急性脑出血 ", " 急性胰腺炎 ",
    " 消化道出血 ", " 昏迷 ", " 休克 ", " 呼吸衰竭 ", " 心力衰竭 ",
    " acute myocardial infarction ", " acute stroke ", " coma ", " shock ",
]


def load_drug_interaction_knowledge() -> Dict[str, Any]:
    """Load drug interaction knowledge base.

    First tries to load from JSON file in data directory.
    Falls back to built-in DEFAULT_DRUG_INTERACTIONS if file not found.

    Returns:
        Dictionary mapping drug names to interaction information
    """
    # Try to load from file first
    possible_paths = [
        os.path.join(os.path.dirname(__file__), "..", "..", "data", "drug_interactions.json"),
        os.path.join(os.path.dirname(__file__), "..", "..", "data", "drug_interactions.json"),
    ]

    for path in possible_paths:
        path = os.path.normpath(path)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass

    # Fallback to built-in knowledge base
    return DEFAULT_DRUG_INTERACTIONS


def _normalize_drug_name(name: str) -> str:
    """Normalize drug name for comparison.

    Args:
        name: Drug name string

    Returns:
        Normalized drug name with surrounding spaces for matching
    """
    if not name:
        return ""
    return " " + str(name).strip().lower() + " "


def _extract_medication_names(patient_records: List[Dict[str, Any]]) -> List[Tuple[str, datetime, Dict[str, Any]]]:
    """Extract all medication names with timestamps from patient records.

    Args:
        patient_records: List of EMR records

    Returns:
        List of (normalized_drug_name, timestamp, record) tuples
    """
    medications: List[Tuple[str, datetime, Dict[str, Any]]] = []

    for record in patient_records:
        ts = extract_timestamp(record)
        if ts is None:
            continue

        meds_parsed = record.get("medication_parsed", [])
        med_text = record.get("medication", "")

        # Add parsed medications
        for med in meds_parsed:
            med_name = med.get("name", "")
            if med_name:
                medications.append((_normalize_drug_name(med_name), ts, record))

        # Also check raw medication text for known drugs
        drug_kb = load_drug_interaction_knowledge()
        for drug_key in drug_kb.keys():
            drug_name = drug_key.strip()
            if drug_name in med_text.lower():
                # Avoid duplicates if already added via parsed
                if not any(drug_name in m[0] for m in medications):
                    medications.append((drug_key, ts, record))

    return medications


def detect_drug_contraindications(patient_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect drug contraindication combinations.

    Detects cases where:
    - Two interacting drugs are prescribed together
    - Drug combinations with known severe interactions

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        List of detected drug contraindication contradictions
    """
    contradictions = []

    if not patient_records:
        return contradictions

    drug_kb = load_drug_interaction_knowledge()
    medications = _extract_medication_names(patient_records)

    # Check each pair of medications for interactions
    checked_pairs: Set[Tuple[str, str]] = set()

    for i, (med1_name, med1_time, med1_record) in enumerate(medications):
        for j, (med2_name, med2_time, med2_record) in enumerate(medications):
            if i >= j:
                continue

            # Create normalized pair key
            pair_key = tuple(sorted([med1_name.strip(), med2_name.strip()]))
            if pair_key in checked_pairs:
                continue
            checked_pairs.add(pair_key)

            # Check if med1 interacts with med2
            if med1_name in drug_kb:
                interacts_with = drug_kb[med1_name].get("interacts_with", [])
                if any(med2_name.strip() in iw.strip() or iw.strip() in med2_name.strip()
                       for iw in interacts_with):
                    severity = drug_kb[med1_name].get("severity", "warning")
                    description = drug_kb[med1_name].get("description", "药物相互作用")

                    contradictions.append({
                        "type": MedicationContradictionType.DRUG_INTERACTION,
                        "severity": severity,
                        "patient_id": patient_records[0].get("patient_id", "Unknown"),
                        "description": f"药物相互作用: '{med1_name.strip()}' 与 '{med2_name.strip()}' - {description}",
                        "drug_1": med1_name.strip(),
                        "drug_2": med2_name.strip(),
                        "drug_1_time": med1_time.isoformat(),
                        "drug_2_time": med2_time.isoformat(),
                        "record_1": str(med1_record.get("timestamp", "")),
                        "record_2": str(med2_record.get("timestamp", "")),
                    })
                    continue

            # Check if med2 interacts with med1
            if med2_name in drug_kb:
                interacts_with = drug_kb[med2_name].get("interacts_with", [])
                if any(med1_name.strip() in iw.strip() or iw.strip() in med1_name.strip()
                       for iw in interacts_with):
                    severity = drug_kb[med2_name].get("severity", "warning")
                    description = drug_kb[med2_name].get("description", "药物相互作用")

                    contradictions.append({
                        "type": MedicationContradictionType.DRUG_INTERACTION,
                        "severity": severity,
                        "patient_id": patient_records[0].get("patient_id", "Unknown"),
                        "description": f"药物相互作用: '{med2_name.strip()}' 与 '{med1_name.strip()}' - {description}",
                        "drug_1": med2_name.strip(),
                        "drug_2": med1_name.strip(),
                        "drug_1_time": med2_time.isoformat(),
                        "drug_2_time": med1_time.isoformat(),
                        "record_1": str(med2_record.get("timestamp", "")),
                        "record_2": str(med1_record.get("timestamp", "")),
                    })

    return contradictions


def detect_dosage_accumulation(patient_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect dosage accumulation across departments.

    Detects cases where:
    - Same drug is prescribed by multiple departments
    - Cumulative dosage exceeds safe limits
    - Duplicate therapy from different sources

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        List of detected dosage accumulation contradictions
    """
    contradictions = []

    if not patient_records:
        return contradictions

    # Group medications by drug name (normalized)
    drug_by_name: Dict[str, List[Tuple[datetime, str, str, Dict[str, Any]]]] = {}

    for record in patient_records:
        ts = extract_timestamp(record)
        if ts is None:
            continue

        meds_parsed = record.get("medication_parsed", [])
        dept = record.get("department", "Unknown")
        record_id = str(record.get("timestamp", ""))

        for med in meds_parsed:
            med_name = med.get("name", "").strip()
            if not med_name:
                continue

            med_name_normalized = _normalize_drug_name(med_name)
            dosage = med.get("dosage", "")

            if med_name_normalized not in drug_by_name:
                drug_by_name[med_name_normalized] = []

            drug_by_name[med_name_normalized].append((ts, dept, dosage, record))

    # Check for cross-department duplication
    for drug_name, med_entries in drug_by_name.items():
        if len(med_entries) < 2:
            continue

        departments: Set[str] = set()
        for ts, dept, dosage, _ in med_entries:
            if dept:
                departments.add(dept)

        # Same drug from 3+ different departments (accumulation risk)
        if len(departments) >= 3:
            dept_list = list(departments)
            contradictions.append({
                "type": MedicationContradictionType.DOSAGE_ACCUMULATION,
                "severity": "warning",
                "patient_id": patient_records[0].get("patient_id", "Unknown"),
                "description": f"药物 '{drug_name.strip()}' 跨 {len(departments)} 个科室重复开具，可能导致剂量累积",
                "drug": drug_name.strip(),
                "departments": dept_list,
                "prescription_count": len(med_entries),
                "records": [str(m[3].get("timestamp", "")) for m in med_entries],
            })

        # Check for same drug prescribed within short time window (1 week)
        med_entries_sorted = sorted(med_entries, key=lambda x: x[0])
        for i in range(len(med_entries_sorted)):
            for j in range(i + 1, len(med_entries_sorted)):
                ts1, dept1, dosage1, rec1 = med_entries_sorted[i]
                ts2, dept2, dosage2, rec2 = med_entries_sorted[j]

                days_apart = (ts2 - ts1).days

                if 0 < days_apart <= 7 and dept1 != dept2:
                    # Same drug from different departments within a week
                    contradictions.append({
                        "type": MedicationContradictionType.DOSAGE_ACCUMULATION,
                        "severity": "info",
                        "patient_id": patient_records[0].get("patient_id", "Unknown"),
                        "description": f"药物 '{drug_name.strip()}' 在 {days_apart} 天内被两个科室开具（{dept1} 和 {dept2}）",
                        "drug": drug_name.strip(),
                        "department_1": dept1,
                        "department_2": dept2,
                        "time_1": ts1.isoformat(),
                        "time_2": ts2.isoformat(),
                        "days_apart": days_apart,
                        "dosage_1": dosage1,
                        "dosage_2": dosage2,
                        "record_1": str(rec1.get("timestamp", "")),
                        "record_2": str(rec2.get("timestamp", "")),
                    })

    return contradictions


def detect_allergy_medication_conflict(patient_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect allergy-medication conflicts.

    Detects cases where:
    - Patient has known allergies that conflict with prescribed medications
    - Drug class allergies apply to prescribed drugs

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        List of detected allergy-medication contradictions
    """
    contradictions = []

    if not patient_records:
        return contradictions

    # Collect all patient allergies
    allergies: Set[str] = set()
    for record in patient_records:
        allergy_text = record.get("allergy", "")
        if allergy_text:
            # Split by common delimiters
            for allery in allergy_text.replace("，", ",").replace("、", ",").split(","):
                allery = allery.strip().lower()
                if allery:
                    allergies.add(" " + allery + " ")

    if not allergies:
        return contradictions

    # Collect all prescribed medications
    medications = _extract_medication_names(patient_records)
    prescribed_drugs: Set[str] = set(med[0] for med in medications)

    # Check each allergy against prescribed drugs
    for allergy in allergies:
        allergy_normalized = allergy.strip()

        # Direct allergy match
        for drug_name in prescribed_drugs:
            if allergy_normalized in drug_name or drug_name in allergy_normalized:
                contradictions.append({
                    "type": MedicationContradictionType.ALLERGY_CONFLICT,
                    "severity": "critical",
                    "patient_id": patient_records[0].get("patient_id", "Unknown"),
                    "description": f"患者过敏史 '{allergy_normalized}' 与处方药物 '{drug_name.strip()}' 存在冲突",
                    "allergy": allergy_normalized,
                    "drug": drug_name.strip(),
                    "record_ids": [str(med[2].get("timestamp", "")) for med in medications if med[0] == drug_name],
                })

        # Class-based allergy checks
        if allergy_normalized in ALLERGY_CONFLICTS:
            conflicting_drugs = ALLERGY_CONFLICTS[allergy_normalized]
            for drug_name in prescribed_drugs:
                for conflicting in conflicting_drugs:
                    if conflicting.strip() in drug_name.strip() or drug_name.strip() in conflicting.strip():
                        contradictions.append({
                            "type": MedicationContradictionType.ALLERGY_CONFLICT,
                            "severity": "critical",
                            "patient_id": patient_records[0].get("patient_id", "Unknown"),
                            "description": f"患者过敏史 '{allergy_normalized}' (类过敏) 与处方药物 '{drug_name.strip()}' 存在冲突（同类药物）",
                            "allergy": allergy_normalized,
                            "drug": drug_name.strip(),
                            "conflict_type": "class_based",
                            "record_ids": [str(med[2].get("timestamp", "")) for med in medications if med[0] == drug_name],
                        })

    return contradictions


def detect_prescription_discharge_conflict(patient_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect prescription-discharge conflicts.

    Detects cases where:
    - Discharge/outpatient medications conflict with acute admission diagnosis
    - Inpatient-only medications appear in outpatient context
    - Long-term medications continue during acute hospitalization

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        List of detected prescription-discharge contradictions
    """
    contradictions = []

    if not patient_records:
        return contradictions

    # Sort records by timestamp
    sorted_records = sorted(
        patient_records,
        key=lambda r: extract_timestamp(r) or datetime.min
    )

    # Identify admission periods and their diagnoses
    admission_periods: List[Tuple[datetime, datetime, str, List[str]]] = []  # (start, end, dept, acute_diagnoses)
    current_admission: Optional[datetime] = None
    current_department: Optional[str] = None
    current_acute_diagnoses: List[str] = []

    discharge_meds: List[Tuple[datetime, str, Dict[str, Any]]] = []  # (time, med_name, record)
    inpatient_meds: List[Tuple[datetime, str, Dict[str, Any]]] = []  # (time, med_name, record)

    for record in sorted_records:
        ts = extract_timestamp(record)
        if ts is None:
            continue

        notes = record.get("notes", "").lower()
        exam = record.get("examination", "").lower()
        diagnosis = record.get("diagnosis", "").lower()
        dept = record.get("department", "")
        combined = notes + " " + exam

        # Detect admission (acute conditions)
        admission_keywords = ["入院", "admit", "收治", "住院", "急诊"]
        for keyword in admission_keywords:
            if keyword in combined and current_admission is None:
                current_admission = ts
                current_department = dept

                # Check for acute diagnoses at admission
                for acute_kw in SEVERE_DIAGNOSIS_KEYWORDS:
                    if acute_kw.strip() in diagnosis:
                        current_acute_diagnoses.append(acute_kw.strip())
                break

        # Detect discharge
        discharge_keywords = ["出院", "discharge", "离院"]
        for keyword in discharge_keywords:
            if keyword in combined and current_admission is not None:
                admission_periods.append((
                    current_admission,
                    ts,
                    current_department or "",
                    current_acute_diagnoses
                ))
                current_admission = None
                current_department = None
                current_acute_diagnoses = []
                break

        # Classify medications
        meds_parsed = record.get("medication_parsed", [])
        for med in meds_parsed:
            med_name = med.get("name", "")
            if not med_name:
                continue

            # Check if this is a discharge/outpatient medication
            is_discharge_med = any(kw in (record.get("medication", "") + notes).lower()
                                   for kw in DISCHARGE_MEDICATION_KEYWORDS)

            # Check if this is an inpatient-only medication
            is_inpatient_only = any(kw in med_name for kw in INPATIENT_ONLY_MEDICATIONS)

            if is_discharge_med:
                discharge_meds.append((ts, med_name, record))
            elif is_inpatient_only:
                inpatient_meds.append((ts, med_name, record))

    # Close any open admission period
    if current_admission is not None:
        admission_periods.append((
            current_admission,
            datetime.now(),
            current_department or "",
            current_acute_diagnoses
        ))

    # Check: Discharge medications during acute admission with severe diagnosis
    for admit_start, admit_end, dept, acute_diags in admission_periods:
        for med_time, med_name, med_record in discharge_meds:
            if admit_start <= med_time <= admit_end:
                if acute_diags:
                    contradictions.append({
                        "type": MedicationContradictionType.PRESCRIPTION_DISCHARGE_CONFLICT,
                        "severity": "warning",
                        "patient_id": patient_records[0].get("patient_id", "Unknown"),
                        "description": f"出院带药/门诊药物 '{med_name}' 在急性入院期间开具（科室: {dept}, 急性诊断: {', '.join(acute_diags)}）",
                        "medication": med_name,
                        "department": dept,
                        "admission_period": f"{admit_start.isoformat()} to {admit_end.isoformat()}",
                        "medication_time": med_time.isoformat(),
                        "acute_diagnoses": acute_diags,
                        "record_id": str(med_record.get("timestamp", "")),
                    })

    # Check: Inpatient-only medications in outpatient context
    if not admission_periods:
        # No admission found, check if inpatient meds appear in isolation
        for med_time, med_name, med_record in inpatient_meds:
            # Check surrounding records for any admission context
            has_admission_context = False
            for record in sorted_records:
                ts = extract_timestamp(record)
                if ts is None:
                    continue
                if abs((ts - med_time).total_seconds()) < 86400:  # Within 24 hours
                    notes = record.get("notes", "").lower()
                    if any(kw in notes for kw in ["入院", "admit", "收治", "住院"]):
                        has_admission_context = True
                        break

            if not has_admission_context:
                contradictions.append({
                    "type": MedicationContradictionType.PRESCRIPTION_DISCHARGE_CONFLICT,
                    "severity": "info",
                    "patient_id": patient_records[0].get("patient_id", "Unknown"),
                    "description": f"住院药物 '{med_name}' 出现在门诊/非住院场景",
                    "medication": med_name,
                    "medication_time": med_time.isoformat(),
                    "record_id": str(med_record.get("timestamp", "")),
                })

    return contradictions


def detect_all_medication_contradictions(patient_records: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Run all medication contradiction detection rules.

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        Dictionary with contradiction types as keys and lists of contradictions as values
    """
    return {
        "drug_interaction": detect_drug_contraindications(patient_records),
        "dosage_accumulation": detect_dosage_accumulation(patient_records),
        "allergy_conflict": detect_allergy_medication_conflict(patient_records),
        "prescription_discharge_conflict": detect_prescription_discharge_conflict(patient_records),
    }
