"""Tests API router."""

from typing import List, Optional
from datetime import datetime
import uuid
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from testagent_ai.generators.playwright_gen import PlaywrightGenerator
from testagent_ai.ai.llm import LLMClient

router = APIRouter()

# Store for tests
tests_store: dict = {}


class TestGenerateRequest(BaseModel):
    """Request to generate test from natural language."""
    description: str
    url: Optional[str] = None
    framework: str = "playwright"  # playwright, selenium, cypress
    options: Optional[dict] = None


class TestResponse(BaseModel):
    """Generated test response."""
    id: str
    description: str
    framework: str
    code: str
    status: str = "generated"
    created_at: datetime


class TestList(BaseModel):
    """List of tests."""
    tests: List[TestResponse]
    total: int


@router.post("/generate", response_model=TestResponse)
async def generate_test(
    request: TestGenerateRequest,
    background_tasks: BackgroundTasks
):
    """Generate test from natural language description."""
    test_id = str(uuid.uuid4())

    # Initialize LLM client
    llm = LLMClient()

    # Generate test code
    if request.framework == "playwright":
        generator = PlaywrightGenerator(llm)
        code = await generator.generate(
            description=request.description,
            url=request.url
        )
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported framework: {request.framework}"
        )

    # Create test record
    test = TestResponse(
        id=test_id,
        description=request.description,
        framework=request.framework,
        code=code,
        created_at=datetime.utcnow()
    )

    tests_store[test_id] = test
    return test


@router.get("/", response_model=TestList)
async def list_tests(
    framework: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
):
    """List all tests."""
    tests = list(tests_store.values())

    if framework:
        tests = [t for t in tests if t.framework == framework]
    if status:
        tests = [t for t in tests if t.status == status]

    return TestList(
        tests=tests[offset:offset + limit],
        total=len(tests)
    )


@router.get("/{test_id}", response_model=TestResponse)
async def get_test(test_id: str):
    """Get test by ID."""
    if test_id not in tests_store:
        raise HTTPException(status_code=404, detail="Test not found")
    return tests_store[test_id]


@router.delete("/{test_id}")
async def delete_test(test_id: str):
    """Delete a test."""
    if test_id not in tests_store:
        raise HTTPException(status_code=404, detail="Test not found")
    del tests_store[test_id]
    return {"message": "Test deleted"}


@router.put("/{test_id}", response_model=TestResponse)
async def update_test(test_id: str, code: str):
    """Update test code."""
    if test_id not in tests_store:
        raise HTTPException(status_code=404, detail="Test not found")

    test = tests_store[test_id]
    test.code = code
    test.status = "modified"
    return test
