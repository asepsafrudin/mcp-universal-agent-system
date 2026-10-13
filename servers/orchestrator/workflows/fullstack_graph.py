"""
Full-Stack Agentic Workflow Engine (Smolagents State Machine)
=============================================================
Deterministic State Machine untuk orkestrasi 4 agent:
ARCHITECT -> BACKEND -> FRONTEND -> QA -> DONE

Mencegah Context Bloat, infinite loops, dan RAG Poisoning.
Terhubung langsung ke smolagents Runtime dan MCP Tool Bindings.
"""

import time
import logging
from dataclasses import dataclass, field
from typing import Literal, List, Dict, Any

from servers.orchestrator.workflows.fullstack_agents import (
    create_architect_agent,
    create_backend_agent,
    create_frontend_agent,
    create_qa_agent,
    semif_validation_gate,
    get_default_model,
)

logger = logging.getLogger("smolagents.workflow.fullstack")


@dataclass
class WorkflowState:
    task_description: str
    current_phase: Literal["ARCHITECT", "BACKEND", "FRONTEND", "QA", "WAITING_APPROVAL", "DONE"] = "ARCHITECT"
    hitl_approved: bool = False
    context_summaries: List[str] = field(default_factory=list)
    recent_errors: List[str] = field(default_factory=list)
    qa_retry_count: int = 0
    max_retries: int = 2
    # Output Artefak Antar-Fase
    blueprint: str = ""
    backend_summary: str = ""
    frontend_summary: str = ""
    qa_result: str = ""
    # Telemetri & Durasi
    total_execution_time_seconds: float = 0.0
    phase_metrics: Dict[str, Any] = field(default_factory=dict)


