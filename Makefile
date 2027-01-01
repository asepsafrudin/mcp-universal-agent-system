# Makefile for Modular MCP
# Usage: make setup && make start && make status
#
# `make start|stop|status|health|logs` drive scripts/ops/mcp_servers.py, which reads
# config/modular-servers.json (single source of truth) and verifies /health
# before reporting success.

.PHONY: help setup test lint secret-scan sikerja-check format gate migrate-gate hooks-check tasks-check global-rules-check dual-audit-check antigravity-verify start stop restart status health logs clean generate-units check-ports check-cron cron test-uu23-parity test-pgvector-retrieval test-bagian-i legal-registry-check reference-check agents-rules-check copilot-skills-check notulensi-check laporan-rapat-check wa-web-check wa-ops-check naskah-check contract-check docs-drift-check storage-audit dev-smoke naskah-fit test-ci typecheck coverage test-legacy requirements-check ci-lint pr-gate protection-status protection-apply pii-check privacy-check premerge rust-lint rust-test rust-build rust-build-embedding zed-mcp zed-mcp-check

# Interpreter and tooling. Override for CI or another machine:
#     make test PYTHON=python
PYTHON ?= /home/aseps/MCP/.venv/bin/python
PIP    ?= $(PYTHON) -m pip
BLACK  ?= $(PYTHON) -m black

# Modular scripts covered by lint (the legacy scripts/ tree is not yet clean)
MODULAR_SCRIPTS = scripts/ops/mcp_servers.py scripts/ops/scan_secrets.py scripts/ops/kependudukan/ scripts/ops/mcp_health_gate.py scripts/ops/generate_systemd_units.py scripts/ops/sync_global_agent_config.py scripts/ops/sync_copilot_skills.py scripts/ops/check_antigravity_rules_injection.py scripts/ops/audit_antigravity_skills.py scripts/ops/run_project_dual_audit.py scripts/ops/switch_skill_profile.py scripts/ops/audit_data_ownership.py scripts/ops/dev_smoke.py scripts/ops/lint_naskah_docx.py scripts/ops/docx_diff_harness.py scripts/maintenance/sqlite_snapshot.py scripts/maintenance/migrate_memory_namespace.py scripts/maintenance/backup_mcp_knowledge.py scripts/maintenance/verify_pg_restore.py scripts/ops/archive_paths.py scripts/ops/report_tool_telemetry.py scripts/run_gdrive_index.py scripts/validate_workflows.py

# --- Ketersediaan path (checkout parsial) --------------------------------------
# `shared` adalah symlink ke submodule `core/shared`; berkas ops tertentu bisa belum
# ter-commit. Gate harus tetap jujur: path yang tidak ada DILAPORKAN sebagai SKIP,
# bukan membuat ruff menjatuhkan seluruh job dengan E902.
EXISTING = $(foreach p,$(1),$(if $(wildcard $(p)),$(p),))
ABSENT   = $(foreach p,$(1),$(if $(wildcard $(p)),,$(p)))
SHARED_TESTS = $(call EXISTING,shared/tests/)
LINT_SRCS    = $(call EXISTING,shared servers apps/gdrive-index apps/bot services/ai-orchestrator/shared $(MODULAR_SCRIPTS))

# Modul inti modular yang wajib bersih tipe (mypy) dan tercakup uji (TASK-345 Fase 5b).
# Tambahkan modul baru di sini hanya setelah mypy hijau untuk modul tersebut.
TYPECHECK_FILES = servers/security_primitives.py servers/capability_guard.py servers/identity_rbac.py servers/stdio_runner.py servers/core/tools/dev_tasks.py core/agent_framework/mcp_registry.py servers/core/tools/path_security.py servers/knowledge/namespace.py servers/core/tools/web.py servers/document/tools/path_guard.py
COVERAGE_TESTS = servers/tests/test_dev_tools.py servers/tests/test_dev_tools_contract.py servers/tests/test_capability_guard.py servers/tests/test_rbac_ltm_plan.py servers/tests/test_identity_rbac.py servers/tests/test_stdio_runner.py servers/tests/security/test_phase1_primitives.py servers/tests/security/test_phase1_core_boundary.py servers/tests/test_knowledge_namespace.py servers/tests/security/test_phase1_web_ssrf.py servers/tests/security/test_ocr_pdf_hardening.py
COVERAGE_MIN = 75
BRANCH ?= main


