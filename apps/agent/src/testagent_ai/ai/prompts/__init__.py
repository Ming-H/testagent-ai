"""
Prompt templates for test case generation
"""

from typing import Dict, List, Optional
from datetime import datetime


class PromptTemplates:
    """Collection of prompt templates for various test generation tasks"""

    # System prompts
    SYSTEM_TEST_GENERATOR = """You are an expert QA engineer specializing in automated testing with Playwright.
Your task is to generate high-quality, maintainable test code from natural language descriptions.
Follow these guidelines:
1. Use semantic selectors (getByRole, getByLabel, getByText) over CSS/XPath when possible
2. Add appropriate assertions to verify expected behavior
3. Include proper wait strategies for dynamic content
4. Follow Playwright best practices
5. Make tests resilient to minor UI changes"""

    SYSTEM_SELECTOR_ANALYZER = """You are an expert in web element analysis and selection strategies.
Your task is to analyze DOM structures and suggest the most robust selectors.
Prioritize selectors in this order:
1. Role-based selectors (getByRole)
2. Label/text-based selectors (getByLabel, getByText)
3. Test ID attributes (data-testid, data-cy)
4. Stable CSS selectors
5. XPath (last resort)"""

    SYSTEM_SELF_HEALING = """You are a test maintenance expert specializing in fixing broken selectors.
When a selector fails, analyze the page changes and suggest alternative selectors.
Consider:
1. Similar elements with matching text/attributes
2. Parent-child relationships
3. Visual proximity to known elements
4. Semantic meaning of the element"""

    # Test generation templates
    TEST_CASE_GENERATION = """Generate a Playwright test case from the following description:

Test Description:
{description}

Target URL: {url}

Requirements:
- Framework: Playwright with Python
- Include proper imports
- Use semantic selectors
- Add descriptive test name and comments
- Include assertions for verification

{additional_requirements}

Generate the complete test code:"""

    SELECTOR_GENERATION = """Analyze the following element description and DOM snippet to generate robust selectors:

Element Description: {element_description}

DOM Snippet:
```html
{dom_snippet}
```

Generate a JSON object with the following structure:
{{
    "primary_selector": {{
        "strategy": "role|text|css|xpath|testid",
        "value": "selector value",
        "confidence": 0.0-1.0
    }},
    "alternative_selectors": [
        {{
            "strategy": "strategy_name",
            "value": "selector value",
            "confidence": 0.0-1.0
        }}
    ],
    "reasoning": "Explanation of selector choices"
}}"""

    SELF_HEALING_ANALYSIS = """A test selector has failed. Analyze the situation and suggest fixes:

Original Selector: {original_selector}
Original Strategy: {original_strategy}
Element Description: {element_description}

Current Page HTML:
```html
{page_html}
```

Previous successful context:
{previous_context}

Generate a JSON response with:
{{
    "can_heal": true/false,
    "confidence": 0.0-1.0,
    "suggested_selectors": [
        {{
            "strategy": "strategy_name",
            "value": "selector value",
            "confidence": 0.0-1.0,
            "reasoning": "why this selector might work"
        }}
    ],
    "analysis": "Explanation of what changed and why the original selector failed"
}}"""

    # Step extraction templates
    STEP_EXTRACTION = """Extract test steps from the following natural language description:

Description:
{description}

Extract each step as a structured object. Generate a JSON array:
[
    {{
        "order": 1,
        "action": "navigate|click|fill|select|assert|wait|hover|scroll|screenshot",
        "description": "Human readable description",
        "selector_description": "Description of target element (if applicable)",
        "value": "Value to input or verify (if applicable)",
        "expected": "Expected result (if applicable)"
    }}
]

Only include valid actions. Be precise and complete."""

    # Test improvement templates
    TEST_IMPROVEMENT = """Improve the following test case for better reliability and maintainability:

Current Test Code:
```python
{current_code}
```

Issues or concerns:
{issues}

Provide an improved version with:
1. Better selectors
2. More robust waits
3. Clearer assertions
4. Better error handling
5. Comments explaining improvements

Improved test code:"""

    # Assertion generation
    ASSERTION_GENERATION = """Generate appropriate assertions for the following test scenario:

Test Description: {description}
Current Page State:
{page_state}

Generate assertions that verify:
1. Expected elements are visible
2. Expected text/content is present
3. URL or navigation is correct
4. Expected state changes occurred

Format as Playwright assertions in Python."""

    @classmethod
    def format_test_generation(
        cls,
        description: str,
        url: str,
        additional_requirements: Optional[str] = None,
    ) -> str:
        """Format test generation prompt"""
        return cls.TEST_CASE_GENERATION.format(
            description=description,
            url=url,
            additional_requirements=additional_requirements or "No additional requirements.",
        )

    @classmethod
    def format_selector_generation(
        cls,
        element_description: str,
        dom_snippet: str,
    ) -> str:
        """Format selector generation prompt"""
        return cls.SELECTOR_GENERATION.format(
            element_description=element_description,
            dom_snippet=dom_snippet,
        )

    @classmethod
    def format_self_healing(
        cls,
        original_selector: str,
        original_strategy: str,
        element_description: str,
        page_html: str,
        previous_context: Optional[str] = None,
    ) -> str:
        """Format self-healing analysis prompt"""
        return cls.SELF_HEALING_ANALYSIS.format(
            original_selector=original_selector,
            original_strategy=original_strategy,
            element_description=element_description,
            page_html=page_html,
            previous_context=previous_context or "No previous context available.",
        )

    @classmethod
    def format_step_extraction(cls, description: str) -> str:
        """Format step extraction prompt"""
        return cls.STEP_EXTRACTION.format(description=description)


# Common test patterns
TEST_PATTERNS = {
    "login": """
Test user login flow:
1. Navigate to login page
2. Fill username/email field
3. Fill password field
4. Click login button
5. Verify successful login (redirect or welcome message)
""",
    "form_submission": """
Test form submission:
1. Navigate to form page
2. Fill all required fields
3. Submit form
4. Verify success message or redirect
""",
    "search": """
Test search functionality:
1. Navigate to page with search
2. Enter search query
3. Submit search
4. Verify results are displayed
5. Verify results match query
""",
    "navigation": """
Test page navigation:
1. Start from homepage
2. Click navigation link
3. Verify correct page loaded
4. Verify page content
""",
    "crud_create": """
Test create operation:
1. Navigate to list page
2. Click create/new button
3. Fill creation form
4. Submit form
5. Verify item created
6. Verify item appears in list
""",
    "crud_update": """
Test update operation:
1. Navigate to item detail
2. Click edit button
3. Modify fields
4. Submit changes
5. Verify changes saved
""",
    "crud_delete": """
Test delete operation:
1. Navigate to item detail or list
2. Click delete button
3. Confirm deletion
4. Verify item removed
""",
}


def get_pattern_template(pattern_name: str) -> Optional[str]:
    """Get a test pattern template by name"""
    return TEST_PATTERNS.get(pattern_name.lower())
