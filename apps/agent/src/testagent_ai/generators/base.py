"""
Base test case generator module
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
import logging
import json

from testagent_ai.core.models import TestCase, TestStep, Selector, SelectorStrategy
from testagent_ai.ai.llm import LLMClient
from testagent_ai.ai.prompts import PromptTemplates

logger = logging.getLogger(__name__)


class BaseGenerator(ABC):
    """Abstract base class for test case generators"""

    @abstractmethod
    async def generate(
        self,
        description: str,
        url: Optional[str] = None,
        **kwargs,
    ) -> TestCase:
        """Generate a test case from description"""
        pass

    @abstractmethod
    async def generate_steps(self, description: str) -> List[TestStep]:
        """Extract test steps from natural language description"""
        pass

    @abstractmethod
    async def generate_selectors(
        self,
        element_description: str,
        dom_snippet: str,
    ) -> List[Selector]:
        """Generate selectors for an element"""
        pass


class TestCaseGenerator(BaseGenerator):
    """
    Main test case generator that uses LLM to generate
    Playwright test cases from natural language descriptions.
    """

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        model: Optional[str] = None,
    ):
        self.llm = llm_client or LLMClient(model=model)
        self.templates = PromptTemplates()

    async def generate(
        self,
        description: str,
        url: Optional[str] = None,
        name: Optional[str] = None,
        additional_requirements: Optional[str] = None,
        **kwargs,
    ) -> TestCase:
        """
        Generate a complete test case from natural language description.

        Args:
            description: Natural language description of the test scenario
            url: Target URL for the test
            name: Optional name for the test case
            additional_requirements: Any additional requirements for the test

        Returns:
            TestCase object with generated code and selectors
        """
        logger.info(f"Generating test case for: {description[:100]}...")

        # Generate test code using LLM
        prompt = self.templates.format_test_generation(
            description=description,
            url=url or "https://example.com",
            additional_requirements=additional_requirements,
        )

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt=self.templates.SYSTEM_TEST_GENERATOR,
            temperature=0.2,
        )

        generated_code = response.content

        # Extract steps from description
        steps = await self.generate_steps(description)

        # Create test case
        test_case = TestCase(
            name=name or self._extract_name(description),
            description=description,
            url=url,
            steps=steps,
            code=generated_code,
            metadata={
                "model": self.llm.provider,
                "generated_at": str(kwargs.get("timestamp", "now")),
            },
        )

        logger.info(f"Generated test case: {test_case.id}")
        return test_case

    async def generate_steps(self, description: str) -> List[TestStep]:
        """
        Extract structured test steps from natural language description.

        Args:
            description: Natural language description of the test

        Returns:
            List of TestStep objects
        """
        prompt = self.templates.format_step_extraction(description)

        try:
            response = await self.llm.generate_json(
                prompt=prompt,
                system_prompt=self.templates.SYSTEM_TEST_GENERATOR,
                temperature=0.1,
            )

            steps = []
            for i, step_data in enumerate(response):
                step = TestStep(
                    id=f"step_{i}",
                    name=step_data.get("description", f"Step {i+1}"),
                    description=step_data.get("description"),
                    action=step_data.get("action", "unknown"),
                    value=step_data.get("value"),
                    expected=step_data.get("expected"),
                    order=i,
                )

                # If there's a selector description, create a placeholder selector
                if step_data.get("selector_description"):
                    step.selector = Selector(
                        name=f"selector_{i}",
                        strategy=SelectorStrategy.CSS,  # Default, will be refined later
                        value=step_data["selector_description"],
                        description=step_data["selector_description"],
                    )

                steps.append(step)

            return steps

        except Exception as e:
            logger.warning(f"Failed to extract steps as JSON, using fallback: {e}")
            return self._fallback_step_extraction(description)

    async def generate_selectors(
        self,
        element_description: str,
        dom_snippet: str,
    ) -> List[Selector]:
        """
        Generate robust selectors for an element based on description and DOM.

        Args:
            element_description: Description of the target element
            dom_snippet: HTML snippet containing the element

        Returns:
            List of Selector objects ordered by confidence
        """
        prompt = self.templates.format_selector_generation(
            element_description=element_description,
            dom_snippet=dom_snippet,
        )

        try:
            response = await self.llm.generate_json(
                prompt=prompt,
                system_prompt=self.templates.SYSTEM_SELECTOR_ANALYZER,
                temperature=0.1,
            )

            selectors = []

            # Primary selector
            if "primary_selector" in response:
                primary = response["primary_selector"]
                strategy = SelectorStrategy(primary.get("strategy", "css"))
                selectors.append(
                    Selector(
                        name="primary",
                        strategy=strategy,
                        value=primary.get("value", ""),
                        confidence=primary.get("confidence", 0.9),
                    )
                )

            # Alternative selectors
            if "alternative_selectors" in response:
                for i, alt in enumerate(response["alternative_selectors"]):
                    strategy = SelectorStrategy(alt.get("strategy", "css"))
                    selectors.append(
                        Selector(
                            name=f"alternative_{i}",
                            strategy=strategy,
                            value=alt.get("value", ""),
                            confidence=alt.get("confidence", 0.7),
                        )
                    )

            return selectors

        except Exception as e:
            logger.error(f"Failed to generate selectors: {e}")
            return []

    def _extract_name(self, description: str) -> str:
        """Extract a test name from description"""
        # Take first line or first 50 chars
        first_line = description.strip().split("\n")[0]
        if len(first_line) > 50:
            return first_line[:50] + "..."
        return first_line

    def _fallback_step_extraction(self, description: str) -> List[TestStep]:
        """
        Fallback method to extract steps when JSON parsing fails.
        Uses simple pattern matching.
        """
        steps = []
        lines = description.strip().split("\n")

        action_patterns = {
            "open": "navigate",
            "navigate": "navigate",
            "go to": "navigate",
            "click": "click",
            "press": "click",
            "fill": "fill",
            "enter": "fill",
            "input": "fill",
            "type": "fill",
            "select": "select",
            "choose": "select",
            "verify": "assert",
            "check": "assert",
            "assert": "assert",
            "wait": "wait",
            "hover": "hover",
            "scroll": "scroll",
        }

        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            # Detect action
            action = "unknown"
            for pattern, action_type in action_patterns.items():
                if pattern in line.lower():
                    action = action_type
                    break

            step = TestStep(
                id=f"step_{i}",
                name=line,
                description=line,
                action=action,
                order=i,
            )
            steps.append(step)

        return steps

    async def improve_test(
        self,
        test_case: TestCase,
        issues: Optional[str] = None,
    ) -> TestCase:
        """
        Improve an existing test case.

        Args:
            test_case: The test case to improve
            issues: Description of issues to address

        Returns:
            Improved TestCase
        """
        prompt = PromptTemplates.TEST_IMPROVEMENT.format(
            current_code=test_case.code or "# No code generated yet",
            issues=issues or "General improvements for reliability and maintainability",
        )

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt=PromptTemplates.SYSTEM_TEST_GENERATOR,
            temperature=0.2,
        )

        test_case.code = response.content
        test_case.updated_at = test_case.updated_at  # Trigger update
        return test_case