class FullstackAgenticWorkflow:
    """Deterministic State Machine untuk Full-Stack App Development berbasis smolagents."""

    def __init__(self, model=None, hitl_enabled: bool = False):
        self.model = model or get_default_model()
        self.hitl_enabled = hitl_enabled

    def run_architect_phase(self, state: WorkflowState) -> WorkflowState:
        start_t = time.time()
        logger.info(">>> [Fase 1/4] Memulai ARCHITECT Phase...")

        agent = create_architect_agent(self.model)
        prompt = (
            f"Kebutuhan Proyek: {state.task_description}\n\n"
            "Tugas: Cari knowledge dan memori proyek, lalu susun Blueprint Teknis lengkap "
            "(arsitektur folder, model data, dan kontrak endpoint API)."
        )

        try:
            blueprint = str(agent.run(prompt))
            if not semif_validation_gate(blueprint):
                logger.warning("Blueprint ditolak oleh SemIf Validation Gate (terlalu pendek/tidak valid). Mengulang dengan prompt tegas...")
                blueprint = str(agent.run(prompt + "\n\nPastikan blueprint sangat detail dan tidak menggunakan placeholder!"))

            state.blueprint = blueprint
            state.context_summaries.append(f"Architect Blueprint: {blueprint[:250]}...")
            state.phase_metrics["ARCHITECT"] = {"duration_sec": round(time.time() - start_t, 2), "status": "success"}
            state.current_phase = "BACKEND"
        except Exception as e:
            logger.error(f"Architect Phase gagal: {e}")
            state.recent_errors.append(f"Architect Error: {e}")
            state.phase_metrics["ARCHITECT"] = {"status": "failed", "error": str(e)}
            state.current_phase = "DONE"

        return state

    def run_backend_phase(self, state: WorkflowState) -> WorkflowState:
        start_t = time.time()
        logger.info(">>> [Fase 2/4] Memulai BACKEND Phase...")

        agent = create_backend_agent(self.model)
        prompt = (
            f"Kebutuhan Proyek: {state.task_description}\n\n"
            f"Spesifikasi Architect:\n{state.blueprint}\n\n"
            "Tugas: Panggil recall_skill jika membutuhkan template, lalu tulis kode backend "
            "menggunakan write_workspace_file. Fokus pada router, schema, dan logic."
        )

        try:
            backend_summary = str(agent.run(prompt))
            state.backend_summary = backend_summary
            state.context_summaries.append(f"Backend Output: {backend_summary[:250]}...")
            state.phase_metrics["BACKEND"] = {"duration_sec": round(time.time() - start_t, 2), "status": "success"}
            state.current_phase = "FRONTEND"
        except Exception as e:
            logger.error(f"Backend Phase gagal: {e}")
            state.recent_errors.append(f"Backend Error: {e}")
            state.phase_metrics["BACKEND"] = {"status": "failed", "error": str(e)}
            state.current_phase = "DONE"

        return state

    def run_frontend_phase(self, state: WorkflowState) -> WorkflowState:
        start_t = time.time()
        logger.info(">>> [Fase 3/4] Memulai FRONTEND Phase...")

        agent = create_frontend_agent(self.model)
        prompt = (
            f"Kebutuhan Proyek: {state.task_description}\n\n"
            f"Spesifikasi Architect:\n{state.blueprint}\n\n"
            f"Status Backend:\n{state.backend_summary}\n\n"
            "Tugas: Buat komponen UI frontend yang selaras dengan kontrak API backend "
            "menggunakan write_workspace_file."
        )

        try:
            frontend_summary = str(agent.run(prompt))
            state.frontend_summary = frontend_summary
            state.context_summaries.append(f"Frontend Output: {frontend_summary[:250]}...")
            state.phase_metrics["FRONTEND"] = {"duration_sec": round(time.time() - start_t, 2), "status": "success"}
            state.current_phase = "QA"
        except Exception as e:
            logger.error(f"Frontend Phase gagal: {e}")
            state.recent_errors.append(f"Frontend Error: {e}")
            state.phase_metrics["FRONTEND"] = {"status": "failed", "error": str(e)}
            state.current_phase = "DONE"

        return state

    def run_qa_phase(self, state: WorkflowState) -> WorkflowState:
        start_t = time.time()
        logger.info(f">>> [Fase 4/4] Memulai QA Phase (Percobaan {state.qa_retry_count + 1}/{state.max_retries + 1})...")

        agent = create_qa_agent(self.model)
        prompt = (
            f"Tugas Proyek: {state.task_description}\n\n"
            f"File Backend:\n{state.backend_summary}\n\n"
            f"File Frontend:\n{state.frontend_summary}\n\n"
            "Tugas: Jalankan test suite via tool `run_tests` (pytest/npm) pada direktori relevan; "
            "bila tak ada konfigurasi test, fallback ke run_sandbox_command (syntax check). "
            "Jika ada error, laporkan detailnya. Jika lolos, panggil store_memory untuk mencatat sukses ke LTM."
        )

        try:
            qa_res = str(agent.run(prompt))
            state.qa_result = qa_res
            state.context_summaries.append(f"QA Output: {qa_res[:250]}...")
            state.phase_metrics["QA"] = {"duration_sec": round(time.time() - start_t, 2), "status": "success"}
            state.current_phase = "DONE"
        except Exception as e:
            state.qa_retry_count += 1
            logger.warning(f"QA Phase mendeteksi kegagalan: {e}")
            if state.qa_retry_count > state.max_retries:
                logger.error("Batas maksimal retry QA tercapai. Menghentikan workflow.")
                state.current_phase = "DONE"
            else:
                state.recent_errors.append(str(e))
                state.current_phase = "BACKEND"

        return state

    def execute_workflow(self, task_description: str) -> WorkflowState:
        """Eksekusi end-to-end seluruh fase state machine."""
        total_start = time.time()
        state = WorkflowState(task_description=task_description)

        while state.current_phase != "DONE":
            if state.current_phase == "ARCHITECT":
                state = self.run_architect_phase(state)
            elif state.current_phase == "BACKEND":
                state = self.run_backend_phase(state)
            elif state.current_phase == "FRONTEND":
                state = self.run_frontend_phase(state)
            elif state.current_phase == "QA":
                state = self.run_qa_phase(state)

        state.total_execution_time_seconds = round(time.time() - total_start, 2)
        logger.info(f"Workflow Selesai dalam {state.total_execution_time_seconds} detik.")
        return state
