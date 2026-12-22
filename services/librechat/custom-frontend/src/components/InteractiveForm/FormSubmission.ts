import { createNullProtoRecord, safeGet } from './FormValidator';
import { FORBIDDEN_FIELD_IDS, FORM_CONTRACT_VERSION, MAX_SUBMISSION_BYTES } from './types';
import type { FormContract, FormFieldSchema, SubmissionEnvelope } from './types';

function formatHumanValue(field: FormFieldSchema, value: unknown): string {
  if (value === undefined || value === null || value === '') {
    return '-';
  }
  if (field.type === 'checkbox' && Array.isArray(value)) {
    if (value.length === 0) {
      return '-';
    }
    const labels = value.map((v) => {
      const opt = field.options?.find((o) => o.value === v);
      return opt ? opt.label : String(v);
    });
    return labels.join(', ');
  }
  if (
    (field.type === 'radio' || field.type === 'select' || field.type === 'segmented') &&
    field.options
  ) {
    const opt = field.options.find((o) => o.value === String(value));
    return opt ? opt.label : String(value);
  }
  return String(value);
}

export function buildDualEnvelopeMessage(
  contract: FormContract,
  values: Record<string, unknown>,
  toolCallId?: string,
): { ok: true; text: string; envelope: SubmissionEnvelope } | { ok: false; error: string } {
  const answers = createNullProtoRecord<unknown>();
  const lines: string[] = [`**${contract.title}**`];

  for (const field of contract.fields) {
    if (FORBIDDEN_FIELD_IDS.has(field.id)) {
      continue;
    }
    const val = safeGet(values, field.id);
    if (val !== undefined && val !== '') {
      answers[field.id] = val;
    }
    lines.push(`- **${field.label}**: ${formatHumanValue(field, val)}`);
  }

  const envelope: SubmissionEnvelope = {
    type: 'interactive_form_submission',
    version: FORM_CONTRACT_VERSION,
    form_id: contract.form_id,
    ...(toolCallId ? { tool_call_id: toolCallId } : {}),
    submitted_at: new Date().toISOString(),
    answers,
  };

  const jsonBlock = JSON.stringify(envelope, null, 2);
  const text = `${lines.join('\n')}\n\n\`\`\`json\n${jsonBlock}\n\`\`\``;

  if (text.length > MAX_SUBMISSION_BYTES) {
    return {
      ok: false,
      error: `Ukuran payload jawaban (${text.length} karakter) melebihi batas ${MAX_SUBMISSION_BYTES} karakter.`,
    };
  }

  return { ok: true, text, envelope };
}