# Default target
help:
	@echo "Available targets:"
	@echo "  make setup          - Install Python dependencies (no sudo)"
	@echo "  make test           - Run all unit tests (shared + servers)"
	@echo "  make lint           - Run ruff on new code (shared/, servers/)"
	@echo "  make format         - Format code with black"
	@echo "  make gate           - Lint + tests in one command (local quality gate)"
	@echo "  make migrate-gate   - Gerbang cepat per PR migrasi (PRD v3.1 Fase 0)"
	@echo "  make pr-gate        - Verifikasi check wajib CI pada PR sebelum merge (PR=n, fail-closed)"
	@echo "  make protection-status - Status proteksi branch (read-only; 403 = paket belum mendukung)"
	@echo "  make protection-apply  - Terapkan required_status_checks (dry-run; CONFIRM=1 untuk kirim)"
	@echo "  make pii-check      - Gerbang pertumbuhan PII (baseline config/pii-baseline.json)"
	@echo "  make privacy-check  - Verifikasi repo tetap privat (read-only, fail-closed)"
	@echo "  make premerge PR=n  - Pemeriksaan sebelum merge: PII + check wajib CI + privasi"



	@echo "  make typecheck      - mypy pada modul inti modular (TYPECHECK_FILES)"
	@echo "  make coverage       - Cakupan uji modul keamanan inti, gagal di bawah COVERAGE_MIN"
	@echo "  make test-legacy    - Jalankan tes terkarantina (non-blokir, lihat tests/legacy_quarantine.json)"
	@echo "  make naskah-check   - Audit format DOCX naskah dinas (NASKAH=path)"
	@echo "  make naskah-fit     - Setel margin bawah agar penutup + autentikasi satu halaman (NASKAH=path)"
	@echo "  make hooks-check    - Verify Command Code hooks (config + offline behavior)"
	@echo "  make tasks-check    - Verify tasks manifest matches task files on disk"
	@echo "  make global-rules-check - Verify global Antigravity config (~/.gemini) matches repo source"
	@echo "  make copilot-skills-check - Test and verify native Copilot skill mirror"
	@echo "  make wa-web-check     - Uji verifier WhatsApp Web (read-only, tanpa browser)"
	@echo "  make wa-ops-check     - Uji skill wa-gateway-operations + verifier read-only"
	@echo "  make contract-check   - Tes kontrak 11 server pada stdio + HTTP"
	@echo "  make docs-drift-check - Drift docs/generated/mcp-stack.md vs manifest"
	@echo "  make storage-audit    - Audit kepemilikan/backup/namespace storage (strict)"
	@echo "  make dev-smoke        - Smoke check developer (core + memory)"
	@echo "  make test-uu23-parity   - Verify UU 23/2014 relational baseline parity with kanonik JSON"
	@echo "  make test-bagian-i      - Gate bertingkat Bagian I (FAIL blokir, WARN telaah)"
	@echo "  make test-pgvector-retrieval - Verify pgvector index hygiene, zero-result, recall, isolation, consumer runtime"
	@echo "  make antigravity-verify - Bukti injeksi rules + audit skill Antigravity (mesin-lokal)"
	@echo "  make legal-registry-check - Validate skill legal-source-registry + registry + project tests"
	@echo "  make reference-check - Validate legal citations across L0/L3 (report-only)"
	@echo ""
	@echo "  make start          - Start all modular servers and verify /health"
	@echo "  make stop           - Stop all modular servers"
	@echo "  make restart        - Restart all modular servers"
	@echo "  make status         - Process/port/health table for every server"
	@echo "  make health         - Machine-readable health JSON (exit 1 if unhealthy)"
	@echo "  make logs S=decision - Tail one server's log"
	@echo "  make check-ports    - Verify manifest ports are free"
	@echo ""
	@echo "  make generate-units - Regenerate systemd units from the manifest"
	@echo "  make zed-mcp        - Sinkronkan context_servers Zed (Windows/WSL) dari .mcp.json"
	@echo "  make zed-mcp-check  - Exit 1 bila context_servers Zed tidak sinkron dengan .mcp.json"
	@echo "  make clean          - Remove __pycache__ and .pytest_cache"

