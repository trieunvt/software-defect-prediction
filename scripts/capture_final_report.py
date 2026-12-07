"""Capture current report screens on an explicitly supplied disposable demo instance."""
import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from playwright.async_api import async_playwright
from check_review_ui import check

ROOT = Path(__file__).resolve().parents[1]


async def capture(url, output):
    output.mkdir(parents=True, exist_ok=True)
    await check(url, ROOT / "demo-assets/candidate.pkl", ROOT / "demo-assets", output / "workflows")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        page = await browser.new_page(viewport={"width": 1440, "height": 1050}, device_scale_factor=1.5)
        errors=[]
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto(url)

        async def shot(name, selector="#main", max_height=None):
            await page.wait_for_load_state("networkidle")
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(150)
            await page.evaluate("document.activeElement?.blur()")
            element = page.locator(selector)
            if max_height:
                await element.scroll_into_view_if_needed()
                box = await element.bounding_box()
                scroll = await page.evaluate("window.scrollY")
                await page.screenshot(path=str(output / name), animations="disabled", clip={
                    "x":box["x"], "y":box["y"]+scroll, "width":box["width"],
                    "height":min(box["height"],max_height)})
            else:
                await element.screenshot(path=str(output / name), animations="disabled")

        async def login(role):
            await page.locator("#login-email").fill(role+"@modulescope.local")
            await page.locator("#login-password").fill("ModuleScope-"+role+"-2026")
            await page.locator('#login-form button[type="submit"]').click()
            await page.locator("#workspace:not([hidden])").wait_for()
            await page.wait_for_load_state("networkidle")

        async def go(name):
            await page.locator(f'#navigation a[href="#{name}"]').click()
            await page.locator(f'#page-{name}:not([hidden])').wait_for()
            await page.wait_for_load_state("networkidle")

        await shot("sign-in.png", "#login-view")
        await login("user")
        await go("overview"); await shot("overview.png", max_height=850)
        await go("predict")
        await page.locator("#metric-fields input").nth(20).wait_for(state="attached")
        await shot("metrics-form.png", "#prediction-form")
        await shot("mccabe-fields.png", ".metric-group >> nth=0")
        # Use a real JM1 observation with varied metrics for the printed example.
        from app.ml import load_dataset
        from app.features import FEATURES
        frame, _ = load_dataset()
        observation = frame.loc[(frame.defects == 1) & (frame["loc"] > 10)].iloc[0]
        await page.locator("#source-file").fill(
            f"JM1 reference row {observation.name} (observed defective)")
        for feature in FEATURES:
            await page.locator("#metric-" + feature["key"]).fill(str(float(observation[feature["column"]])))
        await page.locator('#prediction-form button[type="submit"]').click()
        await page.locator("#result-feedback").wait_for()
        await shot("prediction-result.png", "#prediction-result")
        await shot("result-metadata.png", "#prediction-result > .details")
        await shot("local-effect-chart.png", "#prediction-result .metric-chart")
        await shot("local-effect-table.png", "#prediction-result .explanation .table-wrap")
        await shot("feedback-form.png", "#result-feedback")
        await go("history"); await shot("history.png", max_height=680)
        await page.locator("[data-detail]").first.click()
        await page.locator("#detail-feedback").wait_for()
        await shot("history-detail.png", "#history-detail")
        await go("account"); await shot("my-account.png")
        await page.locator("#logout").click()
        await login("scientist")
        await go("performance")
        await shot("performance.png")
        for name,selector in [("trend.png","#performance-trend"),("drift-chart.png","#drift-chart"),
                              ("drift-table.png","#drift-table")]:
            await shot(name,selector)
        await go("data"); await shot("dataset-feedback.png", max_height=800)
        await go("model")
        await page.locator("#feature-importance svg").wait_for(timeout=60000)
        await shot("model.png")
        await shot("global-importance.png","#feature-importance")
        await shot("candidates.png","#model-candidates")
        await page.locator("#logout").click()
        await login("admin")
        await go("accounts"); await shot("accounts.png", max_height=850)
        await go("logs"); await shot("system-log.png", max_height=800)
        assert not errors,errors
        await browser.close()
    (output / "capture.json").write_text(json.dumps({
        "captured_at":datetime.now(timezone.utc).isoformat(),
        "workspace":"Disposable demo instance; no production records used",
        "viewport":[1440,1050],"device_scale_factor":1.5,
        "screenshots":sorted(str(p.relative_to(output)) for p in output.rglob('*.png')),
        "checks":"CSV preview/commit, feedback, model validation/activation/rollback and role navigation passed"},indent=2)+"\n")
    print("Saved final report screenshots:",output)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url",required=True,help="Disposable demo workspace; this script writes demo records")
    parser.add_argument("--output",type=Path,default=ROOT/"reports/final/assets/ui")
    args=parser.parse_args()
    asyncio.run(capture(args.url.rstrip('/'),args.output.resolve()))
