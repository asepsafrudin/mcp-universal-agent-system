import React from 'react';
import { MAX_TEXTAREA_CHARS } from '../types';
import type { FieldComponentProps } from './TextField';

export const TextareaField: React.FC<FieldComponentProps> = ({
  field,
  value,
  error,
  disabled,
  onChange,
  onBlur,
}) => {
  const inputId = `if-field-${field.id}`;
  const errorId = `${inputId}-err`;
  const strVal = typeof value === 'string' ? value : value == null ? '' : String(value);
  const maxLen = Math.min(field.validation?.maxLength ?? MAX_TEXTAREA_CHARS, MAX_TEXTAREA_CHARS);

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={inputId} className="text-sm font-medium text-text-primary">
        {field.label}
        {field.required && <span className="ml-1 text-red-500" aria-hidden="true">*</span>}
      </label>
      {field.description && (
        <p className="text-xs text-text-secondary">{field.description}</p>
      )}
      <textarea
        id={inputId}
        rows={3}
        value={strVal}
        placeholder={field.placeholder}
        disabled={disabled}
        maxLength={maxLen}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        onChange={(e) => onChange(e.target.value)}
        onBlur={onBlur}
        className="w-full resize-y rounded-lg border border-border-medium bg-surface-primary px-3 py-2 text-sm text-text-primary placeholder:text-text-tertiary focus:border-border-heavy focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
      />
      {error && (
        <p id={errorId} role="alert" className="text-xs text-red-500">
          {error}
        </p>
      )}
    </div>
  );
};
