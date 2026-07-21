"""Headless render + layout extraction via Playwright.

Drives any page implementing the mosaic instrumentation contract:
  - wrapper element: data-m-screen="<name>", data-m-ready="true" when rendered
  - every DSL node element: data-m-path (index path, root "0") + data-m-type

Returns computed geometry + a fixed subset of computed styles per node, in
document order (which equals path order for a well-formed render).
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

READY_SELECTOR = '[data-m-ready="true"]'

# The computed-CSS surface the verifier grades on. Extend deliberately: every
# prop added here becomes assertable in expected-specs.
_EXTRACT_JS = """
() => {
  const wrapper = document.querySelector('[data-m-screen]');
  const nodes = Array.from(document.querySelectorAll('[data-m-path]')).map(el => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return {
      path: el.dataset.mPath,
      type: el.dataset.mType || null,
      rect: { x: r.x, y: r.y, width: r.width, height: r.height },
      styles: {
        display: cs.display,
        flexDirection: cs.flexDirection,
        flexGrow: cs.flexGrow,
        alignItems: cs.alignItems,
        gap: cs.gap,
        padding: cs.padding,
        fontSize: cs.fontSize,
        fontWeight: cs.fontWeight,
        lineHeight: cs.lineHeight,
        color: cs.color,
        backgroundColor: cs.backgroundColor,
        borderRadius: cs.borderRadius,
        borderColor: cs.borderColor,
      },
      text: el.textContent.trim(),
    };
  });
  return { screen: wrapper ? wrapper.dataset.mScreen : null, nodes };
}
"""


def render_and_extract(
    url: str,
    viewport: Sequence[int] = (390, 844),
    screenshot_path: Optional[Path] = None,
    timeout_ms: int = 15000,
) -> dict:
    """Load url headless, wait for the ready signal, extract the node tree.

    Raises RuntimeError if the ready signal never appears (renderer broken or
    page missing) — the caller decides how that scores.
    """
    width, height = viewport
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": width, "height": height})
            page.goto(url, timeout=timeout_ms)
            try:
                page.wait_for_selector(READY_SELECTOR, timeout=timeout_ms, state="attached")
            except PlaywrightTimeoutError:
                raise RuntimeError(
                    f"render never signalled data-m-ready within {timeout_ms}ms at {url}"
                ) from None
            result = page.evaluate(_EXTRACT_JS)
            result["nodes"].sort(key=lambda n: [int(i) for i in n["path"].split(".")])
            result["viewport"] = {"width": width, "height": height}
            if screenshot_path is not None:
                Path(screenshot_path).parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(screenshot_path))
            return result
        finally:
            browser.close()
