"""
BaseSkill - Abstract base class untuk semua skills

Skills adalah intelligence layer yang menentukan HOW to think.
Mereka mengkomposisi tools untuk mencapai goals yang lebih kompleks.

[REVIEWER] All skills MUST extend BaseSkill and implement execute().
Skills can depend on other skills - registry akan detect circular deps.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Set, Type
from dataclasses import dataclass, field
from enum import Enum, auto
import asyncio

from core.task import Task, TaskResult, BaseTaskHandler


class SkillComplexity(Enum):
***REMOVED***Complexity levels untuk skill estimation."""
    SIMPLE = auto()      # Single tool call
    MODERATE = auto()    # Multiple tool calls, no branching
    COMPLEX = auto()     # Conditional logic, multiple paths
    VERY_COMPLEX = auto()  # Multi-step, stateful, error recovery


@dataclass
class SkillDependency:
***REMOVED***Definition untuk skill dependency."""
    skill_name: str
    required: bool = True  # If False, soft dependency (optional enhancement)
    version_constraint: Optional[str] = None  # Semver constraint
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill_name": self.skill_name,
            "required": self.required,
            "version_constraint": self.version_constraint
        }


@dataclass
class SkillDefinition:
***REMOVED***Definition untuk skill metadata."""
    name: str
    description: str
    complexity: SkillComplexity
    dependencies: List[SkillDependency] = field(default_factory=list)
    estimated_duration_ms: Optional[int] = None
    tags: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if self.dependencies is None:
            self.dependencies = []
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "complexity": self.complexity.name,
            "dependencies": [d.to_dict() for d in self.dependencies],
            "estimated_duration_ms": self.estimated_duration_ms,
            "tags": self.tags
        }


class BaseSkill(BaseTaskHandler, ABC):
***REMOVED***
    Abstract base class untuk semua skills.
    
    Skills adalah intelligence layer yang menentukan HOW to accomplish tasks.
    Mereka mengkomposisi tools dan skills lain untuk mencapai goals.
    
    Examples:
        - PlanningSkill: Break down complex tasks
        - ResearchSkill: Gather and synthesize information
        - CommunicationSkill: Summarize, translate, format
        - AnalysisSkill: Data analysis and insights
    
    [REVIEWER] Implementers MUST:
    1. Override skill_definition property
    2. Override execute() method
    3. Declare dependencies via skill_definition
***REMOVED***
    
    def __init__(self):
        self._execution_count = 0
        self._error_count = 0
        self._avg_execution_time_ms = 0.0
    
    @property
    @abstractmethod
    def skill_definition(self) -> SkillDefinition:
    ***REMOVED***
        Get skill definition dengan metadata.
        
***REMOVED***
            SkillDefinition dengan skill metadata
    ***REMOVED***
        pass
    
    @property
    def name(self) -> str:
    ***REMOVED***Get skill name dari definition."""
        return self.skill_definition.name
    
    @property
    def description(self) -> str:
    ***REMOVED***Get skill description dari definition."""
        return self.skill_definition.description
    
    @property
    def dependencies(self) -> List[SkillDependency]:
    ***REMOVED***Get skill dependencies."""
        return self.skill_definition.dependencies
    
    def can_handle(self, task: Task) -> bool:
    ***REMOVED***
        Check if this skill can handle the given task.
        
        Skill dapat handle task jika task.type sama dengan skill name
        atau jika task.type ada di skill tags.
    ***REMOVED***
        if task.type == self.name:
            return True
        return task.type in self.skill_definition.tags
    
    @abstractmethod
    async def execute(self, task: Task) -> TaskResult:
    ***REMOVED***
        Execute skill dengan task payload.
        
    ***REMOVED***
            task: Task dengan skill parameters di payload
            
***REMOVED***
            TaskResult dengan execution outcome
    ***REMOVED***
        pass
    
    def get_capabilities(self) -> List[str]:
    ***REMOVED***Get skill capabilities."""
        caps = [f"skill:{self.name}"]
        caps.extend([f"skill:{tag}" for tag in self.skill_definition.tags])
        return caps
    
    def get_handler_info(self) -> Dict[str, Any]:
    ***REMOVED***Get skill handler info dengan definition."""
        info = super().get_handler_info()
        info["skill_definition"] = self.skill_definition.to_dict()
        info["execution_count"] = self._execution_count
        info["error_count"] = self._error_count
        info["avg_execution_time_ms"] = self._avg_execution_time_ms
        return info
    
    def _update_metrics(self, execution_time_ms: float, success: bool):
    ***REMOVED***Update execution metrics."""
        self._execution_count += 1
        if not success:
            self._error_count += 1
        # Rolling average
        if self._execution_count == 1:
            self._avg_execution_time_ms = execution_time_ms
        else:
            self._avg_execution_time_ms = (
                (self._avg_execution_time_ms * (self._execution_count - 1) + execution_time_ms)
                / self._execution_count
            )


