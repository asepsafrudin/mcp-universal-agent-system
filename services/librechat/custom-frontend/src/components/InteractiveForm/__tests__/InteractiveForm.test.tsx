import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { Provider as JotaiProvider } from 'jotai';
import {
  buildDualEnvelopeMessage,
  extractFormFromToolCall,
  InteractiveFormHost,
  isInteractiveFormToolName,
  parseFormContract,
  reconcileSubmittedFromMessages,
  validateField,
  validateForm,
} from '../index';
import type { FormContract } from '../types';

const mockAsk = jest.fn();
let mockMessages: Array<{ isCreatedByUser?: boolean; text?: string; content?: unknown }> = [];
let mockIsReadOnly = false;
let mockIsSubmitting = false;

jest.mock('~/Providers/MessagesViewContext', () => ({
  useOptionalMessagesOperations: () => ({
    ask: mockAsk,
    getMessages: () => mockMessages,
  }),
  useOptionalMessagesConversation: () => ({
    conversationId: 'conv-test-1',
  }),
  useIsMessagesViewReadOnly: () => mockIsReadOnly,
  useMessagesIsSubmitting: () => mockIsSubmitting,
}));

jest.mock('@librechat/client', () => ({
  Shimmer: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="shimmer">{children}</div>
  ),
}));

const sampleContract: FormContract = {
  version: '1.0',
  form_id: 'nota_dinas_params',
  title: 'Parameter Nota Dinas',
  description: 'Lengkapi data naskah dinas.',
  submit_label: 'Kirim Parameter',
  cancel_label: 'Batal',
  fields: [
    { id: 'perihal', type: 'text', label: 'Perihal', required: true, validation: { minLength: 3 } },
    { id: 'ringkasan', type: 'textarea', label: 'Ringkasan' },
    { id: 'jumlah', type: 'number', label: 'Jumlah Lampiran', validation: { min: 1, max: 10 } },
    { id: 'tanggal', type: 'date', label: 'Tanggal Surat' },
    {
      id: 'sifat',
      type: 'radio',
      label: 'Sifat Surat',
      required: true,
      options: [
        { label: 'Biasa', value: 'biasa' },
        { label: 'Segera', value: 'segera' },
      ],
    },
    {
      id: 'tembusan',
      type: 'checkbox',
      label: 'Tembusan',
      options: [
        { label: 'Sekretaris', value: 'sekretaris' },
        { label: 'Arsip', value: 'arsip' },
      ],
    },
    {
      id: 'unit',
      type: 'select',
      label: 'Unit Pengolah',
      options: [
        { label: 'Bagian Hukum', value: 'hukum' },
        { label: 'Bagian Keuangan', value: 'keuangan' },
      ],
    },
    {
      id: 'bahasa',
      type: 'segmented',
      label: 'Bahasa',
      defaultValue: 'id',
      options: [
        { label: 'Indonesia', value: 'id' },
        { label: 'Inggris', value: 'en' },
      ],
    },
  ],
};

describe('InteractiveForm schema & adapter', () => {
  test('recognizes base and _mcp_ tool names', () => {
    expect(isInteractiveFormToolName('display_interactive_form')).toBe(true);
    expect(isInteractiveFormToolName('display_interactive_form_mcp_office')).toBe(true);
    expect(isInteractiveFormToolName('other_tool')).toBe(false);
    expect(isInteractiveFormToolName(null)).toBe(false);
  });

  test('rejects forbidden field IDs and duplicate IDs', () => {
    const forbidden = parseFormContract({
      ...sampleContract,
      fields: [{ id: '__proto__', type: 'text', label: 'Bad' }],
    });
    expect(forbidden.ok).toBe(false);

    const dup = parseFormContract({
      ...sampleContract,
      fields: [
        { id: 'a', type: 'text', label: 'A1' },
        { id: 'a', type: 'text', label: 'A2' },
      ],
    });
    expect(dup.ok).toBe(false);
  });

  test('rejects invalid regex and oversized payload', () => {
    const badRegex = parseFormContract({
      ...sampleContract,
      fields: [{ id: 'x', type: 'text', label: 'X', validation: { pattern: '[unclosed' } }],
    });
    expect(badRegex.ok).toBe(false);

    const huge = 'x'.repeat(70_000);
    const oversized = parseFormContract(huge);
    expect(oversized.ok).toBe(false);
  });

  test('prioritizes toolCall.output (MCP wrapper) over args and handles streaming', () => {
    const streaming = extractFormFromToolCall(
      { name: 'display_interactive_form', args: '{"form_id": "abc' },
      true,
    );
    expect(streaming.status).toBe('loading');

    const fromMcp = extractFormFromToolCall({
      name: 'display_interactive_form_mcp_office',
      args: '{"form_id": "ignored"}',
      output: JSON.stringify({
        content: [{ type: 'text', text: JSON.stringify(sampleContract) }],
      }),
    });
    expect(fromMcp.status).toBe('ready');
    if (fromMcp.status === 'ready') {
      expect(fromMcp.contract.form_id).toBe('nota_dinas_params');
    }
  });
});

