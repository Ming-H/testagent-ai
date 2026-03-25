"""
Semantic element locator module
Uses accessibility tree and semantic information for robust element location
"""

from typing import List, Optional, Tuple, Dict, Any
from dataclasses import dataclass
import logging
import re

from testagent_ai.core.models import Selector, SelectorStrategy

logger = logging.getLogger(__name__)


@dataclass
class ElementInfo:
    """Information about a located element"""
    selector: Selector
    element_handle: Any  # Playwright ElementHandle
    bounding_box: Optional[Dict[str, float]] = None
    text_content: Optional[str] = None
    attributes: Optional[Dict[str, str]] = None
    confidence: float = 1.0


class SemanticLocator:
    """
    Locates elements using semantic information:
    - ARIA roles
    - Labels and accessible names
    - Text content
    - Placeholders
    """

    # Map HTML elements to ARIA roles
    ELEMENT_ROLE_MAP = {
        "button": "button",
        "a": "link",
        "input[type='submit']": "button",
        "input[type='button']": "button",
        "input[type='reset']": "button",
        "input[type='text']": "textbox",
        "input[type='email']": "textbox",
        "input[type='password']": "textbox",
        "input[type='search']": "searchbox",
        "input[type='number']": "spinbutton",
        "input[type='checkbox']": "checkbox",
        "input[type='radio']": "radio",
        "input[type='range']": "slider",
        "select": "combobox",
        "textarea": "textbox",
        "form": "form",
        "table": "table",
        "tr": "row",
        "td": "cell",
        "th": "columnheader",
        "thead": "rowgroup",
        "tbody": "rowgroup",
        "nav": "navigation",
        "main": "main",
        "header": "banner",
        "footer": "contentinfo",
        "aside": "complementary",
        "article": "article",
        "section": "region",
        "dialog": "dialog",
        "ul": "list",
        "ol": "list",
        "li": "listitem",
        "img": "img",
        "figure": "figure",
        "figcaption": "caption",
        "h1": "heading",
        "h2": "heading",
        "h3": "heading",
        "h4": "heading",
        "h5": "heading",
        "h6": "heading",
        "progress": "progressbar",
        "meter": "meter",
    }

    def __init__(self, page):
        """
        Initialize the semantic locator.

        Args:
            page: Playwright Page object
        """
        self.page = page

    async def locate_by_role(
        self,
        role: str,
        name: Optional[str] = None,
        exact: bool = False,
    ) -> Optional[ElementInfo]:
        """
        Locate element by ARIA role.

        Args:
            role: ARIA role (button, link, textbox, etc.)
            name: Accessible name (optional)
            exact: Whether to match name exactly

        Returns:
            ElementInfo if found, None otherwise
        """
        try:
            locator = self.page.get_by_role(role, name=name, exact=exact)
            count = await locator.count()

            if count == 0:
                return None

            # Get first matching element
            element = locator.first
            await element.wait_for(state="attached", timeout=5000)

            selector = Selector(
                name=f"role_{role}",
                strategy=SelectorStrategy.ROLE,
                value=self._build_role_selector(role, name, exact),
                confidence=0.95,
            )

            return ElementInfo(
                selector=selector,
                element_handle=element,
                text_content=await element.text_content(),
                confidence=0.95,
            )

        except Exception as e:
            logger.debug(f"Role location failed: {e}")
            return None

    async def locate_by_text(
        self,
        text: str,
        exact: bool = False,
    ) -> Optional[ElementInfo]:
        """
        Locate element by text content.

        Args:
            text: Text to search for
            exact: Whether to match exactly

        Returns:
            ElementInfo if found, None otherwise
        """
        try:
            locator = self.page.get_by_text(text, exact=exact)
            count = await locator.count()

            if count == 0:
                return None

            element = locator.first
            await element.wait_for(state="attached", timeout=5000)

            selector = Selector(
                name=f"text_{text[:20]}",
                strategy=SelectorStrategy.TEXT,
                value=text,
                confidence=0.9,
            )

            return ElementInfo(
                selector=selector,
                element_handle=element,
                text_content=await element.text_content(),
                confidence=0.9,
            )

        except Exception as e:
            logger.debug(f"Text location failed: {e}")
            return None

    async def locate_by_label(
        self,
        label: str,
        exact: bool = False,
    ) -> Optional[ElementInfo]:
        """
        Locate form element by associated label.

        Args:
            label: Label text
            exact: Whether to match exactly

        Returns:
            ElementInfo if found, None otherwise
        """
        try:
            locator = self.page.get_by_label(label, exact=exact)
            count = await locator.count()

            if count == 0:
                return None

            element = locator.first
            await element.wait_for(state="attached", timeout=5000)

            selector = Selector(
                name=f"label_{label}",
                strategy=SelectorStrategy.LABEL,
                value=label,
                confidence=0.95,
            )

            return ElementInfo(
                selector=selector,
                element_handle=element,
                text_content=await element.input_value(),
                confidence=0.95,
            )

        except Exception as e:
            logger.debug(f"Label location failed: {e}")
            return None

    async def locate_by_placeholder(
        self,
        placeholder: str,
        exact: bool = False,
    ) -> Optional[ElementInfo]:
        """
        Locate input by placeholder text.

        Args:
            placeholder: Placeholder text
            exact: Whether to match exactly

        Returns:
            ElementInfo if found, None otherwise
        """
        try:
            locator = self.page.get_by_placeholder(placeholder, exact=exact)
            count = await locator.count()

            if count == 0:
                return None

            element = locator.first
            await element.wait_for(state="attached", timeout=5000)

            selector = Selector(
                name=f"placeholder_{placeholder}",
                strategy=SelectorStrategy.PLACEHOLDER,
                value=placeholder,
                confidence=0.9,
            )

            return ElementInfo(
                selector=selector,
                element_handle=element,
                confidence=0.9,
            )

        except Exception as e:
            logger.debug(f"Placeholder location failed: {e}")
            return None

    async def locate_by_test_id(
        self,
        test_id: str,
    ) -> Optional[ElementInfo]:
        """
        Locate element by data-testid attribute.

        Args:
            test_id: Test ID value

        Returns:
            ElementInfo if found, None otherwise
        """
        try:
            locator = self.page.get_by_test_id(test_id)
            count = await locator.count()

            if count == 0:
                return None

            element = locator.first
            await element.wait_for(state="attached", timeout=5000)

            selector = Selector(
                name=f"testid_{test_id}",
                strategy=SelectorStrategy.TEST_ID,
                value=test_id,
                confidence=1.0,
            )

            return ElementInfo(
                selector=selector,
                element_handle=element,
                confidence=1.0,
            )

        except Exception as e:
            logger.debug(f"Test ID location failed: {e}")
            return None

    async def find_all_candidates(
        self,
        description: str,
    ) -> List[ElementInfo]:
        """
        Find all candidate elements matching a description.
        Uses multiple strategies and returns ranked results.

        Args:
            description: Natural language description of the element

        Returns:
            List of ElementInfo objects, ranked by confidence
        """
        candidates = []

        # Try role-based first
        role, name = self._extract_role_and_name(description)
        if role:
            result = await self.locate_by_role(role, name)
            if result:
                candidates.append(result)

        # Try text-based
        result = await self.locate_by_text(description)
        if result:
            candidates.append(result)

        # Try label-based for form elements
        result = await self.locate_by_label(description)
        if result:
            candidates.append(result)

        # Try placeholder
        result = await self.locate_by_placeholder(description)
        if result:
            candidates.append(result)

        # Deduplicate by selector value
        seen = set()
        unique_candidates = []
        for c in candidates:
            key = (c.selector.strategy, c.selector.value)
            if key not in seen:
                seen.add(key)
                unique_candidates.append(c)

        # Sort by confidence
        unique_candidates.sort(key=lambda x: x.confidence, reverse=True)
        return unique_candidates

    def _build_role_selector(
        self,
        role: str,
        name: Optional[str],
        exact: bool,
    ) -> str:
        """Build a role selector string"""
        if name:
            if exact:
                return f"{role}[name='{name}']"
            return f"{role}[name='{name}']"
        return role

    def _extract_role_and_name(
        self,
        description: str,
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Extract ARIA role and name from a description.

        Examples:
            "submit button" -> ("button", "submit")
            "email input" -> ("textbox", "email")
            "login link" -> ("link", "login")
        """
        description = description.lower().strip()

        # Common patterns
        patterns = [
            (r"(\w+)\s+button", "button"),
            (r"(\w+)\s+link", "link"),
            (r"(\w+)\s+input", "textbox"),
            (r"(\w+)\s+field", "textbox"),
            (r"(\w+)\s+textbox", "textbox"),
            (r"(\w+)\s+checkbox", "checkbox"),
            (r"(\w+)\s+radio", "radio"),
            (r"(\w+)\s+dropdown", "combobox"),
            (r"(\w+)\s+select", "combobox"),
            (r"(\w+)\s+heading", "heading"),
            (r"(\w+)\s+menu", "menu"),
            (r"(\w+)\s+tab", "tab"),
        ]

        for pattern, role in patterns:
            match = re.search(pattern, description)
            if match:
                name = match.group(1)
                return role, name

        # Check if description is just a role
        role_keywords = [
            "button", "link", "input", "checkbox", "radio",
            "dropdown", "select", "heading", "menu", "tab",
            "form", "table", "list", "dialog", "alert",
        ]

        for keyword in role_keywords:
            if keyword in description:
                return keyword, None

        return None, None

    def get_element_role(self, tag_name: str, attributes: Dict[str, str]) -> Optional[str]:
        """
        Get the ARIA role for an HTML element.

        Args:
            tag_name: HTML tag name
            attributes: Element attributes

        Returns:
            ARIA role or None
        """
        # Explicit role takes precedence
        if "role" in attributes:
            return attributes["role"]

        # Check element mapping
        tag = tag_name.lower()

        # Handle input types
        if tag == "input":
            input_type = attributes.get("type", "text")
            key = f"input[type='{input_type}']"
            if key in self.ELEMENT_ROLE_MAP:
                return self.ELEMENT_ROLE_MAP[key]
            return self.ELEMENT_ROLE_MAP.get("input[type='text']")

        return self.ELEMENT_ROLE_MAP.get(tag)
