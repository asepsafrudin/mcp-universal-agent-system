"""Tool pilot MCP untuk menampilkan Custom Interactive Form di LibreChat."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from shared.interactive_form import (
    InteractiveFormContract,
    build_nota_dinas_parameter_form,
)


@register_tool
class DisplayInteractiveFormTool(BaseTool):
    """Menampilkan formulir interaktif tervalidasi pada antarmuka LibreChat."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="display_interactive_form",
            description=(
                "Menampilkan formulir interaktif terstruktur (Form Contract v1.0) kepada "
                "pengguna di LibreChat. Gunakan preset='nota_dinas' atau berikan kontrak JSON."
            ),
            returns="Objek JSON FormContract v1.0 tervalidasi untuk dirender oleh LibreChat UI.",
            parameters=[
                ToolParameter(
                    name="preset",
                    type="string",
                    description="Nama preset formulir bawaan (contoh: 'nota_dinas').",
                    required=False,
                ),
                ToolParameter(
                    name="contract",
                    type="string",
                    description="JSON string FormContract v1.0 kustom bila tidak memakai preset.",
                    required=False,
                ),
            ],
        )

    async def execute(self, payload: dict[str, Any]) -> ToolResult:
        preset = payload.get("preset")
        raw_contract = payload.get("contract")

        if preset == "nota_dinas" and not raw_contract:
            contract = build_nota_dinas_parameter_form()
            return ToolResult(success=True, data=contract.model_dump(exclude_none=True))

        if not raw_contract:
            return ToolResult(
                success=False,
                error="Harus menyertakan 'preset' yang dikenal atau 'contract' JSON.",
            )

        try:
            parsed: Any = (
                json.loads(raw_contract) if isinstance(raw_contract, str) else raw_contract
            )
            contract = InteractiveFormContract.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            return ToolResult(success=False, error=f"Kontrak form tidak valid: {exc}")

        return ToolResult(success=True, data=contract.model_dump(exclude_none=True))
