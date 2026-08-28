# Dependency Architecture Audit Report

**Task:** TASK-025
**Date:** Generated automatically
**Status:** Phase 1 - Audit

## 📊 Summary

### Layer Distribution

- **core**: 69 files
- **tools**: 64 files
- **skills**: 26 files
- **agents**: 30 files
- **adapters**: 9 files
- **tests**: 61 files
- **other**: 427 files

### Cross-Layer Dependencies

#### CORE imports from:
- **adapters**: 4 modules
  - `execution.prompt_registry`
  - `execution.discovery`
  - `execution.registry`
  - `execution`
- **tools**: 2 modules
  - `tools.browser.registry_bridge`
  - `tools.orchestrator_bridge`
- **skills**: 1 modules
  - `skills`

#### ADAPTERS imports from:
- **skills**: 1 modules
  - `skills.monitoring.anomaly_analyzer`

#### TOOLS imports from:
- **adapters**: 8 modules
  - `execution.tools.file_tools`
  - `execution.tools.vision_tools`
  - `execution.tools.ops_tools`
  - `execution.tools.vision_enhanced`
  - `execution.tools.shell_tools`
  - ... and 3 more
- **core**: 14 modules
  - `core.browser.output_formatter`
  - `core.browser.session_manager`
  - `core.vision_config`
  - `core.browser.adapters.playwright_adapter`
  - `core.browser.adapters.browser_use_adapter`
  - ... and 9 more
- **agents**: 3 modules
  - `agents.profiles.legal.processors.spm_processor`
  - `agents.profiles.legal.connectors.kb_connector`
  - `agents.profiles.legal.connectors.llm_connector`
- **skills**: 1 modules
  - `skills.office.template_injection_skill`

#### SKILLS imports from:
- **core**: 3 modules
  - `core.mcp_server`
  - `core.task`
  - `core.mcp_unified.services.ocr.doctr_engine`
- **tools**: 9 modules
  - `tools.office.template_tools`
  - `tools.code.self_review`
  - `tools.file.read`
  - `tools.office.xlsx_tools`
  - `tools.office.document_converter_tool`
  - ... and 4 more
- **adapters**: 1 modules
  - `execution.tools.code_analyzer`

#### TESTS imports from:
- **core**: 5 modules
  - `core.vision_config`
  - `core.secrets`
  - `core.protocol`
  - `core.task`
  - `core.config`
- **tools**: 11 modules
  - `tools.browser.snapshot`
  - `tools.browser.extract`
  - `tools.browser.session`
  - `tools.browser.navigate`
  - `tools.browser.screenshot`
  - ... and 6 more
- **skills**: 2 modules
  - `skills.base`
  - `skills`
- **agents**: 2 modules
  - `agents`
  - `agents.base`
- **adapters**: 12 modules
  - `execution.tools.vision_tools`
  - `adapters.skill_adapter`
  - `execution.tools.extract_pdf_opendataloader`
  - `execution.tools.path_utils`
  - `execution.tool_dump`
  - ... and 7 more

#### AGENTS imports from:
- **core**: 1 modules
  - `core.task`
- **skills**: 5 modules
  - `skills.base`
  - `skills.coding`
  - `skills.research`
  - `skills.planning`
  - `skills.media.graphic_design_skill`
- **tools**: 4 modules
  - `tools.admin`
  - `tools.media`
  - `tools.file`
  - `tools.base`
- **adapters**: 1 modules
  - `execution.registry`

## ⚠️ Architecture Violations

**Total:** 35 violations

- **Core imports from upper layers**
  - Source: `core/prompts.py`
  - Target: `adapters` (execution)
- **Core imports from upper layers**
  - Source: `core/prompts.py`
  - Target: `adapters` (execution.prompt_registry)
- **Core imports from upper layers**
  - Source: `core/server.py`
  - Target: `adapters` (execution.registry)
- **Core imports from upper layers**
  - Source: `core/server.py`
  - Target: `adapters` (execution.registry)
- **Core imports from upper layers**
  - Source: `core/bootstrap.py`
  - Target: `adapters` (execution)
- **Core imports from upper layers**
  - Source: `core/bootstrap.py`
  - Target: `adapters` (execution.registry)
- **Core imports from upper layers**
  - Source: `core/bootstrap.py`
  - Target: `adapters` (execution.discovery)
- **Core imports from upper layers**
  - Source: `core/bootstrap.py`
  - Target: `tools` (tools.browser.registry_bridge)
