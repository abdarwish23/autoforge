"""
TUI Data Models
===============

Pydantic v2 models mirroring the TypeScript types in ui/src/lib/types.ts.
These models are used for deserializing API responses and WebSocket messages
in the terminal UI.

Fields use snake_case with camelCase aliases where the server sends camelCase JSON.
"""

from __future__ import annotations

from typing import Literal, Union

from pydantic import BaseModel, ConfigDict, Field


# ============================================================================
# Project Types
# ============================================================================


class ProjectStats(BaseModel):
    """Progress statistics for a project."""

    passing: int = 0
    in_progress: int = 0
    total: int = 0
    percentage: float = 0.0


class ProjectSummary(BaseModel):
    """Summary of a project for list views."""

    name: str
    path: str
    has_spec: bool
    stats: ProjectStats
    default_concurrency: int = 3


class ProjectDetail(ProjectSummary):
    """Detailed project information including prompts directory."""

    prompts_dir: str


# ============================================================================
# Filesystem Types
# ============================================================================


class DriveInfo(BaseModel):
    """Information about a drive (Windows only)."""

    letter: str
    label: str
    available: bool | None = True


class DirectoryEntry(BaseModel):
    """An entry in a directory listing."""

    name: str
    path: str
    is_directory: bool
    has_children: bool = False


class DirectoryListResponse(BaseModel):
    """Response for directory listing."""

    current_path: str
    parent_path: str | None = None
    entries: list[DirectoryEntry]
    drives: list[DriveInfo] | None = None


class PathValidationResponse(BaseModel):
    """Response for path validation."""

    valid: bool
    exists: bool
    is_directory: bool
    can_write: bool
    message: str = ""


# ============================================================================
# Human Input Types
# ============================================================================


class SelectOption(BaseModel):
    """Option for a select-type input field."""

    value: str
    label: str


class HumanInputField(BaseModel):
    """Schema for a single human input field."""

    id: str
    label: str
    type: Literal["text", "textarea", "select", "boolean"] = "text"
    required: bool = True
    placeholder: str | None = None
    options: list[SelectOption] | None = None


class HumanInputRequest(BaseModel):
    """An agent's request for human input."""

    prompt: str
    fields: list[HumanInputField]


class HumanInputResponseData(BaseModel):
    """A human's response to an input request."""

    fields: dict[str, str | bool | list[str]]
    responded_at: str | None = None


# ============================================================================
# Feature Types
# ============================================================================

FeatureStatus = Literal["pending", "in_progress", "done", "blocked", "needs_human_input"]


class Feature(BaseModel):
    """A single feature/task tracked by the system."""

    id: int
    priority: int
    category: str
    name: str
    description: str
    steps: list[str]
    passes: bool
    in_progress: bool
    dependencies: list[int] | None = None
    blocked: bool | None = None
    blocking_dependencies: list[int] | None = None
    needs_human_input: bool | None = None
    human_input_request: HumanInputRequest | None = None
    human_input_response: HumanInputResponseData | None = None


class FeatureCreate(BaseModel):
    """Request schema for creating a feature."""

    category: str
    name: str
    description: str
    steps: list[str]
    priority: int | None = None
    dependencies: list[int] | None = None


class FeatureUpdate(BaseModel):
    """Request schema for partially updating a feature."""

    category: str | None = None
    name: str | None = None
    description: str | None = None
    steps: list[str] | None = None
    priority: int | None = None
    dependencies: list[int] | None = None


class FeatureListResponse(BaseModel):
    """Features organized by status."""

    pending: list[Feature]
    in_progress: list[Feature]
    done: list[Feature]
    needs_human_input: list[Feature] = Field(default_factory=list)


class FeatureBulkCreate(BaseModel):
    """Request schema for bulk creating features."""

    features: list[FeatureCreate]
    starting_priority: int | None = None


class FeatureBulkCreateResponse(BaseModel):
    """Response for bulk feature creation."""

    created: int
    features: list[Feature]


# ============================================================================
# Dependency Graph Types
# ============================================================================


class GraphNode(BaseModel):
    """A node in the dependency graph visualization."""

    id: int
    name: str
    category: str
    status: FeatureStatus
    priority: int
    dependencies: list[int]


class GraphEdge(BaseModel):
    """An edge in the dependency graph."""

    source: int
    target: int


class DependencyGraph(BaseModel):
    """Full dependency graph with nodes and edges."""

    nodes: list[GraphNode]
    edges: list[GraphEdge]


# ============================================================================
# Agent Types
# ============================================================================

AgentStatusType = Literal[
    "stopped", "running", "paused", "crashed", "loading", "pausing", "paused_graceful"
]

AgentState = Literal["idle", "thinking", "working", "testing", "success", "error", "struggling"]

AgentType = Literal["coding", "testing"]

AgentMascot = Literal[
    "Spark", "Fizz", "Octo", "Hoot", "Buzz",
    "Pixel", "Byte", "Nova", "Chip", "Bolt",
    "Dash", "Zap", "Gizmo", "Turbo", "Blip",
    "Neon", "Widget", "Zippy", "Quirk", "Flux",
]


