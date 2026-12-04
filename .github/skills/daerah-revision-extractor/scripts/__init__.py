"""
Daerah Revision Extractor Package.
Engine ekstraksi, rekonstruksi hibrida multi-OPD, validasi stream forensik,
dan ingesti pgvector untuk dokumen saran/masukan Pemerintah Daerah (Revisi UU 23/2014).
"""

from pathlib import Path
import sys

_script_dir = Path(__file__).resolve().parent
if str(_script_dir) not in sys.path:
    sys.path.insert(0, str(_script_dir))

try:
    from .heuristic_header_filter import HeuristicHeaderFilter
    from .cross_boundary_stitcher import CrossBoundaryRowStitcher
    from .stream_forensics_validator import StreamForensicsValidator
    from .daerah_extractor_engine import DaerahRevisionExtractor
    from .daerah_pgvector_ingester import DaerahPgvectorIngester
except (ImportError, ValueError):
    from heuristic_header_filter import HeuristicHeaderFilter
    from cross_boundary_stitcher import CrossBoundaryRowStitcher
    from stream_forensics_validator import StreamForensicsValidator
    from daerah_extractor_engine import DaerahRevisionExtractor
    from daerah_pgvector_ingester import DaerahPgvectorIngester

__all__ = [
    "HeuristicHeaderFilter",
    "CrossBoundaryRowStitcher",
    "StreamForensicsValidator",
    "DaerahRevisionExtractor",
    "DaerahPgvectorIngester",
]
