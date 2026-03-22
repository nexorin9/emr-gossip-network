"""EMR Graph Storage - Persistence and Serialization.

提供图的持久化和加载功能，支持 JSON 和 GEXF 格式。
"""

import csv
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import networkx as nx

from .builder import PatientRecordGraph


class StorageError(Exception):
    """Custom exception for storage operations."""
    pass


def save_graph(graph: PatientRecordGraph, path: Union[str, Path]) -> None:
    """Save a PatientRecordGraph to a JSON file.

    Args:
        graph: PatientRecordGraph instance to save
        path: Output path for the JSON file

    Raises:
        StorageError: If save operation fails
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        # Convert NetworkX graph to serializable dict
        nx_graph = graph.to_networkx()

        data = {
            "metadata": {
                "node_count": nx_graph.number_of_nodes(),
                "edge_count": nx_graph.number_of_edges(),
                "graph_stats": graph.graph_statistics(),
            },
            "nodes": [],
            "edges": [],
            "patient_records": {},
        }

        # Serialize nodes
        for node_id, attrs in nx_graph.nodes(data=True):
            node_data = {
                "id": node_id,
                **attrs
            }
            data["nodes"].append(node_data)

        # Serialize edges
        for u, v, attrs in nx_graph.edges(data=True):
            edge_data = {
                "source": u,
                "target": v,
                **attrs
            }
            data["edges"].append(edge_data)

        # Serialize patient records
        data["patient_records"] = dict(graph._patient_records)

        # Write to file
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    except (IOError, TypeError) as e:
        raise StorageError(f"Failed to save graph to {path}: {e}")


def load_graph(path: Union[str, Path]) -> PatientRecordGraph:
    """Load a PatientRecordGraph from a JSON file.

    Args:
        path: Path to the JSON file

    Returns:
        Loaded PatientRecordGraph instance

    Raises:
        StorageError: If load operation fails
    """
    path = Path(path)

    if not path.exists():
        raise StorageError(f"Graph file not found: {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Create new graph instance
        graph = PatientRecordGraph()

        # Restore nodes
        for node_data in data.get("nodes", []):
            node_id = node_data["id"]
            attrs = {k: v for k, v in node_data.items() if k != "id"}
            graph.graph.add_node(node_id, **attrs)
            # Restore node ID mapping
            parts = node_id.split(":", 1)
            if len(parts) == 2:
                node_type, name = parts
                key = (node_type.lower(), name.lower())
                graph._node_ids[key] = node_id

        # Restore edges
        for edge_data in data.get("edges", []):
            source = edge_data["source"]
            target = edge_data["target"]
            attrs = {k: v for k, v in edge_data.items() if k not in ("source", "target")}
            graph.graph.add_edge(source, target, **attrs)

        # Restore patient records
        graph._patient_records = defaultdict(list)
        for patient_id, records in data.get("patient_records", {}).items():
            graph._patient_records[patient_id] = records

        return graph

    except json.JSONDecodeError as e:
        raise StorageError(f"Invalid JSON in {path}: {e}")
    except (IOError, KeyError) as e:
        raise StorageError(f"Failed to load graph from {path}: {e}")


def export_to_gexf(graph: PatientRecordGraph, path: Union[str, Path]) -> None:
    """Export a PatientRecordGraph to GEXF format for Gephi visualization.

    Args:
        graph: PatientRecordGraph instance to export
        path: Output path for the GEXF file

    Raises:
        StorageError: If export operation fails
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        nx_graph = graph.to_networkx()

        # Clean None values from node and edge attributes
        # GEXF writer cannot handle None values
        for node_id, data in nx_graph.nodes(data=True):
            for key, value in data.items():
                if value is None:
                    data[key] = ""

        for u, v, data in nx_graph.edges(data=True):
            for key, value in data.items():
                if value is None:
                    data[key] = ""

        nx.write_gexf(nx_graph, path)
    except (IOError, nx.NetworkXError) as e:
        raise StorageError(f"Failed to export to GEXF: {e}")


def import_from_csv(directory: Union[str, Path]) -> PatientRecordGraph:
    """Import EMR data from a directory of CSV files and build a PatientRecordGraph.

    Args:
        directory: Path to directory containing CSV files

    Returns:
        PatientRecordGraph built from the CSV data

    Raises:
        StorageError: If import operation fails
    """
    from ..data.loader import load_directory

    directory = Path(directory)

    if not directory.exists():
        raise StorageError(f"Directory not found: {directory}")

    if not directory.is_dir():
        raise StorageError(f"Path is not a directory: {directory}")

    try:
        # Load records from directory
        records = load_directory(directory, show_progress=False)

        # Build graph
        graph = PatientRecordGraph()
        graph.build_from_records(records)

        return graph

    except Exception as e:
        raise StorageError(f"Failed to import from CSV: {e}")


def get_storage_stats(path: Union[str, Path]) -> Dict[str, Any]:
    """Get statistics about a stored graph file.

    Args:
        path: Path to the stored graph JSON file

    Returns:
        Dictionary with file stats and graph metadata
    """
    path = Path(path)

    if not path.exists():
        raise StorageError(f"Graph file not found: {path}")

    stats = {
        "file_size_bytes": path.stat().st_size,
        "file_modified": path.stat().st_mtime,
    }

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if "metadata" in data:
            stats.update(data["metadata"])

    except (json.JSONDecodeError, IOError):
        pass

    return stats
