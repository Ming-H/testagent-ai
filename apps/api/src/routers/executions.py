"""Executions API router."""

from typing import List, Optional
from datetime import datetime
import uuid
import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

router = APIRouter()

# Store for executions
executions_store: dict = {}


class ExecutionCreate(BaseModel):
    """Request to execute a test."""
    test_id: str
    browser: str = "chromium"  # chromium, firefox, webkit
    headless: bool = True
    options: Optional[dict] = None


class ExecutionStep(BaseModel):
    """A single step in execution."""
    step: int
    action: str
    selector: Optional[str] = None
    value: Optional[str] = None
    status: str  # success, failed, skipped
    screenshot: Optional[str] = None
    error: Optional[str] = None
    duration_ms: int = 0


class ExecutionResponse(BaseModel):
    """Execution result."""
    id: str
    test_id: str
    status: str  # pending, running, passed, failed
    browser: str
    steps: List[ExecutionStep] = []
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class ExecutionList(BaseModel):
    """List of executions."""
    executions: List[ExecutionResponse]
    total: int


async def run_test_execution(execution_id: str, test_id: str, browser: str, headless: bool):
    """Background task to run test execution."""
    execution = executions_store[execution_id]

    try:
        execution["status"] = "running"
        execution["started_at"] = datetime.utcnow()

        # Simulate test execution
        # In production, this would use Playwright to run the actual test
        await asyncio.sleep(2)  # Simulate execution time

        # Mock execution steps
        execution["steps"] = [
            ExecutionStep(
                step=1,
                action="navigate",
                selector=None,
                value="https://example.com",
                status="success",
                duration_ms=500
            ),
            ExecutionStep(
                step=2,
                action="waitForSelector",
                selector="h1",
                value=None,
                status="success",
                duration_ms=200
            ),
            ExecutionStep(
                step=3,
                action="click",
                selector="button.submit",
                value=None,
                status="success",
                duration_ms=100
            )
        ]

        execution["status"] = "passed"
        execution["completed_at"] = datetime.utcnow()

    except Exception as e:
        execution["status"] = "failed"
        execution["error"] = str(e)
        execution["completed_at"] = datetime.utcnow()


@router.post("/", response_model=ExecutionResponse)
async def create_execution(
    request: ExecutionCreate,
    background_tasks: BackgroundTasks
):
    """Start a test execution."""
    execution_id = str(uuid.uuid4())

    execution = {
        "id": execution_id,
        "test_id": request.test_id,
        "status": "pending",
        "browser": request.browser,
        "steps": [],
        "error": None,
        "started_at": None,
        "completed_at": None,
        "created_at": datetime.utcnow()
    }

    executions_store[execution_id] = execution

    # Start background execution
    background_tasks.add_task(
        run_test_execution,
        execution_id,
        request.test_id,
        request.browser,
        request.headless
    )

    return ExecutionResponse(**execution)


@router.get("/", response_model=ExecutionList)
async def list_executions(
    test_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
):
    """List executions."""
    executions = list(executions_store.values())

    if test_id:
        executions = [e for e in executions if e["test_id"] == test_id]
    if status:
        executions = [e for e in executions if e["status"] == status]

    return ExecutionList(
        executions=[ExecutionResponse(**e) for e in executions[offset:offset + limit]],
        total=len(executions)
    )


@router.get("/{execution_id}", response_model=ExecutionResponse)
async def get_execution(execution_id: str):
    """Get execution by ID."""
    if execution_id not in executions_store:
        raise HTTPException(status_code=404, detail="Execution not found")
    return ExecutionResponse(**executions_store[execution_id])


@router.post("/{execution_id}/cancel")
async def cancel_execution(execution_id: str):
    """Cancel a running execution."""
    if execution_id not in executions_store:
        raise HTTPException(status_code=404, detail="Execution not found")

    execution = executions_store[execution_id]
    if execution["status"] not in ["pending", "running"]:
        raise HTTPException(status_code=400, detail="Cannot cancel completed execution")

    execution["status"] = "cancelled"
    execution["completed_at"] = datetime.utcnow()
    return {"message": "Execution cancelled"}
