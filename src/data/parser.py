"""EMR Data Parser - Parse and extract entities from EMR records."""

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union


class ParserError(Exception):
    """Custom exception for parsing errors."""
    pass


class DateParseError(Exception):
    """Custom exception for date parsing errors."""
    pass


# ICD-10 code pattern (basic support)
ICD10_PATTERN = re.compile(r'[A-Z]\d{2}(\.\d{1,4})?')

# Common Chinese diagnosis keywords
DIAGNOSIS_KEYWORDS = [
    '诊断', '确诊', '患有', '患有', '病例', '病情', '病症',
    '肺炎', '肝炎', '胃炎', '肠炎', '脑炎', '心肌炎', '肾炎',
    '高血压', '糖尿病', '冠心病', '肺结核', '肺癌', '胃癌',
    '乳腺癌', '肝癌', '结肠癌', '脑卒中', '脑梗死', '脑出血',
    '感冒', '发烧', '咳嗽', '腹泻', '便秘', '呕吐', '头痛',
    '腹痛', '胸痛', '背痛', '腰痛', '关节痛', '骨折', '扭伤',
]

# Medication patterns
MEDICATION_KEYWORDS = [
    '药物', '用药', '服药', '服用', '处方', '开具',
    '阿司匹林', '布洛芬', '对乙酰氨基酚', '头孢', '青霉素',
    ' metformin', '胰岛素', '二甲双胍', '格列齐特', '拜糖平',
    '硝苯地平', '氨氯地平', '贝那普利', '缬沙坦', '美托洛尔',
    '阿托伐他汀', '瑞舒伐他汀', '奥美拉唑', '兰索拉唑',
    '氯吡格雷', '替格瑞洛', '华法林', '肝素',
]

# Dosage patterns (e.g., "500mg", "2.5mg", "10 ml", "2片", "3次/日")
DOSAGE_PATTERN = re.compile(
    r'(\d+(?:\.\d+)?)\s*(mg|g|ml|ml|ug|IU|iu|单位|片|粒|颗|支|袋|盒|次|/日|/天|/周|/月)?',
    re.IGNORECASE
)

# Frequency patterns
FREQUENCY_PATTERN = re.compile(r'(\d+)\s*[~-]?\s*(次|片|粒|支|袋|盒)\s*/\s*(日|天|周|月|小时|时|min)', re.IGNORECASE)


def parse_record(raw_record: Dict[str, Any]) -> Dict[str, Any]:
    """Parse a single EMR record.

    Args:
        raw_record: Raw EMR record dictionary

    Returns:
        Parsed EMR record with normalized fields
    """
    parsed = {
        'patient_id': str(raw_record.get('patient_id', '')).strip(),
        'diagnosis': raw_record.get('diagnosis', ''),
        'medication': raw_record.get('medication', ''),
        'timestamp': raw_record.get('timestamp', ''),
        'department': str(raw_record.get('department', '')).strip(),
        'doctor': raw_record.get('doctor', ''),
        'hospital': raw_record.get('hospital', ''),
        'notes': raw_record.get('notes', ''),
        'examination': raw_record.get('examination', ''),
        'test_results': raw_record.get('test_results', ''),
        'allergy': raw_record.get('allergy', ''),
        'age': raw_record.get('age', ''),
        'gender': raw_record.get('gender', ''),
    }

    # Parse and extract entities
    if parsed['diagnosis']:
        parsed['diagnosis_parsed'] = extract_diagnoses(parsed['diagnosis'])
        parsed['icd10_codes'] = extract_icd10_codes(parsed['diagnosis'])

    if parsed['medication']:
        parsed['medication_parsed'] = extract_medications(parsed['medication'])

    if parsed['timestamp']:
        parsed['timestamp_parsed'] = extract_timestamp(parsed)

    # Normalize patient_id
    parsed['patient_id_normalized'] = normalize_entity(parsed['patient_id'])

    return parsed


