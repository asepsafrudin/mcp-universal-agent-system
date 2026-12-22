import React from 'react';
import type { FieldComponentProps } from './TextField';

export const CheckboxField: React.FC<FieldComponentProps> = ({
  field,
  value,
  error,
  disabled,
  onChange,
  onBlur,
}) => {
  const groupId = `if-field-${field.id}`;
  const errorId = `${groupId}-err`;
  const selected = Array.isArray(value) ? (value as string[]) : [];

  const toggle = (optValue: string) => {
    if (selected.includes(optValue)) {
      onChange(selected.filter((v) => v !== optValue));
    } else {
      onChange([...selected, optValue]);
    }
  };

  return (
    <fieldset className="flex flex-col gap-2" aria-invalid={Boolean(error)} aria-describedby={error ? errorId : undefined}>
      <legend className="text-sm font-medium text-text-primary">
        {field.label}
        {field.required && <span className="ml-1 text-red-500" aria-hidden="true">*</span>}
      </legend>
      {field.description && (
        <p className="text-xs text-text-secondary">{field.description}</p>
      )}
      <div className="flex flex-col gap-1.5">
        {(field.options ?? []).map((opt) => {
          const optId = `${groupId}-${opt.value}`;
          const isChecked = selected.includes(opt.value);
          const isDisabled = disabled || opt.disabled;
          return (
            <label
              key={opt.value}
              htmlFor={optId}
              className={`flex cursor-pointer items-start gap-2.5 rounded-lg border px-3 py-2 text-sm transition-colors ${
                isChecked
                  ? 'border-border-heavy bg-surface-tertiary text-text-primary'
                  : 'border-border-light bg-surface-primary text-text-primary hover:bg-surface-secondary'
              } ${isDisabled ? 'cursor-not-allowed opacity-60' : ''}`}
            >
              <input
                id={optId}
                type="checkbox"
                value={opt.value}
                checked={isChecked}
                disabled={isDisabled}
                onChange={() => toggle(opt.value)}
                onBlur={onBlur}
                className="mt-0.5 h-4 w-4 rounded accent-text-primary"
              />
              <span className="flex flex-col">
                <span className="font-medium">{opt.label}</span>
                {opt.description && (
                  <span className="text-xs text-text-secondary">{opt.description}</span>
                )}
              </span>
            </label>
          );
        })}
      </div>
      {error && (
        <p id={errorId} role="alert" className="text-xs text-red-500">
          {error}
        </p>
      )}
    </fieldset>
  );
};
