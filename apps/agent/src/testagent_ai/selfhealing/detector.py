"""
Change detection module for self-healing
Analyzes page changes and identifies element modifications
"""

from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass
from datetime import datetime
import logging
import hashlib
import json

from testagent_ai.core.models import Selector, SelectorStrategy

logger = logging.getLogger(__name__)


@dataclass
class ElementSnapshot:
    """Snapshot of an element's state"""
    selector: Selector
    tag_name: str
    attributes: Dict[str, str]
    text_content: Optional[str]
    bounding_box: Optional[Dict[str, float]]
    parent_selector: Optional[str]
    sibling_count: int
    class_list: List[str]
    timestamp: datetime

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "selector": {
                "strategy": self.selector.strategy.value,
                "value": self.selector.value,
            },
            "tag_name": self.tag_name,
            "attributes": self.attributes,
            "text_content": self.text_content,
            "bounding_box": self.bounding_box,
            "parent_selector": self.parent_selector,
            "sibling_count": self.sibling_count,
            "class_list": self.class_list,
            "timestamp": self.timestamp.isoformat(),
        }

    def get_hash(self) -> str:
        """Generate a hash for comparison"""
        content = json.dumps(self.to_dict(), sort_keys=True)
        return hashlib.md5(content.encode()).hexdigest()


@dataclass
class PageSnapshot:
    """Snapshot of page state"""
    url: str
    title: str
    element_snapshots: Dict[str, ElementSnapshot]
    dom_hash: str
    timestamp: datetime


@dataclass
class ChangeInfo:
    """Information about detected changes"""
    change_type: str  # added, removed, modified, moved
    element_id: str
    old_snapshot: Optional[ElementSnapshot]
    new_snapshot: Optional[ElementSnapshot]
    change_details: Dict[str, Any]
    confidence: float