def extract_diagnoses(text: str) -> List[str]:
    """Extract diagnoses from free text.

    Supports both ICD-10 codes and Chinese text diagnoses.

    Args:
        text: Free text containing diagnoses

    Returns:
        List of extracted diagnosis strings
    """
    if not text:
        return []

    diagnoses = []
    text = text.strip()

    # Extract ICD-10 codes
    icd_codes = extract_icd10_codes(text)
    diagnoses.extend(icd_codes)

    # Extract Chinese diagnosis keywords
    for keyword in DIAGNOSIS_KEYWORDS:
        if keyword in text:
            # Try to extract the phrase containing the keyword
            pattern = rf'.{{0,15}}{re.escape(keyword)}.{{0,15}}'
            matches = re.findall(pattern, text)
            for match in matches:
                cleaned = match.strip()
                if cleaned and len(cleaned) >= 2:
                    diagnoses.append(cleaned)

    # Remove duplicates while preserving order
    seen = set()
    unique_diagnoses = []
    for d in diagnoses:
        normalized = d.lower().strip()
        if normalized not in seen:
            seen.add(normalized)
            unique_diagnoses.append(d)

    return unique_diagnoses


def extract_icd10_codes(text: str) -> List[str]:
    """Extract ICD-10 codes from text.

    Args:
        text: Text potentially containing ICD-10 codes

    Returns:
        List of ICD-10 codes found
    """
    if not text:
        return []

    matches = ICD10_PATTERN.findall(text)
    # Return full matches (including the dot part)
    return [m[0] if isinstance(m, tuple) else m for m in matches]


def extract_medications(text: str) -> List[Dict[str, str]]:
    """Extract medications with dosage information from free text.

    Args:
        text: Free text containing medication information

    Returns:
        List of dictionaries with medication name and dosage
    """
    if not text:
        return []

    medications = []
    text = text.strip()

    # Extract medication names (Chinese and English)
    # First, look for known medication keywords
    for keyword in MEDICATION_KEYWORDS:
        if keyword.lower() in text.lower():
            medications.append({'name': keyword, 'raw': keyword})

    # Extract dosage information
    dosages = extract_dosages(text)
    if dosages:
        # Try to associate dosages with medications
        if medications:
            for med in medications:
                med['dosage'] = dosages[0] if dosages else ''
        else:
            # No specific medication found, just record the dosage
            for dosage in dosages:
                medications.append({'name': '', 'dosage': dosage, 'raw': dosage})

    # Extract patterns like "X片/次" or "Xmg"
    frequency_matches = FREQUENCY_PATTERN.findall(text)
    for freq in frequency_matches:
        freq_str = f"{freq[0]}{freq[1]}/{freq[2]}"
        if medications:
            medications[-1]['frequency'] = freq_str
        else:
            medications.append({'name': '', 'dosage': '', 'frequency': freq_str, 'raw': freq_str})

    return medications


def extract_dosages(text: str) -> List[str]:
    """Extract dosage values from text.

    Args:
        text: Text containing dosage information

    Returns:
        List of dosage strings
    """
    if not text:
        return []

    dosages = []
    matches = DOSAGE_PATTERN.findall(text)

    for match in matches:
        value = match[0]
        unit = match[1] if len(match) > 1 else ''
        if value:
            dosage_str = f"{value}{unit}" if unit else value
            if dosage_str not in dosages:
                dosages.append(dosage_str)

    return dosages


def extract_timestamp(record: Dict[str, Any]) -> Optional[datetime]:
    """Extract standard timestamp from record.

    Args:
        record: EMR record dictionary

    Returns:
        Standardized datetime object or None
    """
    ts = record.get('timestamp')
    if not ts:
        return None

    if isinstance(ts, datetime):
        return ts

    if isinstance(ts, (int, float)):
        # Unix timestamp
        try:
            return datetime.fromtimestamp(ts)
        except (ValueError, OSError):
            return None

    if isinstance(ts, str):
        return parse_date_flexible(ts)

    return None