describe('InteractiveForm validator & submission', () => {
  test('validates field types and bounds', () => {
    const errs = validateForm(sampleContract, { perihal: 'ab', jumlah: 99, tanggal: '2026-02-30' });
    expect(errs.perihal).toBeDefined();
    expect(errs.jumlah).toBeDefined();
    expect(errs.tanggal).toBeDefined();
    expect(errs.sifat).toBeDefined();

    expect(validateField({ id: 'd', type: 'date', label: 'Tgl' }, '2026-12-22')).toBeUndefined();
  });

  test('builds dual envelope and reconciles from messages', () => {
    const res = buildDualEnvelopeMessage(
      sampleContract,
      { perihal: 'Undangan Rapat', sifat: 'segera', bahasa: 'id' },
      'call-99',
    );
    expect(res.ok).toBe(true);
    if (!res.ok) return;

    expect(res.text).toContain('**Parameter Nota Dinas**');
    expect(res.text).toContain('interactive_form_submission');

    const reconciled = reconcileSubmittedFromMessages(
      [{ isCreatedByUser: true, text: res.text }],
      'nota_dinas_params',
      'call-99',
    );
    expect(reconciled).not.toBeNull();
    expect(reconciled?.answers.perihal).toBe('Undangan Rapat');
  });
});

describe('InteractiveFormHost component', () => {
  beforeEach(() => {
    mockAsk.mockReset();
    mockMessages = [];
    mockIsReadOnly = false;
    mockIsSubmitting = false;
  });

  test('validates required fields and submits isolated ask() payload', () => {
    render(
      <JotaiProvider>
        <InteractiveFormHost
          toolCall={{ name: 'display_interactive_form', output: JSON.stringify(sampleContract) }}
          messageId="msg-1"
          toolCallId="tc-1"
        />
      </JotaiProvider>,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Kirim Parameter' }));
    expect(screen.getAllByRole('alert').length).toBeGreaterThan(0);
    expect(mockAsk).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Perihal/), { target: { value: 'Rapat Koordinasi' } });
    fireEvent.click(screen.getByLabelText('Segera'));
    fireEvent.click(screen.getByRole('button', { name: 'Kirim Parameter' }));

    expect(mockAsk).toHaveBeenCalledTimes(1);
    const [payload, options] = mockAsk.mock.calls[0];
    expect(payload.text).toContain('Rapat Koordinasi');
    expect(options.overrideFiles).toEqual([]);
    expect(screen.getByText('Terkirim')).toBeInTheDocument();
  });

  test('locks form on cancel without calling ask()', () => {
    render(
      <JotaiProvider>
        <InteractiveFormHost
          toolCall={{ name: 'display_interactive_form', output: JSON.stringify(sampleContract) }}
          messageId="msg-2"
          toolCallId="tc-2"
        />
      </JotaiProvider>,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Batal' }));
    expect(mockAsk).not.toHaveBeenCalled();
    expect(screen.getByText('Dibatalkan')).toBeInTheDocument();
  });

  test('disables form in read-only mode', () => {
    mockIsReadOnly = true;
    render(
      <JotaiProvider>
        <InteractiveFormHost
          toolCall={{ name: 'display_interactive_form', output: JSON.stringify(sampleContract) }}
          messageId="msg-3"
          toolCallId="tc-3"
        />
      </JotaiProvider>,
    );

    expect(screen.getByLabelText(/Perihal/)).toBeDisabled();
    expect(screen.queryByRole('button', { name: 'Kirim Parameter' })).not.toBeInTheDocument();
  });
});
