import React from 'react';
import type { FieldComponentProps } from './TextField';

export const SegmentedField: React.FC<FieldComponentProps> = ({
  field,
  value,
  error,
  disabled,
  onChange,
  onBlur,
}) => {
  const groupId = `if-field-${field.id}`;
  const errorId = `${groupId}-err`;
  const selected = typeof value === 'string' ? value : '';

  return (
    <div className="flex flex-col gap-1.5">
      <span id={`${groupId}-label`} className="text-sm font-medium text-text-primary">
        {field.label}
        {field.required && <span className="ml-1 text-red-500" aria-hidden="true">*</span>}
      </span>
      {field.description && (
        <p className="text-xs text-text-secondary">{field.description}</p>
      )}
      <div
        role="radiogroup"
        aria-labelledby={`${groupId}-label`}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        className="inline-flex flex-wrap gap-1 rounded-lg border border-border-light bg-surface-secondary p-1"
      >
        {(field.options ?? []).map((opt) => {
          const isSelected = selected === opt.value;
          const isDisabled = disabled || opt.disabled;
          return (
            <button
              key={opt.value}
              type="button"
              role="radio"
              aria-checked={isSelected}
              disabled={isDisabled}
              onClick={() => {
                onChange(opt.value);
                onBlur();
              }}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                isSelected
                  ? 'bg-surface-primary text-text-primary shadow-sm'
                  : 'text-text-secondary hover:text-text-primary'
              } ${isDisabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'}`}
            >
              {opt.label}
            </button>
          );
        })}
      </div>
      {error && (
        <p id={errorId} role="alert" className="text-xs text-red-500">
          {error}
        </p>
      )}
    </div>
  );
};
