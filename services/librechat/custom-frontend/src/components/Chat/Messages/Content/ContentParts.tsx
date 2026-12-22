import { ContentTypes } from 'librechat-data-provider';
import { ContentParts as ChatContentParts } from '@librechat/chat/components';
import type { ContentPartsProps, ContentPartsSlots } from '@librechat/chat/components';
import type { StoredContentPart } from 'librechat-data-provider';
import { useSubagentAttachmentCallsQueries } from '~/data-provider';
import { useMCPAppsPolicy } from '~/Providers/MCPAppsPolicyContext';
import { MCPAppViews } from '~/components/MCPUIResource';
import {
  InteractiveFormHost,
  isInteractiveFormToolName,
  type ToolCallLike,
} from '~/components/InteractiveForm';
import WorkspaceChanges from './Parts/WorkspaceChanges';
import EditContentParts from './EditContentParts';
import Sources from '~/components/Web/Sources';
import { useColumnBranch } from './branch';
import { renderers } from './Part';

/**
 * What this app adds to the chat package's content renderer: its own part cards, embedded MCP
 * Apps, the workspace changes row, the message editor, search sources, the branch a column's
 * header offers and the query for files a subagent's stored transcript owns. One object for the
 * life of the app, as the renderer requires.
 */
export const contentSlots: ContentPartsSlots = {
  renderers,
  renderAppViews: (attachments) => <MCPAppViews attachments={attachments} />,
  renderApp: (resource, ordinal) => <MCPAppViews resources={[resource]} ordinalStart={ordinal} />,
  useAppsEnabled: () => useMCPAppsPolicy().enabled,
  renderWorkspaceChanges: (changes) => <WorkspaceChanges attachments={changes} />,
  renderEdit: (props) => <EditContentParts {...props} />,
  renderSources: (props) => <Sources {...props} />,
  useColumnBranch,
  useSubagentAttachmentCalls: useSubagentAttachmentCallsQueries,
};

function extractInteractiveFormParts(
  content: Array<StoredContentPart | undefined> | undefined,
): Array<{ toolCall: ToolCallLike; toolCallId?: string; key: string }> {
  if (!Array.isArray(content)) {
    return [];
  }
  const found: Array<{ toolCall: ToolCallLike; toolCallId?: string; key: string }> = [];
  for (let i = 0; i < content.length; i += 1) {
    const part = content[i];
    if (!part || part.type !== ContentTypes.TOOL_CALL) {
      continue;
    }
    const toolCall = (part as Record<string, unknown>)[ContentTypes.TOOL_CALL] as
      | (ToolCallLike & { id?: string })
      | undefined;
    if (toolCall && isInteractiveFormToolName(toolCall.name)) {
      found.push({
        toolCall,
        toolCallId: typeof toolCall.id === 'string' ? toolCall.id : undefined,
        key: typeof toolCall.id === 'string' ? toolCall.id : `if-part-${i}`,
      });
    }
  }
  return found;
}

/** The package's renderer with this app's slots, for the surfaces that draw it directly. */
export default function ContentParts(props: Omit<ContentPartsProps, 'slots'>) {
  const shouldHoist =
    !props.nestedActivityPhase &&
    !props.withinActivityPhase &&
    !props.continuation &&
    !props.edit;

  const hoistedForms = shouldHoist ? extractInteractiveFormParts(props.content) : [];

  return (
    <>
      <ChatContentParts {...props} slots={contentSlots} />
      {hoistedForms.map((item) => (
        <InteractiveFormHost
          key={item.key}
          toolCall={item.toolCall}
          messageId={props.messageId}
          toolCallId={item.toolCallId}
          isSubmitting={props.isSubmitting}
        />
      ))}
    </>
  );
}
