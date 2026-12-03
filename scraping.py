import time
import random
from io import BytesIO
from PIL import Image
import pytesseract
from bs4 import BeautifulSoup
from patchright.sync_api import sync_playwright

TARGET_IDS = ["2738527"]  # Add more IDs here for your learning run
BASE_URL = "https://www.nmlsconsumeraccess.org/EntityDetails.aspx/INDIVIDUAL"


def solve_captcha(page) -> bool:
    """
    Automates CAPTCHA resolution using local Tesseract OCR, filling the input,
    submitting the form, and verifying challenge clearance.
    """
    captcha_img = page.locator("img[id*='captcha' i], img[alt*='captcha' i]")
    if captcha_img.count() > 0 and captcha_img.first.is_visible():
        try:
            img_bytes = captcha_img.first.screenshot()
            image = Image.open(BytesIO(img_bytes))
            ocr_text = pytesseract.image_to_string(image).strip()
            print(f"Tesseract OCR extracted CAPTCHA text: '{ocr_text}'")

            # Fill CAPTCHA input field
            captcha_input = page.locator("input[id*='captcha' i]")
            if captcha_input.count() > 0 and captcha_input.first.is_visible():
                captcha_input.first.fill(ocr_text)

            # Submit form
            submit_btn = page.locator("input[type='submit'], button[type='submit']")
            if submit_btn.count() > 0 and submit_btn.first.is_visible():
                submit_btn.first.click()
                page.wait_for_load_state("networkidle")

            # Verify challenge is cleared
            if captcha_img.count() == 0 or not captcha_img.first.is_visible():
                print("CAPTCHA successfully bypassed via Tesseract OCR.")
                return True
            else:
                print("CAPTCHA element still visible after submission.")
                return False
        except Exception as e:
            print(f"Error during automated Tesseract CAPTCHA resolution: {e}")
            return False

    if len(page.frames) > 1:
        print(f"Detected {len(page.frames) - 1} child frame(s); inspect frame URLs in DevTools.")
        return True

    return False


def expand_dropdowns(page) -> None:
    """Clicks visible expand/accordion buttons before grabbing HTML."""
    triggers = page.locator("button[aria-expanded='false'], a[id*='expand' i], button[id*='expand' i]")
    total = triggers.count()

    for idx in range(total):
        el = triggers.nth(idx)
        if el.is_visible():
            el.click()
            page.wait_for_timeout(400)


def parse_entity_html(html: str, nmls_id: str) -> dict:
    """Parses rendered HTML with BeautifulSoup."""
    soup = BeautifulSoup(html, "html.parser")
    title_text = soup.title.get_text(strip=True) if soup.title else ""
    tables = soup.find_all("table")
    return {
        "nmls_id": nmls_id,
        "page_title": title_text,
        "table_count": len(tables),
    }


def process_entity(page, nmls_id: str) -> dict:
    """Navigates, checks CAPTCHA, expands accordions, and parses entity HTML with error boundary."""
    url = f"{BASE_URL}/{nmls_id}"
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_load_state("networkidle", timeout=15000)

        if solve_captcha(page):
            page.wait_for_load_state("networkidle")

        expand_dropdowns(page)
        html = page.content()
        return parse_entity_html(html, nmls_id)
    except Exception as e:
        print(f"Error processing entity {nmls_id}: {e}")
        try:
            screenshot_path = f"error_{nmls_id}.png"
            page.screenshot(path=screenshot_path)
            print(f"Saved debug screenshot to {screenshot_path}")
        except Exception as screenshot_err:
            print(f"Failed to save debug screenshot: {screenshot_err}")
        return None


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        for idx, nmls_id in enumerate(TARGET_IDS):
            record = process_entity(page, nmls_id)
            if record:
                print("Scraped:", record)

            if idx < len(TARGET_IDS) - 1:
                delay = random.uniform(2.0, 5.0)
                time.sleep(delay)

        browser.close()


if __name__ == "__main__":
    main()
