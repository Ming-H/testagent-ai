"""
Confidence evaluation module for self-healing
Evaluates and scores the confidence of healing suggestions
"""

from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import logging
import re

from testagent_ai.core.models import Selector, SelectorStrategy

logger = logging.getLogger(__name__)


@dataclass
class ConfidenceFactors:
    """Factors that contribute to confidence score"""
    selector_stability: float  # How stable the selector type is
    match_quality: float  # Quality of element match
    context_similarity: float  # Similarity to original context
    visual_similarity: float  # Visual similarity if applicable
    historical_success: float  # Success rate in history
    llm_confidence: float  # LLM confidence if applicable

    def to_dict(self) -> Dict[str, float]:
        return {
            "selector_stability": self.selector_stability,
            "match_quality": self.match_quality,
            "context_similarity": self.context_similarity,
            "visual_similarity": self.visual_similarity,
            "historical_success": self.historical_success,
            "llm_confidence": self.llm_confidence,
        }


class ConfidenceEvaluator:
    """
    Evaluates confidence scores for self-healing suggestions.
    Combines multiple factors into a single confidence score.
    """

    # Strategy stability weights (higher = more stable)
    STRATEGY_STABILITY = {
        SelectorStrategy.TEST_ID: 1.0,
        SelectorStrategy.ROLE: 0.95,
        SelectorStrategy.LABEL: 0.9,
        SelectorStrategy.PLACEHOLDER: 0.85,
        SelectorStrategy.TEXT: 0.75,
        SelectorStrategy.CSS: 0.6,
        SelectorStrategy.XPATH: 0.5,
        SelectorStrategy.VISUAL: 0.4,
    }

    # Weights for combining confidence factors
    FACTOR_WEIGHTS = {
        "selector_stability": 0.25,
        "match_quality": 0.20,
        "context_similarity": 0.20,
        "visual_similarity": 0.15,
        "historical_success": 0.10,
        "llm_confidence": 0.10,
    }

    def __init__(self, historical_data: Optional[Dict[str, Any]] = None):
        """
        Initialize the confidence evaluator.

        Args:
            historical_data: Historical healing success data
        """
        self.historical_data = historical_data or {}
        self._success_history: Dict[str, List[bool]] = {}

    def evaluate(
        self,
        selector: Selector,
        original_selector: Optional[Selector] = None,
        element_info: Optional[Dict[str, Any]] = None,
        llm_confidence: Optional[float] = None,
        visual_similarity: Optional[float] = None,
    ) -> Tuple[float, ConfidenceFactors]:
        """
        Evaluate confidence for a healing suggestion.

        Args:
            selector: The suggested selector
            original_selector: The original failed selector
            element_info: Information about the matched element
            llm_confidence: Confidence from LLM analysis
            visual_similarity: Visual similarity score

        Returns:
            Tuple of (overall_confidence, confidence_factors)
        """
        factors = ConfidenceFactors(
            selector_stability=self._evaluate_selector_stability(selector),
            match_quality=self._evaluate_match_quality(element_info),
            context_similarity=self._evaluate_context_similarity(
                selector, original_selector, element_info
            ),
            visual_similarity=visual_similarity or 0.5,
            historical_success=self._evaluate_historical_success(selector),
            llm_confidence=llm_confidence or 0.5,
        )

        # Calculate weighted average
        overall = self._calculate_weighted_confidence(factors)

        return overall, factors

    def _evaluate_selector_stability(self, selector: Selector) -> float:
        """Evaluate the stability of a selector strategy"""
        base_stability = self.STRATEGY_STABILITY.get(selector.strategy, 0.5)

        # Adjust based on selector characteristics
        adjustments = 0.0

        # Penalize very long selectors
        if len(selector.value) > 100:
            adjustments -= 0.1

        # Reward selectors with IDs
        if selector.strategy == SelectorStrategy.CSS and "#" in selector.value:
            adjustments += 0.1

        # Penalize selectors with indices
        if ":nth-child" in selector.value or ":nth-of-type" in selector.value:
            adjustments -= 0.15

        # Reward semantic selectors
        if selector.strategy in [SelectorStrategy.ROLE, SelectorStrategy.LABEL]:
            adjustments += 0.05

        return min(1.0, max(0.0, base_stability + adjustments))

    def _evaluate_match_quality(
        self,
        element_info: Optional[Dict[str, Any]],
    ) -> float:
        """Evaluate the quality of the element match"""
        if not element_info:
            return 0.5

        score = 0.5

        # Element is visible
        if element_info.get("visible"):
            score += 0.15

        # Element is enabled
        if element_info.get("enabled"):
            score += 0.1

        # Element has expected tag type
        if element_info.get("expected_tag") == element_info.get("actual_tag"):
            score += 0.1

        # Element has expected text
        if element_info.get("expected_text"):
            actual_text = element_info.get("actual_text", "")
            expected = element_info["expected_text"].lower()
            if expected in actual_text.lower():
                score += 0.15

        return min(1.0, score)

    def _evaluate_context_similarity(
        self,
        selector: Selector,
        original: Optional[Selector],
        element_info: Optional[Dict[str, Any]],
    ) -> float:
        """Evaluate similarity to original context"""
        if not original or not element_info:
            return 0.5

        score = 0.5

        # Same parent element
        if element_info.get("same_parent"):
            score += 0.2

        # Same sibling structure
        if element_info.get("same_sibling_count"):
            score += 0.1

        # Similar position on page
        if element_info.get("position_similarity"):
            score += element_info["position_similarity"] * 0.2

        # Similar attributes
        if element_info.get("attribute_similarity"):
            score += element_info["attribute_similarity"] * 0.1

        return min(1.0, score)

    def _evaluate_historical_success(self, selector: Selector) -> float:
        """Evaluate based on historical success rate"""
        key = f"{selector.strategy.value}:{selector.value[:50]}"

        if key in self._success_history:
            history = self._success_history[key]
            if history:
                return sum(history) / len(history)

        # Check global historical data
        strategy_key = selector.strategy.value
        if strategy_key in self.historical_data:
            return self.historical_data[strategy_key]

        return 0.5  # Default if no history

    def _calculate_weighted_confidence(self, factors: ConfidenceFactors) -> float:
        """Calculate weighted average of confidence factors"""
        weighted_sum = 0.0
        weight_sum = 0.0

        factor_values = factors.to_dict()

        for factor_name, weight in self.FACTOR_WEIGHTS.items():
            value = factor_values.get(factor_name, 0.5)
            weighted_sum += value * weight
            weight_sum += weight

        return weighted_sum / weight_sum if weight_sum > 0 else 0.5

    def record_success(
        self,
        selector: Selector,
        success: bool,
    ) -> None:
        """Record the outcome of a healing attempt"""
        key = f"{selector.strategy.value}:{selector.value[:50]}"

        if key not in self._success_history:
            self._success_history[key] = []

        self._success_history[key].append(success)

        # Keep only last 10 records
        if len(self._success_history[key]) > 10:
            self._success_history[key] = self._success_history[key][-10:]

    def compare_selectors(
        self,
        selectors: List[Selector],
        original: Optional[Selector] = None,
    ) -> List[Tuple[Selector, float, ConfidenceFactors]]:
        """
        Compare and rank multiple selector suggestions.

        Args:
            selectors: List of selectors to compare
            original: Original failed selector

        Returns:
            List of (selector, confidence, factors) tuples sorted by confidence
        """
        results = []

        for selector in selectors:
            confidence, factors = self.evaluate(selector, original)
            results.append((selector, confidence, factors))

        # Sort by confidence descending
        results.sort(key=lambda x: x[1], reverse=True)

        return results

    def get_confidence_explanation(
        self,
        factors: ConfidenceFactors,
    ) -> str:
        """Generate a human-readable explanation of confidence factors"""
        explanations = []

        factor_values = factors.to_dict()

        for factor_name, value in factor_values.items():
            weight = self.FACTOR_WEIGHTS.get(factor_name, 0)
            contribution = value * weight

            if value >= 0.8:
                quality = "high"
            elif value >= 0.6:
                quality = "moderate"
            else:
                quality = "low"

            explanations.append(
                f"- {factor_name.replace('_', ' ').title()}: {quality} ({value:.2f}, weight: {weight:.2f})"
            )

        total = self._calculate_weighted_confidence(factors)

        explanation = (
            f"Overall Confidence: {total:.2%}\n\n"
            f"Contributing Factors:\n"
            + "\n".join(explanations)
        )

        return explanation

    def should_auto_apply(
        self,
        confidence: float,
        threshold: float = 0.7,
        require_human_approval_below: float = 0.8,
    ) -> bool:
        """
        Determine if a healing suggestion should be auto-applied.

        Args:
            confidence: The confidence score
            threshold: Minimum confidence for auto-apply
            require_human_approval_below: Confidence below which human approval needed

        Returns:
            True if should auto-apply
        """
        return confidence >= threshold and confidence >= require_human_approval_below
