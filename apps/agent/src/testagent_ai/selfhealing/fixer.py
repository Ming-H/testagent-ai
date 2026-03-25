"""
Self-healing fixer module
Automatically repairs broken selectors when elements change
"""

from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass
import logging
import asyncio

from testagent_ai.core.models import Selector, SelectorStrategy, SelfHealingRecord
from testagent_ai.selfhealing.detector import ChangeDetector, ChangeInfo, ElementSnapshot
from testagent_ai.locators.hybrid import HybridLocator
from testagent_ai.ai.llm import LLMClient
from testagent_ai.ai.prompts import PromptTemplates

logger = logging.getLogger(__name__)


@dataclass
class HealingResult:
    """Result of a self-healing attempt"""
    success: bool
    original_selector: Selector
    healed_selector: Optional[Selector]
    confidence: float
    alternatives: List[Selector]
    reasoning: str
    auto_applied: bool = False
    record: Optional[SelfHealingRecord] = None


class SelfHealingFixer:
    """
    Automatically repairs broken selectors when UI changes occur.
    Uses multiple strategies to find alternative selectors.
    """

    def __init__(
        self,
        page,
        locator: Optional[HybridLocator] = None,
        llm_client: Optional[LLMClient] = None,
        auto_apply: bool = False,
        confidence_threshold: float = 0.7,
    ):
        """
        Initialize the self-healing fixer.

        Args:
            page: Playwright Page object
            locator: HybridLocator instance
            llm_client: LLM client for intelligent healing
            auto_apply: Whether to automatically apply fixes
            confidence_threshold: Minimum confidence to auto-apply
        """
        self.page = page
        self.locator = locator or HybridLocator(page)
        self.llm = llm_client
        self.auto_apply = auto_apply
        self.confidence_threshold = confidence_threshold
        self._healing_history: List[SelfHealingRecord] = []

    async def analyze_and_heal(
        self,
        failed_selector: Selector,
        element_description: Optional[str] = None,
        page_html: Optional[str] = None,
        previous_context: Optional[Dict[str, Any]] = None,
    ) -> HealingResult:
        """
        Analyze a failed selector and attempt to find alternatives.

        Args:
            failed_selector: The selector that failed
            element_description: Description of the target element
            page_html: Current page HTML (optional, will be fetched if not provided)
            previous_context: Context from previous successful locations

        Returns:
            HealingResult with healing outcome
        """
        logger.info(f"Analyzing failed selector: {failed_selector.value}")

        # Get page HTML if not provided
        if not page_html:
            page_html = await self.page.content()

        # Try multiple healing strategies
        candidates = []

        # Strategy 1: Similar element search
        similar = await self._find_similar_elements(failed_selector, element_description)
        candidates.extend(similar)

        # Strategy 2: Neighbor-based location
        if previous_context:
            neighbor_based = await self._find_by_neighbors(failed_selector, previous_context)
            candidates.extend(neighbor_based)

        # Strategy 3: LLM-based analysis
        if self.llm:
            llm_suggestions = await self._llm_healing_analysis(
                failed_selector,
                element_description,
                page_html,
                previous_context,
            )
            candidates.extend(llm_suggestions)

        # Strategy 4: Visual fallback
        if element_description:
            visual = await self._find_by_visual_similarity(element_description)
            candidates.extend(visual)

        # Deduplicate and rank candidates
        ranked = self._rank_candidates(candidates, failed_selector)

        if not ranked:
            return HealingResult(
                success=False,
                original_selector=failed_selector,
                healed_selector=None,
                confidence=0.0,
                alternatives=[],
                reasoning="No suitable alternative selectors found",
            )

        best = ranked[0]
        should_auto_apply = (
            self.auto_apply and
            best.confidence >= self.confidence_threshold
        )

        # Create healing record
        record = SelfHealingRecord(
            testcase_id="",  # Will be set by caller
            original_selector=failed_selector,
            healed_selector=best if should_auto_apply else None,
            confidence=best.confidence,
            approved=should_auto_apply,
            auto_applied=should_auto_apply,
        )
        self._healing_history.append(record)

        return HealingResult(
            success=True,
            original_selector=failed_selector,
            healed_selector=best if should_auto_apply else None,
            confidence=best.confidence,
            alternatives=ranked[1:5],  # Top 4 alternatives
            reasoning=f"Found {len(ranked)} candidate selectors using multiple strategies",
            auto_applied=should_auto_apply,
            record=record,
        )

    async def _find_similar_elements(
        self,
        failed_selector: Selector,
        description: Optional[str],
    ) -> List[Selector]:
        """Find elements similar to the failed selector target"""
        candidates = []

        # Extract key attributes from selector value
        selector_value = failed_selector.value

        # Try text-based search if description available
        if description:
            result = await self.locator.locate(description)
            if result.success and result.selector:
                candidates.append(result.selector)

        # Try fuzzy CSS matching
        if failed_selector.strategy == SelectorStrategy.CSS:
            # Try variations of the selector
            variations = self._generate_selector_variations(selector_value)
            for var in variations:
                try:
                    locator = self.page.locator(var)
                    if await locator.count() > 0:
                        candidates.append(Selector(
                            name=f"variation_{len(candidates)}",
                            strategy=SelectorStrategy.CSS,
                            value=var,
                            confidence=0.7,
                        ))
                except Exception:
                    continue

        return candidates

    async def _find_by_neighbors(
        self,
        failed_selector: Selector,
        context: Dict[str, Any],
    ) -> List[Selector]:
        """Find element using neighboring elements as anchors"""
        candidates = []

        # Get neighbor selectors from context
        neighbors = context.get("neighbors", {})
        relative_position = context.get("relative_position")

        for neighbor_type, neighbor_selector in neighbors.items():
            try:
                # Find the neighbor element
                neighbor_locator = self.page.locator(neighbor_selector.value)
                if await neighbor_locator.count() == 0:
                    continue

                neighbor = neighbor_locator.first

                # Find target relative to neighbor
                if relative_position == "next_sibling":
                    target = await neighbor.evaluate_handle(
                        "el => el.nextElementSibling"
                    )
                elif relative_position == "prev_sibling":
                    target = await neighbor.evaluate_handle(
                        "el => el.previousElementSibling"
                    )
                elif relative_position == "parent":
                    target = await neighbor.evaluate_handle(
                        "el => el.parentElement"
                    )
                elif relative_position == "child":
                    target = await neighbor.evaluate_handle(
                        "el => el.firstElementChild"
                    )
                else:
                    continue

                # Generate selector for found element
                if target:
                    new_selector = await self._generate_selector_for_element(target)
                    if new_selector:
                        new_selector.confidence = 0.75
                        candidates.append(new_selector)

            except Exception as e:
                logger.debug(f"Neighbor-based search failed: {e}")
                continue

        return candidates

    async def _llm_healing_analysis(
        self,
        failed_selector: Selector,
        description: Optional[str],
        page_html: str,
        context: Optional[Dict[str, Any]],
    ) -> List[Selector]:
        """Use LLM to analyze page and suggest alternative selectors"""
        if not self.llm:
            return []

        try:
            prompt = PromptTemplates.format_self_healing(
                original_selector=failed_selector.value,
                original_strategy=failed_selector.strategy.value,
                element_description=description or "Unknown element",
                page_html=page_html[:5000],  # Truncate for token limit
                previous_context=str(context) if context else None,
            )

            response = await self.llm.generate_json(
                prompt=prompt,
                system_prompt=PromptTemplates.SYSTEM_SELF_HEALING,
                temperature=0.1,
            )

            candidates = []
            if response.get("can_heal") and "suggested_selectors" in response:
                for i, suggestion in enumerate(response["suggested_selectors"]):
                    strategy = SelectorStrategy(suggestion.get("strategy", "css"))
                    candidates.append(Selector(
                        name=f"llm_suggestion_{i}",
                        strategy=strategy,
                        value=suggestion.get("value", ""),
                        confidence=suggestion.get("confidence", 0.7),
                        description=suggestion.get("reasoning"),
                    ))

            return candidates

        except Exception as e:
            logger.error(f"LLM healing analysis failed: {e}")
            return []

    async def _find_by_visual_similarity(
        self,
        description: str,
    ) -> List[Selector]:
        """Find element using visual similarity"""
        candidates = []

        if not self.locator.visual_locator:
            return candidates

        try:
            # Use OCR to find text matching description
            matches = await self.locator.visual_locator.locate_by_text_ocr(description)

            for match in matches[:3]:  # Top 3 matches
                # Get element at location
                element = await self.locator.visual_locator.find_element_at_coordinates(
                    match.x + match.width / 2,
                    match.y + match.height / 2,
                )

                if element:
                    # Generate selector for found element
                    selector = Selector(
                        name="visual_match",
                        strategy=SelectorStrategy.VISUAL,
                        value=f"visual:{match.x},{match.y},{match.width},{match.height}",
                        confidence=match.confidence * 0.8,  # Reduce confidence for visual
                    )
                    candidates.append(selector)

        except Exception as e:
            logger.debug(f"Visual similarity search failed: {e}")

        return candidates

    def _generate_selector_variations(self, selector: str) -> List[str]:
        """Generate variations of a CSS selector"""
        variations = []

        # Remove specific indices
        if ":nth-child" in selector:
            variations.append(selector.split(":nth-child")[0])

        # Remove last class
        if "." in selector and not selector.startswith("."):
            parts = selector.rsplit(".", 1)
            variations.append(parts[0])

        # Try parent selector
        if " > " in selector:
            parts = selector.split(" > ")
            if len(parts) > 2:
                variations.append(" > ".join(parts[:-1]))

        # Try tag only
        tag = selector.split(".")[0].split("#")[0].split("[")[0]
        if tag and tag != selector:
            variations.append(tag)

        return variations

    async def _generate_selector_for_element(self, element) -> Optional[Selector]:
        """Generate a selector for an element handle"""
        try:
            # Try to get role
            role = await element.evaluate("el => el.getAttribute('role') || el.tagName.toLowerCase()")
            text = await element.evaluate("el => el.textContent?.trim().substring(0, 50)")

            if role and text:
                return Selector(
                    name="generated",
                    strategy=SelectorStrategy.TEXT,
                    value=text,
                    confidence=0.7,
                )

            # Fallback to CSS path
            css_path = await element.evaluate("""
                (el) => {
                    const path = [];
                    let current = el;
                    while (current && current !== document.body) {
                        let selector = current.tagName.toLowerCase();
                        if (current.id) {
                            selector = `#${current.id}`;
                            path.unshift(selector);
                            break;
                        }
                        if (current.className) {
                            const classes = current.className.split(' ').filter(c => c);
                            if (classes.length > 0) {
                                selector += `.${classes[0]}`;
                            }
                        }
                        path.unshift(selector);
                        current = current.parentElement;
                    }
                    return path.join(' > ');
                }
            """)

            if css_path:
                return Selector(
                    name="generated_css",
                    strategy=SelectorStrategy.CSS,
                    value=css_path,
                    confidence=0.6,
                )

        except Exception as e:
            logger.debug(f"Failed to generate selector: {e}")

        return None

    def _rank_candidates(
        self,
        candidates: List[Selector],
        original: Selector,
    ) -> List[Selector]:
        """Rank candidate selectors by likelihood of being correct"""
        # Remove duplicates
        seen = set()
        unique = []
        for c in candidates:
            key = (c.strategy, c.value)
            if key not in seen:
                seen.add(key)
                unique.append(c)

        # Sort by confidence
        unique.sort(key=lambda s: s.confidence, reverse=True)

        return unique

    def get_healing_history(self) -> List[SelfHealingRecord]:
        """Get history of healing attempts"""
        return self._healing_history

    def clear_history(self) -> None:
        """Clear healing history"""
        self._healing_history.clear()
