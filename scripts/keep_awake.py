"""Visit the Streamlit Community Cloud app so it does not go to sleep.

Run on a schedule by .github/workflows/keep-awake.yml. Opens the app in a
headless browser; if the "app is asleep" page is shown, clicks the wake-up
button and waits for the app to load.
"""

import os
import sys

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

APP_URL = os.environ.get("APP_URL", "https://rubric-feedback-companion.streamlit.app/")
WAKE_BUTTON = "button:has-text('get this app back up')"


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(APP_URL, wait_until="domcontentloaded", timeout=60_000)

        try:
            page.locator(WAKE_BUTTON).click(timeout=15_000)
            print("App was asleep; clicked wake-up button.")
        except PlaywrightTimeout:
            print("App is awake.")

        # The app itself renders inside an iframe on *.streamlit.app.
        try:
            page.frame_locator("iframe[title='streamlitApp']").locator("[data-testid='stApp']").wait_for(timeout=180_000)
            print("App loaded.")
        except PlaywrightTimeout:
            print("App did not finish loading within 3 minutes.", file=sys.stderr)
            browser.close()
            return 1

        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
