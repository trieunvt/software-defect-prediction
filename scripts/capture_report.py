"""Exercise the live role workflows and save report screenshots (demo accounts)."""
import argparse
import asyncio
import tempfile
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent


async def run(url, output):
    output.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True, args=["--no-sandbox"])
        page = await browser.new_page(viewport={"width": 1440, "height": 1050}, device_scale_factor=1)
        failures = []
        page.on("pageerror", lambda error: failures.append(str(error)))

        async def shot(name):
            await page.evaluate("document.activeElement?.blur(); window.scrollTo(0, 0)")
            await page.wait_for_timeout(150)
            assert await page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            await page.screenshot(path=str(output / name), full_page=True)

        async def navigate(page_id):
            await page.locator(f'#navigation a[href="#{page_id}"]').click()
            await page.locator(f'#page-{page_id}:not([hidden])').wait_for()
            # Each page renders its data after the request completes.
            await page.wait_for_load_state("networkidle")
            assert not await page.locator("#page-message.error").is_visible(), await page.locator("#page-message").inner_text()

        async def login(role):
            account = {"User": ("user", "user"), "Admin": ("admin", "admin"),
                       "Data Scientist": ("scientist", "scientist")}[role]
            await page.locator("#login-email").fill(account[0] + "@modulescope.local")
            await page.locator("#login-password").fill("ModuleScope-" + account[1] + "-2026")
            await page.locator('#login-form button[type="submit"]').click()
            await page.locator("#workspace:not([hidden])").wait_for()
            await page.wait_for_load_state("networkidle")
            assert await page.locator("#session-role").inner_text() == role

        await page.goto(url)
        await page.wait_for_load_state("networkidle")
        await shot("01-sign-in.png")
        await login("User")
        assert await page.locator("#navigation a").count() == 4
        await navigate("predict")
        for index in (0, 1):
            await page.locator("#example-select").select_option(str(index))
            await page.locator("#source-file").fill("JM1 reference example — " + ("clean" if index == 0 else "defective"))
            await page.locator('#prediction-form button[type="submit"]').click()
            await page.locator("#result-feedback").wait_for()
            await page.wait_for_load_state("networkidle")
            response = await page.request.get(url + "/api/history?limit=1")
            record = (await response.json())["items"][0]
            correct = record["predicted_defects"] == bool(index)
            await page.locator(f'#result-feedback button[data-correct="{str(correct).lower()}"]').click()
            await page.locator("#result-note").fill("Observed label from the supplied JM1 reference example.")
            await page.locator('#result-feedback button[type="submit"]').click()
            await page.get_by_text("Feedback saved.", exact=True).wait_for()
        await shot("03-prediction.png")
        await navigate("overview")
        await shot("02-user-overview.png")
        await navigate("history")
        await page.locator("[data-detail]").first.click()
        await page.locator("#detail-feedback").wait_for()
        await shot("04-history.png")
        await page.locator("#logout").click()
        await page.locator("#login-view:not([hidden])").wait_for()
        await login("Data Scientist")
        await navigate("performance")
        await page.locator("#performance-stats .summary-item").first.wait_for()
        await shot("05-performance.png")
        await navigate("data")
        async with page.expect_download() as pending:
            await page.locator("#export-feedback").click()
        download = await pending.value
        assert download.suggested_filename == "feedbacks.csv"
        await shot("07-data.png")
        await navigate("model")
        await page.locator("#model-details dd").first.wait_for()
        candidate = ROOT / "demo-assets" / "candidate.pkl"
        if candidate.exists():
            await page.locator("#model-file").set_input_files(candidate)
            await page.locator("#upload-confirm").check()
            await page.locator('#upload-form button[type="submit"]').click()
            await page.locator("[data-activate]").first.wait_for(timeout=60000)
            page.once("dialog", lambda dialog: dialog.accept())
            await page.locator("[data-activate]").first.click()
            await page.get_by_text("Candidate activated.", exact=True).wait_for(timeout=60000)
        await shot("06-model.png")
        await page.locator("#logout").click()
        await page.locator("#login-view:not([hidden])").wait_for()
        await login("Admin")
        assert await page.locator('#navigation a[href="#predict"]').count() == 0
        await navigate("accounts")
        # Unique report-only account name makes repeated runs non-destructive.
        suffix = datetime.now().strftime("%Y%m%d%H%M%S")
        form = page.locator("#account-form")
        await form.locator('[name="name"]').fill("Report reviewer")
        await form.locator('[name="email"]').fill("report-" + suffix + "@modulescope.local")
        await form.locator('[name="password"]').fill("Workspace-reviewer-2026")
        await form.locator('button[type="submit"]').click()
        await page.get_by_text("Account created.", exact=True).wait_for()
        row = page.locator("#account-rows tr").filter(has_text="report-" + suffix)
        await row.locator("[data-edit]").click()
        await page.locator('#edit-account-form [name="role"]').select_option("Data Scientist")
        await page.locator("#edit-account-form .primary").click()
        await page.get_by_text("Account updated. Existing sessions have been revoked.", exact=True).wait_for()
        await row.locator("[data-lock]").click()
        await page.get_by_text("Account locked. Existing sessions have been revoked.", exact=True).wait_for()
        await shot("08-accounts.png")
        await navigate("logs")
        await page.locator("#log-rows tr").first.wait_for()
        await shot("09-system-log.png")
        await navigate("account")
        await shot("11-account.png")
        # Validate self-service password change without leaving changed demo credentials.
        original = "ModuleScope-admin-2026"
        changed = "ModuleScope-admin-changed"
        for old, new in ((original, changed), (changed, original)):
            await page.locator("#current-password").fill(old)
            await page.locator("#new-password").fill(new)
            await page.locator("#confirm-password").fill(new)
            await page.locator('#password-form button[type="submit"]').click()
            await page.locator("#login-view:not([hidden])").wait_for()
            await page.locator("#login-email").fill("admin@modulescope.local")
            await page.locator("#login-password").fill(new)
            await page.locator('#login-form button[type="submit"]').click()
            await page.locator("#workspace:not([hidden])").wait_for()
            await navigate("account")
        assert not failures, failures
        await browser.close()
        print("PASS: user prediction + feedback + history; DS export + model; admin create/edit/lock.")
        print("Saved report screens:", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", type=Path, default=Path(tempfile.gettempdir()) / "modulescope-baseline-ui")
    args = parser.parse_args()
    asyncio.run(run(args.url.rstrip("/"), args.output))
