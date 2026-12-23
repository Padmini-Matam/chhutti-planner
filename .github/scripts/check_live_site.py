"""Check the live Streamlit UI independently of its HTTP status."""

import re

from playwright.sync_api import expect, sync_playwright


def check_site(url: str) -> None:
    """Require a completed Welcome screen without Streamlit error boxes."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            response = page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            assert response is not None and response.ok, response

            # Community Cloud embeds the app in its own iframe. Local Streamlit
            # serves the same UI directly, so support either entry point.
            app_frame = page.locator('iframe[title="streamlitApp"]')
            direct_app = page.get_by_test_id("stApp")
            wake_name = re.compile("get this app back up", re.I)
            outer_wake = page.get_by_role("button", name=wake_name)
            app_frame.or_(direct_app).or_(outer_wake).first.wait_for(
                state="visible", timeout=180_000
            )
            if outer_wake.is_visible():
                outer_wake.click()
                app_frame.or_(direct_app).first.wait_for(state="visible", timeout=180_000)
            app = app_frame.content_frame if app_frame.is_visible() else page

            headline = app.get_by_role(
                "heading", name="Can I take leave without falling short?", exact=True
            )
            # Welcome has no Streamlit alerts. Include both alert and exception
            # variants, including the redacted Cloud error element.
            errors = app.locator(
                '[data-testid="stException"], [data-testid="stAlert"], '
                '[data-testid="stAlertContentError"]'
            )
            wake = app.get_by_role("button", name=wake_name)
            headline.or_(errors).or_(wake).first.wait_for(state="visible", timeout=180_000)
            if wake.is_visible():
                wake.click()
                headline.or_(errors).first.wait_for(state="visible", timeout=180_000)

            expect(errors).to_have_count(0)
            expect(app.get_by_test_id("stApp")).to_have_attribute(
                "data-test-script-state", "notRunning", timeout=60_000
            )
            expect(headline).to_be_visible()
            expect(errors).to_have_count(0)
            print("Welcome page rendered without Streamlit errors.")
        finally:
            browser.close()


if __name__ == "__main__":
    check_site("https://chhutti.streamlit.app/")
