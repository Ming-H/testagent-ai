"""
Self-healing module initialization
"""

from testagent_ai.selfhealing.detector import (
    ChangeDetector,
    ChangeInfo,
    ElementSnapshot,
    PageSnapshot,
)
from testagent_ai.selfhealing.fixer import (
    SelfHealingFixer,
    HealingResult,
)
from testagent_ai.selfhealing.confidence import (
    ConfidenceEvaluator,
    ConfidenceFactors,
)

__all__ = [
    "ChangeDetector",
    "ChangeInfo",
    "ElementSnapshot",
    "PageSnapshot",
    "SelfHealingFixer",
    "HealingResult",
    "ConfidenceEvaluator",
    "ConfidenceFactors",
]


class SelfHealingEngine:
    """
    Unified self-healing engine that combines detection, fixing, and confidence.
    """

    def __init__(
        self,
        page,
        llm_client=None,
        auto_apply: bool = False,
        confidence_threshold: float = 0.7,
    ):
        """
        Initialize the self-healing engine.

        Args:
            page: Playwright Page object
            llm_client: Optional LLM client for intelligent healing
            auto_apply: Whether to automatically apply fixes
            confidence_threshold: Minimum confidence to auto-apply
        """
        from testagent_ai.locators import HybridLocator

        self.page = page
        self.locator = HybridLocator(page)
        self.detector = ChangeDetector(page)
        self.fixer = SelfHealingFixer(
            page,
            locator=self.locator,
            llm_client=llm_client,
            auto_apply=auto_apply,
            confidence_threshold=confidence_threshold,
        )
        self.confidence_evaluator = ConfidenceEvaluator()
        self.auto_apply = auto_apply
        self.confidence_threshold = confidence_threshold

    async def heal_selector(
        self,
        failed_selector: Selector,
        element_description: Optional[str] = None,
        previous_context: Optional[Dict] = None,
    ) -> HealingResult:
        """
        Attempt to heal a failed selector.

        Args:
            failed_selector: The selector that failed
            element_description: Description of the target element
            previous_context: Context from previous successful locations

        Returns:
            HealingResult with healing outcome
        """
        return await self.fixer.analyze_and_heal(
            failed_selector=failed_selector,
            element_description=element_description,
            previous_context=previous_context,
        )

    async def validate_healing(
        self,
        healed_selector: Selector,
        expected_behavior: Optional[str] = None,
    ) -> bool:
        """
        Validate that a healed selector works correctly.

        Args:
            healed_selector: The healed selector to validate
            expected_behavior: Optional expected behavior to verify

        Returns:
            True if validation passes
        """
        try:
            # Try to locate element with healed selector
            result = await self.locator.locate(
                healed_selector.value,
                preferred_strategy=healed_selector.strategy,
            )

            if not result.success:
                return False

            # TODO: Add behavior validation if specified

            return True

        except Exception as e:
            logger.error(f"Healing validation failed: {e}")
            return False

    def record_healing_outcome(
        self,
        selector: Selector,
        success: bool,
    ) -> None:
        """Record the outcome of a healing attempt for learning"""
        self.confidence_evaluator.record_success(selector, success)

    def get_statistics(self) -> Dict[str, Any]:
        """Get statistics about healing attempts"""
        history = self.fixer.get_healing_history()

        if not history:
            return {
                "total_attempts": 0,
                "successful_heals": 0,
                "auto_applied": 0,
                "success_rate": 0.0,
            }

        successful = sum(1 for h in history if h.healed_selector is not None)
        auto_applied = sum(1 for h in history if h.auto_applied)

        return {
            "total_attempts": len(history),
            "successful_heals": successful,
            "auto_applied": auto_applied,
            "success_rate": successful / len(history) if history else 0.0,
        }


# Import Dict for type hints
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)
