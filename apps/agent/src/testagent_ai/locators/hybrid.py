"""
Hybrid element locator module
Combines multiple locator strategies for robust element location
"""

from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass
import logging
import asyncio
from enum import Enum

from testagent_ai.core.models import Selector, SelectorStrategy
from testagent_ai.locators.semantic import SemanticLocator, ElementInfo
from testagent_ai.locators.visual import VisualLocator, VisualMatch

logger = logging.getLogger(__name__)


class LocatorPriority(Enum):
    """Priority order for locator strategies"""
    TEST_ID = 1
    ROLE = 2
    LABEL = 3
    PLACEHOLDER = 4
    TEXT = 5
    CSS = 6
    XPATH = 7
    VISUAL = 8


@dataclass
class LocatorResult:
    """Result of element location attempt"""
    success: bool
    element: Optional[Any] = None  # Playwright ElementHandle
    selector: Optional[Selector] = None
    confidence: float = 0.0
    strategy_used: Optional[SelectorStrategy] = None
    alternatives: List[Selector] = None
    error_message: Optional[str] = None

    def __post_init__(self):
        if self.alternatives is None:
            self.alternatives = []


class HybridLocator:
    """
    Hybrid element locator that combines multiple strategies.

    Strategy priority:
    1. Test ID (data-testid) - most stable
    2. Semantic (role, label) - accessible and stable
    3. Text content - readable but may change
    4. CSS/XPath - brittle, last resort
    5. Visual - fallback when all else fails
    """

    def __init__(
        self,
        page,
        confidence_threshold: float = 0.7,
        enable_visual: bool = True,
    ):
        """
        Initialize the hybrid locator.

        Args:
            page: Playwright Page object
            confidence_threshold: Minimum confidence for matches
            enable_visual: Whether to enable visual location
        """
        self.page = page
        self.confidence_threshold = confidence_threshold
        self.semantic_locator = SemanticLocator(page)
        self.visual_locator = VisualLocator(page) if enable_visual else None
        self._location_history: Dict[str, Selector] = {}

    async def locate(
        self,
        description: str,
        url: Optional[str] = None,
        preferred_strategy: Optional[SelectorStrategy] = None,
    ) -> LocatorResult:
        """
        Locate an element using multiple strategies.

        Args:
            description: Element description or selector
            url: Current page URL (for context)
            preferred_strategy: Strategy to try first

        Returns:
            LocatorResult with element and selector info
        """
        logger.info(f"Locating element: {description}")

        # Check if description looks like a specific selector type
        detected_strategy = self._detect_selector_type(description)

        # Try strategies in priority order
        strategies = self._get_strategy_order(preferred_strategy or detected_strategy)

        for strategy in strategies:
            result = await self._try_strategy(strategy, description)
            if result.success and result.confidence >= self.confidence_threshold:
                logger.info(f"Located element using {strategy.value} strategy")
                return result

        # All strategies failed
        return LocatorResult(
            success=False,
            error_message=f"Failed to locate element: {description}",
        )

    async def locate_with_alternatives(
        self,
        description: str,
    ) -> Tuple[Optional[Any], List[Selector]]:
        """
        Locate element and return all alternative selectors.

        Args:
            description: Element description

        Returns:
            Tuple of (element, list of selectors)
        """
        # Get all candidates from semantic locator
        candidates = await self.semantic_locator.find_all_candidates(description)

        if not candidates:
            return None, []

        # Get the best candidate
        best = candidates[0]
        alternatives = [c.selector for c in candidates[1:]]

        return best.element_handle, [best.selector] + alternatives

    async def _try_strategy(
        self,
        strategy: SelectorStrategy,
        description: str,
    ) -> LocatorResult:
        """Try to locate element using a specific strategy"""

        try:
            if strategy == SelectorStrategy.TEST_ID:
                return await self._try_test_id(description)

            elif strategy == SelectorStrategy.ROLE:
                return await self._try_role(description)

            elif strategy == SelectorStrategy.LABEL:
                return await self._try_label(description)

            elif strategy == SelectorStrategy.PLACEHOLDER:
                return await self._try_placeholder(description)

            elif strategy == SelectorStrategy.TEXT:
                return await self._try_text(description)

            elif strategy == SelectorStrategy.CSS:
                return await self._try_css(description)

            elif strategy == SelectorStrategy.XPATH:
                return await self._try_xpath(description)

            elif strategy == SelectorStrategy.VISUAL:
                return await self._try_visual(description)

            else:
                return LocatorResult(
                    success=False,
                    error_message=f"Unknown strategy: {strategy}",
                )

        except Exception as e:
            logger.debug(f"Strategy {strategy.value} failed: {e}")
            return LocatorResult(
                success=False,
                error_message=str(e),
            )

    async def _try_test_id(self, description: str) -> LocatorResult:
        """Try test ID strategy"""
        # Extract test ID from description or use as-is
        test_id = description.replace("data-testid=", "").strip('"\'')
        result = await self.semantic_locator.locate_by_test_id(test_id)

        if result:
            return LocatorResult(
                success=True,
                element=result.element_handle,
                selector=result.selector,
                confidence=result.confidence,
                strategy_used=SelectorStrategy.TEST_ID,
            )

        return LocatorResult(success=False)

    async def _try_role(self, description: str) -> LocatorResult:
        """Try role-based strategy"""
        role, name = self.semantic_locator._extract_role_and_name(description)

        if not role:
            # Try treating description as role directly
            role = description.lower().strip()
            name = None

        result = await self.semantic_locator.locate_by_role(role, name)

        if result:
            return LocatorResult(
                success=True,
                element=result.element_handle,
                selector=result.selector,
                confidence=result.confidence,
                strategy_used=SelectorStrategy.ROLE,
            )

        return LocatorResult(success=False)

    async def _try_label(self, description: str) -> LocatorResult:
        """Try label-based strategy"""
        result = await self.semantic_locator.locate_by_label(description)

        if result:
            return LocatorResult(
                success=True,
                element=result.element_handle,
                selector=result.selector,
                confidence=result.confidence,
                strategy_used=SelectorStrategy.LABEL,
            )

        return LocatorResult(success=False)

    async def _try_placeholder(self, description: str) -> LocatorResult:
        """Try placeholder strategy"""
        result = await self.semantic_locator.locate_by_placeholder(description)

        if result:
            return LocatorResult(
                success=True,
                element=result.element_handle,
                selector=result.selector,
                confidence=result.confidence,
                strategy_used=SelectorStrategy.PLACEHOLDER,
            )

        return LocatorResult(success=False)

    async def _try_text(self, description: str) -> LocatorResult:
        """Try text-based strategy"""
        result = await self.semantic_locator.locate_by_text(description)

        if result:
            return LocatorResult(
                success=True,
                element=result.element_handle,
                selector=result.selector,
                confidence=result.confidence,
                strategy_used=SelectorStrategy.TEXT,
            )

        return LocatorResult(success=False)

    async def _try_css(self, description: str) -> LocatorResult:
        """Try CSS selector strategy"""
        try:
            locator = self.page.locator(description)
            count = await locator.count()

            if count > 0:
                element = locator.first
                await element.wait_for(state="attached", timeout=5000)

                selector = Selector(
                    name="css_selector",
                    strategy=SelectorStrategy.CSS,
                    value=description,
                    confidence=0.7,
                )

                return LocatorResult(
                    success=True,
                    element=element,
                    selector=selector,
                    confidence=0.7,
                    strategy_used=SelectorStrategy.CSS,
                )

        except Exception as e:
            logger.debug(f"CSS selector failed: {e}")

        return LocatorResult(success=False)

    async def _try_xpath(self, description: str) -> LocatorResult:
        """Try XPath strategy"""
        try:
            xpath = description
            if not xpath.startswith("//") and not xpath.startswith(".//"):
                xpath = f"//{xpath}"

            locator = self.page.locator(f"xpath={xpath}")
            count = await locator.count()

            if count > 0:
                element = locator.first
                await element.wait_for(state="attached", timeout=5000)

                selector = Selector(
                    name="xpath_selector",
                    strategy=SelectorStrategy.XPATH,
                    value=xpath,
                    confidence=0.6,
                )

                return LocatorResult(
                    success=True,
                    element=element,
                    selector=selector,
                    confidence=0.6,
                    strategy_used=SelectorStrategy.XPATH,
                )

        except Exception as e:
            logger.debug(f"XPath selector failed: {e}")

        return LocatorResult(success=False)

    async def _try_visual(self, description: str) -> LocatorResult:
        """Try visual location strategy"""
        if not self.visual_locator:
            return LocatorResult(success=False, error_message="Visual locator not enabled")

        # Try OCR text detection
        matches = await self.visual_locator.locate_by_text_ocr(description)

        if matches:
            best_match = max(matches, key=lambda m: m.confidence)
            element = await self.visual_locator.find_element_at_coordinates(
                best_match.x + best_match.width / 2,
                best_match.y + best_match.height / 2,
            )

            if element:
                selector = Selector(
                    name="visual_selector",
                    strategy=SelectorStrategy.VISUAL,
                    value=f"visual:{description}",
                    confidence=best_match.confidence,
                )

                return LocatorResult(
                    success=True,
                    element=element,
                    selector=selector,
                    confidence=best_match.confidence,
                    strategy_used=SelectorStrategy.VISUAL,
                )

        return LocatorResult(success=False)

    def _detect_selector_type(self, description: str) -> Optional[SelectorStrategy]:
        """Detect the type of selector from description format"""
        description = description.strip()

        # XPath patterns
        if description.startswith("//") or description.startswith(".//"):
            return SelectorStrategy.XPATH

        # CSS ID pattern
        if description.startswith("#"):
            return SelectorStrategy.CSS

        # Test ID pattern
        if "data-testid=" in description.lower() or "[data-testid" in description:
            return SelectorStrategy.TEST_ID

        # CSS class pattern
        if description.startswith(".") or "[" in description:
            return SelectorStrategy.CSS

        return None

    def _get_strategy_order(
        self,
        preferred: Optional[SelectorStrategy] = None,
    ) -> List[SelectorStrategy]:
        """Get the order of strategies to try"""
        default_order = [
            SelectorStrategy.TEST_ID,
            SelectorStrategy.ROLE,
            SelectorStrategy.LABEL,
            SelectorStrategy.PLACEHOLDER,
            SelectorStrategy.TEXT,
            SelectorStrategy.CSS,
            SelectorStrategy.XPATH,
            SelectorStrategy.VISUAL,
        ]

        if preferred and preferred in default_order:
            # Move preferred strategy to front
            order = [preferred]
            order.extend([s for s in default_order if s != preferred])
            return order

        return default_order

    def record_successful_location(
        self,
        element_id: str,
        selector: Selector,
    ) -> None:
        """Record a successful location for future reference"""
        self._location_history[element_id] = selector

    def get_historical_selector(
        self,
        element_id: str,
    ) -> Optional[Selector]:
        """Get a previously successful selector"""
        return self._location_history.get(element_id)
