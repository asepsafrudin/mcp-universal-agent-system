import { parseFormContract } from './schema';
import type { FormExtractionResult } from './types';

export const INTERACTIVE_FORM_TOOL_BASE = 'display_interactive_form';
export const INTERACTIVE_FORM_MCP_PREFIX = 'display_interactive_form_mcp_';
export const INTERACTIVE_FORM_UI_URI_PREFIX = 'ui://interactive-form/';

export interface ToolCallLike {
  name?: string | null;
  args?: unknown;
  output?: unknown;
  progress?: number;
}

export function isInteractiveFormToolName(name?: string | null): boolean {
  if (!name || typeof name !== 'string') {
    return false;
  }
  return (
    name === INTERACTIVE_FORM_TOOL_BASE || name.startsWith(INTERACTIVE_FORM_MCP_PREFIX)
  );
}

function unwrapMcpPayload(raw: unknown): unknown {
  if (raw == null) {
    return null;
  }
  let candidate = raw;
  if (typeof candidate === 'string') {
    const trimmed = candidate.trim();
    if (!trimmed) {
      return null;
    }
    try {
      candidate = JSON.parse(trimmed);
    } catch {
      return candidate;
    }
  }

  if (typeof candidate === 'object' && candidate !== null) {
    const obj = candidate as Record<string, unknown>;
    // Handle MCP ToolResult shape: { content: [{ type: 'text', text: '...' }] }
    if (Array.isArray(obj.content)) {
      for (const item of obj.content) {
        if (
          typeof item === 'object' &&
          item !== null &&
          (item as Record<string, unknown>).type === 'text' &&
          typeof (item as Record<string, unknown>).text === 'string'
        ) {
          const text = ((item as Record<string, unknown>).text as string).trim();
          try {
            const inner = JSON.parse(text);
            if (typeof inner === 'object' && inner !== null) {
              return unwrapMcpPayload(inner);
            }
          } catch {
            // Ignore non-JSON text items
          }
        }
      }
    }
    if ('contract' in obj && typeof obj.contract === 'object' && obj.contract !== null) {
      return obj.contract;
    }
    if ('form' in obj && typeof obj.form === 'object' && obj.form !== null) {
      return obj.form;
    }
  }

  return candidate;
}

function isLikelyIncompleteJson(raw: unknown): boolean {
  if (typeof raw !== 'string') {
    return false;
  }
  const trimmed = raw.trim();
  if (!trimmed) {
    return true;
  }
  try {
    JSON.parse(trimmed);
    return false;
  } catch {
    return true;
  }
}

export function extractFormFromToolCall(
  toolCall: ToolCallLike | null | undefined,
  isSubmitting = false,
): FormExtractionResult {
  if (!toolCall) {
    return { status: 'invalid', error: 'Tool call tidak ditemukan.' };
  }

  const hasOutput =
    toolCall.output !== undefined &&
    toolCall.output !== null &&
    String(toolCall.output).trim() !== '';

  if (hasOutput) {
    const unwrapped = unwrapMcpPayload(toolCall.output);
    const parsed = parseFormContract(unwrapped);
    if (parsed.ok) {
      return { status: 'ready', contract: parsed.data };
    }
    // If output exists but isn't a valid contract, fall through to args if args is valid,
    // otherwise report invalid.
    const fromArgs = unwrapMcpPayload(toolCall.args);
    if (fromArgs !== null) {
      const parsedArgs = parseFormContract(fromArgs);
      if (parsedArgs.ok) {
        return { status: 'ready', contract: parsedArgs.data };
      }
    }
    return { status: 'invalid', error: parsed.error };
  }

  // No output yet: check if still streaming
  const isStreaming =
    isSubmitting || (typeof toolCall.progress === 'number' && toolCall.progress < 1);

  if (isStreaming && isLikelyIncompleteJson(toolCall.args)) {
    return { status: 'loading' };
  }

  const unwrappedArgs = unwrapMcpPayload(toolCall.args);
  if (unwrappedArgs === null || unwrappedArgs === '') {
    return isStreaming
      ? { status: 'loading' }
      : { status: 'invalid', error: 'Konfigurasi form kosong.' };
  }

  const parsedArgs = parseFormContract(unwrappedArgs);
  if (parsedArgs.ok) {
    return { status: 'ready', contract: parsedArgs.data };
  }

  if (isStreaming) {
    return { status: 'loading' };
  }

  return { status: 'invalid', error: parsedArgs.error };
}