- **Core imports from upper layers**
  - Source: `core/bootstrap.py`
  - Target: `tools` (tools.orchestrator_bridge)
- **Core imports from upper layers**
  - Source: `core/bootstrap.py`
  - Target: `skills` (skills)
- **Core imports from upper layers**
  - Source: `core/resources.py`
  - Target: `adapters` (execution)
- **Core imports from upper layers**
  - Source: `core/monitoring/health_check.py`
  - Target: `adapters` (execution.registry)
- **Tools imports from upper layers**
  - Source: `plugins/tools/correspondence_tools.py`
  - Target: `adapters` (execution.registry)
- **Tools imports from upper layers**
  - Source: `execution/tools/self_review_tool.py`
  - Target: `adapters` (execution)
- **Tools imports from upper layers**
  - Source: `execution/tools/code_analyzer.py`
  - Target: `adapters` (execution)
- **Tools imports from upper layers**
  - Source: `execution/tools/ops_tools.py`
  - Target: `adapters` (execution)
- **Tools imports from upper layers**
  - Source: `execution/tools/shell_tools.py`
  - Target: `adapters` (execution)
- **Tools imports from upper layers**
  - Source: `execution/tools/vision_tools.py`
  - Target: `adapters` (execution)
- **Tools imports from upper layers**
  - Source: `execution/tools/file_tools.py`
  - Target: `adapters` (execution)
- **Tools imports from upper layers**
  - Source: `execution/tools/sip_dades_ocr_worker.py`
  - Target: `adapters` (execution)
- **Tools imports from upper layers**
  - Source: `execution/tools/filesystem_index_manager.py`
  - Target: `adapters` (execution)
- **Tools imports from upper layers**
  - Source: `execution/tools/vision_enhanced.py`
  - Target: `adapters` (execution)
- **Tools imports from upper layers**
  - Source: `execution/tools/vision_enhanced.py`
  - Target: `adapters` (execution.tools.vision_tools)
- **Tools imports from upper layers**
  - Source: `execution/tools/__init__.py`
  - Target: `adapters` (execution.tools.vision_tools)
- **Tools imports from upper layers**
  - Source: `execution/tools/__init__.py`
  - Target: `adapters` (execution.tools.vision_enhanced)
- **Tools imports from upper layers**
  - Source: `execution/tools/__init__.py`
  - Target: `adapters` (execution.tools.file_tools)
- **Tools imports from upper layers**
  - Source: `execution/tools/__init__.py`
  - Target: `adapters` (execution.tools.filesystem_index_manager)
- **Tools imports from upper layers**
  - Source: `execution/tools/__init__.py`
  - Target: `adapters` (execution.tools.shell_tools)
- **Tools imports from upper layers**
  - Source: `execution/tools/__init__.py`
  - Target: `adapters` (execution.tools.ops_tools)
- **Tools imports from upper layers**
  - Source: `execution/tools/extract_pdf_opendataloader.py`
  - Target: `adapters` (execution.registry)
- **Tools imports from upper layers**
  - Source: `tools/legal_tools.py`
  - Target: `agents` (agents.profiles.legal.connectors.llm_connector)
- **Tools imports from upper layers**
  - Source: `tools/legal_tools.py`
  - Target: `agents` (agents.profiles.legal.connectors.kb_connector)
- **Tools imports from upper layers**
  - Source: `tools/legal_tools.py`
  - Target: `agents` (agents.profiles.legal.processors.spm_processor)
- **Tools imports from upper layers**
  - Source: `tools/office/test_template_injection.py`
  - Target: `skills` (skills.office.template_injection_skill)
- **Skills imports from upper layers**
  - Source: `skills/coding/code_analysis.py`
  - Target: `adapters` (execution.tools.code_analyzer)

## 🔄 Circular Dependencies

**Total:** 148 potential circular dependencies

- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `skills` ↔ `core`
- `adapters` ↔ `skills`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `agents`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `skills`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`
- `tools` ↔ `core`

## 📝 Recommendations

Based on the audit results:

### Immediate Actions

1. Fix architecture violations listed above
2. Ensure one-way dependency flow: core → tools → skills → agents
3. Remove or reposition adapters layer

### Clean Architecture Target

```
agents/     → can import: skills, tools, core
skills/     → can import: tools, core
tools/      → can import: core only
core/       → no internal imports
adapters/   → TO BE REMOVED
```
