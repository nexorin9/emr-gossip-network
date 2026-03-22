"""EMR Graph Builder - Patient-Record Relationship Graph Construction.

构建患者-诊断-药物-检查关系图，用于发现跨时间、跨科室的病历矛盾。
"""

import networkx as nx
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple
from collections import defaultdict


class GraphBuildError(Exception):
    """Custom exception for graph building errors."""
    pass


class PatientRecordGraph:
    """Patient-Record Relationship Graph Builder.

    构建包含以下节点类型的图：
    - Patient（患者）
    - Diagnosis（诊断）
    - Medication（药物）
    - Examination（检查）
    - Department（科室）
    - Doctor（医生）
    - Hospital（医院）

    边类型：
    - has_diagnosis / diagnosed_with
    - prescribed / prescribed_to
    - underwent / performed_on
    - visited / visited_by
    - treated_by
    """

    NODE_TYPES = ["patient", "diagnosis", "medication", "examination", "department", "doctor", "hospital"]

    EDGE_TYPES = [
        "has_diagnosis", "diagnosed_with",
        "prescribed", "prescribed_to",
        "underwent", "performed_on",
        "visited", "visited_by",
        "treated_by"
    ]

    def __init__(self):
        """Initialize an empty PatientRecordGraph."""
        self.graph = nx.MultiDiGraph()
        self._patient_records: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self._node_ids: Dict[str, str] = {}  # (type, name) -> node_id

    def _get_node_id(self, node_type: str, name: str) -> str:
        """Get or create a unique node ID for a given type and name.

        Args:
            node_type: Type of node (patient, diagnosis, medication, etc.)
            name: Name/identifier of the entity

        Returns:
            Unique node ID string
        """
        key = (node_type.lower(), name.lower().strip())
        if key not in self._node_ids:
            node_id = f"{node_type.upper()}:{name.strip()}"
            self._node_ids[key] = node_id
        return self._node_ids[key]

    def _parse_record_timestamp(self, record: Dict[str, Any]) -> Optional[datetime]:
        """Parse timestamp from record.

        Args:
            record: EMR record

        Returns:
            datetime object or None
        """
        ts = record.get("timestamp")
        if not ts:
            return None

        if isinstance(ts, datetime):
            return ts

        if isinstance(ts, str):
            ts = ts.strip()
            # Try common formats
            for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d"]:
                try:
                    return datetime.strptime(ts, fmt)
                except ValueError:
                    continue
        return None

    def _add_node_if_not_exists(self, node_type: str, name: str, **attributes) -> None:
        """Add a node to the graph if it doesn't exist.

        Args:
            node_type: Type of the node
            name: Name/identifier
            **attributes: Additional node attributes
        """
        node_id = self._get_node_id(node_type, name)
        if not self.graph.has_node(node_id):
            self.graph.add_node(node_id, node_type=node_type.lower(), name=name, **attributes)

    def add_record(self, record: Dict[str, Any]) -> None:
        """Add a single EMR record to the graph.

        Creates nodes for patient, diagnosis, medications, examinations, etc.
        Creates edges representing relationships with timestamps.

        Args:
            record: A single EMR record dictionary

        Raises:
            GraphBuildError: If record is invalid
        """
        if not record:
            raise GraphBuildError("Cannot add empty record")

        patient_id = record.get("patient_id")
        if not patient_id:
            raise GraphBuildError("Record missing patient_id")

        timestamp = self._parse_record_timestamp(record)
        timestamp_str = timestamp.isoformat() if timestamp else None

        # Add patient node
        self._add_node_if_not_exists("patient", patient_id)

        # Add and connect diagnosis
        diagnosis = record.get("diagnosis", "")
        if diagnosis:
            self._add_node_if_not_exists("diagnosis", diagnosis)
            patient_node = self._get_node_id("patient", patient_id)
            diag_node = self._get_node_id("diagnosis", diagnosis)
            self.graph.add_edge(
                patient_node, diag_node,
                edge_type="has_diagnosis",
                timestamp=timestamp_str,
                record_id=record.get("record_id", id(record))
            )
            self.graph.add_edge(
                diag_node, patient_node,
                edge_type="diagnosed_with",
                timestamp=timestamp_str,
                record_id=record.get("record_id", id(record))
            )

        # Add and connect medications (comma or semicolon separated)
        medications = record.get("medication", "")
        if medications:
            med_list = [m.strip() for m in medications.replace(";", ",").split(",") if m.strip()]
            for med in med_list:
                self._add_node_if_not_exists("medication", med)
                patient_node = self._get_node_id("patient", patient_id)
                med_node = self._get_node_id("medication", med)
                self.graph.add_edge(
                    patient_node, med_node,
                    edge_type="prescribed",
                    timestamp=timestamp_str,
                    record_id=record.get("record_id", id(record))
                )
                self.graph.add_edge(
                    med_node, patient_node,
                    edge_type="prescribed_to",
                    timestamp=timestamp_str,
                    record_id=record.get("record_id", id(record))
                )

        # Add and connect examinations
        examination = record.get("examination", "")
        if examination:
            exam_list = [e.strip() for e in examination.replace(";", ",").split(",") if e.strip()]
            for exam in exam_list:
                self._add_node_if_not_exists("examination", exam)
                patient_node = self._get_node_id("patient", patient_id)
                exam_node = self._get_node_id("examination", exam)
                self.graph.add_edge(
                    patient_node, exam_node,
                    edge_type="underwent",
                    timestamp=timestamp_str,
                    record_id=record.get("record_id", id(record))
                )
                self.graph.add_edge(
                    exam_node, patient_node,
                    edge_type="performed_on",
                    timestamp=timestamp_str,
                    record_id=record.get("record_id", id(record))
                )

        # Add and connect department
        department = record.get("department", "")
        if department:
            self._add_node_if_not_exists("department", department)
            patient_node = self._get_node_id("patient", patient_id)
            dept_node = self._get_node_id("department", department)
            self.graph.add_edge(
                patient_node, dept_node,
                edge_type="visited",
                timestamp=timestamp_str,
                record_id=record.get("record_id", id(record))
            )
            self.graph.add_edge(
                dept_node, patient_node,
                edge_type="visited_by",
                timestamp=timestamp_str,
                record_id=record.get("record_id", id(record))
            )

        # Add and connect doctor (if present)
        doctor = record.get("doctor", "")
        if doctor:
            self._add_node_if_not_exists("doctor", doctor)
            patient_node = self._get_node_id("patient", patient_id)
            doctor_node = self._get_node_id("doctor", doctor)
            self.graph.add_edge(
                patient_node, doctor_node,
                edge_type="treated_by",
                timestamp=timestamp_str,
                record_id=record.get("record_id", id(record))
            )

        # Add hospital (if present)
        hospital = record.get("hospital", "")
        if hospital:
            self._add_node_if_not_exists("hospital", hospital)

        # Store record for later retrieval
        self._patient_records[patient_id].append(record)

    def build_from_records(self, records: List[Dict[str, Any]]) -> None:
        """Build the graph from a list of EMR records.

        Args:
            records: List of EMR record dictionaries

        Raises:
            GraphBuildError: If records list is empty or invalid
        """
        if not records:
            raise GraphBuildError("Cannot build graph from empty records list")

        for i, record in enumerate(records):
            try:
                self.add_record(record)
            except GraphBuildError as e:
                raise GraphBuildError(f"Error adding record {i}: {e}")

    def get_patient_subgraph(self, patient_id: str) -> nx.MultiDiGraph:
        """Extract subgraph containing all nodes related to a specific patient.

        Args:
            patient_id: The patient identifier

        Returns:
            Subgraph containing all patient's related nodes and edges
        """
        patient_node = self._get_node_id("patient", patient_id)

        if not self.graph.has_node(patient_node):
            return nx.MultiDiGraph()

        # Get all nodes connected to patient (1-hop neighbors)
        neighbors = list(self.graph.neighbors(patient_node))
        nodes_to_include = [patient_node] + neighbors

        # Get edges involving patient and neighbors
        subgraph = self.graph.subgraph(nodes_to_include).copy()
        return subgraph

    def get_related_records(
        self,
        patient_id: str,
        entity_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get all records for a patient, optionally filtered by entity type.

        Args:
            patient_id: The patient identifier
            entity_type: Optional filter - 'diagnosis', 'medication', 'examination', 'department'

        Returns:
            List of matching records
        """
        if patient_id not in self._patient_records:
            return []

        records = self._patient_records[patient_id]

        if entity_type is None:
            return records.copy()

        entity_type = entity_type.lower()
        filtered = []

        for record in records:
            if entity_type == "diagnosis" and record.get("diagnosis"):
                filtered.append(record)
            elif entity_type == "medication" and record.get("medication"):
                filtered.append(record)
            elif entity_type == "examination" and record.get("examination"):
                filtered.append(record)
            elif entity_type == "department" and record.get("department"):
                filtered.append(record)
            elif entity_type == "doctor" and record.get("doctor"):
                filtered.append(record)

        return filtered

    def get_cross_department_records(self, patient_id: str) -> Dict[str, List[Dict[str, Any]]]:
        """Get all records for a patient grouped by department.

        Useful for identifying cross-department contradictions.

        Args:
            patient_id: The patient identifier

        Returns:
            Dictionary mapping department name to list of records
        """
        records = self._patient_records.get(patient_id, [])
        department_records: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

        for record in records:
            dept = record.get("department", "Unknown")
            department_records[dept].append(record)

        return dict(department_records)

    def get_all_patients(self) -> List[str]:
        """Get list of all patient IDs in the graph.

        Returns:
            List of patient IDs
        """
        patients = []
        for node_id, attrs in self.graph.nodes(data=True):
            if attrs.get("node_type") == "patient":
                patients.append(attrs.get("name", ""))
        return [p for p in patients if p]

    def get_patient_diagnoses(self, patient_id: str) -> List[str]:
        """Get all unique diagnoses for a patient.

        Args:
            patient_id: The patient identifier

        Returns:
            List of diagnosis names
        """
        patient_node = self._get_node_id("patient", patient_id)
        if not self.graph.has_node(patient_node):
            return []

        diagnoses = []
        for _, neighbor, data in self.graph.out_edges(patient_node, data=True):
            if data.get("edge_type") == "has_diagnosis":
                neighbor_attrs = self.graph.nodes[neighbor]
                if neighbor_attrs.get("node_type") == "diagnosis":
                    diagnoses.append(neighbor_attrs.get("name", ""))
        return list(set(diagnoses))

    def get_patient_medications(self, patient_id: str) -> List[str]:
        """Get all unique medications for a patient.

        Args:
            patient_id: The patient identifier

        Returns:
            List of medication names
        """
        patient_node = self._get_node_id("patient", patient_id)
        if not self.graph.has_node(patient_node):
            return []

        medications = []
        for _, neighbor, data in self.graph.out_edges(patient_node, data=True):
            if data.get("edge_type") == "prescribed":
                neighbor_attrs = self.graph.nodes[neighbor]
                if neighbor_attrs.get("node_type") == "medication":
                    medications.append(neighbor_attrs.get("name", ""))
        return list(set(medications))

    def get_temporal_edges(
        self,
        patient_id: str,
        edge_type: Optional[str] = None
    ) -> List[Tuple[str, str, Dict[str, Any]]]:
        """Get all edges for a patient with temporal information.

        Args:
            patient_id: The patient identifier
            edge_type: Optional filter by edge type

        Returns:
            List of (source, target, data) tuples with timestamps
        """
        patient_node = self._get_node_id("patient", patient_id)
        if not self.graph.has_node(patient_node):
            return []

        temporal_edges = []
        for u, v, data in self.graph.edges(data=True):
            if u == patient_node or v == patient_node:
                if edge_type is None or data.get("edge_type") == edge_type:
                    temporal_edges.append((u, v, data))

        # Sort by timestamp
        temporal_edges.sort(key=lambda x: x[2].get("timestamp") or "")
        return temporal_edges

    def graph_statistics(self) -> Dict[str, Any]:
        """Get basic statistics about the graph.

        Returns:
            Dictionary with node counts, edge counts, average degree, etc.
        """
        node_counts = defaultdict(int)
        edge_counts = defaultdict(int)

        for node_id, attrs in self.graph.nodes(data=True):
            node_type = attrs.get("node_type", "unknown")
            node_counts[node_type] += 1

        for u, v, data in self.graph.edges(data=True):
            edge_type = data.get("edge_type", "unknown")
            edge_counts[edge_type] += 1

        total_nodes = self.graph.number_of_nodes()
        total_edges = self.graph.number_of_edges()
        avg_degree = sum(dict(self.graph.degree()).values()) / total_nodes if total_nodes > 0 else 0

        return {
            "total_nodes": total_nodes,
            "total_edges": total_edges,
            "node_counts": dict(node_counts),
            "edge_counts": dict(edge_counts),
            "average_degree": round(avg_degree, 2),
            "unique_patients": node_counts.get("patient", 0),
            "unique_diagnoses": node_counts.get("diagnosis", 0),
            "unique_medications": node_counts.get("medication", 0),
            "unique_examinations": node_counts.get("examination", 0),
            "unique_departments": node_counts.get("department", 0),
        }

    def to_networkx(self) -> nx.MultiDiGraph:
        """Return the underlying NetworkX graph.

        Returns:
            The NetworkX MultiDiGraph object
        """
        return self.graph
