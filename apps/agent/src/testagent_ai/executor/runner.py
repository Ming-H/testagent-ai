"""
Test executor module for running Playwright tests
"""

from typing import Dict, List, Optional, Any, Callable
from datetime import datetime
import logging
import asyncio
import traceback
from pathlib import Path

from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from playwright.async_api import Error as PlaywrightError

from testagent_ai.core.models import (
    TestCase,
    TestStep,
    ExecutionConfig,
    ExecutionResult,
    ExecutionStepResult,
    TestStatus,
    ErrorInfo,
    Selector,
)
from testagent_ai.locators import HybridLocator
from testagent_ai.selfhealing import SelfHealingEngine

logger = logging.getLogger(__name__)


class TestExecutor:
    """
    Executes test cases using Playwright.
    Supports self-healing and detailed result collection.
    """

    def __init__(
        self,
        config: Optional[ExecutionConfig] = None,
        self_healing_enabled: bool = True,
        output_dir: str = "./output",
    ):
        """
        Initialize the test executor.

        Args:
            config: Execution configuration
            self_healing_enabled: Whether to enable self-healing
            output_dir: Directory for output files
        """
        self.config = config or ExecutionConfig()
        self.self_healing_enabled = self_healing_enabled
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._locator: Optional[HybridLocator] = None
        self._healing_engine: Optional[SelfHealingEngine] = None

    async def setup(self) -> None:
        """Set up browser and context"""
        playwright = await async_playwright().start()

        # Select browser type
        browser_type = self.config.browser.lower()
        if browser_type == "firefox":
            self._browser = await playwright.firefox.launch(
                headless=self.config.headless
            )
        elif browser_type == "webkit":
            self._browser = await playwright.webkit.launch(
                headless=self.config.headless
            )
        else:
            self._browser = await playwright.chromium.launch(
                headless=self.config.headless
            )

        # Create context with viewport
        self._context = await self._browser.new_context(
            viewport={
                "width": self.config.viewport_width,
                "height": self.config.viewport_height,
            },
            record_video={"dir": str(self.output_dir / "videos")} if self.config.record_video else None,
        )

        # Create page
        self._page = await self._context.new_page()
        self._page.set_default_timeout(self.config.timeout)

        # Initialize locator and healing engine
        self._locator = HybridLocator(self._page)
        if self.self_healing_enabled:
            self._healing_engine = SelfHealingEngine(self._page)

        logger.info(f"Browser setup complete: {browser_type}")

    async def teardown(self) -> None:
        """Clean up browser resources"""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()

        logger.info("Browser teardown complete")

    async def execute_test(
        self,
        test_case: TestCase,
        on_step_complete: Optional[Callable[[ExecutionStepResult], None]] = None,
    ) -> ExecutionResult:
        """
        Execute a test case.

        Args:
            test_case: The test case to execute
            on_step_complete: Callback for step completion

        Returns:
            ExecutionResult with execution details
        """
        result = ExecutionResult(
            testcase_id=test_case.id,
            config=self.config,
            status=TestStatus.RUNNING,
            started_at=datetime.now(),
        )

        await self.setup()

        try:
            # Navigate to URL if specified
            if test_case.url:
                await self._page.goto(test_case.url)
                await self._page.wait_for_load_state("networkidle")

            # Execute each step
            for step in test_case.steps:
                step_result = await self._execute_step(step, test_case)

                result.step_results.append(step_result)

                if on_step_complete:
                    on_step_complete(step_result)

                # Stop on failure unless configured otherwise
                if step_result.status == TestStatus.FAILED:
                    result.status = TestStatus.FAILED
                    break

            # Determine final status
            if result.status == TestStatus.RUNNING:
                result.status = TestStatus.PASSED

        except Exception as e:
            result.status = TestStatus.FAILED
            logger.error(f"Test execution failed: {e}")
            logger.error(traceback.format_exc())

        finally:
            result.completed_at = datetime.now()
            result.duration = int(
                (result.completed_at - result.started_at).total_seconds() * 1000
            )

            # Collect artifacts
            await self._collect_artifacts(result)

            await self.teardown()

        return result

    async def _execute_step(
        self,
        step: TestStep,
        test_case: TestCase,
    ) -> ExecutionStepResult:
        """Execute a single test step"""
        result = ExecutionStepResult(
            step_id=step.id,
            name=step.name,
            status=TestStatus.RUNNING,
            started_at=datetime.now(),
        )

        try:
            action = step.action.lower()

            if action == "navigate":
                await self._action_navigate(step)

            elif action == "click":
                await self._action_click(step, result)

            elif action in ("fill", "input", "type"):
                await self._action_fill(step, result)

            elif action == "select":
                await self._action_select(step, result)

            elif action in ("assert", "verify", "check"):
                await self._action_assert(step, result)

            elif action == "wait":
                await self._action_wait(step)

            elif action == "hover":
                await self._action_hover(step, result)

            elif action == "scroll":
                await self._action_scroll(step, result)

            elif action == "screenshot":
                await self._action_screenshot(step, result)

            else:
                logger.warning(f"Unknown action: {action}")
                # Try to execute as generic action
                await self._action_generic(step, result)

            result.status = TestStatus.PASSED

        except PlaywrightError as e:
            result.status = TestStatus.FAILED
            result.error = ErrorInfo(
                message=str(e),
                stack_trace=traceback.format_exc(),
            )

            # Take failure screenshot
            if self.config.screenshot_on_failure:
                screenshot_path = str(
                    self.output_dir / f"failure_{step.id}.png"
                )
                await self._page.screenshot(path=screenshot_path)
                result.screenshot = screenshot_path

            # Attempt self-healing if enabled
            if self.self_healing_enabled and step.selector:
                healed = await self._attempt_self_healing(step, test_case)
                if healed:
                    result.status = TestStatus.PASSED
                    result.error = None

        except Exception as e:
            result.status = TestStatus.FAILED
            result.error = ErrorInfo(
                message=str(e),
                stack_trace=traceback.format_exc(),
            )

        finally:
            result.completed_at = datetime.now()
            result.duration = int(
                (result.completed_at - result.started_at).total_seconds() * 1000
            )

        return result

    async def _action_navigate(self, step: TestStep) -> None:
        """Navigate to URL"""
        url = step.value or step.expected
        if not url:
            raise ValueError(f"No URL specified for navigate action in step {step.id}")

        await self._page.goto(url)
        await self._page.wait_for_load_state("networkidle")

    async def _action_click(
        self,
        step: TestStep,
        result: ExecutionStepResult,
    ) -> None:
        """Click on element"""
        element = await self._locate_element(step.selector)
        await element.click()

    async def _action_fill(
        self,
        step: TestStep,
        result: ExecutionStepResult,
    ) -> None:
        """Fill input field"""
        element = await self._locate_element(step.selector)
        value = step.value or ""
        await element.fill(value)

    async def _action_select(
        self,
        step: TestStep,
        result: ExecutionStepResult,
    ) -> None:
        """Select option from dropdown"""
        element = await self._locate_element(step.selector)
        value = step.value or ""
        await element.select_option(label=value)

    async def _action_assert(
        self,
        step: TestStep,
        result: ExecutionStepResult,
    ) -> None:
        """Perform assertion"""
        expected = step.expected

        if "url" in step.name.lower() or "url" in (step.description or "").lower():
            # URL assertion
            current_url = self._page.url
            if expected not in current_url:
                raise AssertionError(
                    f"URL assertion failed: expected '{expected}' in '{current_url}'"
                )

        elif step.selector:
            # Element assertion
            element = await self._locate_element(step.selector)

            if expected:
                # Text content assertion
                text = await element.text_content()
                if expected not in (text or ""):
                    raise AssertionError(
                        f"Text assertion failed: expected '{expected}' in '{text}'"
                    )
            else:
                # Visibility assertion
                await element.wait_for(state="visible")

    async def _action_wait(self, step: TestStep) -> None:
        """Wait for specified time or condition"""
        if step.value and step.value.isdigit():
            await self._page.wait_for_timeout(int(step.value))
        elif step.selector:
            element = await self._locate_element(step.selector)
            await element.wait_for(state="visible")

    async def _action_hover(
        self,
        step: TestStep,
        result: ExecutionStepResult,
    ) -> None:
        """Hover over element"""
        element = await self._locate_element(step.selector)
        await element.hover()

    async def _action_scroll(
        self,
        step: TestStep,
        result: ExecutionStepResult,
    ) -> None:
        """Scroll page or element"""
        if step.selector:
            element = await self._locate_element(step.selector)
            await element.scroll_into_view_if_needed()
        else:
            # Scroll page
            await self._page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

    async def _action_screenshot(
        self,
        step: TestStep,
        result: ExecutionStepResult,
    ) -> None:
        """Take screenshot"""
        path = step.value or str(self.output_dir / f"screenshot_{step.id}.png")
        await self._page.screenshot(path=path)
        result.screenshot = path

    async def _action_generic(
        self,
        step: TestStep,
        result: ExecutionStepResult,
    ) -> None:
        """Handle generic/unknown actions"""
        logger.warning(f"Executing generic action: {step.action}")

        # Try to execute as JavaScript if it looks like code
        if step.value and ("function" in step.value or "=>" in step.value):
            await self._page.evaluate(step.value)

    async def _locate_element(self, selector: Optional[Selector]) -> Any:
        """Locate element using hybrid locator"""
        if not selector:
            raise ValueError("No selector provided")

        result = await self._locator.locate(
            selector.value,
            preferred_strategy=selector.strategy,
        )

        if not result.success or not result.element:
            raise PlaywrightError(f"Element not found: {selector.value}")

        return result.element

    async def _attempt_self_healing(
        self,
        step: TestStep,
        test_case: TestCase,
    ) -> bool:
        """Attempt to heal a failed step"""
        if not self._healing_engine or not step.selector:
            return False

        try:
            healing_result = await self._healing_engine.heal_selector(
                failed_selector=step.selector,
                element_description=step.description,
            )

            if healing_result.success and healing_result.healed_selector:
                # Retry with healed selector
                step.selector = healing_result.healed_selector

                # Retry the action
                action = step.action.lower()

                if action == "click":
                    element = await self._locate_element(step.selector)
                    await element.click()
                elif action in ("fill", "input", "type"):
                    element = await self._locate_element(step.selector)
                    await element.fill(step.value or "")
                # Add other actions as needed

                logger.info(f"Self-healing successful for step {step.id}")
                return True

        except Exception as e:
            logger.warning(f"Self-healing failed: {e}")

        return False

    async def _collect_artifacts(self, result: ExecutionResult) -> None:
        """Collect execution artifacts"""
        try:
            # Collect trace
            if self.config.trace and self._context:
                trace_path = str(self.output_dir / f"trace_{result.execution_id}.zip")
                await self._context.tracing.stop(path=trace_path)
                result.trace_url = trace_path

            # Collect video
            if self.config.record_video and self._page:
                video = await self._page.video()
                if video:
                    video_path = await video.path()
                    result.video_url = str(video_path)

        except Exception as e:
            logger.warning(f"Failed to collect artifacts: {e}")

    async def execute_tests_parallel(
        self,
        test_cases: List[TestCase],
        max_workers: int = 4,
    ) -> List[ExecutionResult]:
        """
        Execute multiple test cases in parallel.

        Args:
            test_cases: List of test cases to execute
            max_workers: Maximum number of parallel workers

        Returns:
            List of execution results
        """
        semaphore = asyncio.Semaphore(max_workers)

        async def run_with_semaphore(test_case: TestCase) -> ExecutionResult:
            async with semaphore:
                # Create new executor for each test
                executor = TestExecutor(
                    config=self.config,
                    self_healing_enabled=self.self_healing_enabled,
                    output_dir=str(self.output_dir),
                )
                return await executor.execute_test(test_case)

        tasks = [run_with_semaphore(tc) for tc in test_cases]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle exceptions
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                final_results.append(ExecutionResult(
                    testcase_id=test_cases[i].id,
                    status=TestStatus.FAILED,
                ))
            else:
                final_results.append(result)

        return final_results
