"""EMR Gossip Network - Main CLI Entry Point.

This module provides the command-line interface for the EMR Gossip Network system,
which detects contradictions in electronic medical records and generates gossip-style reports.
"""

import argparse
import sys
import os
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add parent directory to path so 'src' package can be imported
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data.loader import load_csv, load_json, load_directory, get_loader_stats, DataLoadError
from src.data.parser import parse_record
from src.graph.builder import PatientRecordGraph
from src.detection.rules import detect_all_contradictions
from src.detection.semantic import SemanticAnalyzer, LLMProvider
from src.reports.gossip import GossipReportGenerator, GossipTone
from src.reports.output import output_json, output_markdown, output_html, output_console, output_gexf


# ---------------------------------------------------------------------------
# Logging Setup
# ---------------------------------------------------------------------------

def setup_logging(verbose: bool = False) -> None:
    """Configure logging based on verbosity level.

    Args:
        verbose: If True, set log level to DEBUG; otherwise INFO
    """
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


# ---------------------------------------------------------------------------
# Data Loading
# ---------------------------------------------------------------------------

def load_input_data(input_path: str) -> List[Dict[str, Any]]:
    """Load EMR data from the specified input path.

    Supports:
    - Single CSV file
    - Single JSON file
    - Directory containing CSV/JSON files
    - Database connection string (SQLite .db file)

    Args:
        input_path: Path to file or directory

    Returns:
        List of loaded EMR records

    Raises:
        DataLoadError: If loading fails
    """
    input_path = Path(input_path)

    # Check if it's a database file
    if input_path.suffix.lower() in (".db", ".sqlite", ".sqlite3"):
        return _load_from_database(input_path)

    # Check if it's a single file
    if input_path.is_file():
        if input_path.suffix.lower() == ".csv":
            logging.info(f"Loading CSV file: {input_path}")
            return load_csv(input_path)
        elif input_path.suffix.lower() == ".json":
            logging.info(f"Loading JSON file: {input_path}")
            return load_json(input_path)
        else:
            raise DataLoadError(f"Unsupported file format: {input_path.suffix}")

    # Check if it's a directory
    if input_path.is_dir():
        logging.info(f"Loading directory: {input_path}")
        return load_directory(input_path)

    raise DataLoadError(f"Input path not found or not accessible: {input_path}")


def _load_from_database(db_path: Path) -> List[Dict[str, Any]]:
    """Load EMR data from a SQLite database.

    Args:
        db_path: Path to SQLite database file

    Returns:
        List of EMR records from database
    """
    try:
        import sqlite3
    except ImportError:
        raise DataLoadError("sqlite3 module not available. Install Python with sqlite3 support.")

    logging.info(f"Loading from SQLite database: {db_path}")

    records = []
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    try:
        # Try to get table names
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()

        if not tables:
            raise DataLoadError(f"No tables found in database: {db_path}")

        # Look for EMR-related tables
        emr_table = None
        for table_name in tables:
            name = table_name[0].lower()
            if "emr" in name or "record" in name or "patient" in name:
                emr_table = table_name[0]
                break

        if emr_table is None:
            # Use the first table
            emr_table = tables[0][0]
            logging.warning(f"No obvious EMR table found, using: {emr_table}")

        # Get column names
        cursor.execute(f"PRAGMA table_info({emr_table})")
        columns = [col[1] for col in cursor.fetchall()]

        # Load all records
        cursor.execute(f"SELECT * FROM {emr_table}")
        rows = cursor.fetchall()

        for row in rows:
            record = dict(zip(columns, row))
            records.append(record)

        logging.info(f"Loaded {len(records)} records from table '{emr_table}'")

    finally:
        conn.close()

    return records


# ---------------------------------------------------------------------------
# Contradiction Detection
# ---------------------------------------------------------------------------

