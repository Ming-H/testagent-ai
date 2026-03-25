"""
Playwright-specific test code generator
"""

from typing import Dict, List, Optional
import logging
from datetime import datetime

from jinja2 import Environment, FileSystemLoader, Template
from pathlib import Path

from testagent_ai.core.models import TestCase, TestStep, Selector, SelectorStrategy
from testagent_ai.generators.base import TestCaseGenerator
from testagent_ai.ai.llm import LLMClient

logger = logging.getLogger(__name__)

# Inline templates for Playwright code generation
PLAYWRIGHT_TEMPLATES = {
    "base_test": '''"""
Generated Test: {{ test_name }}
Description: {{ description }}
Generated at: {{ timestamp }}
"""

import pytest
from playwright.async_api import Page, expect


{{ test_code }}
''',

    "test_function": '''@pytest.mark.asyncio
async def test_{{ test_id }}(page: Page) -> None:
    """{{ description }}"""
{{ steps|indent(4) }}
''',

    "navigate": '''    # Navigate to {{ url }}
    await page.goto("{{ url }}")
    await page.wait_for_load_state("networkidle")
''',

    "click": '''    # Click: {{ description }}
    await page.{{ selector_method }}("{{ selector_value }}").click()
''',

    "fill": '''    # Fill: {{ description }}
    await page.{{ selector_method }}("{{ selector_value }}").fill("{{ value }}")
''',

    "assert_visible": '''    # Assert visible: {{ description }}
    await expect(page.{{ selector_method }}("{{ selector_value }}")).to_be_visible()
''',

    "assert_text": '''    # Assert text: {{ description }}
    await expect(page.{{ selector_method }}("{{ selector_value }}")).to_contain_text("{{ expected }}")
''',

    "assert_url": '''    # Assert URL contains: {{ expected }}
    await expect(page).to_have_url(lambda url: "{{ expected }}" in str(url))
''',

    "wait": '''    # Wait: {{ description }}
    await page.wait_for_timeout({{ timeout }})
''',

    "screenshot": '''    # Take screenshot
    await page.screenshot(path="{{ path }}")
''',
}


class PlaywrightCodeGenerator:
    """
    Generates Playwright Python code from test steps.
    Uses templates for consistent code generation.
    """

    def __init__(self):
        self.templates = {k: Template(v) for k, v in PLAYWRIGHT_TEMPLATES.items()}

    def get_selector_method(self, strategy: SelectorStrategy) -> str:
        """Convert selector strategy to Playwright method"""
        strategy_methods = {
            SelectorStrategy.ROLE: "get_by_role",
            SelectorStrategy.TEXT: "get_by_text",
            SelectorStrategy.LABEL: "get_by_label",
            SelectorStrategy.PLACEHOLDER: "get_by_placeholder",
            SelectorStrategy.TEST_ID: "get_by_test_id",
            SelectorStrategy.CSS: "locator",
            SelectorStrategy.XPATH: "locator",
        }
        return strategy_methods.get(strategy, "locator")

    def generate_step_code(self, step: TestStep) -> str:
        """Generate code for a single test step"""
        action = step.action.lower()

        if action == "navigate":
            return self.templates["navigate"].render(
                url=step.value or step.expected or "",
            )

        elif action == "click":
            selector_method = "locator"
            selector_value = ""
            if step.selector:
                selector_method = self.get_selector_method(step.selector.strategy)
                selector_value = step.selector.value

            return self.templates["click"].render(
                description=step.description or step.name,
                selector_method=selector_method,
                selector_value=selector_value,
            )

        elif action in ("fill", "input", "type"):
            selector_method = "locator"
            selector_value = ""
            if step.selector:
                selector_method = self.get_selector_method(step.selector.strategy)
                selector_value = step.selector.value

            return self.templates["fill"].render(
                description=step.description or step.name,
                selector_method=selector_method,
                selector_value=selector_value,
                value=step.value or "",
            )

        elif action in ("assert", "verify", "check"):
            if step.expected and "url" in (step.description or "").lower():
                return self.templates["assert_url"].render(
                    description=step.description or step.name,
                    expected=step.expected,
                )
            elif step.expected:
                selector_method = "locator"
                selector_value = ""
                if step.selector:
                    selector_method = self.get_selector_method(step.selector.strategy)
                    selector_value = step.selector.value

                return self.templates["assert_text"].render(
                    description=step.description or step.name,
                    selector_method=selector_method,
                    selector_value=selector_value,
                    expected=step.expected,
                )
            else:
                selector_method = "locator"
                selector_value = ""
                if step.selector:
                    selector_method = self.get_selector_method(step.selector.strategy)
                    selector_value = step.selector.value

                return self.templates["assert_visible"].render(
                    description=step.description or step.name,
                    selector_method=selector_method,
                    selector_value=selector_value,
                )

        elif action == "wait":
            timeout = 1000
            if step.value and step.value.isdigit():
                timeout = int(step.value)
            return self.templates["wait"].render(
                description=step.description or step.name,
                timeout=timeout,
            )

        elif action == "screenshot":
            path = step.value or f"screenshot_{step.id}.png"
            return self.templates["screenshot"].render(path=path)

        else:
            # Generic step as comment
            return f"    # TODO: {step.action} - {step.description or step.name}\n"

    def generate_test_code(
        self,
        test_case: TestCase,
        include_imports: bool = True,
    ) -> str:
        """Generate complete test code from TestCase"""
        # Generate step code
        step_codes = []
        for step in test_case.steps:
            step_codes.append(self.generate_step_code(step))

        steps_code = "\n".join(step_codes)

        # Generate test function
        test_function = self.templates["test_function"].render(
            test_id=test_case.id.replace("-", "_").replace("tc_", ""),
            description=test_case.description,
            steps=steps_code,
        )

        if include_imports:
            return self.templates["base_test"].render(
                test_name=test_case.name,
                description=test_case.description,
                timestamp=datetime.now().isoformat(),
                test_code=test_function,
            )

        return test_function