# Install dependencies into project .venv (no sudo)
setup:
	@echo "Installing dependencies into .venv..."
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements-ci.txt
	$(PIP) install fastapi uvicorn httpx scikit-learn numpy joblib sqlite-vec pypdf

# Lingkup uji untuk CI (R1 TASK-347): hanya suite yang tidak bergantung data lokal
# (`storage/` gitignored), biner OCR, submodule privat, atau state working-tree.
# Uji data/host-spesifik tetap dijalankan lokal lewat `make test`.
CI_TEST_PATHS = shared/tests servers/tests/test_dev_tools.py servers/tests/test_dev_tools_contract.py \
	servers/tests/test_capability_guard.py servers/tests/test_legacy_quarantine.py \
	servers/tests/test_agent_framework_registry.py servers/tests/test_workspace_root_binding.py \
	tests/test_requirements_ci_coverage.py tests/test_docs_manifest_drift.py tests/test_scan_secrets.py \
	tests/test_switch_skill_profile.py tests/test_rule_frontmatter.py \
	services/ai-orchestrator/tests tests/test_agent_framework_maf_mock.py

# Uji yang aman dijalankan runner tanpa data lokal / biner sistem / submodule privat.
test-ci:
	@echo "Running CI-scoped tests (data-independent)..."
	$(PYTHON) -m pytest $(CI_TEST_PATHS) -m "not live" -q

# Run unit tests (shared infra + all modular server suites + tests/ root)
test:
	@echo "Running unit tests (hub)..."
	$(PYTHON) -m pytest $(SHARED_TESTS) servers/ tests/ -q
	@echo "Running unit tests (satria-mcp)..."
	$(PYTHON) -m pytest services/satria-mcp/tests -q
	@echo "Running unit tests (satria-bot scripts)..."
	# TASK-349 Fase G: argumen berupa DIREKTORI (bukan glob test_*.py) karena
	# `collect_ignore`/`pytest_ignore_collect` pada conftest tidak berlaku untuk
	# berkas yang disebut eksplisit di CLI — berkas yang sumber kodenya tidak ada
	# di checkout (mis. ula_discovery) akan menggagalkan collection seluruh sesi.
	$(PYTHON) -m pytest apps/satria-bot/scripts -q
	@echo "Running unit tests (ai-orchestrator, mock-only)..."
	$(PYTHON) -m pytest services/ai-orchestrator/tests -m "not live" -q

# Type-check modul inti modular (follow-imports=silent: hanya berkas terdaftar yang dinilai)
typecheck:
	@echo "Type-checking modul inti modular (mypy)..."
	$(PYTHON) -m mypy --follow-imports=silent --ignore-missing-imports --namespace-packages --explicit-package-bases $(TYPECHECK_FILES)

# Cakupan uji modul keamanan inti dengan ambang minimum
coverage:
	@echo "Measuring coverage of core security modules (min $(COVERAGE_MIN)%)..."
	$(PYTHON) -m pytest $(COVERAGE_TESTS) --cov=servers.security_primitives --cov=servers.capability_guard --cov=servers.identity_rbac --cov=servers.core.tools.dev_tasks --cov=servers.core.tools.path_security --cov=servers.knowledge.namespace --cov=servers.core.tools.web --cov=servers.document.tools.path_guard --cov-report=term --cov-fail-under=$(COVERAGE_MIN) -q

# Tes terkarantina: informatif, tidak memblokir (selalu exit 0 tanpa --strict)
test-legacy:
	@echo "Running quarantined legacy tests (non-blocking)..."
	$(PYTHON) scripts/ops/run_legacy_tests.py

# Gate Bagian I (TASK-262 fase 3): strict = FAIL memblokir + WARN baru di luar baseline memblokir.
test-bagian-i:
	$(PYTHON) workspace/evaluasi-uu23-2014/scripts/validate_bagian_i.py --mode strict \
		--baseline storage/reports/bagian_i_gate_baseline.json