class ChangeDetector:
    """
    Detects changes in web pages between snapshots.
    Identifies what changed and provides context for self-healing.
    """

    def __init__(self, page):
        """
        Initialize the change detector.

        Args:
            page: Playwright Page object
        """
        self.page = page
        self._previous_snapshot: Optional[PageSnapshot] = None
        self._element_history: Dict[str, List[ElementSnapshot]] = {}

    async def capture_element_snapshot(
        self,
        element,
        selector: Selector,
    ) -> ElementSnapshot:
        """
        Capture a snapshot of an element's current state.

        Args:
            element: Playwright ElementHandle
            selector: The selector used to find the element

        Returns:
            ElementSnapshot with element state
        """
        try:
            # Get basic properties
            tag_name = await element.evaluate("el => el.tagName.toLowerCase()")
            text_content = await element.text_content()

            # Get attributes
            attributes = await element.evaluate("""
                (el) => {
                    const attrs = {};
                    for (const attr of el.attributes) {
                        attrs[attr.name] = attr.value;
                    }
                    return attrs;
                }
            """)

            # Get bounding box
            bounding_box = await element.bounding_box()

            # Get parent selector
            parent_selector = await element.evaluate("""
                (el) => {
                    const parent = el.parentElement;
                    if (!parent) return null;
                    if (parent.id) return `#${parent.id}`;
                    if (parent.className) {
                        const classes = parent.className.split(' ').filter(c => c);
                        if (classes.length > 0) return `${parent.tagName.toLowerCase()}.${classes[0]}`;
                    }
                    return parent.tagName.toLowerCase();
                }
            """)

            # Get sibling count
            sibling_count = await element.evaluate("""
                (el) => {
                    const parent = el.parentElement;
                    return parent ? parent.children.length : 0;
                }
            """)

            # Get class list
            class_list = await element.evaluate("""
                (el) => {
                    return Array.from(el.classList);
                }
            """)

            return ElementSnapshot(
                selector=selector,
                tag_name=tag_name,
                attributes=attributes or {},
                text_content=text_content,
                bounding_box=bounding_box,
                parent_selector=parent_selector,
                sibling_count=sibling_count,
                class_list=class_list or [],
                timestamp=datetime.now(),
            )

        except Exception as e:
            logger.error(f"Failed to capture element snapshot: {e}")
            raise

    async def capture_page_snapshot(
        self,
        tracked_selectors: Optional[Dict[str, Selector]] = None,
    ) -> PageSnapshot:
        """
        Capture a snapshot of the current page state.

        Args:
            tracked_selectors: Dictionary of element_id -> selector to track

        Returns:
            PageSnapshot with page state
        """
        element_snapshots = {}

        if tracked_selectors:
            for element_id, selector in tracked_selectors.items():
                try:
                    locator = self._get_locator(selector)
                    element = locator.first
                    if await element.count() > 0:
                        snapshot = await self.capture_element_snapshot(element, selector)
                        element_snapshots[element_id] = snapshot
                except Exception as e:
                    logger.warning(f"Failed to snapshot element {element_id}: {e}")

        # Get DOM hash
        dom_hash = await self.page.evaluate("""
            () => {
                const content = document.body.innerHTML;
                let hash = 0;
                for (let i = 0; i < content.length; i++) {
                    const char = content.charCodeAt(i);
                    hash = ((hash << 5) - hash) + char;
                    hash = hash & hash;
                }
                return hash.toString(16);
            }
        """)

        snapshot = PageSnapshot(
            url=self.page.url,
            title=await self.page.title(),
            element_snapshots=element_snapshots,
            dom_hash=dom_hash,
            timestamp=datetime.now(),
        )

        self._previous_snapshot = snapshot
        return snapshot

    async def detect_changes(
        self,
        current_snapshot: PageSnapshot,
        previous_snapshot: Optional[PageSnapshot] = None,
    ) -> List[ChangeInfo]:
        """
        Detect changes between two page snapshots.

        Args:
            current_snapshot: Current page snapshot
            previous_snapshot: Previous page snapshot (uses stored if None)

        Returns:
            List of detected changes
        """
        previous = previous_snapshot or self._previous_snapshot
        if not previous:
            logger.warning("No previous snapshot available for comparison")
            return []

        changes = []
        current_ids = set(current_snapshot.element_snapshots.keys())
        previous_ids = set(previous.element_snapshots.keys())

        # Detect removed elements
        for element_id in previous_ids - current_ids:
            old_snapshot = previous.element_snapshots[element_id]
            changes.append(ChangeInfo(
                change_type="removed",
                element_id=element_id,
                old_snapshot=old_snapshot,
                new_snapshot=None,
                change_details={"reason": "Element not found with selector"},
                confidence=0.9,
            ))

        # Detect added elements
        for element_id in current_ids - previous_ids:
            new_snapshot = current_snapshot.element_snapshots[element_id]
            changes.append(ChangeInfo(
                change_type="added",
                element_id=element_id,
                old_snapshot=None,
                new_snapshot=new_snapshot,
                change_details={"reason": "New element detected"},
                confidence=0.9,
            ))

        # Detect modified elements
        for element_id in current_ids & previous_ids:
            old_snapshot = previous.element_snapshots[element_id]
            new_snapshot = current_snapshot.element_snapshots[element_id]

            modification_details = self._detect_modification(old_snapshot, new_snapshot)
            if modification_details:
                changes.append(ChangeInfo(
                    change_type="modified",
                    element_id=element_id,
                    old_snapshot=old_snapshot,
                    new_snapshot=new_snapshot,
                    change_details=modification_details,
                    confidence=0.8,
                ))

        return changes

    def _detect_modification(
        self,
        old_snapshot: ElementSnapshot,
        new_snapshot: ElementSnapshot,
    ) -> Optional[Dict[str, Any]]:
        """
        Detect modifications between two element snapshots.

        Returns:
            Dictionary of changes or None if no significant changes
        """
        changes = {}

        # Check text content changes
        if old_snapshot.text_content != new_snapshot.text_content:
            changes["text_changed"] = {
                "old": old_snapshot.text_content,
                "new": new_snapshot.text_content,
            }

        # Check attribute changes
        attr_changes = {}
        all_attrs = set(old_snapshot.attributes.keys()) | set(new_snapshot.attributes.keys())
        for attr in all_attrs:
            old_val = old_snapshot.attributes.get(attr)
            new_val = new_snapshot.attributes.get(attr)
            if old_val != new_val:
                attr_changes[attr] = {"old": old_val, "new": new_val}

        if attr_changes:
            changes["attributes_changed"] = attr_changes

        # Check class changes
        old_classes = set(old_snapshot.class_list)
        new_classes = set(new_snapshot.class_list)
        if old_classes != new_classes:
            changes["classes_changed"] = {
                "added": list(new_classes - old_classes),
                "removed": list(old_classes - new_classes),
            }

        # Check position changes
        if old_snapshot.bounding_box and new_snapshot.bounding_box:
            old_pos = old_snapshot.bounding_box
            new_pos = new_snapshot.bounding_box
            if (abs(old_pos["x"] - new_pos["x"]) > 10 or
                abs(old_pos["y"] - new_pos["y"]) > 10):
                changes["position_changed"] = {
                    "old": old_pos,
                    "new": new_pos,
                }

        return changes if changes else None

    def _get_locator(self, selector: Selector):
        """Get Playwright locator from selector"""
        strategy = selector.strategy
        value = selector.value

        if strategy == SelectorStrategy.ROLE:
            return self.page.get_by_role(value)
        elif strategy == SelectorStrategy.TEXT:
            return self.page.get_by_text(value)
        elif strategy == SelectorStrategy.LABEL:
            return self.page.get_by_label(value)
        elif strategy == SelectorStrategy.PLACEHOLDER:
            return self.page.get_by_placeholder(value)
        elif strategy == SelectorStrategy.TEST_ID:
            return self.page.get_by_test_id(value)
        elif strategy == SelectorStrategy.CSS:
            return self.page.locator(value)
        elif strategy == SelectorStrategy.XPATH:
            return self.page.locator(f"xpath={value}")
        else:
            return self.page.locator(value)

    def store_element_history(
        self,
        element_id: str,
        snapshot: ElementSnapshot,
    ) -> None:
        """Store element snapshot in history"""
        if element_id not in self._element_history:
            self._element_history[element_id] = []
        self._element_history[element_id].append(snapshot)

    def get_element_history(
        self,
        element_id: str,
    ) -> List[ElementSnapshot]:
        """Get history of element snapshots"""
        return self._element_history.get(element_id, [])
