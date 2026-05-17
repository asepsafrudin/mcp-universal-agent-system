# Implementation Plan: Antigravity Orchestration Layer

This plan outlines the implementation of a middleware layer to manage tokens, traffic, and shared state for AI agents in the MCP Unified ecosystem.

## 1. Objectives
- **Token Control**: Accurate estimation and tracking of token usage.
- **Traffic Management**: RPM/TPM-based queuing (Virtual Queue).
- **Shared State**: Real-time synchronization of agent goals and metadata via Redis.

## 2. Components

### A. State Ledger (Core)
- **File**: `core/mcp-unified/orchestration/antigravity_ledger.py`
- **Responsibility**: Abstracting Redis operations for quota and state management.
- **Keys**:
  - `quota:rpm_current` (Int)
  - `quota:tpm_current` (Int)
  - `agent:global_goal` (JSON)
  - `file_index:cache` (Hash)

### B. Token Controller (Skill)
- **File**: `core/mcp-unified/skills/token_controller.py`
- **Responsibility**:
  - `estimate_tokens(content: str)`: $Token_{est} = (\text{Chars} / 4) \times 1.2$.
  - `record_usage(usage_metadata: dict)`: Update Redis with actual usage.

### C. Virtual Queue (Skill)
- **File**: `core/mcp-unified/skills/virtual_queue.py`
- **Responsibility**: 
  - `check_quota(needed_tokens: int)`: Check if current TPM/RPM allows the request.
  - `wait_and_execute(func, *args, **kwargs)`: Stagger execution if limits are near.

## 3. Workflow Integration
1. **Pre-Flight**: Orchestrator calls `TokenController.estimate_tokens()` for all provided files.
2. **Scheduling**: Orchestrator calls `VirtualQueue.check_quota()`. If insufficient, it delays or queues.
3. **Execution**: Call OpenHands SDK / LLM.
4. **Post-Response**: Extract `usage_metadata` and call `TokenController.record_usage()`.

## 4. Proposed Redis Schema (Detailed)
| Key | Type | Description | TTL |
|-----|------|-------------|-----|
| `antigravity:quota:rpm` | String (Int) | Counter for RPM | 60s |
| `antigravity:quota:tpm` | String (Int) | Counter for TPM | 60s |
| `antigravity:global_goal` | String (JSON) | Shared project objective | None |
| `antigravity:file_cache` | Hash | Filename -> Metadata/Checksum | 1h |

## 5. Execution Steps
1. [ ] Setup `antigravity_ledger.py` with basic Redis connectivity.
2. [ ] Implement `token_controller.py` with estimation logic.
3. [ ] Implement `virtual_queue.py` with RPM/TPM tracking logic.
4. [ ] Integrate into `orchestrator.py` lifecycle.
5. [ ] Verify and Test.