# Gate skill legal-source-registry (TASK-275): paket + spec + registry + test proyek
legal-registry-check:
	@echo "Checking legal-source-registry package, specs, registry, and project tests..."
	$(PYTHON) .commandcode/skills/legal-source-registry/scripts/check_skill_package.py
	$(PYTHON) .commandcode/skills/legal-source-registry/scripts/validate_legal_specs.py \
		--registry workspace/paparan-uu23-2026/storage/legal/registry.json \
		--sources workspace/paparan-uu23-2026/storage/legal/sources.json
	$(PYTHON) .commandcode/skills/legal-source-registry/scripts/legal_source.py registry verify \
		--registry workspace/paparan-uu23-2026/storage/legal/registry.json \
		--sources workspace/paparan-uu23-2026/storage/legal/sources.json \
		--project-root workspace/paparan-uu23-2026 --repo-root .
	$(PYTHON) -m pytest workspace/paparan-uu23-2026/tests -q
	$(PYTHON) workspace/paparan-uu23-2026/scripts/verify_output.py

# Audit rujukan hukum L0 + L3 (TASK-276): laporan, bukan gate blokir.
reference-check:
	@echo "Validating legal citations across L0/L3..."
	$(PYTHON) .commandcode/skills/legal-source-registry/scripts/validate_citations.py \
		--registry workspace/paparan-uu23-2026/storage/legal/registry.json \
		--documents workspace/paparan-uu23-2026/storage/normalized \
		--semantic workspace/paparan-uu23-2026/storage/semantic \
		--errata workspace/paparan-uu23-2026/storage/legal/errata.json \
		--context-rules workspace/paparan-uu23-2026/storage/legal/context-rules.json \
		--out workspace/paparan-uu23-2026/storage/reports/reference-validation.md \
		--json-out workspace/paparan-uu23-2026/storage/reports/reference-validation.json

# Local quality gate: lint + tests + config drift checks. Run before claiming done.
gate: lint typecheck test hooks-check tasks-check global-rules-check agents-rules-check copilot-skills-check dual-audit-check test-uu23-parity test-pgvector-retrieval test-bagian-i docs-drift-check requirements-check ci-lint storage-audit sikerja-check pii-check
	@if [ -n "$(NASKAH)" ]; then $(PYTHON) scripts/ops/lint_naskah_docx.py --strict "$(NASKAH)"; fi
	@echo "Gate OK: lint + tests (kontrak MCP termasuk) + hooks + tasks + global-rules + agents-rules + dual-audit + uu23-parity + pgvector-retrieval + bagian-i + docs-drift + storage-audit + sikerja + pii passed."

# PRD v3.1 Fase 0 (TASK-358): gerbang cepat per sub-fase / per PR migrasi.
migrate-gate: lint typecheck contract-check docs-drift-check pii-check hooks-check
	@echo "Checking modular servers manifest..."
	$(PYTHON) -m pytest servers/tests/test_modular_manifest.py -q
	@echo "Migrate-Gate OK: lint + typecheck + contract-check + manifest + docs-drift + pii + hooks passed."

# TASK-350: gerbang check wajib SEBELUM merge. Pengganti `required_status_checks`
# sisi-server selama repo privat pada paket GitHub Free (lihat
# config/ci-required-checks.json). Fail-closed: exit 1 = gagal, exit 2 = belum siap.
pr-gate:
	@echo "Memeriksa check wajib CI pada PR $(PR)..."
	$(PYTHON) scripts/ops/pr_gate.py --pr $(PR)

# TASK-350: proteksi branch sisi-server. `status` read-only; `apply` DRY-RUN
# kecuali CONFIRM=1, dan menolak berjalan bila proteksi belum tersedia (fail-closed).
protection-status:
	@echo "Memeriksa proteksi branch $(BRANCH) (read-only)..."
	$(PYTHON) scripts/ops/branch_protection.py status --branch $(BRANCH)


# TASK-350 (opsi C): penjagaan mode privat tanpa paket berbayar.
# `pii-check` offline & ikut `make gate`; `privacy-check` & `pr-gate` butuh jaringan.
pii-check:
	@echo "Memeriksa pertumbuhan PII (baseline-aware)..."
	$(PYTHON) scripts/ops/scan_pii.py

privacy-check:
	@echo "Memverifikasi repositori tetap privat (read-only)..."
	$(PYTHON) scripts/ops/verify_repo_privacy.py

premerge:
	@echo "Pemeriksaan sebelum merge PR $(PR)..."
	$(PYTHON) scripts/ops/scan_pii.py
	$(PYTHON) scripts/ops/pr_gate.py --pr $(PR)
	$(PYTHON) scripts/ops/verify_repo_privacy.py

