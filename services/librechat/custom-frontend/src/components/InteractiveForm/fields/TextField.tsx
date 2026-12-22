import React from 'react';
import type { FormFieldSchema } from '../types';

export interface FieldComponentProps {
  field: FormFieldSchema;
  value: unknown;
  error?: string;
  disabled?: boolean;
  onChange: (value: unknown) => void;
  onBlur: () => void;
}

export const TextField: React.FC<FieldComponentProps> = ({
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
        type="text"
        value={strVal}
        placeholder={field.placeholder}
        disabled={disabled}
        maxLength={field.validation?.maxLength}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        onChange={(e) => onChange(e.target.value)}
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
