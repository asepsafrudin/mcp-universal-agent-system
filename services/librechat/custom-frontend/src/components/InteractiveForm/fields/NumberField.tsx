import React from 'react';
import type { FieldComponentProps } from './TextField';

export const NumberField: React.FC<FieldComponentProps> = ({
  field,
  value,
  error,
  disabled,
  onChange,
  onBlur,
}) => {
  const inputId = `if-field-${field.id}`;
  const errorId = `${inputId}-err`;
  const displayVal =
    typeof value === 'number' && !Number.isNaN(value)
      ? String(value)
      : typeof value === 'string'
        ? value
        : '';

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={inputId} className="text-sm font-medium text-text-primary">
        {field.label}
        {field.required && <span className="ml-1 text-red-500" aria-hidden="true">*</span>}
      </label>
      {field.description && (
        <p className="text-xs text-text-secondary">{field.description}</p>
      )}
      <input
        id={inputId}
        type="number"
        value={displayVal}
        placeholder={field.placeholder}
        disabled={disabled}
        min={typeof field.validation?.min === 'number' ? field.validation.min : undefined}
        max={typeof field.validation?.max === 'number' ? field.validation.max : undefined}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        onChange={(e) => {
          const raw = e.target.value;
          if (raw === '') {
            onChange('');
            return;
          }
          const parsed = Number(raw);
          onChange(Number.isFinite(parsed) ? parsed : raw);
        }}
        onBlur={onBlur}
        className="w-full rounded-lg border border-border-medium bg-surface-primary px-3 py-2 text-sm text-text-primary placeholder:text-text-tertiary focus:border-border-heavy focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
      />
      {error && (
        <p id={errorId} role="alert" className="text-xs text-red-500">
          {error}
        </p>
      )}
    </div>
  );
};