def detect_contradictions(
    records: List[Dict[str, Any]],
    use_llm: bool = False,
    llm_provider: str = "mock",
    verbose: bool = False,
) -> Dict[str, List[Dict[str, Any]]]:
    """Detect contradictions in EMR records using rules and optionally LLM.

    Args:
        records: List of EMR records
        use_llm: Whether to use LLM for semantic analysis
        llm_provider: LLM provider ("openai", "anthropic", "local", "mock")
        verbose: Whether to show detailed progress

    Returns:
        Dictionary mapping patient_ids to lists of contradictions
    """
    from collections import defaultdict

    # Group records by patient
    patient_records: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for record in records:
        patient_id = record.get("patient_id", "unknown")
        patient_records[patient_id].append(record)

    all_contradictions: Dict[str, List[Dict[str, Any]]] = {}

    # Rule-based detection for each patient
    logging.info(f"Running rule-based detection on {len(patient_records)} patients...")

    for patient_id, p_records in patient_records.items():
        if verbose:
            logging.debug(f"Detecting contradictions for patient: {patient_id}")

        # Parse records
        parsed_records = []
        for record in p_records:
            try:
                parsed = parse_record(record)
                parsed_records.append(parsed)
            except Exception as e:
                logging.warning(f"Failed to parse record for patient {patient_id}: {e}")
                parsed_records.append(record)

        # Run rule-based detection
        contradictions = detect_all_contradictions(parsed_records)

        # Flatten contradictions by type
        flat_contradictions = []
        for category, contr_list in contradictions.items():
            for contr in contr_list:
                contr["detection_method"] = "rule_based"
                contr["semantic_category"] = category
                flat_contradictions.append(contr)

        if flat_contradictions:
            all_contradictions[patient_id] = flat_contradictions

    # LLM-based semantic detection (optional)
    if use_llm:
        logging.info(f"Running LLM semantic analysis (provider: {llm_provider})...")
        analyzer = SemanticAnalyzer(provider=LLMProvider(llm_provider))

        for patient_id, p_records in patient_records.items():
            if verbose:
                logging.debug(f"Running LLM analysis for patient: {patient_id}")

            # Analyze record pairs
            for i in range(len(p_records)):
                for j in range(i + 1, len(p_records)):
                    result = analyzer.analyze_consistency(p_records[i], p_records[j])

                    if result.is_contradictory:
                        llm_contr = {
                            "type": "semantic",
                            "severity": _severity_from_confidence(result.confidence),
                            "patient_id": patient_id,
                            "description": result.reason,
                            "detection_method": "llm",
                            "llm_provider": result.llm_provider,
                            "confidence": result.confidence,
                            "contradiction_type": result.contradiction_type.value if result.contradiction_type else "unknown",
                            "details": result.details,
                        }
                        if patient_id not in all_contradictions:
                            all_contradictions[patient_id] = []
                        all_contradictions[patient_id].append(llm_contr)

    return all_contradictions


def _severity_from_confidence(confidence: float) -> str:
    """Convert LLM confidence to severity level.

    Args:
        confidence: LLM confidence score (0.0 to 1.0)

    Returns:
        Severity string ("critical", "warning", "info")
    """
    if confidence >= 0.8:
        return "critical"
    elif confidence >= 0.5:
        return "warning"
    return "info"


# ---------------------------------------------------------------------------
# Report Generation
# ---------------------------------------------------------------------------

