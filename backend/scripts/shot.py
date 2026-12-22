"""Headless browser check: open a page, run steps, save a screenshot, print console errors.

usage: .venv/bin/python scripts/shot.py URL OUT.png [step ...]
steps: a key name (ArrowDown), click:<css>, wait:<ms>, type:<text>
"""
import asyncio
import sys

from playwright.async_api import async_playwright


async def main(url, out, steps, w=1600, h=950):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": w, "height": h})
        logs = []
        pg.on("console", lambda m: logs.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: logs.append(f"PAGEERROR: {e}"))
        await pg.goto(url)
        await pg.wait_for_timeout(1500)
        for s in steps:
            if s.startswith("click:"):
                await pg.click(s[6:])
            elif s.startswith("wait:"):
                await pg.wait_for_timeout(int(s[5:]))
            elif s.startswith("type:"):
                await pg.keyboard.type(s[5:])
            else:
                await pg.keyboard.press(s)
            await pg.wait_for_timeout(300)
        await pg.screenshot(path=out)
        for line in logs:
            print(line)
        await b.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2], sys.argv[3:]))
