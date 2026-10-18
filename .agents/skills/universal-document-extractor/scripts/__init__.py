"""Universal Document Extractor Scripts Package."""
from .universal_extractor_engine import UniversalDocumentExtractor
from .archetype_classifier import ArchetypeClassifier
from .color_detector import ColorDetector
from .cross_boundary_stitcher import CrossBoundaryStitcher
from .table_fuser import TableDeFragmenter
from .forensic_quality_gate import ForensicQualityGate

__all__ = [
    "UniversalDocumentExtractor",
    "ArchetypeClassifier",
    "ColorDetector",
    "CrossBoundaryStitcher",
    "TableDeFragmenter",
    "ForensicQualityGate",
]
