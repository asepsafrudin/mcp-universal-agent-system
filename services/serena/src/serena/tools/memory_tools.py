from typing import Literal

from serena.tools import Tool, ToolMarkerCanEdit


class WriteMemoryTool(Tool, ToolMarkerCanEdit):
***REMOVED***
    Write some information (utf-8-encoded) about this project that can be useful for future tasks to a memory in md format.
    The memory name should be meaningful.
***REMOVED***

    def apply(self, memory_name: str, content: str, max_chars: int = -1) -> str:
    ***REMOVED***
        Write information (utf-8-encoded) about this project that can be useful for future tasks to a memory in md format.
        The memory name should be meaningful and can include "/" to organize into topics (e.g., "auth/login/logic").
        If explicitly instructed, use the "global/" prefix for writing a memory that is shared across projects
        (e.g., "global/java/style_guide")

        :param max_chars: the maximum number of characters to write. By default, determined by the config,
            change only if instructed to do so.
    ***REMOVED***
        # NOTE: utf-8 encoding is configured in the MemoriesManager
        if max_chars == -1:
            max_chars = self.agent.serena_config.default_max_tool_answer_chars
        if len(content) > max_chars:
            raise ValueError(
                f"Content for {memory_name} is too long. Max length is {max_chars} characters. " + "Please make the content shorter."
            )

        return self.memories_manager.save_memory(memory_name, content, is_tool_context=True)


class ReadMemoryTool(Tool):
***REMOVED***
    Read the content of a memory file. This tool should only be used if the information
    is relevant to the current task. You can infer whether the information
    is relevant from the memory file name.
    You should not read the same memory file multiple times in the same conversation.
***REMOVED***

    def apply(self, memory_name: str) -> str:
    ***REMOVED***
        Reads the contents of a memory. Should only be used if the information
        is likely to be relevant to the current task, inferring relevance from the memory name.
    ***REMOVED***
        return self.memories_manager.load_memory(memory_name)


class ListMemoriesTool(Tool):
***REMOVED***
    List available memories. Any memory can be read using the `read_memory` tool.
***REMOVED***

    def apply(self, topic: str = "") -> str:
    ***REMOVED***
        Lists available memories, optionally filtered by topic.
    ***REMOVED***
        return self._to_json(self.memories_manager.list_memories(topic).to_dict())


class DeleteMemoryTool(Tool, ToolMarkerCanEdit):
***REMOVED***
    Delete a memory file. Should only happen if a user asks for it explicitly,
    for example by saying that the information retrieved from a memory file is no longer correct
    or no longer relevant for the project.
***REMOVED***

    def apply(self, memory_name: str) -> str:
    ***REMOVED***
        Delete a memory, only call if instructed explicitly or permission was granted by the user.
    ***REMOVED***
        return self.memories_manager.delete_memory(memory_name, is_tool_context=True)


class RenameMemoryTool(Tool, ToolMarkerCanEdit):
***REMOVED***
    Renames or moves a memory. Moving between project and global scope is supported
    (e.g., renaming "global/foo" to "bar" moves it from global to project scope).
***REMOVED***

    def apply(self, old_name: str, new_name: str) -> str:
    ***REMOVED***
        Rename or move a memory, use "/" in the name to organize into topics.
        The "global" topic should only be used if explicitly instructed.
    ***REMOVED***
        return self.memories_manager.move_memory(old_name, new_name, is_tool_context=True)


class EditMemoryTool(Tool, ToolMarkerCanEdit):
***REMOVED***
    Replaces content matching a regular expression in a memory.
***REMOVED***

    def apply(
        self,
        memory_name: str,
        needle: str,
        repl: str,
        mode: Literal["literal", "regex"],
        allow_multiple_occurrences: bool = False,
    ) -> str:
        r"""
        Replaces content matching a regular expression in a memory.

        :param memory_name: the name of the memory
        :param needle: the string or regex pattern to search for.
            If `mode` is "literal", this string will be matched exactly.
            If `mode` is "regex", this string will be treated as a regular expression (syntax of Python's `re` module,
            with flags DOTALL and MULTILINE enabled).
        :param repl: the replacement string (verbatim).
        :param mode: either "literal" or "regex", specifying how the `needle` parameter is to be interpreted.
        :param allow_multiple_occurrences: whether to allow matching and replacing multiple occurrences.
            If false and multiple occurrences are found, an error will be returned.
    ***REMOVED***
        return self.memories_manager.edit_memory(memory_name, needle, repl, mode, allow_multiple_occurrences, is_tool_context=True)