class CircularDependencyError(Exception):
***REMOVED***Raised when circular dependency detected di skill graph."""
    pass


class SkillRegistry:
***REMOVED***
    Registry untuk managing dan discovering skills.
    
    SkillRegistry menyimpan semua registered skills dan menyediakan:
    - Discovery mechanism untuk agents
    - Circular dependency detection
    - Dependency resolution
***REMOVED***
    
    def __init__(self):
        self._skills: Dict[str, BaseSkill] = {}
        self._dependency_graph: Dict[str, Set[str]] = {}
    
    def register(self, skill: BaseSkill) -> None:
    ***REMOVED***
        Register a skill ke registry.
        
    ***REMOVED***
            skill: Skill instance untuk diregister
            
***REMOVED***
            ValueError: Jika skill dengan nama sama sudah diregister
            CircularDependencyError: Jika dependency graph akan memiliki cycle
    ***REMOVED***
        if skill.name in self._skills:
            raise ValueError(f"Skill '{skill.name}' is already registered")
        
        # Check for circular dependencies
        self._check_circular_dependencies(skill)
        
        # Add to dependency graph
        dep_names = {d.skill_name for d in skill.dependencies if d.required}
        self._dependency_graph[skill.name] = dep_names
        
        self._skills[skill.name] = skill
    
    def unregister(self, skill_name: str) -> None:
    ***REMOVED***
        Unregister a skill dari registry.
        
    ***REMOVED***
            skill_name: Name of skill to unregister
    ***REMOVED***
        if skill_name in self._skills:
            del self._skills[skill_name]
            del self._dependency_graph[skill_name]
    
    def _check_circular_dependencies(self, skill: BaseSkill) -> None:
    ***REMOVED***
        Check if adding this skill would create circular dependency.
        
    ***REMOVED***
            skill: Skill to check
            
***REMOVED***
            CircularDependencyError: Jika circular dependency terdeteksi
    ***REMOVED***
        visited = set()
        rec_stack = set()
        
        def has_cycle(node: str) -> bool:
            visited.add(node)
            rec_stack.add(node)
            
            # Get dependencies dari node (existing + new skill)
            if node == skill.name:
                deps = {d.skill_name for d in skill.dependencies if d.required}
            else:
                deps = self._dependency_graph.get(node, set())
            
            for neighbor in deps:
                if neighbor not in visited:
                    if has_cycle(neighbor):
                        return True
                elif neighbor in rec_stack:
                    return True
            
            rec_stack.remove(node)
***REMOVED***
        
        # Check from new skill
        if has_cycle(skill.name):
            raise CircularDependencyError(
                f"Registering '{skill.name}' would create circular dependency"
            )
        
        # Also check if any existing skill depends on this new skill
        # (which would create cycle if new skill depends on existing)
        for existing_name, existing_deps in self._dependency_graph.items():
            if skill.name in existing_deps:
                # Check if new skill depends on existing (cycle!)
                new_deps = {d.skill_name for d in skill.dependencies if d.required}
                if existing_name in new_deps:
                    raise CircularDependencyError(
                        f"Circular dependency: '{skill.name}' <-> '{existing_name}'"
                    )
    
    def get_skill(self, skill_name: str) -> Optional[BaseSkill]:
    ***REMOVED***
        Get skill by name.
        
    ***REMOVED***
            skill_name: Name of skill to retrieve
            
***REMOVED***
            Skill instance atau None jika tidak ditemukan
    ***REMOVED***
        return self._skills.get(skill_name)
    
    def list_skills(self) -> List[str]:
    ***REMOVED***
        List all registered skill names.
        
***REMOVED***
            List of skill names
    ***REMOVED***
        return list(self._skills.keys())
    
    def get_all_definitions(self) -> List[Dict[str, Any]]:
    ***REMOVED***
        Get definitions untuk semua registered skills.
        
***REMOVED***
            List of skill definitions
    ***REMOVED***
        return [
            skill.skill_definition.to_dict()
            for skill in self._skills.values()
        ]
    
    def find_skill_for_task(self, task: Task) -> Optional[BaseSkill]:
    ***REMOVED***
        Find skill yang bisa handle given task.
        
    ***REMOVED***
            task: Task untuk dicari handler
            
***REMOVED***
            Skill instance atau None
    ***REMOVED***
        for skill in self._skills.values():
            if skill.can_handle(task):
                return skill
        return None
    
    def resolve_dependencies(self, skill_name: str) -> List[str]:
    ***REMOVED***
        Resolve dependencies untuk skill dalam topological order.
        
    ***REMOVED***
            skill_name: Name of skill to resolve
            
***REMOVED***
            List of skill names dalam dependency order (dependencies first)
            
***REMOVED***
            ValueError: Jika skill tidak ditemukan
    ***REMOVED***
        if skill_name not in self._skills:
            raise ValueError(f"Skill '{skill_name}' not found")
        
        # Topological sort
        visited = set()
        result = []
        
        def visit(node: str):
            if node in visited:
                return
            visited.add(node)
            
            for dep in self._dependency_graph.get(node, set()):
                visit(dep)
            
            result.append(node)
        
        visit(skill_name)
        return result[:-1]  # Exclude the skill itself, return only dependencies
    
    def get_dependency_graph(self) -> Dict[str, List[str]]:
    ***REMOVED***
        Get full dependency graph.
        
***REMOVED***
            Dictionary mapping skill names ke list of dependencies
    ***REMOVED***
        return {name: list(deps) for name, deps in self._dependency_graph.items()}
    
    def get_registry_info(self) -> Dict[str, Any]:
    ***REMOVED***
        Get registry metadata.
        
***REMOVED***
            Dictionary dengan registry info
    ***REMOVED***
        return {
            "registered_skills": len(self._skills),
            "skill_names": self.list_skills(),
            "dependency_graph": self.get_dependency_graph(),
            "skills": {
                name: skill.get_handler_info()
                for name, skill in self._skills.items()
            }
        }


# Global registry instance
skill_registry = SkillRegistry()


def register_skill(skill_class: Type[BaseSkill]) -> Type[BaseSkill]:
***REMOVED***
    Decorator untuk register skill class ke global registry.
    
    Usage:
        @register_skill
        class MySkill(BaseSkill):
            ...
***REMOVED***
    skill_instance = skill_class()
    skill_registry.register(skill_instance)
    return skill_class