def generate_reports(
    contradictions: Dict[str, List[Dict[str, Any]]],
    tone: str = "light",
    verbose: bool = False,
) -> Dict[str, Any]:
    """Generate gossip reports from detected contradictions.

    Args:
        contradictions: Dictionary of patient_id -> list of contradictions
        tone: Gossip tone ("light", "serious", "heavy")
        verbose: Whether to show detailed progress

    Returns:
        Dictionary containing various report formats
    """
    # Map tone string to enum
    tone_map = {
        "light": GossipTone.LIGHT,
        "serious": GossipTone.SERIOUS,
        "heavy": GossipTone.HEAVY,
    }
    gossip_tone = tone_map.get(tone.lower(), GossipTone.LIGHT)

    generator = GossipReportGenerator(tone=gossip_tone)

    reports = {}

    # Global report
    if verbose:
        logging.info("Generating global gossip report...")
    reports["global"] = generator.generate_global_gossip(contradictions)

    # Per-patient reports
    if verbose:
        logging.info(f"Generating patient gossip reports for {len(contradictions)} patients...")
    reports["patients"] = {}
    for patient_id, patient_contrs in contradictions.items():
        patient_contr_dict = {
            "temporal": [],
            "medication_duration": [],
            "repeated_diagnosis": [],
            "department_conflict": [],
            "drug_interaction": [],
            "dosage_accumulation": [],
            "allergy_conflict": [],
            "prescription_discharge_conflict": [],
            "semantic": [],
        }
        for contr in patient_contrs:
            category = contr.get("semantic_category", "semantic")
            if category not in patient_contr_dict:
                patient_contr_dict["semantic"] = []
            patient_contr_dict[category].append(contr)
        reports["patients"][patient_id] = generator.generate_patient_gossip(patient_id, patient_contr_dict)

    return reports


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def write_reports(
    reports: Dict[str, Any],
    output_path: Optional[str],
    output_format: str,
    verbose: bool = False,
) -> None:
    """Write reports to specified output format.

    Args:
        reports: Dictionary containing report data
        output_path: Output directory path (optional for console output)
        output_format: Output format ("json", "markdown", "html", "console")
        verbose: Whether to show detailed progress
    """
    if output_format == "console":
        output_console(reports["global"])
        return

    if output_path is None:
        logging.error("--output is required for non-console output formats")
        sys.exit(1)

    output_dir = Path(output_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    if output_format == "json":
        output_json(reports["global"], output_dir / "gossip_report.json")
        logging.info(f"JSON report written to: {output_dir / 'gossip_report.json'}")

        # Also write patient-specific reports
        for patient_id, patient_report in reports["patients"].items():
            safe_id = patient_id.replace("/", "_").replace("\\", "_")
            output_json(patient_report, output_dir / f"patient_{safe_id}.json")
        logging.info(f"Patient reports written to: {output_dir}")

    elif output_format == "markdown":
        output_markdown(reports["global"], output_dir / "gossip_report.md")
        logging.info(f"Markdown report written to: {output_dir / 'gossip_report.md'}")

        # Also write patient-specific reports
        for patient_id, patient_report in reports["patients"].items():
            safe_id = patient_id.replace("/", "_").replace("\\", "_")
            output_markdown(patient_report, output_dir / f"patient_{safe_id}.md")
        logging.info(f"Patient reports written to: {output_dir}")

    elif output_format == "html":
        output_html(reports["global"], output_dir / "gossip_report.html")
        logging.info(f"HTML report written to: {output_dir / 'gossip_report.html'}")

        # Also write patient-specific reports
        for patient_id, patient_report in reports["patients"].items():
            safe_id = patient_id.replace("/", "_").replace("\\", "_")
            output_html(patient_report, output_dir / f"patient_{safe_id}.html")
        logging.info(f"Patient reports written to: {output_dir}")

    else:
        logging.error(f"Unknown output format: {output_format}")
        sys.exit(1)


# ---------------------------------------------------------------------------
# Graph Export
# ---------------------------------------------------------------------------

def export_graph(
    records: List[Dict[str, Any]],
    output_path: Optional[str],
    verbose: bool = False,
) -> None:
    """Build and export patient record graph.

    Args:
        records: List of EMR records
        output_path: Path for graph export (GEXF format)
        verbose: Whether to show detailed progress
    """
    if output_path is None:
        logging.error("--graphviz output path is required for graph export")
        sys.exit(1)

    from src.detection.rules import detect_all_contradictions
    from collections import defaultdict

    logging.info("Building patient record graph...")

    # Build graph
    graph = PatientRecordGraph()
    graph.build_from_records(records)

    stats = graph.graph_statistics()
    logging.info(f"Graph built: {stats['total_nodes']} nodes, {stats['total_edges']} edges")

    # Save graph to GEXF
    output_gexf_path = Path(output_path)
    output_gexf_path.parent.mkdir(parents=True, exist_ok=True)

    # Use storage module to save (pass PatientRecordGraph, not nx graph)
    from src.graph.storage import export_to_gexf as storage_export_gexf
    storage_export_gexf(graph, output_gexf_path)
    logging.info(f"Graph exported to: {output_gexf_path}")

    # Also export contradictions as graph
    patient_records = defaultdict(list)
    for record in records:
        patient_id = record.get("patient_id", "unknown")
        patient_records[patient_id].append(record)

    contradiction_graph = {}
    for patient_id, p_records in patient_records.items():
        parsed_records = [parse_record(r) for r in p_records]
        detected_contrs = detect_all_contradictions(parsed_records)
        flat = []
        for category, contr_list in detected_contrs.items():
            for c in contr_list:
                c["detection_method"] = "rule_based"
                flat.append(c)
        if flat:
            contradiction_graph[patient_id] = flat

    gexf_path = output_gexf_path.parent / f"{output_gexf_path.stem}_contradictions.gexf"
    output_gexf(contradiction_graph, gexf_path)
    logging.info(f"Contradiction graph exported to: {gexf_path}")


# ---------------------------------------------------------------------------
# CLI Argument Parser
# ---------------------------------------------------------------------------

def create_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser.

    Returns:
        Configured ArgumentParser instance
    """
    parser = argparse.ArgumentParser(
        prog="emr-gossip-network",
        description="EMR Gossip Network - 病历八卦网络: AI驱动的病历矛盾检测与八卦报告生成",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Analyze a directory of EMR data and output console report
  emr-gossip-network --input ./data --format console

  # Analyze with JSON output
  emr-gossip-network --input ./data --output ./reports --format json

  # Analyze with LLM (requires API key)
  emr-gossip-network --input ./data --output ./reports --llm openai

  # Export graph visualization
  emr-gossip-network --input ./data --graphviz ./output/graph.gexf

  # Heavy gossip mode for dramatic reports
  emr-gossip-network --input ./data --gossip-tone heavy --format console
        """,
    )

    # Main options
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="输入路径：CSV/JSON文件、目录或SQLite数据库文件",
    )

    parser.add_argument(
        "--output", "-o",
        help="报告输出目录路径（控制台输出时可选）",
    )

    parser.add_argument(
        "--format", "-f",
        choices=["json", "markdown", "html", "console"],
        default="console",
        help="输出格式 (默认: console)",
    )

    # LLM options
    parser.add_argument(
        "--llm",
        choices=["openai", "anthropic", "local", "mock"],
        default="mock",
        help="LLM提供商 (默认: mock，不调用真实API)",
    )

    parser.add_argument(
        "--llm-model",
        help="LLM模型名称 (如 gpt-4, claude-3-opus-20240229)",
    )

    # Report options
    parser.add_argument(
        "--gossip-tone", "-t",
        choices=["light", "serious", "heavy"],
        default="light",
        help="八卦语气等级 (默认: light)",
    )

    # Graph export
    parser.add_argument(
        "--graphviz",
        help="导出患者关系图到GEXF格式文件路径",
    )

    # Verbosity
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="显示详细日志",
    )

    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0",
    )

    return parser


