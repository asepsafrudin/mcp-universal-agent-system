import React from 'react';
import { ClipboardList } from 'lucide-react';
import { extractFormFromToolCall } from './adapter';
import type { ToolCallLike } from './adapter';

export interface InteractiveFormChipProps {
  toolCall: ToolCallLike;
  isSubmitting?: boolean;
}

/**
 * Compact 1-line chip rendered inside ToolCallGroup / Part.tsx so the full form
 * is not duplicated inside the collapsible tool accordion.
 */
export const InteractiveFormToolChip: React.FC<InteractiveFormChipProps> = ({
  toolCall,
  isSubmitting = false,
}) => {
  const extraction = extractFormFromToolCall(toolCall, isSubmitting);
  const label =
    extraction.status === 'ready'
      ? `Formulir: ${extraction.contract.title}`
      : extraction.status === 'loading'
        ? 'Menyiapkan formulir interaktif...'
        : 'Formulir interaktif (konfigurasi tidak valid)';

  return (
    <div className="my-1 inline-flex items-center gap-2 rounded-lg border border-border-light bg-surface-secondary px-2.5 py-1.5 text-xs text-text-secondary">
      <ClipboardList className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
};
