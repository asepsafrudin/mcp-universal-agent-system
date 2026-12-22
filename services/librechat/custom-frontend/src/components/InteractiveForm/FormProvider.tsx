import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef } from 'react';
import { useAtom } from 'jotai';
import {
  useIsMessagesViewReadOnly,
  useMessagesIsSubmitting,
  useOptionalMessagesConversation,
  useOptionalMessagesOperations,
} from '~/Providers/MessagesViewContext';
import { buildDualEnvelopeMessage } from './FormSubmission';
import { createNullProtoRecord, safeGet, validateField, validateForm } from './FormValidator';
import {
  createInitialFormState,
  formInstanceAtomFamily,
  makeFormInstanceKey,
  reconcileSubmittedFromMessages,
} from './store';
import { FORBIDDEN_FIELD_IDS } from './types';
import type { FormContract, FormInstanceState, FormStatus } from './types';

interface FormContextValue {
  contract: FormContract;
  values: Record<string, unknown>;
  errors: Record<string, string>;
  touched: Record<string, boolean>;
  status: FormStatus;
  submitError?: string;
  isReadOnly: boolean;
  isAgentSubmitting: boolean;
  setFieldValue: (fieldId: string, value: unknown) => void;
  touchField: (fieldId: string) => void;
  submitForm: () => void;
  cancelForm: () => void;
}

const FormContext = createContext<FormContextValue | null>(null);

export function useInteractiveForm(): FormContextValue {
  const ctx = useContext(FormContext);
  if (!ctx) {
    throw new Error('useInteractiveForm must be used within InteractiveFormProvider');
  }
  return ctx;
}

interface InteractiveFormProviderProps {
  contract: FormContract;
  messageId?: string;
  toolCallId?: string;
  children: React.ReactNode;
}