# ---------------------------------------------------------------------------
# Main Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    """Main entry point for the CLI."""
    parser = create_parser()
    args = parser.parse_args()

    # Setup logging
    setup_logging(args.verbose)

    logging.info("=" * 60)
    logging.info("EMR Gossip Network - 病历八卦网络")
    logging.info("=" * 60)

    try:
        # Step 1: Load data
        logging.info(f"Loading data from: {args.input}")
        records = load_input_data(args.input)
        stats = get_loader_stats(records)
        logging.info(f"Loaded {stats['total_records']} records for {stats['unique_patients']} patients")
        if stats.get("date_range"):
            logging.info(f"Date range: {stats['date_range']['earliest']} to {stats['date_range']['latest']}")

        if not records:
            logging.warning("No records loaded. Exiting.")
            sys.exit(0)

        # Step 2: Detect contradictions
        use_llm = args.llm != "mock"
        contradictions = detect_contradictions(
            records,
            use_llm=use_llm,
            llm_provider=args.llm,
            verbose=args.verbose,
        )

        total_contradictions = sum(len(v) for v in contradictions.values())
        logging.info(f"Detected contradictions in {len(contradictions)} patients (total: {total_contradictions})")

        # Step 3: Generate reports
        reports = generate_reports(
            contradictions,
            tone=args.gossip_tone,
            verbose=args.verbose,
        )

        # Step 4: Output reports
        write_reports(
            reports,
            output_path=args.output,
            output_format=args.format,
            verbose=args.verbose,
        )

        # Step 5: Export graph (optional)
        if args.graphviz:
            export_graph(records, args.graphviz, verbose=args.verbose)

        logging.info("=" * 60)
        logging.info("Analysis complete!")
        logging.info("=" * 60)

    except DataLoadError as e:
        logging.error(f"Data loading error: {e}")
        sys.exit(1)
    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
