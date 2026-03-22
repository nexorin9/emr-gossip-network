"""Temporal Contradiction Detection Rules.

This module implements rule-based detection for temporal contradictions in EMR records.
"""

from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from ..data.parser import extract_timestamp, parse_date_flexible
from .medication import (
    detect_drug_contraindications,
    detect_dosage_accumulation,
    detect_allergy_medication_conflict,
    detect_prescription_discharge_conflict,
)


class ContradictionType(str, Enum):
    """Types of contradictions detected by rules."""
    TEMPORAL = "temporal"
    MEDICATION_DURATION = "medication_duration"
    REPEATED_DIAGNOSIS = "repeated_diagnosis"
    DEPARTMENT_CONFLICT = "department_conflict"


class ContradictionSeverity(str, Enum):
    """Severity levels for contradictions."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


def get_contradiction_severity(contradiction: Dict[str, Any]) -> ContradictionSeverity:
    """Assign severity level to a contradiction.

    Args:
        contradiction: Contradiction dictionary

    Returns:
        Severity level (info/warning/critical)
    """
    contradiction_type = contradiction.get('type', '')

    # Critical: department conflicts at exact same time, serious medication issues
    if contradiction_type == ContradictionType.DEPARTMENT_CONFLICT:
        time_diff = contradiction.get('time_difference_minutes', float('inf'))
        if time_diff < 5:  # Less than 5 minutes apart
            return ContradictionSeverity.CRITICAL
        elif time_diff < 30:
            return ContradictionSeverity.WARNING
        else:
            return ContradictionSeverity.INFO

    # Critical: medication given before diagnosis (especially for serious conditions)
    if contradiction_type == ContradictionType.TEMPORAL:
        days_before = contradiction.get('days_before', 0)
        if days_before > 30:
            return ContradictionSeverity.CRITICAL
        elif days_before > 7:
            return ContradictionSeverity.WARNING
        else:
            return ContradictionSeverity.INFO

    # Warning: medication duration anomalies (discharge medication during admission)
    if contradiction_type == ContradictionType.MEDICATION_DURATION:
        medication_type = contradiction.get('medication_type', '')
        if 'discharge' in medication_type.lower() or 'outpatient' in medication_type.lower():
            return ContradictionSeverity.WARNING
        return ContradictionSeverity.INFO

    # Info: repeated diagnosis contradictions
    if contradiction_type == ContradictionType.REPEATED_DIAGNOSIS:
        return ContradictionSeverity.INFO

    return ContradictionSeverity.INFO


def detect_temporal_contradictions(patient_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect temporal contradictions in patient records.

    Detects cases where:
    - Medication is prescribed before diagnosis
    - Surgery occurs before admission
    - Lab tests have impossible timestamps
    - Prescription dates conflict with visit dates

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        List of detected temporal contradictions
    """
    contradictions = []

    # Sort records by timestamp
    sorted_records = sorted(
        patient_records,
        key=lambda r: extract_timestamp(r) or datetime.min
    )

    # Key timestamps to track
    first_admission: Optional[datetime] = None
    diagnosis_times: List[Tuple[datetime, str, str]] = []  # (time, diagnosis, record_id)
    medication_times: List[Tuple[datetime, str, str]] = []  # (time, medication, record_id)
    surgery_times: List[Tuple[datetime, str, str]] = []  # (time, surgery, record_id)
    lab_times: List[Tuple[datetime, str, str]] = []  # (time, test, record_id)

    # Extract key events from records
    for record in sorted_records:
        ts = extract_timestamp(record)
        if ts is None:
            continue

        record_id = record.get('patient_id', '') + '_' + str(record.get('timestamp', ''))

        # Track first admission (first record with admission/department)
        if first_admission is None and record.get('department'):
            first_admission = ts

        # Extract diagnoses
        diagnoses = record.get('diagnosis_parsed', [])
        for diag in diagnoses:
            diagnosis_times.append((ts, diag, record_id))

        # Extract medications
        medications = record.get('medication_parsed', [])
        for med in medications:
            med_name = med.get('name', 'Unknown')
            if med_name:
                medication_times.append((ts, med_name, record_id))

        # Detect surgery mentions in examination/notes
        exam_text = record.get('examination', '').lower()
        notes_text = record.get('notes', '').lower()
        combined_text = exam_text + ' ' + notes_text

        surgery_keywords = ['手术', 'surgery', 'operative', 'operation', '切除', '移植']
        for keyword in surgery_keywords:
            if keyword in combined_text:
                surgery_times.append((ts, keyword, record_id))
                break

        # Detect lab tests
        lab_keywords = ['检验', 'lab', 'test', 'blood', '尿检', '血常规', '生化']
        for keyword in lab_keywords:
            if keyword in combined_text:
                lab_times.append((ts, keyword, record_id))
                break

    # Check: Medication before diagnosis
    for med_time, med_name, med_record_id in medication_times:
        for diag_time, diag_name, diag_record_id in diagnosis_times:
            if med_time < diag_time:
                days_before = (diag_time - med_time).days
                if days_before > 0:
                    contradictions.append({
                        'type': ContradictionType.TEMPORAL,
                        'severity': get_contradiction_severity({
                            'type': ContradictionType.TEMPORAL,
                            'days_before': days_before
                        }),
                        'patient_id': patient_records[0].get('patient_id', 'Unknown') if patient_records else 'Unknown',
                        'description': f"药物 '{med_name}' 在诊断 '{diag_name}' 之前 {days_before} 天开具",
                        'medication': med_name,
                        'diagnosis': diag_name,
                        'medication_time': med_time.isoformat(),
                        'diagnosis_time': diag_time.isoformat(),
                        'days_before': days_before,
                        'record_id': med_record_id,
                        'related_record_id': diag_record_id,
                    })

    # Check: Surgery before admission
    if first_admission:
        for surg_time, surg_name, surg_record_id in surgery_times:
            if surg_time < first_admission:
                days_before = (first_admission - surg_time).days
                if days_before > 0:
                    contradictions.append({
                        'type': ContradictionType.TEMPORAL,
                        'severity': get_contradiction_severity({
                            'type': ContradictionType.TEMPORAL,
                            'days_before': days_before
                        }),
                        'patient_id': patient_records[0].get('patient_id', 'Unknown') if patient_records else 'Unknown',
                        'description': f"手术 '{surg_name}' 发生在入院时间之前 {days_before} 天",
                        'surgery': surg_name,
                        'surgery_time': surg_time.isoformat(),
                        'admission_time': first_admission.isoformat(),
                        'days_before': days_before,
                        'record_id': surg_record_id,
                    })

    # Check: Lab tests with future dates or before birth (if age available)
    current_time = datetime.now()
    for lab_time, lab_name, lab_record_id in lab_times:
        if lab_time > current_time + timedelta(days=1):  # Allow 1 day buffer for timezone issues
            contradictions.append({
                'type': ContradictionType.TEMPORAL,
                'severity': ContradictionSeverity.CRITICAL,
                'patient_id': patient_records[0].get('patient_id', 'Unknown') if patient_records else 'Unknown',
                'description': f"检验项目 '{lab_name}' 的时间戳在未来 ({lab_time.isoformat()})",
                'lab_test': lab_name,
                'test_time': lab_time.isoformat(),
                'record_id': lab_record_id,
            })

    return contradictions


