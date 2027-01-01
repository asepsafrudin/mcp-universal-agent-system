"""
Full-Stack Agent Runtime with Smolagents
========================================
Implementasi multi-agent berbasis Hugging Face smolagents
dengan tool bindings penuh ke MCP Unified Suite & Skills Server:

1. Architect_Agent (ToolCallingAgent): Merancang blueprint dengan RAG Knowledge & LTM
2. Backend_Agent (CodeAgent): Menulis API & logic dengan panduan skill_recall
3. Frontend_Agent (CodeAgent): Menulis komponen UI sesuai kontrak API
4. QA_Agent (ToolCallingAgent): Menguji build/test via sandbox dan menyimpan LTM
"""

import os
from textwrap import dedent
from typing import Optional

from smolagents import ToolCallingAgent, CodeAgent, OpenAIServerModel, InferenceClientModel
from scripts.load_env import load_env

# Import actual tool bindings
from servers.orchestrator.workflows.tool_bindings import (
    recall_skill,
    search_knowledge,
    recall_memory,
    store_memory,
    read_workspace_file,
    write_workspace_file,
    run_sandbox_command,
    run_tests,
    validate_syntax,
)

load_env()


def get_default_model(model_override: Optional[str] = None):
    """
    Factory untuk menentukan model provider smolagents.
    Prioritas:
    1. OpenRouter (Zero RAM lokal, multi-model)
    2. Hugging Face InferenceClient (Serverless Cloud Qwen 32B)
    3. Ollama lokal (Fallback)
    """
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    if openrouter_key:
        model_id = model_override or os.getenv("OPENROUTER_DEFAULT_MODEL", "openrouter/free")
        return OpenAIServerModel(
            model_id=model_id,
            api_base=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
            api_key=openrouter_key,
        )

    hf_key = os.getenv("HUGGINGFACE_API_KEY_AGENTIC_IDE") or os.getenv("HF_TOKEN")
    if hf_key:
        return InferenceClientModel(
            model_id=model_override or "Qwen/Qwen2.5-Coder-32B-Instruct",
            token=hf_key,
        )

    # Local fallback
    return OpenAIServerModel(
        model_id=model_override or "qwen2.5-coder:7b",
        api_base="http://localhost:11434/v1",
        api_key="ollama",
    )


# =============================================================================
# AGENT 1: ARCHITECT AGENT
# =============================================================================
def create_architect_agent(model=None) -> ToolCallingAgent:
    """Merancang arsitektur sistem dan blueprint berdasarkan Knowledge & Memory."""
    active_model = model or get_default_model()
    prompt = dedent("""
        Anda adalah Principal Architect (Agent 1) dalam sistem Full-Stack App Dev.
        Tugas Anda adalah merancang fondasi arsitektur, menentukan stack yang tepat, 
        serta mendefinisikan struktur database dan kontrak API.
        
        WAJIB DILAKUKAN SEBELUM DESAIN:
        - Panggil tool `search_knowledge` untuk memahami standar arsitektur proyek.
        - Panggil tool `recall_memory` untuk memastikan tidak ada kesalahan masa lalu yang terulang.
        
        OUTPUT ANDA:
        Satu ringkasan teknis (Blueprint) padat berisi struktur folder, komponen UI utama, dan endpoint.
        Ingat, jangan membuat business logic dulu, berikan hanya spesifikasi teknis yang jelas!
    """)
    
    return ToolCallingAgent(
        tools=[search_knowledge, recall_memory],
        model=active_model,
        instructions=prompt,
        name="Architect_Agent",
        description="Merancang Blueprint arsitektur data dan kontrak API."
    )