def normalize_entity(entity: str) -> str:
    """Normalize entity name (deduplication, case normalization).

    Args:
        entity: Entity string to normalize

    Returns:
        Normalized entity string
    """
    if not entity:
        return ''

    # Strip whitespace
    entity = str(entity).strip()

    # Convert to lowercase for comparison
    normalized = entity.lower()

    # Remove extra spaces
    normalized = re.sub(r'\s+', ' ', normalized)

    # Remove common prefixes/suffixes that might cause duplicates
    normalized = normalized.strip('_-.,')

    return normalized


def parse_date_flexible(date_str: str) -> Optional[datetime]:
    """Parse date strings in multiple formats.

    Supports:
    - ISO format: 2024-01-15, 2024-01-15T10:30:00
    - Chinese format: 2024/01/15, 2024年01月15日
    - US format: 01/15/2024, 01-15-2024
    - Timestamp: 1705312200

    Args:
        date_str: Date string to parse

    Returns:
        Parsed datetime object or None
    """
    if not date_str:
        return None

    date_str = str(date_str).strip()

    # Try Unix timestamp first
    try:
        if date_str.isdigit() and len(date_str) >= 10:
            return datetime.fromtimestamp(int(date_str))
    except (ValueError, OSError, OverflowError):
        pass

    # Try ISO format (with T separator)
    for fmt in [
        '%Y-%m-%dT%H:%M:%S',
        '%Y-%m-%dT%H:%M:%S.%f',
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%d %H:%M:%S.%f',
        '%Y-%m-%d',
    ]:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue

    # Try Chinese format
    for fmt in [
        '%Y年%m月%d日 %H:%M:%S',
        '%Y年%m月%d日 %H:%M',
        '%Y年%m月%d日',
        '%Y/%m/%d %H:%M:%S',
        '%Y/%m/%d %H:%M',
        '%Y/%m/%d',
    ]:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue

    # Try US format (MM/DD/YYYY or MM-DD-YYYY)
    for sep in ['/', '-']:
        try:
            # Only try if it looks like MM/DD/YYYY
            parts = date_str.split(sep)
            if len(parts) == 3 and len(parts[0]) <= 2 and len(parts[2]) == 4:
                us_fmt = f'%m{sep}%d{sep}%Y'
                return datetime.strptime(date_str, us_fmt)
        except ValueError:
            continue

    # Try with time only (assume today)
    time_patterns = [
        '%H:%M:%S',
        '%H:%M',
    ]
    for fmt in time_patterns:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue

    return None


def extract_patient_id_components(patient_id: str) -> Dict[str, str]:
    """Extract components from patient ID for normalization.

    Args:
        patient_id: Patient ID string

    Returns:
        Dictionary with id components
    """
    if not patient_id:
        return {'original': '', 'normalized': '', 'prefix': '', 'number': ''}

    original = str(patient_id).strip()
    normalized = normalize_entity(original)

    # Try to split prefix and number
    match = re.match(r'^([A-Za-z]+)(\d+)$', normalized)
    if match:
        prefix = match.group(1)
        number = match.group(2)
    else:
        prefix = ''
        number = normalized

    return {
        'original': original,
        'normalized': normalized,
        'prefix': prefix,
        'number': number,
    }


def get_record_summary(record: Dict[str, Any]) -> str:
    """Generate a summary string for a parsed record.

    Args:
        record: Parsed EMR record

    Returns:
        Summary string
    """
    patient_id = record.get('patient_id', 'Unknown')
    department = record.get('department', 'Unknown')
    timestamp = record.get('timestamp', 'Unknown')

    diagnoses = record.get('diagnosis_parsed', [])
    medications = record.get('medication_parsed', [])

    summary_parts = [
        f"Patient: {patient_id}",
        f"Dept: {department}",
        f"Time: {timestamp}",
    ]

    if diagnoses:
        summary_parts.append(f"Diagnoses: {', '.join(diagnoses[:3])}")
    if medications:
        med_names = [m.get('name', '') for m in medications if m.get('name')]
        summary_parts.append(f"Meds: {', '.join(med_names[:3])}")

    return " | ".join(summary_parts)