class AgentStatusResponse(BaseModel):
    """Current agent status from the server."""

    status: AgentStatusType
    pid: int | None = None
    started_at: str | None = None
    yolo_mode: bool = False
    model: str | None = None
    parallel_mode: bool = False
    max_concurrency: int | None = None
    testing_agent_ratio: int = 1


class AgentActionResponse(BaseModel):
    """Response for agent control actions (start/stop/pause)."""

    success: bool
    status: AgentStatusType
    message: str = ""


class AgentLogEntry(BaseModel):
    """Individual log entry for an agent."""

    line: str
    timestamp: str
    type: Literal["output", "state_change", "error"] = "output"


class ActiveAgent(BaseModel):
    """An active agent as reported by the backend."""

    model_config = ConfigDict(populate_by_name=True)

    agent_index: int = Field(alias="agentIndex")
    agent_name: str = Field(alias="agentName")
    agent_type: AgentType = Field(alias="agentType", default="coding")
    feature_id: int = Field(alias="featureId")
    feature_ids: list[int] = Field(alias="featureIds", default_factory=list)
    feature_name: str = Field(alias="featureName")
    state: AgentState
    thought: str | None = None
    timestamp: str
    logs: list[AgentLogEntry] | None = None


# ============================================================================
# Orchestrator Types
# ============================================================================

OrchestratorState = Literal[
    "idle", "initializing", "scheduling", "spawning",
    "monitoring", "complete", "draining", "paused",
]


class OrchestratorEvent(BaseModel):
    """A recent event from the orchestrator."""

    model_config = ConfigDict(populate_by_name=True)

    event_type: str = Field(alias="eventType")
    message: str
    timestamp: str
    feature_id: int | None = Field(alias="featureId", default=None)
    feature_name: str | None = Field(alias="featureName", default=None)


class OrchestratorStatus(BaseModel):
    """Full orchestrator status for Mission Control."""

    model_config = ConfigDict(populate_by_name=True)

    state: OrchestratorState
    message: str
    coding_agents: int = Field(alias="codingAgents")
    testing_agents: int = Field(alias="testingAgents")
    max_concurrency: int = Field(alias="maxConcurrency")
    ready_count: int = Field(alias="readyCount")
    blocked_count: int = Field(alias="blockedCount")
    timestamp: str
    recent_events: list[OrchestratorEvent] = Field(alias="recentEvents", default_factory=list)


# ============================================================================
# Settings Types
# ============================================================================


class ModelInfo(BaseModel):
    """Information about an available model."""

    id: str
    name: str


class ModelsResponse(BaseModel):
    """Available models list."""

    models: list[ModelInfo]
    default: str


class ProviderInfo(BaseModel):
    """Information about an API provider."""

    id: str
    name: str
    base_url: str | None = None
    models: list[ModelInfo]
    default_model: str
    requires_auth: bool = False


class ProvidersResponse(BaseModel):
    """Available providers list."""

    providers: list[ProviderInfo]
    current: str


class Settings(BaseModel):
    """Global settings state."""

    yolo_mode: bool = False
    model: str = ""
    glm_mode: bool = False
    ollama_mode: bool = False
    testing_agent_ratio: int = 1
    playwright_headless: bool = True
    batch_size: int = 3
    api_provider: str = "claude"
    api_base_url: str | None = None
    api_has_auth_token: bool = False
    api_model: str | None = None


class SettingsUpdate(BaseModel):
    """Request schema for updating global settings."""

    yolo_mode: bool | None = None
    model: str | None = None
    testing_agent_ratio: int | None = None
    playwright_headless: bool | None = None
    batch_size: int | None = None
    api_provider: str | None = None
    api_base_url: str | None = None
    api_auth_token: str | None = None
    api_model: str | None = None


class ProjectSettingsUpdate(BaseModel):
    """Request schema for updating project-level settings."""

    default_concurrency: int | None = None


# ============================================================================
# Schedule Types
# ============================================================================


class Schedule(BaseModel):
    """A scheduled agent run."""

    id: int
    project_name: str
    start_time: str
    duration_minutes: int
    days_of_week: int
    enabled: bool
    yolo_mode: bool
    model: str | None = None
    max_concurrency: int
    crash_count: int = 0
    created_at: str


class ScheduleCreate(BaseModel):
    """Request schema for creating a schedule."""

    start_time: str
    duration_minutes: int
    days_of_week: int = 127
    enabled: bool = True
    yolo_mode: bool = False
    model: str | None = None
    max_concurrency: int = 3


class ScheduleUpdate(BaseModel):
    """Request schema for partially updating a schedule."""

    start_time: str | None = None
    duration_minutes: int | None = None
    days_of_week: int | None = None
    enabled: bool | None = None
    yolo_mode: bool | None = None
    model: str | None = None
    max_concurrency: int | None = None


class ScheduleListResponse(BaseModel):
    """Response containing list of schedules."""

    schedules: list[Schedule]