protection-apply:
	@echo "Menerapkan required_status_checks pada $(BRANCH)..."
	$(PYTHON) scripts/ops/branch_protection.py apply --branch $(BRANCH) \
		$(if $(filter 1,$(CONFIRM)),--confirm,)



# Verify AGENTS.md length, links, and skill frontmatter alignment
agents-rules-check:
	@echo "Checking AGENTS.md and skills alignment..."
	$(PYTHON) scripts/ops/lint_agents_rules.py

copilot-skills-check:
	@echo "Checking native Copilot skill mirror and drift..."
	$(PYTHON) -m pytest tests/test_sync_copilot_skills.py -q
	$(PYTHON) scripts/ops/sync_copilot_skills.py --check

# Gate skill notulensi-moderator: bangun DOCX + validasi format kanonik
notulensi-check:
	@echo "Checking notulensi-moderator skill (build + format validator)..."
	$(PYTHON) -m pytest tests/test_notulensi_moderator.py -q

laporan-rapat-check:
	@echo "Checking laporan-rapat-harness skill (builder + validator + ekstraksi)..."
	$(PYTHON) -m pytest tests/test_laporan_rapat_harness.py -q

# Verifier WhatsApp Web (read-only): uji batas keamanan tanpa membuka browser
wa-web-check:
	@echo "Checking WhatsApp Web verifier (read-only)..."
	$(PYTHON) -m pytest tests/test_wa_web_verifier.py -q

# Kontrak operasional WhatsApp: skill wa-gateway-operations + verifier read-only
wa-ops-check:
	@echo "Checking WhatsApp ops (skill + verifier)..."
	$(PYTHON) -m pytest tests/test_wa_gateway_skill.py tests/test_wa_web_verifier.py -q

# Audit format DOCX naskah dinas sebelum diserahkan (wajib pra-serah naskah)
naskah-check:
	@if [ -z "$(NASKAH)" ]; then echo "Pemakaian: make naskah-check NASKAH=storage/naskah_dinas_output/ND.docx"; exit 2; fi
	$(PYTHON) scripts/ops/lint_naskah_docx.py --strict --profil nota "$(NASKAH)"
	$(PYTHON) -m pytest tests/test_lint_naskah_docx.py -q

# Jaga paragraf penutup tetap satu halaman dengan blok autentikasi (margin bawah 1,5-2,5 cm)
naskah-fit:
	@if [ -z "$(NASKAH)" ]; then echo "Pemakaian: make naskah-fit NASKAH=storage/naskah_dinas_output/ND.docx [BATAS=2.5]"; exit 2; fi
	$(PYTHON) scripts/ops/fit_autentikasi_nota.py --max $${BATAS:-2.5} "$(NASKAH)"
	$(PYTHON) -m pytest tests/test_fit_autentikasi.py -q

# Verify Dual-Audit Runner (unit tests + self-audit on frontend tools)
dual-audit-check:
	@echo "Checking Dual-Audit Runner (code quality + anti-AI slop gate)..."
	$(PYTHON) -m pytest tests/test_run_project_dual_audit.py -q

# Verify Command Code hooks: config drift-test + offline behavior test
hooks-check:
	@echo "Checking Command Code hooks (config + offline behavior)..."
	$(PYTHON) -m pytest tests/test_hooks_config.py -q
	bash scripts/ops/test_hooks.sh

# Verify tasks manifest matches the task files on disk
tasks-check:
	@echo "Checking tasks manifest drift..."
	$(PYTHON) -m pytest tests/test_tasks_manifest.py -q

# Kontrak MCP: 11 server x (stdio, HTTP, baseline skema) + golden call read-only — cepat, tanpa kredensial
contract-check:
	@echo "Checking MCP contract matrix (stdio + HTTP + schema baselines + golden calls, 11 servers)..."
	$(PYTHON) -m pytest servers/tests/test_contract_stdio_matrix.py servers/tests/test_contract_http_matrix.py servers/tests/test_golden_calls_readonly.py -q

# TASK-153: gate yang memvalidasi CI itu sendiri. Validator deterministik selalu jalan;
# actionlint dipakai bila tersedia (di CI dijalankan sebagai job terpisah dari image resmi).
ci-lint:
	@echo "Validating GitHub Actions workflows..."
	$(PYTHON) scripts/validate_workflows.py
	@if command -v actionlint >/dev/null 2>&1; then actionlint -color -shellcheck=; \
	else echo "[ci-lint] actionlint tidak terpasang di host (opsional); validasi struktural sudah dijalankan"; fi

