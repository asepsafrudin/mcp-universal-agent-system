#!/usr/bin/env python3
"""
CLI Launcher for OpenHands Antigravity Bridge.
Usage:
    python scripts/run_openhands_antigravity.py --prompt "Task prompt here" [--title "Title"] [--conversation-id "UUID"] [--sync-walkthrough]
"""
import argparse
import asyncio
import os
import sys
from pathlib import Path

# Ensure repo and core/mcp-unified are in sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

from integrations.openhands.bridge import get_openhands_bridge
from integrations.openhands.context import get_antigravity_context


async def main_async(args: argparse.Namespace) -> int:
    context = get_antigravity_context(
        conversation_id=args.conversation_id,
        workspace_dir=args.workspace,
    )

    print(f"🚀 [OpenHands Bridge] Memulai tugas...")
    print(f"   📂 Workspace      : {context.workspace_dir}")
    print(f"   💬 Conversation ID: {context.conversation_id}")
    print(f"   📄 Artifact Dir   : {context.artifact_dir}")
    print(f"   🎯 Prompt         : {args.prompt[:100]}...\n")

    bridge = get_openhands_bridge()
    bridge.workspace = context.workspace_dir

    result = await bridge.execute_task(
        prompt=args.prompt,
        title=args.title,
        conversation_id=context.conversation_id,
        timeout_seconds=args.timeout,
        sync_to_walkthrough=args.sync_walkthrough,
    )

    print(f"\n✨ [OpenHands Bridge] Eksekusi Selesai!")
    print(f"   Status      : {result['status']}")
    print(f"   Durasi      : {result['duration_seconds']:.2f}s")
    print(f"   Artefak File: {result['artifact_path']}\n")
    print("--- [Chat IDE Summary] ---")
    print(result['chat_summary'])
    print("--------------------------\n")

    return 0 if result['status'] in ("SUCCESS", "COMPLETED") else 1


def main():
    parser = argparse.ArgumentParser(description="OpenHands Antigravity Bridge CLI")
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