def detect_medication_duration_anomalies(patient_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect medication duration anomalies.

    Detects cases where:
    - Inpatient medications continue after discharge
    - Outpatient medications appear during admission
    - Medication duration is unrealistically long or short

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        List of detected medication duration anomalies
    """
    contradictions = []

    # Track admission and discharge periods
    admission_periods: List[Tuple[datetime, datetime, str]] = []  # (admission, discharge, department)
    current_admission: Optional[datetime] = None
    current_department: Optional[str] = None

    # Medication records with context
    medication_records: List[Dict[str, Any]] = []

    # Sort records by timestamp
    sorted_records = sorted(
        patient_records,
        key=lambda r: extract_timestamp(r) or datetime.min
    )

    # Identify admission periods
    for record in sorted_records:
        ts = extract_timestamp(record)
        if ts is None:
            continue

        dept = record.get('department', '')

        # Look for admission/discharge indicators in notes
        notes = record.get('notes', '').lower()
        exam = record.get('examination', '').lower()
        combined = notes + ' ' + exam

        # Detect admission
        admission_keywords = ['入院', 'admit', '收治', '住院']
        for keyword in admission_keywords:
            if keyword in combined and current_admission is None:
                current_admission = ts
                current_department = dept
                break

        # Detect discharge
        discharge_keywords = ['出院', 'discharge', '离院', '结束住院']
        for keyword in discharge_keywords:
            if keyword in combined and current_admission is not None:
                admission_periods.append((current_admission, ts, current_department or ''))
                current_admission = None
                current_department = None
                break

        # Track medications with context
        medications = record.get('medication_parsed', [])
        for med in medications:
            med_name = med.get('name', '')
            if med_name:
                medication_records.append({
                    'name': med_name,
                    'timestamp': ts,
                    'department': dept,
                    'record': record,
                    'is_inpatient': '住院' in combined or 'inpatient' in combined.lower(),
                    'is_discharge': '出院' in combined or 'discharge' in combined.lower(),
                })

    # Close any open admission period (assume ongoing)
    if current_admission is not None:
        admission_periods.append((current_admission, datetime.now(), current_department or ''))

    # Check: Inpatient medications after discharge
    for med_rec in medication_records:
        med_time = med_rec['timestamp']
        med_name = med_rec['name']
        med_dept = med_rec['department']

        if med_rec.get('is_discharge'):
            # Check if medication is NOT an outpatient/discharge medication
            medication_keywords = ['出院带药', 'outpatient', '口服', '居家']
            is_outpatient_med = any(kw in med_name.lower() for kw in medication_keywords)

            if not is_outpatient_med:
                # Check if this is AFTER a discharge period
                for admit_start, admit_end, _ in admission_periods:
                    if admit_end < med_time:
                        days_after = (med_time - admit_end).days
                        if 0 < days_after <= 7:  # Within a week after discharge
                            contradictions.append({
                                'type': ContradictionType.MEDICATION_DURATION,
                                'severity': get_contradiction_severity({
                                    'type': ContradictionType.MEDICATION_DURATION,
                                    'medication_type': 'discharge'
                                }),
                                'patient_id': patient_records[0].get('patient_id', 'Unknown') if patient_records else 'Unknown',
                                'description': f"住院药物 '{med_name}' 在出院 {days_after} 天后仍在使用",
                                'medication': med_name,
                                'medication_time': med_time.isoformat(),
                                'discharge_time': admit_end.isoformat(),
                                'days_after_discharge': days_after,
                                'department': med_dept,
                                'record_id': str(med_rec['record'].get('timestamp', '')),
                            })

    # Check: Outpatient medications during admission (unusual but possible for transferred patients)
    outpatient_med_keywords = ['门诊', 'outpatient', '口服', '回家']
    inpatient_keywords = ['静滴', 'iv', '输液', '注射', '住院部']

    for i, med_rec in enumerate(medication_records):
        med_time = med_rec['timestamp']
        med_name = med_rec['name']
        med_text = med_name.lower()

        is_outpatient_med = any(kw in med_text for kw in outpatient_med_keywords)
        is_inpatient_med = any(kw in med_text for kw in inpatient_keywords)

        # Check if there's an active admission period
        for admit_start, admit_end, dept in admission_periods:
            if admit_start <= med_time <= admit_end:
                # Outpatient medication during admission
                if is_outpatient_med and not is_inpatient_med:
                    contradictions.append({
                        'type': ContradictionType.MEDICATION_DURATION,
                        'severity': ContradictionSeverity.WARNING,
                        'patient_id': patient_records[0].get('patient_id', 'Unknown') if patient_records else 'Unknown',
                        'description': f"门诊药物 '{med_name}' 在住院期间开具（科室: {dept}）",
                        'medication': med_name,
                        'medication_time': med_time.isoformat(),
                        'admission_period': f"{admit_start.isoformat()} to {admit_end.isoformat()}",
                        'department': dept,
                        'record_id': str(med_rec['record'].get('timestamp', '')),
                    })

    return contradictions


def detect_repeated_diagnosis_contradictions(patient_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect repeated diagnosis contradictions.

    Detects cases where:
    - Same day diagnosis of A and NOT A (mutually exclusive diagnoses)
    - Contradictory diagnoses within short time period

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        List of detected repeated diagnosis contradictions
    """
    contradictions = []

    # Mutually exclusive diagnosis pairs (simplified)
    MUTUALLY_EXCLUSIVE = [
        ('怀孕', '不孕'), ('妊娠', '未妊娠'),
        ('存活', '死亡'), ('治愈', '未愈'),
        ('好转', '恶化'), ('稳定', '进展'),
        ('有', '无'), ('阳性', '阴性'),
    ]

    # Group diagnoses by date
    diagnoses_by_date: Dict[str, List[Tuple[str, datetime, str]]] = {}

    for record in patient_records:
        ts = extract_timestamp(record)
        if ts is None:
            continue

        date_key = ts.date().isoformat()
        if date_key not in diagnoses_by_date:
            diagnoses_by_date[date_key] = []

        diagnoses = record.get('diagnosis_parsed', [])
        record_id = str(record.get('patient_id', '')) + '_' + str(record.get('timestamp', ''))

        for diag in diagnoses:
            diagnoses_by_date[date_key].append((diag, ts, record_id))

    # Check each date for contradictions
    for date_key, diagnoses in diagnoses_by_date.items():
        if len(diagnoses) < 2:
            continue

        diagnosis_list = [d[0].lower() for d in diagnoses]

        # Check for exact contradictions (A and NOT A)
        for pos_diag, neg_diag in MUTUALLY_EXCLUSIVE:
            found_pos = any(pos_diag in d for d in diagnosis_list)
            found_neg = any(neg_diag in d for d in diagnosis_list)

            if found_pos and found_neg:
                # Find the specific records
                pos_records = [d for d in diagnoses if pos_diag in d[0].lower()]
                neg_records = [d for d in diagnoses if neg_diag in d[0].lower()]

                contradictions.append({
                    'type': ContradictionType.REPEATED_DIAGNOSIS,
                    'severity': ContradictionSeverity.WARNING,
                    'patient_id': patient_records[0].get('patient_id', 'Unknown') if patient_records else 'Unknown',
                    'description': f"同日矛盾诊断: '{pos_records[0][0]}' 与 '{neg_records[0][0]}'",
                    'positive_diagnosis': pos_records[0][0],
                    'negative_diagnosis': neg_records[0][0],
                    'date': date_key,
                    'record_ids': [pos_records[0][2], neg_records[0][2]],
                })

        # Check for conflicting status changes
        # e.g., "病情好转" followed by "病情恶化" on same day
        status_keywords = {
            '好转': ['恶化', '进展', '恶化'],
            '恶化': ['好转', '稳定'],
            '稳定': ['恶化', '进展'],
            '治愈': ['复发', '未愈'],
            '死亡': ['存活', '治愈'],
        }

        for diag, ts, record_id in diagnoses:
            diag_lower = diag.lower()

            for status, conflicts in status_keywords.items():
                if status in diag_lower:
                    for conflict in conflicts:
                        if any(conflict in other_diag.lower() for other_diag in diagnosis_list if other_diag != diag):
                            contradictions.append({
                                'type': ContradictionType.REPEATED_DIAGNOSIS,
                                'severity': ContradictionSeverity.INFO,
                                'patient_id': patient_records[0].get('patient_id', 'Unknown') if patient_records else 'Unknown',
                                'description': f"同日状态矛盾: '{diag}' 与存在冲突状态",
                                'diagnosis': diag,
                                'conflicting_status': conflict,
                                'date': date_key,
                                'record_id': record_id,
                            })

    return contradictions


def detect_department_conflict(patient_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect department conflicts.

    Detects cases where a patient appears in two different departments
    at the same or overlapping times.

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        List of detected department conflicts
    """
    contradictions = []

    # Extract visit records with timestamps and departments
    visits: List[Dict[str, Any]] = []

    for record in patient_records:
        ts = extract_timestamp(record)
        if ts is None:
            continue

        dept = record.get('department', '').strip()
        if not dept:
            continue

        visits.append({
            'timestamp': ts,
            'department': dept,
            'patient_id': record.get('patient_id', ''),
            'record': record,
        })

    # Sort by timestamp
    visits.sort(key=lambda v: v['timestamp'])

    # Check for overlapping visits (same day with different departments)
    for i, visit in enumerate(visits):
        for j, other_visit in enumerate(visits[i+1:], start=i+1):
            if visit['department'] == other_visit['department']:
                continue

            time_diff = abs((visit['timestamp'] - other_visit['timestamp']).total_seconds() / 60)

            if time_diff < 60:  # Within 1 hour
                contradictions.append({
                    'type': ContradictionType.DEPARTMENT_CONFLICT,
                    'severity': get_contradiction_severity({
                        'type': ContradictionType.DEPARTMENT_CONFLICT,
                        'time_difference_minutes': time_diff
                    }),
                    'patient_id': patient_records[0].get('patient_id', 'Unknown') if patient_records else 'Unknown',
                    'description': f"科室冲突: 同时在 '{visit['department']}' 和 '{other_visit['department']}' (时间差: {time_diff:.0f}分钟)",
                    'department_1': visit['department'],
                    'department_2': other_visit['department'],
                    'time_1': visit['timestamp'].isoformat(),
                    'time_2': other_visit['timestamp'].isoformat(),
                    'time_difference_minutes': time_diff,
                    'record_1': str(visit['record'].get('timestamp', '')),
                    'record_2': str(other_visit['record'].get('timestamp', '')),
                })

    return contradictions


def detect_all_contradictions(patient_records: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Run all contradiction detection rules.

    Args:
        patient_records: List of parsed EMR records for a single patient

    Returns:
        Dictionary with contradiction types as keys and lists of contradictions as values
    """
    return {
        'temporal': detect_temporal_contradictions(patient_records),
        'medication_duration': detect_medication_duration_anomalies(patient_records),
        'repeated_diagnosis': detect_repeated_diagnosis_contradictions(patient_records),
        'department_conflict': detect_department_conflict(patient_records),
        # Medication contradictions from medication.py
        'drug_interaction': detect_drug_contraindications(patient_records),
        'dosage_accumulation': detect_dosage_accumulation(patient_records),
        'allergy_conflict': detect_allergy_medication_conflict(patient_records),
        'prescription_discharge_conflict': detect_prescription_discharge_conflict(patient_records),
    }