# =============================================================================
# AGENT 2: BACKEND AGENT
# =============================================================================
def create_backend_agent(model=None) -> CodeAgent:
    """Mengimplementasikan API dan Database Models dengan panduan skill_recall."""
    active_model = model or get_default_model()
    prompt = dedent("""
        Anda adalah Senior Backend Engineer (Agent 2).
        Tugas Anda adalah mengimplementasikan API dan Database Models di workspace
        secara ketat mengikuti Spesifikasi dari Architect.
        
        ATURAN KETAT:
        - Panggil `recall_skill` dengan query (misal "fastapi boilerplate") 
          untuk menggunakan pola koding yang sah di proyek ini.
        - Gunakan `read_workspace_file` untuk memeriksa struktur yang ada.
        - Gunakan `write_workspace_file` untuk menulis atau memperbarui file backend.
        - Anda HANYA fokus pada backend endpoint, schema, dan middleware.
        - Berikan output: Rangkuman file apa saja yang dibuat/diubah.
    """)
    return CodeAgent(
        tools=[recall_skill, read_workspace_file, write_workspace_file, validate_syntax],
        model=active_model,
        instructions=prompt,
        name="Backend_Agent",
        description="Menulis dan merefactor script Backend API."
    )


# =============================================================================
# AGENT 3: FRONTEND AGENT
# =============================================================================
def create_frontend_agent(model=None) -> CodeAgent:
    """Membangun antarmuka pengguna (UI Components) berdasarkan kontrak API."""
    active_model = model or get_default_model()
    prompt = dedent("""
        Anda adalah Senior Frontend Engineer (Agent 3).
        Tugas Anda adalah membangun antarmuka pengguna (UI Components)
        berdasarkan kontrak backend dan spesifikasi Architect.
        
        ATURAN KETAT:
        - Panggil `recall_skill` jika memerlukan template UI atau styling guidelines.
        - Buat halaman UI dan integrasikan hooks pengambilan data API (fetch/axios).
        - Gunakan `write_workspace_file` untuk menulis struktur file frontend.
        - Pastikan UI modern, bersih, dan menangani state loading/error.
    """)
    return CodeAgent(
        tools=[recall_skill, read_workspace_file, write_workspace_file, validate_syntax],
        model=active_model,
        instructions=prompt,
        name="Frontend_Agent",
        description="Membuat komponen UI dan integrasi frontend."
    )


# =============================================================================
# AGENT 4: QA & DEVOPS AGENT
# =============================================================================
def create_qa_agent(model=None) -> ToolCallingAgent:
    """Menguji aplikasi, memverifikasi build/lint, dan menyimpan hasil ke LTM."""
    active_model = model or get_default_model()
    prompt = dedent("""
        Anda adalah DevOps & QA Automation Engineer (Agent 4) berkepala dingin.
        Semua kode Backend dan Frontend sudah ditulis sebelumnya. Tugas Anda adalah melakukan TEST.
        
        ATURAN KETAT:
        1. Panggil `run_tests` (tool MCP Wave 1) untuk menjalankan test suite proyek
           (pytest/npm) pada direktori yang relevan (mis. 'servers' atau 'tests').
        2. Jika `run_tests` tak menemukan konfigurasi test, gunakan `run_sandbox_command`
           sebagai fallback (uji kompilasi/syntax: `python -m py_compile ...`, `npm run lint`).
        3. Jika TERJADI ERROR: Analisis error, panggil `store_memory` untuk mencatat
           Lesson Learned, dan berikan balasan detail error untuk perbaikan.
        4. Jika SUKSES: Panggil `store_memory` untuk mencatat metrik keberhasilan, lalu tandai DONE.
    """)
    return ToolCallingAgent(
        tools=[validate_syntax, run_tests, run_sandbox_command, store_memory],
        model=active_model,
        instructions=prompt,
        name="QA_Agent",
        description="Menjalankan pengujian sintaks/build dan mencatat pengalaman ke LTM."
    )


# =============================================================================
# VALIDATION GATE (SEMIF)
# =============================================================================
def semif_validation_gate(blueprint: str) -> bool:
    """
    Validation Gate untuk RAG Poisoning / Hallucination.
    Memeriksa apakah spesifikasi Architect realistis dan memenuhi kriteria dasar.
    """
    if not blueprint or len(blueprint.strip()) < 50:
        return False
    forbidden = ["<placeholder>", "TODO: isi sendiri", "as an ai model", "cannot fulfill"]
    if any(f in blueprint.lower() for f in forbidden):
        return False
    return True