export const InteractiveFormProvider: React.FC<InteractiveFormProviderProps> = ({
  contract,
  messageId,
  toolCallId,
  children,
}) => {
  const ops = useOptionalMessagesOperations();
  const conv = useOptionalMessagesConversation();
  const isReadOnly = useIsMessagesViewReadOnly();
  const isAgentSubmitting = useMessagesIsSubmitting();

  const instanceKey = makeFormInstanceKey(
    conv?.conversationId ?? undefined,
    messageId,
    toolCallId,
    contract.form_id,
  );
  const instanceAtom = useMemo(() => formInstanceAtomFamily(instanceKey), [instanceKey]);
  const [storedState, setStoredState] = useAtom(instanceAtom);

  const state: FormInstanceState = useMemo(
    () => storedState ?? createInitialFormState(contract),
    [storedState, contract],
  );

  const submittingLockRef = useRef(false);

  // Reconcile submitted state from message tree (survives page refresh & scroll virtualization)
  useEffect(() => {
    const messages = ops?.getMessages?.();
    const reconciled = reconcileSubmittedFromMessages(
      messages as Array<{ isCreatedByUser?: boolean; text?: string; content?: unknown }> | undefined,
      contract.form_id,
      toolCallId,
    );
    if (reconciled && state.status !== 'submitted') {
      setStoredState({
        values: reconciled.answers,
        errors: createNullProtoRecord<string>(),
        touched: createNullProtoRecord<boolean>(),
        status: 'submitted',
        submittedAt: reconciled.submittedAt,
      });
    }
  }, [ops, contract.form_id, toolCallId, state.status, setStoredState]);

  const isLocked =
    isReadOnly || state.status === 'submitted' || state.status === 'cancelled' || state.status === 'submitting';

  const setFieldValue = useCallback(
    (fieldId: string, value: unknown) => {
      if (isLocked || FORBIDDEN_FIELD_IDS.has(fieldId)) {
        return;
      }
      setStoredState((prev) => {
        const base = prev ?? createInitialFormState(contract);
        const nextValues = Object.assign(createNullProtoRecord<unknown>(), base.values, {
          [fieldId]: value,
        });
        const nextErrors = Object.assign(createNullProtoRecord<string>(), base.errors);
        const field = contract.fields.find((f) => f.id === fieldId);
        if (field && safeGet(base.touched, fieldId)) {
          const err = validateField(field, value);
          if (err) {
            nextErrors[fieldId] = err;
          } else {
            delete nextErrors[fieldId];
          }
        }
        return {
          ...base,
          values: nextValues,
          errors: nextErrors,
          submitError: undefined,
        };
      });
    },
    [isLocked, contract, setStoredState],
  );

  const touchField = useCallback(
    (fieldId: string) => {
      if (isLocked || FORBIDDEN_FIELD_IDS.has(fieldId)) {
        return;
      }
      setStoredState((prev) => {
        const base = prev ?? createInitialFormState(contract);
        const nextTouched = Object.assign(createNullProtoRecord<boolean>(), base.touched, {
          [fieldId]: true,
        });
        const nextErrors = Object.assign(createNullProtoRecord<string>(), base.errors);
        const field = contract.fields.find((f) => f.id === fieldId);
        if (field) {
          const err = validateField(field, safeGet(base.values, fieldId));
          if (err) {
            nextErrors[fieldId] = err;
          } else {
            delete nextErrors[fieldId];
          }
        }
        return {
          ...base,
          touched: nextTouched,
          errors: nextErrors,
        };
      });
    },
    [isLocked, contract, setStoredState],
  );

  const submitForm = useCallback(() => {
    if (isLocked || isAgentSubmitting || submittingLockRef.current) {
      return;
    }

    const errors = validateForm(contract, state.values);
    const hasErrors = Object.keys(errors).length > 0;
    if (hasErrors) {
      const allTouched = createNullProtoRecord<boolean>();
      for (const f of contract.fields) {
        if (!FORBIDDEN_FIELD_IDS.has(f.id)) {
          allTouched[f.id] = true;
        }
      }
      setStoredState({
        ...state,
        errors,
        touched: allTouched,
      });
      return;
    }

    const envelopeResult = buildDualEnvelopeMessage(contract, state.values, toolCallId);
    if (!envelopeResult.ok) {
      setStoredState({
        ...state,
        submitError: envelopeResult.error,
      });
      return;
    }

    submittingLockRef.current = true;
    setStoredState({
      ...state,
      status: 'submitting',
      submitError: undefined,
    });

    try {
      ops?.ask?.(
        { text: envelopeResult.text },
        {
          overrideFiles: [],
          overrideManualSkills: [],
          overrideQuotes: [],
          overrideReasoning: null,
        } as Parameters<NonNullable<typeof ops>['ask']>[1],
      );
      setStoredState({
        ...state,
        status: 'submitted',
        submittedAt: envelopeResult.envelope.submitted_at,
        errors: createNullProtoRecord<string>(),
        submitError: undefined,
      });
    } catch {
      setStoredState({
        ...state,
        status: 'error',
        submitError: 'Gagal mengirim jawaban form ke Agent.',
      });
    } finally {
      submittingLockRef.current = false;
    }
  }, [isLocked, isAgentSubmitting, contract, state, toolCallId, ops, setStoredState]);

  const cancelForm = useCallback(() => {
    if (isLocked) {
      return;
    }
    setStoredState({
      ...state,
      status: 'cancelled',
      submitError: undefined,
    });
  }, [isLocked, state, setStoredState]);

  const value: FormContextValue = useMemo(
    () => ({
      contract,
      values: state.values,
      errors: state.errors,
      touched: state.touched,
      status: state.status,
      submitError: state.submitError,
      isReadOnly,
      isAgentSubmitting,
      setFieldValue,
      touchField,
      submitForm,
      cancelForm,
    }),
    [
      contract,
      state,
      isReadOnly,
      isAgentSubmitting,
      setFieldValue,
      touchField,
      submitForm,
      cancelForm,
    ],
  );

  return <FormContext.Provider value={value}>{children}</FormContext.Provider>;
};
