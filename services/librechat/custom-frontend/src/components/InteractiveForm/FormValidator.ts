import { FORBIDDEN_FIELD_IDS, MAX_TEXTAREA_CHARS } from './types';
import type { FormContract, FormFieldSchema } from './types';

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

export function createNullProtoRecord<T = unknown>(): Record<string, T> {
  return Object.create(null) as Record<string, T>;
}

export function safeGet<T = unknown>(
  record: Record<string, T> | undefined | null,
  key: string,
): T | undefined {
  if (!record || FORBIDDEN_FIELD_IDS.has(key)) {
    return undefined;
  }
  return Object.prototype.hasOwnProperty.call(record, key) ? record[key] : undefined;
}

function isEmptyValue(field: FormFieldSchema, value: unknown): boolean {
  if (value === undefined || value === null) {
    return true;
  }
  if (field.type === 'checkbox') {
    return !Array.isArray(value) || value.length === 0;
  }
  if (field.type === 'number') {
    return value === '' || (typeof value === 'number' && Number.isNaN(value));
  }
  return typeof value === 'string' ? value.trim() === '' : String(value).trim() === '';
}

function isValidIsoDate(val: string): boolean {
  if (!ISO_DATE_RE.test(val)) {
    return false;
  }
  const [y, m, d] = val.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d;
}

export function validateField(field: FormFieldSchema, value: unknown): string | undefined {
  const empty = isEmptyValue(field, value);
  if (field.required && empty) {
    return `${field.label} wajib diisi.`;
  }
  if (empty) {
    return undefined;
  }

  const v = field.validation;

  switch (field.type) {
    case 'text':
    case 'textarea': {
      const str = typeof value === 'string' ? value : String(value);
      if (field.type === 'textarea' && str.length > MAX_TEXTAREA_CHARS) {
        return `${field.label} maksimal ${MAX_TEXTAREA_CHARS} karakter.`;
      }
      if (v?.minLength !== undefined && str.length < v.minLength) {
        return `${field.label} minimal ${v.minLength} karakter.`;
      }
      if (v?.maxLength !== undefined && str.length > v.maxLength) {
        return `${field.label} maksimal ${v.maxLength} karakter.`;
      }
      if (v?.pattern) {
        const re = new RegExp(v.pattern);
        if (!re.test(str)) {
          return v.patternMessage || `Format ${field.label} tidak sesuai.`;
        }
      }
      return undefined;
    }

    case 'number': {
      const num = typeof value === 'number' ? value : Number(value);
      if (!Number.isFinite(num)) {
        return `${field.label} harus berupa angka yang valid.`;
      }
      if (v?.min !== undefined && typeof v.min === 'number' && num < v.min) {
        return `${field.label} minimal ${v.min}.`;
      }
      if (v?.max !== undefined && typeof v.max === 'number' && num > v.max) {
        return `${field.label} maksimal ${v.max}.`;
      }
      return undefined;
    }

    case 'date': {
      const str = typeof value === 'string' ? value.trim() : '';
      if (!isValidIsoDate(str)) {
        return `${field.label} harus berupa tanggal valid (YYYY-MM-DD).`;
      }
      if (typeof v?.min === 'string' && isValidIsoDate(v.min) && str < v.min) {
        return `${field.label} tidak boleh sebelum ${v.min}.`;
      }
      if (typeof v?.max === 'string' && isValidIsoDate(v.max) && str > v.max) {
        return `${field.label} tidak boleh setelah ${v.max}.`;
      }
      return undefined;
    }

    case 'radio':
    case 'select':
    case 'segmented': {
      const str = typeof value === 'string' ? value : String(value);
      const allowed = new Set((field.options ?? []).map((o) => o.value));
      if (!allowed.has(str)) {
        return `Pilihan untuk ${field.label} tidak valid.`;
      }
      return undefined;
    }

    case 'checkbox': {
      if (!Array.isArray(value)) {
        return `Pilihan ${field.label} tidak valid.`;
      }
      const allowed = new Set((field.options ?? []).map((o) => o.value));
      for (const item of value) {
        if (typeof item !== 'string' || !allowed.has(item)) {
          return `Terdapat pilihan tidak valid pada ${field.label}.`;
        }
      }
      if (typeof v?.min === 'number' && value.length < v.min) {
        return `Pilih minimal ${v.min} opsi untuk ${field.label}.`;
      }
      if (typeof v?.max === 'number' && value.length > v.max) {
        return `Pilih maksimal ${v.max} opsi untuk ${field.label}.`;
      }
      return undefined;
    }
  }
}

export function validateForm(
  contract: FormContract,
  values: Record<string, unknown>,
): Record<string, string> {
  const errors = createNullProtoRecord<string>();
  for (const field of contract.fields) {
    if (FORBIDDEN_FIELD_IDS.has(field.id)) {
      continue;
    }
    const err = validateField(field, safeGet(values, field.id));
    if (err) {
      errors[field.id] = err;
    }
  }
  return errors;
}
