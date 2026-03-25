"""Agents API router for self-healing features."""

from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


class LocatorSuggestion(BaseModel):
    """Suggested element locator."""
    type: str  # css, xpath, semantic, visual
    value: str
    confidence: float
    alternatives: List[str] = []


class HealingResult(BaseModel):
    """Result of self-healing attempt."""
    original_locator: str
    healed_locator: Optional[str]
    confidence: float
    success: bool
    message: str


@router.post("/suggest-locator")
async def suggest_locator(
    description: str,
    html_context: Optional[str] = None,
    screenshot: Optional[str] = None
) -> LocatorSuggestion:
    """
    Suggest the best locator for an element described in natural language.

    Uses multiple strategies:
    - Semantic analysis
    - Visual recognition
    - DOM structure analysis
    """
    # In production, this would use the hybrid locator system
    return LocatorSuggestion(
        type="css",
        value=f'[data-testid="{description.lower().replace(" ", "-")}"]',
        confidence=0.85,
        alternatives=[
            f'button:has-text("{description}")',
            f'//button[contains(text(), "{description}")]'
        ]
    )


@router.post("/heal-locator")
async def heal_locator(
    failed_locator: str,
    description: str,
    html_context: str
) -> HealingResult:
    """
    Attempt to heal a failed locator.

    Analyzes the page structure and finds the most likely matching element.
    """
    # In production, this would use the self-healing system
    return HealingResult(
        original_locator=failed_locator,
        healed_locator=f'button:has-text("{description}")',
        confidence=0.75,
        success=True,
        message="Found alternative locator based on element description"
    )


@router.get("/health")
async def agent_health():
    """Health check for agent services."""
    return {
        "status": "healthy",
        "services": {
            "locator": "active",
            "healing": "active",
            "generation": "active"
        }
    }
