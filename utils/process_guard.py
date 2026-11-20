"""Compatibility shim re-exporting ProcessGuard from shared.process_guard."""
from shared.process_guard import ProcessGuard, ProcessResult, run_guarded_command

__all__ = ["ProcessGuard", "ProcessResult", "run_guarded_command"]
