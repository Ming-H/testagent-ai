"""
Core data models for TestAgent AI
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SelectorStrategy(str, Enum):
    """Element selector strategies"""
    ROLE = "role"
    TEXT = "text"
    CSS = "css"
    XPATH = "xpath"
    TEST_ID = "testid"
    LABEL = "label"
    PLACEHOLDER = "placeholder"
    VISUAL = "visual"


class TestStatus(str, Enum):
    """Test execution status"""
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    TIMEOUT = "timeout"


class Selector(BaseModel):
    """Element selector model"""
    id: str = Field(default_factory=lambda: f"sel_{datetime.now().strftime('%Y%m%d%H%M%S')}")
    name: str
    strategy: SelectorStrategy
    value: str
    alternatives: Optional[List["Selector"]] = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class TestStep(BaseModel):
    """Single test step model"""
    id: str = Field(default_factory=lambda: f"step_{datetime.now().strftime('%Y%m%d%H%M%S%f')}")
    name: str
    description: Optional[str] = None
    action: str  # click, fill, navigate, assert, wait, etc.
    selector: Optional[Selector] = None
    value: Optional[str] = None
    expected: Optional[str] = None
    order: int = 0


class TestCaseMetadata(BaseModel):
    """Test case metadata"""
    estimated_duration: Optional[int] = None  # in seconds
    complexity: str = Field(default="medium")  # low, medium, high
    tags: List[str] = Field(default_factory=list)
    author: Optional[str] = None
    version: str = Field(default="1.0.0")


class TestCase(BaseModel):
    """Test case model"""
    id: str = Field(default_factory=lambda: f"tc_{datetime.now().strftime('%Y%m%d%H%M%S')}")
    name: str
    description: str
    url: Optional[str] = None
    steps: List[TestStep] = Field(default_factory=list)
    selectors: List[Selector] = Field(default_factory=list)
    code: Optional[str] = None  # Generated Playwright code
    metadata: TestCaseMetadata = Field(default_factory=TestCaseMetadata)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class ExecutionConfig(BaseModel):
    """Test execution configuration"""
    browser: str = Field(default="chromium")
    viewport_width: int = Field(default=1280)
    viewport_height: int = Field(default=720)
    record_video: bool = Field(default=False)
    screenshot_on_failure: bool = Field(default=True)
    trace: bool = Field(default=True)
    retry_count: int = Field(default=2)
    timeout: int = Field(default=30000)
    headless: bool = Field(default=True)


class ErrorInfo(BaseModel):
    """Error information model"""
    message: str
    stack_trace: Optional[str] = None
    screenshot: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)


class ExecutionStepResult(BaseModel):
    """Execution result for a single step"""
    step_id: str
    name: str
    status: TestStatus
    duration: int = 0  # in milliseconds
    error: Optional[ErrorInfo] = None
    screenshot: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class ExecutionResult(BaseModel):
    """Test execution result"""
    execution_id: str = Field(
        default_factory=lambda: f"exec_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    )
    testcase_id: str
    status: TestStatus = TestStatus.PENDING
    config: ExecutionConfig = Field(default_factory=ExecutionConfig)
    step_results: List[ExecutionStepResult] = Field(default_factory=list)
    duration: int = 0  # total duration in milliseconds
    video_url: Optional[str] = None
    trace_url: Optional[str] = None
    har_url: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class SelfHealingRecord(BaseModel):
    """Self-healing attempt record"""
    id: str = Field(
        default_factory=lambda: f"heal_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    )
    testcase_id: str
    original_selector: Selector
    healed_selector: Optional[Selector] = None
    confidence: float = 0.0
    approved: bool = False
    auto_applied: bool = False
    page_snapshot: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)


# Update forward references
Selector.model_rebuild()
