export const FORM_CONTRACT_VERSION = '1.0' as const;

export const MAX_CONTRACT_BYTES = 65_536;
export const MAX_FIELDS = 30;
export const MAX_OPTIONS = 100;
export const MAX_TEXTAREA_CHARS = 10_000;
export const MAX_SUBMISSION_BYTES = 32_768;
export const MAX_REGEX_LENGTH = 256;

export const FORBIDDEN_FIELD_IDS = new Set(['__proto__', 'constructor', 'prototype']);

export type FieldType =
  | 'text'
  | 'textarea'
  | 'number'
  | 'date'
  | 'radio'
  | 'checkbox'
  | 'select'
  | 'segmented';

export interface FieldOption {
  label: string;
  value: string;
  description?: string;
  disabled?: boolean;
}

export interface FieldValidation {
  minLength?: number;
  maxLength?: number;
  min?: number | string;
  max?: number | string;
  pattern?: string;
  patternMessage?: string;
}

export interface FormFieldSchema {
  id: string;
  type: FieldType;
  label: string;
  description?: string;
  placeholder?: string;
  required?: boolean;
  defaultValue?: string | number | string[];
  options?: FieldOption[];
  validation?: FieldValidation;
}

export interface FormContract {
  version: string;
  form_id: string;
  title: string;
  description?: string;
  submit_label?: string;
  cancel_label?: string;
  fields: FormFieldSchema[];
}

export type FormStatus = 'idle' | 'submitting' | 'submitted' | 'cancelled' | 'error';

export interface FormInstanceState {
  values: Record<string, unknown>;
  errors: Record<string, string>;
  touched: Record<string, boolean>;
  status: FormStatus;
  submittedAt?: string;
  submitError?: string;
}

export interface SubmissionEnvelope {
  type: 'interactive_form_submission';
  version: string;
  form_id: string;
  tool_call_id?: string;
  submitted_at: string;
  answers: Record<string, unknown>;
}

export type FormExtractionResult =
  | { status: 'loading' }
  | { status: 'ready'; contract: FormContract }
  | { status: 'invalid'; error: string };
