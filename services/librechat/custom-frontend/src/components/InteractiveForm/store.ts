import { atom } from 'jotai';
import { atomFamily } from 'jotai/utils';
import { createNullProtoRecord } from './FormValidator';
import { FORBIDDEN_FIELD_IDS } from './types';
import type { FormContract, FormInstanceState, SubmissionEnvelope } from './types';

export function buildInitialValues(contract: FormContract): Record<string, unknown> {
  const values = createNullProtoRecord<unknown>();
  for (const field of contract.fields) {
    if (FORBIDDEN_FIELD_IDS.has(field.id)) {
      continue;
    }
    if (field.defaultValue !== undefined) {
      values[field.id] = field.defaultValue;
    } else if (field.type === 'checkbox') {
      values[field.id] = [];
    } else {
      values[field.id] = '';
    }
  }
  return values;
}

export function createInitialFormState(contract: FormContract): FormInstanceState {
  return {
    values: buildInitialValues(contract),
    errors: createNullProtoRecord<string>(),
    touched: createNullProtoRecord<boolean>(),
    status: 'idle',
  };
}

export function makeFormInstanceKey(
  conversationId: string | undefined,
  messageId: string | undefined,
  toolCallId: string | undefined,
  formId: string,
): string {
  return `${conversationId || 'new'}::${messageId || 'msg'}::${toolCallId || formId}`;
}

export const formInstanceAtomFamily = atomFamily((_key: string) =>
  atom<FormInstanceState | null>(null),
);

const JSON_FENCE_RE = /```json\s*([\s\S]*?)```/gi;

function extractMessageText(msg: { text?: string; content?: unknown }): string {
  if (typeof msg.text === 'string' && msg.text.trim()) {
    return msg.text;
  }
  if (Array.isArray(msg.content)) {
    const parts: string[] = [];
    for (const part of msg.content) {
      if (
        typeof part === 'object' &&
        part !== null &&
        (part as Record<string, unknown>).type === 'text' &&
        typeof (part as Record<string, unknown>).text === 'string'
      ) {
        parts.push((part as Record<string, unknown>).text as string);
      }
    }
    return parts.join('\n');
  }
  return '';
}

export function reconcileSubmittedFromMessages(
  messages: Array<{ isCreatedByUser?: boolean; text?: string; content?: unknown }> | undefined,
  formId: string,
  toolCallId?: string,
): { answers: Record<string, unknown>; submittedAt: string } | null {
  if (!Array.isArray(messages) || messages.length === 0) {
    return null;
  }

  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const msg = messages[i];
    if (!msg?.isCreatedByUser) {
      continue;
    }
    const text = extractMessageText(msg);
    if (!text.includes('interactive_form_submission')) {
      continue;
    }

    JSON_FENCE_RE.lastIndex = 0;
    let match: RegExpExecArray | null;
    while ((match = JSON_FENCE_RE.exec(text)) !== null) {
      try {
        const parsed = JSON.parse(match[1]) as Partial<SubmissionEnvelope>;
        if (parsed?.type !== 'interactive_form_submission') {
          continue;
        }
        const matchesToolCall =
          Boolean(toolCallId) && parsed.tool_call_id === toolCallId;
        const matchesFormFallback =
          (!toolCallId || !parsed.tool_call_id) && parsed.form_id === formId;

        if (!matchesToolCall && !matchesFormFallback) {
          continue;
        }

        const safeAnswers = createNullProtoRecord<unknown>();
        if (parsed.answers && typeof parsed.answers === 'object') {
          for (const [k, v] of Object.entries(parsed.answers)) {
            if (!FORBIDDEN_FIELD_IDS.has(k)) {
              safeAnswers[k] = v;
            }
          }
        }
        return {
          answers: safeAnswers,
          submittedAt: typeof parsed.submitted_at === 'string' ? parsed.submitted_at : '',
        };
      } catch {
        // Ignore malformed json fences
      }
    }
  }

  return null;
}
