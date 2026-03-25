"""
Visual element locator module
Uses computer vision and image matching for element location
"""

from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass
import logging
import base64
import asyncio
from pathlib import Path

from testagent_ai.core.models import Selector, SelectorStrategy

logger = logging.getLogger(__name__)


@dataclass
class VisualMatch:
    """Represents a visual match result"""
    x: float
    y: float
    width: float
    height: float
    confidence: float
    template_id: Optional[str] = None


class VisualLocator:
    """
    Locates elements using visual recognition:
    - Template matching
    - OCR text detection
    - Feature matching
    - Screenshot comparison
    """

    def __init__(self, page, confidence_threshold: float = 0.8):
        """
        Initialize the visual locator.

        Args:
            page: Playwright Page object
            confidence_threshold: Minimum confidence for matches
        """
        self.page = page
        self.confidence_threshold = confidence_threshold
        self._opencv_available = self._check_opencv()
        self._ocr_available = self._check_ocr()

    def _check_opencv(self) -> bool:
        """Check if OpenCV is available"""
        try:
            import cv2
            return True
        except ImportError:
            logger.warning("OpenCV not available. Visual matching will be limited.")
            return False

    def _check_ocr(self) -> bool:
        """Check if OCR is available"""
        try:
            import pytesseract
            return True
        except ImportError:
            logger.warning("Tesseract OCR not available. Text detection will be limited.")
            return False

    async def locate_by_image(
        self,
        image_path: str,
        confidence: Optional[float] = None,
    ) -> Optional[VisualMatch]:
        """
        Locate element by template image matching.

        Args:
            image_path: Path to template image
            confidence: Minimum confidence threshold

        Returns:
            VisualMatch if found, None otherwise
        """
        if not self._opencv_available:
            logger.warning("OpenCV not available for image matching")
            return None

        confidence = confidence or self.confidence_threshold

        try:
            import cv2
            import numpy as np

            # Take screenshot
            screenshot = await self.page.screenshot()
            screenshot_array = np.frombuffer(screenshot, dtype=np.uint8)
            screenshot_img = cv2.imdecode(screenshot_array, cv2.IMREAD_COLOR)

            # Load template
            template = cv2.imread(image_path)
            if template is None:
                logger.error(f"Failed to load template image: {image_path}")
                return None

            # Template matching
            result = cv2.matchTemplate(screenshot_img, template, cv2.TM_CCOEFF_NORMED)
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

            if max_val < confidence:
                logger.debug(f"Template match confidence {max_val:.2f} below threshold {confidence}")
                return None

            # Get template dimensions
            h, w = template.shape[:2]

            return VisualMatch(
                x=max_loc[0],
                y=max_loc[1],
                width=w,
                height=h,
                confidence=max_val,
                template_id=image_path,
            )

        except Exception as e:
            logger.error(f"Image matching failed: {e}")
            return None

    async def locate_by_text_ocr(
        self,
        text: str,
        case_sensitive: bool = False,
    ) -> List[VisualMatch]:
        """
        Locate text on screen using OCR.

        Args:
            text: Text to locate
            case_sensitive: Whether to match case

        Returns:
            List of VisualMatch objects
        """
        if not self._ocr_available:
            logger.warning("OCR not available for text detection")
            return []

        try:
            import pytesseract
            from PIL import Image
            import io

            # Take screenshot
            screenshot = await self.page.screenshot()
            image = Image.open(io.BytesIO(screenshot))

            # Get OCR data with bounding boxes
            ocr_data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)

            matches = []
            search_text = text if case_sensitive else text.lower()

            for i, detected_text in enumerate(ocr_data["text"]):
                if not detected_text:
                    continue

                compare_text = detected_text if case_sensitive else detected_text.lower()

                if search_text in compare_text:
                    x = ocr_data["left"][i]
                    y = ocr_data["top"][i]
                    w = ocr_data["width"][i]
                    h = ocr_data["height"][i]
                    conf = float(ocr_data["conf"][i]) / 100.0  # Normalize to 0-1

                    matches.append(VisualMatch(
                        x=x,
                        y=y,
                        width=w,
                        height=h,
                        confidence=conf,
                    ))

            return matches

        except Exception as e:
            logger.error(f"OCR text detection failed: {e}")
            return []

    async def find_element_at_coordinates(
        self,
        x: float,
        y: float,
    ) -> Optional[Any]:
        """
        Find element at specific coordinates.

        Args:
            x: X coordinate
            y: Y coordinate

        Returns:
            Playwright ElementHandle or None
        """
        try:
            element = await self.page.evaluate_handle(
                f"document.elementFromPoint({x}, {y})"
            )
            if element:
                return element
            return None
        except Exception as e:
            logger.error(f"Failed to find element at ({x}, {y}): {e}")
            return None

    async def click_at_position(
        self,
        x: float,
        y: float,
    ) -> bool:
        """
        Click at specific screen coordinates.

        Args:
            x: X coordinate
            y: Y coordinate

        Returns:
            True if click succeeded
        """
        try:
            await self.page.mouse.click(x, y)
            return True
        except Exception as e:
            logger.error(f"Failed to click at ({x}, {y}): {e}")
            return False

    async def get_visual_selector(
        self,
        element,
    ) -> Optional[Selector]:
        """
        Create a visual selector for an element.

        Args:
            element: Playwright ElementHandle

        Returns:
            Selector with visual information
        """
        try:
            # Get bounding box
            bbox = await element.bounding_box()
            if not bbox:
                return None

            # Take element screenshot
            screenshot = await element.screenshot()
            screenshot_b64 = base64.b64encode(screenshot).decode("utf-8")

            return Selector(
                name="visual_selector",
                strategy=SelectorStrategy.VISUAL,
                value=f"visual:{bbox['x']},{bbox['y']},{bbox['width']},{bbox['height']}",
                confidence=0.8,
                description=f"Visual selector at ({bbox['x']}, {bbox['y']})",
            )

        except Exception as e:
            logger.error(f"Failed to create visual selector: {e}")
            return None

    async def compare_screenshots(
        self,
        screenshot1: bytes,
        screenshot2: bytes,
        threshold: float = 0.1,
    ) -> Tuple[bool, float]:
        """
        Compare two screenshots for visual differences.

        Args:
            screenshot1: First screenshot bytes
            screenshot2: Second screenshot bytes
            threshold: Difference threshold (0-1)

        Returns:
            Tuple of (is_similar, difference_score)
        """
        if not self._opencv_available:
            logger.warning("OpenCV not available for screenshot comparison")
            return True, 0.0

        try:
            import cv2
            import numpy as np

            # Decode images
            img1 = cv2.imdecode(np.frombuffer(screenshot1, dtype=np.uint8), cv2.IMREAD_COLOR)
            img2 = cv2.imdecode(np.frombuffer(screenshot2, dtype=np.uint8), cv2.IMREAD_COLOR)

            # Resize if needed
            if img1.shape != img2.shape:
                img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))

            # Calculate difference
            diff = cv2.absdiff(img1, img2)
            diff_score = np.mean(diff) / 255.0

            is_similar = diff_score < threshold
            return is_similar, diff_score

        except Exception as e:
            logger.error(f"Screenshot comparison failed: {e}")
            return True, 0.0

    async def highlight_element(
        self,
        element,
        color: str = "red",
        duration: int = 1000,
    ) -> bool:
        """
        Highlight an element visually on the page.

        Args:
            element: Playwright ElementHandle
            color: Highlight color
            duration: Duration in milliseconds

        Returns:
            True if highlight succeeded
        """
        try:
            await element.evaluate(f"""
                (element) => {{
                    const originalOutline = element.style.outline;
                    element.style.outline = '3px solid {color}';
                    setTimeout(() => {{
                        element.style.outline = originalOutline;
                    }}, {duration});
                }}
            """)
            return True
        except Exception as e:
            logger.error(f"Failed to highlight element: {e}")
            return False

    async def capture_element_screenshot(
        self,
        element,
        save_path: Optional[str] = None,
    ) -> Optional[bytes]:
        """
        Capture a screenshot of a specific element.

        Args:
            element: Playwright ElementHandle
            save_path: Optional path to save screenshot

        Returns:
            Screenshot bytes or None
        """
        try:
            screenshot = await element.screenshot(path=save_path)
            return screenshot
        except Exception as e:
            logger.error(f"Failed to capture element screenshot: {e}")
            return None
