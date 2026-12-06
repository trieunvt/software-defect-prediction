"""Check review workflows on an explicitly supplied, disposable demo workspace."""
import argparse
import asyncio
import sys
import re
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]


async def check(url, candidate, assets, output):
    sys.path.insert(0, str(ROOT))
    from app.ml import load_dataset
    reference_frame, _ = load_dataset()
    content = (assets / "modules-valid.csv").read_bytes()
    broken = (assets / "modules-invalid.csv").read_bytes()
    output.mkdir(parents=True, exist_ok=True)
    failures = []
    expected_upload_rejection = [False]
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True, args=["--no-sandbox"])
        page = await browser.new_page(viewport={"width": 1520, "height": 1080})
        page.on("pageerror", lambda error: failures.append(str(error)))
        page.on("response", lambda response: failures.append(f"HTTP {response.status}: {response.url}")
                if response.status >= 400 and not (response.status == 401 and response.url.endswith('/api/auth/me'))
                and not (expected_upload_rejection[0] and response.status == 422 and response.url.endswith('/api/model/upload')) else None)
        page.on("dialog", lambda dialog: dialog.accept())
        await page.goto(url)

        async def login(email, password):
            await page.locator("#login-email").fill(email)
            await page.locator("#login-password").fill(password)
            await page.locator('#login-form button[type="submit"]').click()
            await page.locator("#workspace:not([hidden])").wait_for()
            await page.wait_for_load_state("networkidle")

        async def navigate(name):
            await page.locator(f'#navigation a[href="#{name}"]').click()
            await page.wait_for_load_state("networkidle")
            await page.locator(f'#page-{name}:not([hidden])').wait_for()
            assert not await page.locator("#page-message.error").is_visible(), await page.locator("#page-message").inner_text()

        async def shot(name, selector=None):
            await page.locator("#main").click(position={"x": 5, "y": 5})
            assert await page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            if selector:
                await page.locator(selector).screenshot(path=str(output / name))
            else:
                await page.screenshot(path=str(output / name), full_page=True)

        await login("user@modulescope.local", "ModuleScope-user-2026")
        prior_count = (await (await page.request.get(url + "/api/stats")).json())["predictions"]
        await navigate("predict")
        await page.locator("#example-select").select_option("1")
        await page.locator('#prediction-form button[type="submit"]').click()
        await page.locator("#result-feedback").wait_for()
        assert await page.locator(".explanation .metric-chart").is_visible()
        await shot("01-prediction-explanation.png", ".result-panel")

        await page.locator(".import-panel > summary").click()
        template = await page.request.get(url + "/api/batch/template.csv")
        assert template.ok
        assert content == await template.body(), "Prepared CSV differs from the current JM1 template."
        await page.locator("#batch-file").set_input_files({"name": "invalid.csv", "mimeType": "text/csv", "buffer": broken})
        await page.locator('#batch-form button[type="submit"]').click()
        await page.get_by_text("1 invalid rows", exact=False).wait_for()
        assert await page.locator("#batch-run").is_disabled()
        await shot("02-csv-validation.png", ".import-panel")
        await page.locator("#batch-file").set_input_files({"name": "modules.csv", "mimeType": "text/csv", "buffer": content})
        await page.locator('#batch-form button[type="submit"]').click()
        await page.get_by_text("32 valid rows, 0 invalid rows", exact=False).wait_for()
        await page.locator("#batch-confirm").check()
        await page.locator("#batch-run").click()
        await page.locator("#batch-download").wait_for()
        async with page.expect_download() as pending:
            await page.locator("#batch-download").click()
        assert (await pending.value).suggested_filename == "batch-results.csv"
        await shot("03-batch-completed.png", ".import-panel")

        records = (await (await page.request.get(url + "/api/history?limit=100")).json())["items"]
        for record in records[:8]:
            if record["source_file"].startswith("JM1 reference row "):
                row_number = int(re.search(r"JM1 reference row (\d+)", record["source_file"])[1])
                actual = bool(reference_frame.loc[row_number, "defects"])
            else:
                continue  # Feedback requires a known JM1 observation.
            response = await page.request.post(url + "/api/feedback", data={
                "prediction_id": record["prediction_id"], "correct": record["predicted_defects"] == actual,
                "note": "Observed label from the supplied JM1 reference example; demo, not independent quality evaluation."})
            assert response.ok
        await page.locator("#logout").click()
        await login("scientist@modulescope.local", "ModuleScope-scientist-2026")
        await navigate("performance")
        await page.locator("#drift-chart svg").wait_for()
        await shot("04-performance-and-drift.png")
        assert str(prior_count + 33) + " submitted modules" in await page.locator("#drift-summary").inner_text()
        await page.locator("#performance-period").select_option("month")
        await page.locator("#refresh-performance").click()
        await page.wait_for_load_state("networkidle")

        await navigate("model")
        await page.locator("#feature-importance svg").wait_for(timeout=60000)
        before = (await (await page.request.get(url + "/api/model")).json())["version"]
        expected_upload_rejection[0] = True
        await page.locator("#model-file").set_input_files({"name": "broken.pkl", "mimeType": "application/octet-stream", "buffer": b"not a model"})
        await page.locator("#upload-confirm").check()
        await page.locator('#upload-form button[type="submit"]').click()
        await page.locator("#page-message.error:not([hidden])").wait_for(timeout=60000)
        assert "rejected" in await page.locator("#model-candidates").inner_text()
        assert (await (await page.request.get(url + "/api/model")).json())["version"] == before
        expected_upload_rejection[0] = False
        await page.locator("#model-file").set_input_files(candidate)
        await page.locator("#upload-confirm").check()
        await page.locator('#upload-form button[type="submit"]').click()
        activate = page.locator("[data-activate]").first
        await activate.wait_for(timeout=60000)
        assert (await (await page.request.get(url + "/api/model")).json())["version"] == before
        await shot("05-model-validation-and-importance.png")
        await activate.click()
        await page.get_by_text("Candidate activated.", exact=True).wait_for(timeout=60000)
        await page.locator(f'[data-rollback="{before}"]').click()
        await page.get_by_text("Archived model restored. History retains each original version.", exact=True).wait_for(timeout=60000)
        assert (await (await page.request.get(url + "/api/model")).json())["version"] == before
        await shot("06-rollback.png")
        assert not failures, failures
        await browser.close()
    print("PASS: explanation, CSV errors, batch commit/download, time report, drift, staged upload, activation and rollback; no browser errors.")
    print("Screenshots:", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="Disposable demo workspace URL")
    parser.add_argument("--candidate", type=Path, default=ROOT / "demo-assets" / "candidate.pkl")
    parser.add_argument("--assets", type=Path, default=ROOT / "demo-assets")
    parser.add_argument("--output", type=Path, default=Path(tempfile.gettempdir()) / "modulescope-review-ui")
    args = parser.parse_args()
    asyncio.run(check(args.url.rstrip("/"), args.candidate, args.assets, args.output))