class PlaywrightGenerator(TestCaseGenerator):
    """
    Enhanced test case generator with Playwright-specific optimizations.
    Combines LLM generation with template-based code generation.
    """

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        model: Optional[str] = None,
        use_templates: bool = True,
    ):
        super().__init__(llm_client=llm_client, model=model)
        self.code_generator = PlaywrightCodeGenerator()
        self.use_templates = use_templates

    async def generate(
        self,
        description: str,
        url: Optional[str] = None,
        name: Optional[str] = None,
        additional_requirements: Optional[str] = None,
        **kwargs,
    ) -> TestCase:
        """
        Generate a Playwright test case.

        This method combines LLM-based generation with template-based
        code generation for more reliable output.
        """
        # First, generate using the base LLM approach
        test_case = await super().generate(
            description=description,
            url=url,
            name=name,
            additional_requirements=additional_requirements,
            **kwargs,
        )

        # If using templates, also generate template-based code
        if self.use_templates and test_case.steps:
            template_code = self.code_generator.generate_test_code(test_case)

            # Store both versions
            test_case.metadata["llm_code"] = test_case.code
            test_case.metadata["template_code"] = template_code

            # Use template code as primary if LLM code seems incomplete
            if not test_case.code or "TODO" in test_case.code:
                test_case.code = template_code

        return test_case

    async def generate_from_steps(
        self,
        steps: List[TestStep],
        name: str,
        description: str,
        url: Optional[str] = None,
    ) -> TestCase:
        """
        Generate a test case directly from pre-defined steps.

        Useful when steps are already known or extracted.
        """
        test_case = TestCase(
            name=name,
            description=description,
            url=url,
            steps=steps,
        )

        # Generate code using templates
        test_case.code = self.code_generator.generate_test_code(test_case)

        return test_case

    def generate_selector_code(self, selector: Selector) -> str:
        """Generate Playwright selector code"""
        method = self.code_generator.get_selector_method(selector.strategy)

        if method == "locator":
            if selector.strategy == SelectorStrategy.XPATH:
                return f'page.locator("xpath={selector.value}")'
            return f'page.locator("{selector.value}")'
        else:
            return f'page.{method}("{selector.value}")'

    def get_best_selector(self, selectors: List[Selector]) -> Optional[Selector]:
        """Get the best selector from a list based on strategy priority and confidence"""
        if not selectors:
            return None

        # Priority order for selector strategies
        priority = {
            SelectorStrategy.ROLE: 10,
            SelectorStrategy.LABEL: 9,
            SelectorStrategy.TEXT: 8,
            SelectorStrategy.TEST_ID: 7,
            SelectorStrategy.PLACEHOLDER: 6,
            SelectorStrategy.CSS: 5,
            SelectorStrategy.XPATH: 3,
            SelectorStrategy.VISUAL: 1,
        }

        def selector_score(s: Selector) -> float:
            return priority.get(s.strategy, 0) * 0.1 + s.confidence

        return max(selectors, key=selector_score)