# Drift dokumen tumpukan vs manifest + klaim port retired
docs-drift-check:
	@echo "Checking docs/generated/mcp-stack.md drift vs manifest..."
	$(PYTHON) -m pytest tests/test_docs_manifest_drift.py -q

# Drift dependensi CI: requirements-ci.txt harus menutup semua import pihak-ketiga
# di servers/ + shared/ + core/agent_framework (TASK-347 Fase B).
requirements-check:
	@echo "Checking requirements-ci.txt coverage of third-party imports..."
	$(PYTHON) -m pytest tests/test_requirements_ci_coverage.py -q

# Audit kepemilikan/backup/namespace storage (read-only, strict)
storage-audit:
	@echo "Auditing data ownership, backup coverage, and namespace isolation..."
	$(PYTHON) scripts/ops/audit_data_ownership.py --strict

# Smoke satu jalur untuk developer (core + memory, stdio + HTTP)
dev-smoke:
	$(PYTHON) scripts/ops/dev_smoke.py --quick

# Verify global Antigravity config (~/.gemini) stays in sync with repo source
global-rules-check:
	@echo "Checking global agent config drift (GEMINI.md + skills.json)..."
	$(PYTHON) -m pytest tests/test_global_agent_config.py -q
	@echo "Checking rule delimiter hygiene (frontmatter vs '---' horizontal rule)..."
	$(PYTHON) -m pytest tests/test_rule_frontmatter.py -q

# Verify UU 23/2014 relational baseline parity with kanonik JSON (TASK-233)
test-uu23-parity:
	@echo "Checking UU 23/2014 relational baseline parity with kanonik JSON..."
	$(PYTHON) -m pytest tests/uu23_relational_parity_test.py -q

test-pgvector-retrieval:
	@echo "Checking pgvector filtered retrieval hardening (index hygiene, zero-result, recall, isolation, consumer runtime)..."
	$(PYTHON) -m pytest tests/pgvector_filtered_retrieval_test.py -q

# Bukti empiris (mesin-lokal, butuh sesi Antigravity): injeksi rules + audit skill exclude
antigravity-verify:
	@echo "Bukti injeksi rules Antigravity..."
	$(PYTHON) scripts/ops/check_antigravity_rules_injection.py
	@echo ""
	@echo "Audit skill excluded vs disuntik..."
	$(PYTHON) scripts/ops/audit_antigravity_skills.py

# Lint with ruff (new code only: shared/, servers/, modular scripts)
lint: secret-scan
	@echo "Running ruff linter on new code..."
	@absent="$(call ABSENT,shared servers $(MODULAR_SCRIPTS))"; \
	if [ -n "$$absent" ]; then echo "[lint] SKIP (tidak ada di checkout ini): $$absent"; fi
	$(PYTHON) -m ruff check $(LINT_SRCS)

# Higiene secret: pemindai kredensial hardcoded + tes loader fail-closed.
# Gagal (exit 1) bila ada temuan BARU; utang lama ditriase di config/secret-scan-baseline.json.
secret-scan:
	@echo "Scanning for hardcoded credentials (fail-closed)..."
	$(PYTHON) scripts/ops/scan_secrets.py
	$(PYTHON) -m pytest workspace/sikerja_kemendagri/tests/test_sikerja_credentials.py tests/test_scan_secrets.py -q

