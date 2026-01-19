import asyncio
from dataclasses import dataclass
from typing import Optional, Dict, Any

from playwright.async_api import async_playwright, Browser, Page, BrowserContext


@dataclass
class BrowserState:
    screenshot: bytes
    accessibility_tree: str
    url: str
    title: str


class BrowserManager:
    def __init__(self):
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        
    async def start(
        self,
        headless: bool = False,
        viewport_width: int = 1280,
        viewport_height: int = 900,
        slow_mo: int = 50
    ) -> None:
        self._playwright = await async_playwright().start()
        
        self._browser = await self._playwright.chromium.launch(
            headless=headless,
            slow_mo=slow_mo,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ]
        )
        
        self._context = await self._browser.new_context(
            viewport={"width": viewport_width, "height": viewport_height},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="en-US",
        )
        
        self._page = await self._context.new_page()
        self._page.set_default_timeout(30000)
        
    async def go_to(self, url: str) -> None:
        if not self._page:
            raise RuntimeError("Browser not started. Call start() first.")
            
        await self._page.goto(url, wait_until="domcontentloaded")
        await asyncio.sleep(1.5)
        
    async def click_at(self, x: int, y: int) -> None:
        if not self._page:
            raise RuntimeError("Browser not started. Call start() first.")
            
        await self._page.mouse.click(x, y)
        await asyncio.sleep(0.8)
        
    async def double_click_at(self, x: int, y: int) -> None:
        if not self._page:
            raise RuntimeError("Browser not started. Call start() first.")
            
        await self._page.mouse.dblclick(x, y)
        await asyncio.sleep(0.5)
        
    async def type_text(self, text: str, press_enter: bool = False) -> None:
        if not self._page:
            raise RuntimeError("Browser not started. Call start() first.")
            
        await self._page.keyboard.type(text, delay=50)
        
        if press_enter:
            await asyncio.sleep(0.2)
            await self._page.keyboard.press("Enter")
            await asyncio.sleep(1.0)
            
    async def press_key(self, key: str) -> None:
        if not self._page:
            raise RuntimeError("Browser not started. Call start() first.")
            
        await self._page.keyboard.press(key)
        await asyncio.sleep(0.3)
        
    async def scroll(self, direction: str, amount: int = 500) -> None:
        if not self._page:
            raise RuntimeError("Browser not started. Call start() first.")
            
        delta = -amount if direction == "up" else amount
        await self._page.mouse.wheel(0, delta)
        await asyncio.sleep(0.5)
        
    async def get_state(self) -> BrowserState:
        if not self._page:
            raise RuntimeError("Browser not started. Call start() first.")
            
        screenshot = await self._page.screenshot(type="png", full_page=False)
        a11y_snapshot = await self._page.accessibility.snapshot()
        a11y_text = self._format_accessibility_tree(a11y_snapshot)
        
        return BrowserState(
            screenshot=screenshot,
            accessibility_tree=a11y_text,
            url=self._page.url,
            title=await self._page.title(),
        )
        
    def _format_accessibility_tree(
        self,
        node: Optional[Dict[str, Any]],
        indent: int = 0
    ) -> str:
        if not node:
            return "Page is empty or loading..."
            
        lines = []
        prefix = "  " * indent
        
        role = node.get("role", "")
        name = node.get("name", "")
        value = node.get("value", "")
        
        if role:
            desc_parts = [f"[{role}]"]
            if name:
                display_name = name[:100] + "..." if len(name) > 100 else name
                desc_parts.append(f'"{display_name}"')
            if value:
                display_value = value[:50] + "..." if len(value) > 50 else value
                desc_parts.append(f"value={display_value}")
                
            lines.append(f"{prefix}{' '.join(desc_parts)}")
        
        children = node.get("children", [])
        for child in children:
            lines.append(self._format_accessibility_tree(child, indent + 1))
            
        return "\n".join(filter(None, lines))
        
    async def wait_for_load(self, timeout: int = 5000) -> None:
        if not self._page:
            raise RuntimeError("Browser not started. Call start() first.")
            
        try:
            await self._page.wait_for_load_state("networkidle", timeout=timeout)
        except Exception:
            pass
            
    async def close(self) -> None:
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
            
        self._page = None
        self._context = None
        self._browser = None
        self._playwright = None


if __name__ == "__main__":
    async def test():
        manager = BrowserManager()
        await manager.start(headless=False)
        
        await manager.go_to("https://www.google.com")
        state = await manager.get_state()
        
        print(f"URL: {state.url}")
        print(f"Title: {state.title}")
        print(f"Screenshot size: {len(state.screenshot)} bytes")
        print(f"\nAccessibility Tree:\n{state.accessibility_tree[:2000]}...")
        
        await asyncio.sleep(3)
        await manager.close()
        print("\n✓ Browser manager test complete!")
        
    asyncio.run(test())
