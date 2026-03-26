from serena.tools import Tool, ToolMarkerDoesNotRequireActiveProject, ToolMarkerOptional


class OpenDashboardTool(Tool, ToolMarkerOptional, ToolMarkerDoesNotRequireActiveProject):
***REMOVED***
    Opens the Serena web dashboard in the default web browser.
    The dashboard provides logs, session information, and tool usage statistics.
***REMOVED***

    def apply(self) -> str:
    ***REMOVED***
        Opens the Serena web dashboard in the default web browser.
    ***REMOVED***
        if self.agent.open_dashboard():
            return f"Serena web dashboard has been opened in the user's default web browser: {self.agent.get_dashboard_url()}"
        else:
            return f"Serena web dashboard could not be opened automatically; tell the user to open it via {self.agent.get_dashboard_url()}"


class ActivateProjectTool(Tool, ToolMarkerDoesNotRequireActiveProject):
***REMOVED***
    Activates a project based on the project name or path.
***REMOVED***

    def apply(self, project: str) -> str:
    ***REMOVED***
        Activates the project with the given name or path.

        :param project: the name of a registered project to activate or a path to a project directory
    ***REMOVED***
        active_project = self.agent.activate_project_from_path_or_name(project)
        result = active_project.get_activation_message()
        result += "\nIMPORTANT: If you have not yet read the 'Serena Instructions Manual', do it now before continuing!"
        return result


class RemoveProjectTool(Tool, ToolMarkerDoesNotRequireActiveProject, ToolMarkerOptional):
***REMOVED***
    Removes a project from the Serena configuration.
***REMOVED***

    def apply(self, project_name: str) -> str:
    ***REMOVED***
        Removes a project from the Serena configuration.

        :param project_name: Name of the project to remove
    ***REMOVED***
        self.agent.serena_config.remove_project(project_name)
        return f"Successfully removed project '{project_name}' from configuration."


class SwitchModesTool(Tool, ToolMarkerOptional):
***REMOVED***
    Activates modes by providing a list of their names
***REMOVED***

    def apply(self, modes: list[str]) -> str:
    ***REMOVED***
        Activates the desired modes, like ["editing", "interactive"] or ["planning", "one-shot"]

        :param modes: the names of the modes to activate
    ***REMOVED***
        self.agent.set_modes(modes)

        # Inform the Agent about the activated modes and the currently active tools
        mode_instances = self.agent.get_active_modes()
        result_str = f"Active modes: {', '.join([mode.name for mode in mode_instances])}" + "\n"
        result_str += "\n".join([mode_instance.prompt for mode_instance in mode_instances]) + "\n"
        result_str += f"Currently active tools: {', '.join(self.agent.get_active_tool_names())}"
        return result_str


class GetCurrentConfigTool(Tool):
***REMOVED***
    Prints the current configuration of the agent, including the active and available projects, tools, contexts, and modes.
***REMOVED***

    def apply(self) -> str:
    ***REMOVED***
        Print the current configuration of the agent, including the active and available projects, tools, contexts, and modes.
    ***REMOVED***
        return self.agent.get_current_config_overview()
