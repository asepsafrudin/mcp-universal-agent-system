import { z } from 'zod';
import {
  FORBIDDEN_FIELD_IDS,
  FORM_CONTRACT_VERSION,
  MAX_CONTRACT_BYTES,
  MAX_FIELDS,
  MAX_OPTIONS,
  MAX_REGEX_LENGTH,
} from './types';
import type { FormContract } from './types';

const FieldTypeSchema = z.enum([
  'text',
  'textarea',
  'number',
  'date',
  'radio',
  'checkbox',
  'select',
  'segmented',
]);

const FieldOptionSchema = z.object({
  label: z.string().min(1).max(200),
  value: z.string().min(1).max(200),
  description: z.string().max(500).optional(),
  disabled: z.boolean().optional(),
});

const FieldValidationSchema = z
  .object({
    minLength: z.number().int().min(0).max(10_000).optional(),
    maxLength: z.number().int().min(1).max(10_000).optional(),
    min: z.union([z.number().finite(), z.string().max(50)]).optional(),
    max: z.union([z.number().finite(), z.string().max(50)]).optional(),
    pattern: z.string().max(MAX_REGEX_LENGTH).optional(),
    patternMessage: z.string().max(300).optional(),
  })
  .superRefine((val, ctx) => {
    if (val.pattern !== undefined) {
      try {
        // Validate regex syntax upfront so runtime validation never throws.
        new RegExp(val.pattern);
      } catch {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Pola regex validasi tidak valid.',
          path: ['pattern'],
        });
      }
    }
  });

const FieldSchema = z
  .object({
    id: z.string().min(1).max(100),
    type: FieldTypeSchema,
    label: z.string().min(1).max(300),
    description: z.string().max(1000).optional(),
    placeholder: z.string().max(300).optional(),
    required: z.boolean().optional(),
    defaultValue: z.union([z.string(), z.number().finite(), z.array(z.string())]).optional(),
    options: z.array(FieldOptionSchema).max(MAX_OPTIONS).optional(),
    validation: FieldValidationSchema.optional(),
  })
  .superRefine((field, ctx) => {
    if (FORBIDDEN_FIELD_IDS.has(field.id)) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: `ID field "${field.id}" tidak diizinkan.`,
        path: ['id'],
      });
    }
    const needsOptions =
      field.type === 'radio' ||
      field.type === 'checkbox' ||
      field.type === 'select' ||
      field.type === 'segmented';
    if (needsOptions && (!field.options || field.options.length === 0)) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: `Field "${field.id}" bertipe "${field.type}" wajib memiliki minimal 1 opsi.`,
        path: ['options'],
      });
    }
  });

export const FormContractSchema = z
  .object({
    version: z.string().default(FORM_CONTRACT_VERSION),
    form_id: z.string().min(1).max(120),
    title: z.string().min(1).max(300),
    description: z.string().max(2000).optional(),
    submit_label: z.string().min(1).max(80).optional(),
    cancel_label: z.string().min(1).max(80).optional(),
    fields: z.array(FieldSchema).min(1).max(MAX_FIELDS),
  })
  .superRefine((contract, ctx) => {
    const seen = new Set<string>();
    for (let i = 0; i < contract.fields.length; i += 1) {
      const id = contract.fields[i].id;
      if (seen.has(id)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: `ID field duplikat: "${id}".`,
          path: ['fields', i, 'id'],
        });
      }
      seen.add(id);
    }
  });

export function parseFormContract(
  raw: unknown,
): { ok: true; data: FormContract } | { ok: false; error: string } {
  try {
    const serialized = typeof raw === 'string' ? raw : JSON.stringify(raw ?? '');
    if (serialized.length > MAX_CONTRACT_BYTES) {
      return {
        ok: false,
        error: `Ukuran kontrak form (${serialized.length} karakter) melebihi batas ${MAX_CONTRACT_BYTES} karakter.`,
      };
    }

    const parsedJson: unknown = typeof raw === 'string' ? JSON.parse(raw) : raw;
    const result = FormContractSchema.safeParse(parsedJson);
    if (!result.success) {
      const firstIssue = result.error.issues[0];
      const path = firstIssue?.path?.length ? `[${firstIssue.path.join('.')}] ` : '';
      return {
        ok: false,
        error: `${path}${firstIssue?.message ?? 'Skema kontrak form tidak valid.'}`,
      };
    }

    return { ok: true, data: result.data as FormContract };
  } catch {
    return {
      ok: false,
      error: 'Format JSON kontrak form tidak valid.',
    };
  }
}
