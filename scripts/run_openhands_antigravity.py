#!/usr/bin/env python3
"""
CLI Launcher: Migrated from OpenHands to Microsoft Agent Framework (MAF).
[DEPRECATED] OpenHands runtime is superseded by MAF (TASK-132).
This launcher automatically forwards all tasks to MAFCodeAgent for backward compatibility.
"""
import argparse
import asyncio
import os
import sys
from pathlib import Path

# Ensure repo root is on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from core.agent_framework.code_agent import MAFCodeAgent


async def main_async(args: argparse.Namespace) -> int:
    print(f"⚠️ [DEPRECATION NOTICE] OpenHands runtime is deprecated in favor of Microsoft Agent Framework (MAF).")
    print(f"🚀 [MAF Code Agent] Memulai tugas coding/refactoring...")
    print(f"   📂 Workspace : {args.workspace}")
    print(f"   🎯 Prompt    : {args.prompt[:100]}...\n")

    agent = MAFCodeAgent(workspace_dir=Path(args.workspace))
    result = await agent.execute_task(
        prompt=args.prompt,
        title=args.title or "MAF Autonomous Coding Task",
        timeout_seconds=args.timeout,
    )

    print(f"\n✨ [MAF Code Agent] Eksekusi Selesai!")
    print(f"   Status      : {result['status']}")
    print(f"   Durasi      : {result['duration_seconds']:.2f}s")
    print("--- [Chat IDE Summary] ---")
    print(result.get('chat_summary', 'Selesai.'))
    print("--------------------------\n")

    return 0 if result['status'] == "COMPLETED" else 1


def main():
    parser = argparse.ArgumentParser(description="MAF Autonomous Coding CLI (formerly OpenHands)")
    parser.add_argument("--prompt", "-p", required=True, help="Task prompt or instruction")
    parser.add_argument("--title", "-t", default=None, help="Task title")
    parser.add_argument("--conversation-id", "-c", default=None, help="Antigravity conversation ID")
    parser.add_argument("--workspace", "-w", default="/home/aseps/MCP", help="Workspace path")
    parser.add_argument("--timeout", type=int, default=600, help="Timeout in seconds")
    parser.add_argument("--sync-walkthrough", action="store_true", help="Sync output to walkthrough.md")

    args = parser.parse_args()
    exit_code = asyncio.run(main_async(args))
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