# Modul laporan SIKERJA (Fase 2-3): tes logika inti + smoke offline entrypoint.
sikerja-check:
	@echo "Checking SIKERJA core logic (loader/matcher/skp/state/verify/runner)..."
	$(PYTHON) -m pytest workspace/sikerja_kemendagri/tests/test_sikerja_core_loader.py \
		workspace/sikerja_kemendagri/tests/test_sikerja_core_match_state_skp.py \
		workspace/sikerja_kemendagri/tests/test_sikerja_core_tabs_state.py \
		workspace/sikerja_kemendagri/tests/test_sikerja_core_verify.py \
		workspace/sikerja_kemendagri/tests/test_sikerja_core_submit_verify.py \
		workspace/sikerja_kemendagri/tests/test_sikerja_core_runner.py \
		workspace/sikerja_kemendagri/tests/test_sikerja_cleanup_groq.py \
		workspace/sikerja_kemendagri/tests/test_sikerja_taksonomi.py -q
	$(PYTHON) -m pytest workspace/sikerja_kemendagri/tests/test_sikerja_substansi.py -q
	$(PYTHON) -m pytest workspace/sikerja_kemendagri/tests/test_sikerja_credentials.py -q
	$(PYTHON) workspace/sikerja_kemendagri/run_laporan.py \
		--json workspace/sikerja_kemendagri/data/single_record.json \
		--offline --report-dir storage/sikerja/checks
	$(PYTHON) workspace/sikerja_kemendagri/state_tool.py stats

# Format with black (only new code)
format:
	@echo "Formatting with black..."
	$(BLACK) shared/ servers/

# --- Runtime: modular servers -------------------------------------------------
start:
	@$(PYTHON) scripts/ops/mcp_servers.py start

stop:
	@$(PYTHON) scripts/ops/mcp_servers.py stop

restart:
	@$(PYTHON) scripts/ops/mcp_servers.py restart

status:
	@$(PYTHON) scripts/ops/mcp_servers.py status

health:
	@$(PYTHON) scripts/ops/mcp_servers.py health

# make logs S=decision
logs:
	@if [ -z "$(S)" ]; then echo "usage: make logs S=<server-id>"; exit 2; fi
	@$(PYTHON) scripts/ops/mcp_servers.py logs $(S) -n 60

check-ports:
	@$(PYTHON) scripts/ops/mcp_servers.py status

check-cron:
	@$(PYTHON) scripts/cron_registry_audit.py

cron: check-cron

generate-units:
	@$(PYTHON) scripts/ops/generate_systemd_units.py

# Sinkronkan context_servers Zed dengan .mcp.json (backup settings lama otomatis).
# Default target = Zed di Windows + proyek via WSL (jembatan wsl.exe).
#   make zed-mcp                  -> tulis semua server (Windows/WSL)
#   make zed-mcp ZED_ONLY=core,memory   -> subset domain
#   make zed-mcp ZED_WSL=         -> target Zed native Linux (tanpa wsl.exe)
#   ZED_PATCH=--prune             -> sekaligus buang entri asing (mis. monolit lama)
ZED_WSL ?= --wsl

zed-mcp:
	@$(PYTHON) scripts/ops/zed_mcp_snippet.py --apply $(ZED_WSL) $(ZED_PATCH) \
		$(if $(ZED_ONLY),--only $(ZED_ONLY),)

# Gerbang drift: exit 1 bila context_servers Zed tidak sinkron dengan .mcp.json
zed-mcp-check:
	@$(PYTHON) scripts/ops/zed_mcp_snippet.py --check $(ZED_WSL) \
		$(if $(ZED_ONLY),--only $(ZED_ONLY),)

# Clean cache directories
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	@echo "Cleaned cache directories"

# --- Rust Workspace Quality Gates ---------------------------------------------
CARGO ?= $(HOME)/.cargo/bin/cargo

rust-lint:
	@echo "Running Rust formatting & clippy checks..."
	PATH="$(HOME)/.cargo/bin:$$PATH" $(CARGO) fmt --all -- --check
	PATH="$(HOME)/.cargo/bin:$$PATH" $(CARGO) clippy --workspace --all-targets -- -D warnings

rust-test:
	@echo "Running Rust workspace tests..."
	PATH="$(HOME)/.cargo/bin:$$PATH" $(CARGO) test --workspace

# embedding-worker harus di-build terpisah dari --workspace agar fitur
# `ort/load-dynamic` milik ocr-worker tidak ikut menyatu dan membuang
# static ONNX Runtime dari binary embedding-worker.
rust-build-embedding:
	@echo "Building release binary (embedding-worker, static ort)..."
	PATH="$(HOME)/.cargo/bin:$$PATH" $(CARGO) build --release -p embedding-worker

rust-build:
	@echo "Building release binaries (workspace excluding embedding-worker)..."
	PATH="$(HOME)/.cargo/bin:$$PATH" $(CARGO) build --release --workspace --exclude embedding-worker
	$(MAKE) rust-build-embedding