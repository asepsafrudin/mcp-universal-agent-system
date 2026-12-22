import React from 'react';
import type { FieldComponentProps } from './TextField';

export const SelectField: React.FC<FieldComponentProps> = ({
  field,
  value,
  error,
  disabled,
  onChange,
  onBlur,
}) => {
  const inputId = `if-field-${field.id}`;
  const errorId = `${inputId}-err`;
  const strVal = typeof value === 'string' ? value : '';

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={inputId} className="text-sm font-medium text-text-primary">
        {field.label}
        {field.required && <span className="ml-1 text-red-500" aria-hidden="true">*</span>}
      </label>
      {field.description && (
        <p className="text-xs text-text-secondary">{field.description}</p>
      )}
      <select
        id={inputId}
        value={strVal}
        disabled={disabled}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        onChange={(e) => onChange(e.target.value)}
        onBlur={onBlur}
        className="w-full rounded-lg border border-border-medium bg-surface-primary px-3 py-2 text-sm text-text-primary focus:border-border-heavy focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
      >
        <option value="">{field.placeholder || '-- Pilih salah satu --'}</option>
        {(field.options ?? []).map((opt) => (
          <option key={opt.value} value={opt.value} disabled={opt.disabled}>
            {opt.label}
          </option>
        ))}
      </select>
      {error && (
        <p id={errorId} role="alert" className="text-xs text-red-500">
          {error}
        </p>
      )}
    </div>
  );
};
