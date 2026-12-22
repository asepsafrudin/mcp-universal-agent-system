import React from 'react';
import { Shimmer } from '@librechat/client';
import { AlertCircle, CheckCircle2, ClipboardList, XCircle } from 'lucide-react';
import { extractFormFromToolCall } from './adapter';
import type { ToolCallLike } from './adapter';
import { InteractiveFormProvider, useInteractiveForm } from './FormProvider';
import { safeGet } from './FormValidator';
import { CheckboxField } from './fields/CheckboxField';
import { DateField } from './fields/DateField';
import { NumberField } from './fields/NumberField';
import { RadioField } from './fields/RadioField';
import { SegmentedField } from './fields/SegmentedField';
import { SelectField } from './fields/SelectField';
import { TextareaField } from './fields/TextareaField';
import { TextField } from './fields/TextField';
import type { FieldComponentProps } from './fields/TextField';
import type { FieldType, FormFieldSchema } from './types';

const FIELD_COMPONENTS: Record<FieldType, React.FC<FieldComponentProps>> = {
  text: TextField,
  textarea: TextareaField,
  number: NumberField,
  date: DateField,
  radio: RadioField,
  checkbox: CheckboxField,
  select: SelectField,
  segmented: SegmentedField,
};

const FormCardBody: React.FC = () => {
  const {
    contract,
    values,
    errors,
    status,
    submitError,
    isReadOnly,
    isAgentSubmitting,
    setFieldValue,
    touchField,
    submitForm,
    cancelForm,
  } = useInteractiveForm();

  const isDisabled =
    isReadOnly || status === 'submitted' || status === 'cancelled' || status === 'submitting';

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitForm();
  };

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="my-3 w-full max-w-2xl rounded-xl border border-border-medium bg-surface-primary p-4 shadow-sm"
    >
      <div className="mb-4 flex items-start justify-between gap-3 border-b border-border-light pb-3">
        <div className="flex items-start gap-2.5">
          <ClipboardList className="mt-0.5 h-5 w-5 shrink-0 text-text-secondary" aria-hidden="true" />
          <div>
            <h3 className="text-base font-semibold text-text-primary">{contract.title}</h3>
            {contract.description && (
              <p className="mt-0.5 text-xs text-text-secondary">{contract.description}</p>
            )}
          </div>
        </div>
        {status === 'submitted' && (
          <span className="inline-flex items-center gap-1 rounded-full bg-green-500/15 px-2.5 py-0.5 text-xs font-medium text-green-600 dark:text-green-400">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Terkirim
          </span>
        )}
        {status === 'cancelled' && (
          <span className="inline-flex items-center gap-1 rounded-full bg-surface-tertiary px-2.5 py-0.5 text-xs font-medium text-text-secondary">
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            Dibatalkan
          </span>
        )}
      </div>

      <div className="flex flex-col gap-4">
        {contract.fields.map((field: FormFieldSchema) => {
          const FieldComponent = FIELD_COMPONENTS[field.type];
          return (
            <FieldComponent
              key={field.id}
              field={field}
              value={safeGet(values, field.id)}
              error={safeGet(errors, field.id)}
              disabled={isDisabled}
              onChange={(val) => setFieldValue(field.id, val)}
              onBlur={() => touchField(field.id)}
            />
          );
        })}
      </div>

      {submitError && (
        <div
          role="alert"
          className="mt-3 flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-600 dark:text-red-400"
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{submitError}</span>
        </div>
      )}

      {!isDisabled && (
        <div className="mt-5 flex flex-wrap items-center justify-end gap-2 border-t border-border-light pt-3">
          <button
            type="button"
            onClick={cancelForm}
            disabled={isAgentSubmitting}
            className="rounded-lg border border-border-medium bg-surface-secondary px-3.5 py-1.5 text-sm font-medium text-text-primary transition-colors hover:bg-surface-tertiary disabled:cursor-not-allowed disabled:opacity-60"
          >
            {contract.cancel_label || 'Batal'}
          </button>
          <button
            type="submit"
            disabled={isAgentSubmitting}
            className="rounded-lg bg-text-primary px-4 py-1.5 text-sm font-medium text-surface-primary transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {contract.submit_label || 'Kirim'}
          </button>
        </div>
      )}
    </form>
  );
};

export interface InteractiveFormHostProps {
  toolCall: ToolCallLike;
  messageId?: string;
  toolCallId?: string;
  isSubmitting?: boolean;
}

export const InteractiveFormHost: React.FC<InteractiveFormHostProps> = ({
  toolCall,
  messageId,
  toolCallId,
  isSubmitting = false,
}) => {
  const extraction = extractFormFromToolCall(toolCall, isSubmitting);

  if (extraction.status === 'loading') {
    return (
      <div className="my-3 w-full max-w-2xl rounded-xl border border-border-light bg-surface-secondary p-4">
        <Shimmer className="text-sm">Menyiapkan formulir interaktif...</Shimmer>
      </div>
    );
  }

  if (extraction.status === 'invalid') {
    return (
      <div
        role="alert"
        className="my-3 flex w-full max-w-2xl items-start gap-2.5 rounded-xl border border-red-500/30 bg-red-500/10 p-3.5 text-sm text-red-600 dark:text-red-400"
      >
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <p className="font-medium">Konfigurasi formulir tidak valid</p>
          <p className="mt-0.5 text-xs opacity-90">{extraction.error}</p>
        </div>
      </div>
    );
  }

  return (
    <InteractiveFormProvider
      contract={extraction.contract}
      messageId={messageId}
      toolCallId={toolCallId}
    >
      <FormCardBody />
    </InteractiveFormProvider>
  );
};
