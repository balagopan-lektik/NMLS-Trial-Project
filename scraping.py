import time
import random
from io import BytesIO
from PIL import Image, ImageEnhance, ImageOps
import numpy as np
import easyocr
from bs4 import BeautifulSoup
from patchright.sync_api import sync_playwright

TARGET_IDS = ["2738527"]  # Add more IDs here for your learning run
BASE_URL = "https://www.nmlsconsumeraccess.org/EntityDetails.aspx/INDIVIDUAL"

# Initialize EasyOCR Reader once (loads English model weights)
print("Initializing EasyOCR reader...")
READER = easyocr.Reader(['en'], gpu=False)
print("EasyOCR reader initialized.")


def preprocess_captcha_image(img_bytes: bytes) -> Image.Image:
    """
    Preprocesses CAPTCHA screenshot bytes with color inversion to produce
    dark text on a clean white background:
    1. Loads into PIL Image.
    2. Converts to grayscale ('L').
    3. Inverts colors (ImageOps.invert) so dark text appears on a white canvas.
    4. Resizes/upscales 3x using LANCZOS resampling.
    5. Enhances contrast smoothly.
    """
    image = Image.open(BytesIO(img_bytes))
    gray = image.convert("L")
    inverted = ImageOps.invert(gray)
    w, h = inverted.size
    upscaled = inverted.resize((w * 3, h * 3), Image.Resampling.LANCZOS)
    enhancer = ImageEnhance.Contrast(upscaled)
    enhanced = enhancer.enhance(2.0)
    return enhanced


def solve_captcha(page) -> bool:
    """
    Automates CAPTCHA resolution using EasyOCR deep learning inference with
    token-level configuration (`paragraph=False`), filling the input, submitting the form,
    and verifying challenge clearance.
    """
    captcha_img = page.locator("img[id*='captcha' i], img[alt*='captcha' i]")
    if captcha_img.count() > 0 and captcha_img.first.is_visible():
        try:
            img_bytes = captcha_img.first.screenshot()
            processed_img = preprocess_captcha_image(img_bytes)
            processed_img.save("processed_captcha.png")

            # Convert PIL Image to numpy array for EasyOCR
            img_np = np.array(processed_img)
            
            # EasyOCR inference configured for character/token-level recognition
            results = READER.readtext(
                img_np,
                detail=0,
                allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789',
                paragraph=False,
                contrast_ths=0.1,
                adjust_contrast=0.5
            )
            ocr_text = "".join(results).strip()
            print(f"EasyOCR (Inverted Preprocessing) extracted CAPTCHA text: '{ocr_text}'")

            if not ocr_text:
                print("EasyOCR returned empty string. Cannot submit empty CAPTCHA.")
                return False

            captcha_input = page.locator("input[id*='captcha' i]")
            if captcha_input.count() > 0 and captcha_input.first.is_visible():
                captcha_input.first.fill(ocr_text)

            submit_btn = page.locator("input[type='submit'], button[type='submit']")
            if submit_btn.count() > 0 and submit_btn.first.is_visible():
                submit_btn.first.click()
                page.wait_for_load_state("networkidle")

            if captcha_img.count() == 0 or not captcha_img.first.is_visible():
                print("CAPTCHA successfully bypassed via EasyOCR.")
                return True
            else:
                print("CAPTCHA element still visible after submission.")
                return False
        except Exception as e:
            print(f"Error during automated EasyOCR CAPTCHA resolution: {e}")
            return False

    if len(page.frames) > 1:
        print(f"Detected {len(page.frames) - 1} child frame(s); inspect frame URLs in DevTools.")
        return True

    return True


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
    """Parses rendered HTML with BeautifulSoup into comprehensive structured data."""
    soup = BeautifulSoup(html, "html.parser")
    title_text = soup.title.get_text(strip=True) if soup.title else ""

    parsed_tables = []
    for table in soup.find_all("table"):
        headers = [th.get_text(strip=True) for th in table.find_all("th")]
        rows = []
        for tr in table.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all("td")]
            if cells:
                if headers and len(headers) == len(cells):
                    rows.append(dict(zip(headers, cells)))
                else:
                    rows.append({"cells": cells})
        parsed_tables.append({
            "headers": headers,
            "rows": rows
        })

    attributes = {}
    for dt in soup.find_all("dt"):
        dd = dt.find_next_sibling("dd")
        if dd:
            attributes[dt.get_text(strip=True)] = dd.get_text(strip=True)

    return {
        "nmls_id": nmls_id,
        "page_title": title_text,
        "attributes": attributes,
        "tables": parsed_tables,
    }


def process_entity(page, nmls_id: str) -> dict:
    """Navigates, checks CAPTCHA, strictly enforces gate clearance, expands accordions, and parses entity HTML."""
    url = f"{BASE_URL}/{nmls_id}"
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_load_state("networkidle", timeout=15000)

        captcha_present_init = page.locator("img[id*='captcha' i], img[alt*='captcha' i]").count() > 0
        if captcha_present_init:
            solved = solve_captcha(page)
            if not solved:
                print(f"ABORTING scraping for ID {nmls_id}: CAPTCHA challenge gate could not be bypassed.")
                page.screenshot(path=f"gate_blocked_{nmls_id}.png")
                return None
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
                print("\n" + "="*50)
                print(f"COMPREHENSIVE SCRAPED RECORD FOR ID: {nmls_id}")
                print("="*50)
                import pprint
                pprint.pprint(record)
                print("="*50 + "\n")
            else:
                print(f"Skipped parsing for ID {nmls_id} due to gate block or error.\n")

            if idx < len(TARGET_IDS) - 1:
                delay = random.uniform(2.0, 5.0)
                time.sleep(delay)

        browser.close()


if __name__ == "__main__":
    main()