class NextRunResponse(BaseModel):
    """Next scheduled run information."""

    has_schedules: bool
    next_start: str | None = None
    next_end: str | None = None
    is_currently_running: bool = False
    active_schedule_count: int = 0


# ============================================================================
# Setup & Dev Server Types
# ============================================================================


class SetupStatus(BaseModel):
    """System setup status (CLI tools and credentials)."""

    claude_cli: bool
    credentials: bool
    node: bool
    npm: bool


DevServerStatusType = Literal["stopped", "running", "crashed"]


class DevServerStatusResponse(BaseModel):
    """Current dev server status."""

    status: DevServerStatusType
    pid: int | None = None
    url: str | None = None
    command: str | None = None
    started_at: str | None = None


class DevServerConfig(BaseModel):
    """Dev server configuration."""

    detected_type: str | None = None
    detected_command: str | None = None
    custom_command: str | None = None
    effective_command: str | None = None


# ============================================================================
# Spec & Reset Types
# ============================================================================


class SpecFileStatus(BaseModel):
    """Status of the spec file for a project."""

    exists: bool
    status: Literal["complete", "in_progress", "not_started", "error", "unknown"]
    feature_count: int | None = None
    timestamp: str | None = None
    files_written: list[str] = Field(default_factory=list)


class ResetProjectResponse(BaseModel):
    """Response from resetting a project."""

    success: bool
    reset_type: Literal["quick", "full"]
    deleted_files: list[str] = Field(default_factory=list)
    message: str = ""


# ============================================================================
# WebSocket Message Types
# ============================================================================

WSMessageType = Literal[
    "progress", "feature_update", "log", "agent_status",
    "pong", "dev_log", "dev_server_status", "agent_update",
    "orchestrator_update",
]


class WSProgressMessage(BaseModel):
    """WebSocket progress update."""

    type: Literal["progress"] = "progress"
    passing: int
    in_progress: int
    total: int
    percentage: float
    needs_human_input: int | None = None


class WSFeatureUpdateMessage(BaseModel):
    """WebSocket feature status change."""

    type: Literal["feature_update"] = "feature_update"
    feature_id: int
    passes: bool


class WSLogMessage(BaseModel):
    """WebSocket agent log output."""

    model_config = ConfigDict(populate_by_name=True)

    type: Literal["log"] = "log"
    line: str
    timestamp: str
    feature_id: int | None = Field(alias="featureId", default=None)
    agent_index: int | None = Field(alias="agentIndex", default=None)
    agent_name: str | None = Field(alias="agentName", default=None)


class WSAgentStatusMessage(BaseModel):
    """WebSocket agent status change."""

    type: Literal["agent_status"] = "agent_status"
    status: AgentStatusType


class WSAgentUpdateMessage(BaseModel):
    """WebSocket multi-agent status update."""

    model_config = ConfigDict(populate_by_name=True)

    type: Literal["agent_update"] = "agent_update"
    agent_index: int = Field(alias="agentIndex")
    agent_name: str = Field(alias="agentName")
    agent_type: AgentType = Field(alias="agentType", default="coding")
    feature_id: int = Field(alias="featureId")
    feature_ids: list[int] | None = Field(alias="featureIds", default=None)
    feature_name: str = Field(alias="featureName")
    state: AgentState
    thought: str | None = None
    timestamp: str
    synthetic: bool | None = None


class WSOrchestratorUpdateMessage(BaseModel):
    """WebSocket orchestrator state update."""

    model_config = ConfigDict(populate_by_name=True)

    type: Literal["orchestrator_update"] = "orchestrator_update"
    event_type: str = Field(alias="eventType")
    state: OrchestratorState
    message: str
    timestamp: str
    coding_agents: int | None = Field(alias="codingAgents", default=None)
    testing_agents: int | None = Field(alias="testingAgents", default=None)
    max_concurrency: int | None = Field(alias="maxConcurrency", default=None)
    ready_count: int | None = Field(alias="readyCount", default=None)
    blocked_count: int | None = Field(alias="blockedCount", default=None)
    feature_id: int | None = Field(alias="featureId", default=None)
    feature_name: str | None = Field(alias="featureName", default=None)


class WSPongMessage(BaseModel):
    """WebSocket pong (keepalive response)."""

    type: Literal["pong"] = "pong"


class WSDevLogMessage(BaseModel):
    """WebSocket dev server log output."""

    type: Literal["dev_log"] = "dev_log"
    line: str
    timestamp: str


class WSDevServerStatusMessage(BaseModel):
    """WebSocket dev server status change."""

    type: Literal["dev_server_status"] = "dev_server_status"
    status: DevServerStatusType
    url: str | None = None


# Discriminated union of all WebSocket message types
WSMessage = Union[
    WSProgressMessage,
    WSFeatureUpdateMessage,
    WSLogMessage,
    WSAgentStatusMessage,
    WSAgentUpdateMessage,
    WSOrchestratorUpdateMessage,
    WSPongMessage,
    WSDevLogMessage,
    WSDevServerStatusMessage,
]
