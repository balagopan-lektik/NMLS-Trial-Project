import time
import random
from functools import lru_cache
from datetime import datetime
from io import BytesIO
from typing import Callable

from PIL import Image, ImageEnhance, ImageOps
from bs4 import BeautifulSoup, Comment, Tag
from patchright.sync_api import sync_playwright

TARGET_IDS = ["2738527"]  # Add more IDs here for your learning run
ENTITY_TYPE = "INDIVIDUAL"  # Set to "COMPANY" for company IDs.
BASE_URL = "https://www.nmlsconsumeraccess.org/EntityDetails.aspx"
OCR_ENGINE = "ddddocr"  # Set to "easyocr" to use the previous recognizer.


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


@lru_cache(maxsize=2)
def get_captcha_recognizer(engine: str) -> Callable[[bytes], str]:
    if engine == "ddddocr":
        import ddddocr

        model = ddddocr.DdddOcr(show_ad=False)
        return model.classification
    if engine == "easyocr":
        import easyocr
        import numpy as np

        reader = easyocr.Reader(['en'], gpu=False)

        def recognize(image_bytes: bytes) -> str:
            processed_img = preprocess_captcha_image(image_bytes)
            processed_img.save("processed_captcha.png")
            results = reader.readtext(
                np.array(processed_img),
                detail=0,
                allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789',
                paragraph=False,
                contrast_ths=0.1,
                adjust_contrast=0.5
            )
            return "".join(results).strip()

        return recognize
    raise ValueError(f"Unsupported OCR engine: {engine!r}")


def solve_captcha(page) -> bool:
    """Recognize and submit a visible image CAPTCHA."""
    captcha_img = page.locator("img[id*='captcha' i], img[alt*='captcha' i]")
    if captcha_img.count() > 0 and captcha_img.first.is_visible():
        try:
            recognize = get_captcha_recognizer(OCR_ENGINE)
            img_bytes = captcha_img.first.screenshot()
            ocr_text = recognize(img_bytes).strip()
            print(f"{OCR_ENGINE} extracted CAPTCHA text: '{ocr_text}'")

            if not ocr_text:
                print(f"{OCR_ENGINE} returned empty text. Cannot submit CAPTCHA.")
                return False

            captcha_input = page.locator("input[id*='ctl00_MainContent_txtTuringText' i]")
            submit_btn = page.locator("input[id*='ctl00_MainContent_btnContinue' i]")
            if not captcha_input.count() or not captcha_input.first.is_visible():
                print("CAPTCHA input is missing or not visible.")
                return False
            if not submit_btn.count() or not submit_btn.first.is_visible():
                print("CAPTCHA submit button is missing or not visible.")
                return False
            captcha_input.first.fill(ocr_text)
            terms_checkbox = page.locator("[id='ctl00_MainContent_cbxAgreeToTerms']")
            if terms_checkbox.count() > 0:
                terms_checkbox.first.check()
            submit_btn.first.click()
            page.wait_for_load_state("networkidle")

            if captcha_img.count() == 0 or not captcha_img.first.is_visible():
                print("CAPTCHA element is no longer visible after submission.")
                return True
            else:
                print("CAPTCHA element still visible after submission.")
                return False
        except Exception as e:
            print(f"Error during {OCR_ENGINE} CAPTCHA resolution: {e}")
            return False

    if len(page.frames) > 1:
        print(f"Detected {len(page.frames) - 1} child frame(s); inspect frame URLs in DevTools.")
        return True

    return True


def _text(node) -> str:
    if node is None:
        return ""
    text = node if isinstance(node, str) else node.get_text()
    return " ".join(text.split())


def _value(node) -> str | None:
    text = _text(node).lstrip(":").strip()
    return None if text.lower() in ("", "none", "not provided") else text


def _date(text: str | None, warnings: list[str]) -> str | None:
    if not text:
        return None
    try:
        return datetime.strptime(text, "%m/%d/%Y").date().isoformat()
    except ValueError:
        warnings.append(f"Unrecognized date: {text}")
        return None


def _link(node) -> str | None:
    link = node.find("a", href=True) if node else None
    return link["href"] if link and not link["href"].startswith("#") else None


def _summary_fields(summary) -> dict:
    fields = {}
    for label in summary.find_all("td", class_="label"):
        value = label.find_next_sibling("td")
        if value is not None:
            fields[_text(label).rstrip(": ")] = value
    return fields


def _labelled_values(container):
    """Yield (label, value, link URL, row) for each span.label outside history blocks."""
    for label in container.find_all("span", class_="label"):
        if label.find_parent("div", class_="licenseStatusHst"):
            continue
        parts, url = [], None
        for sibling in label.next_siblings:
            if isinstance(sibling, Tag):
                if sibling.name == "br" or "label" in sibling.get("class", []):
                    break
                if sibling.name == "a":
                    url = sibling.get("href")
                elif url is None:
                    url = _link(sibling)
                parts.append(sibling.get_text())
            elif not isinstance(sibling, Comment):
                parts.append(str(sibling))
        yield _text(label).rstrip(": "), _value("".join(parts)), url, label.find_parent("tr")


_NAME_SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "v", "esq", "esq."}
_INACTIVE_TERMS = (
    "inactive",
    "previous",
    "prior",
    "terminated",
    "ended",
    "expired",
    "revoked",
    "no longer",
    "not active",
)


def _split_name(display_name: str | None) -> tuple[str | None, str | None, str | None]:
    """Split a normalized full name into (first_name, middle_name, last_name)."""
    if not display_name:
        return None, None, None
    tokens = display_name.split()
    if len(tokens) == 1:
        return tokens[0], None, None
    if len(tokens) == 2:
        return tokens[0], None, tokens[1]
    if tokens[-1].lower() in _NAME_SUFFIXES:
        last_name = f"{tokens[-2].rstrip(',')} {tokens[-1]}"
        middle_tokens = tokens[1:-2]
    else:
        last_name = tokens[-1]
        middle_tokens = tokens[1:-1]
    middle_name = " ".join(middle_tokens) if middle_tokens else None
    return tokens[0], middle_name, last_name


def _split_name_list(raw: str | None) -> list[str]:
    """Split semicolon-, newline-, or comma-delimited names while preserving suffixes."""
    if not raw:
        return []
    if ";" in raw or "\n" in raw or "\r" in raw:
        parts = [part.strip() for chunk in raw.splitlines() for part in chunk.split(";")]
        return [part for part in parts if part]
    if "," in raw:
        raw_parts = [part.strip() for part in raw.split(",") if part.strip()]
        merged: list[str] = []
        for part in raw_parts:
            if merged and part.lower() in _NAME_SUFFIXES:
                merged[-1] = f"{merged[-1]}, {part}"
            else:
                merged.append(part)
        return merged
    return [raw.strip()] if raw.strip() else []


def _individual_names(
    display_name: str | None,
    other_names: str | None,
    prior_other_names: str | None,
    prior_legal_names: str | None,
) -> list[dict]:
    """Build IndividualName-aligned records with deduplication per (name_type, name)."""
    records: list[dict] = []
    seen: set[tuple[str, str]] = set()
    groups = (
        ("LEGAL", [display_name] if display_name else []),
        ("OTHER", _split_name_list(other_names)),
        ("PRIOR_OTHER", _split_name_list(prior_other_names)),
        ("PRIOR_LEGAL", _split_name_list(prior_legal_names)),
    )
    for name_type, items in groups:
        for item in items:
            key = (name_type, item)
            if key in seen:
                continue
            seen.add(key)
            records.append({"name": item, "name_type": name_type})
    return records


def _detail_fields(details, warnings: list[str]) -> dict:
    """Read a collapsed details row: license attributes and represented companies."""
    attributes = {
        "license_number": None,
        "issue_date": None,
        "original_issue_date": None,
        "expiration_date": None,
        "license_status": None,
        "status_date": None,
        "renewed_through": None,
    }
    current, previous = [], []
    company = None
    keys = {
        "Company Legal Name": "company_legal_name",
        "NMLS ID": "company_nmls_id",
        "Primary Federal Regulator": "regulator",
        "Start Date": "start_date",
        "End Date": "end_date",
    }
    for label, value, url, row in _labelled_values(details):
        if label == "Company":
            company = {
                "company_name": value,
                "company_legal_name": None,
                "company_nmls_id": None,
                "regulator": None,
                "regulator_url": None,
                "start_date": None,
                "end_date": None,
            }
            is_previous = row is not None and "nonActiveSponsorRow" in row.get("class", [])
            (previous if is_previous else current).append(company)
        elif company is not None and label in keys:
            key = keys[label]
            company[key] = _date(value, warnings) if key.endswith("_date") else value
            if key == "regulator":
                company["regulator_url"] = url
        elif label == "License/Registration #":
            attributes["license_number"] = value
        elif label == "Issue Date":
            attributes["issue_date"] = _date(value, warnings)
        elif label == "Original Issue Date":
            attributes["original_issue_date"] = _date(value, warnings)
        elif label == "Expiration Date":
            attributes["expiration_date"] = _date(value, warnings)
        elif label == "Status":
            attributes["license_status"] = value
        elif label == "Status Date":
            attributes["status_date"] = _date(value, warnings)
        elif label == "Renewed Through":
            attributes["renewed_through"] = value
    for record in current + previous:
        if not record.get("company_nmls_id"):
            warnings.append(f"Represented company without NMLS ID: {record['company_name']}")
    return {
        **attributes,
        "current_representation": current,
        "previous_representation": previous,
        "status_history": _status_history(details, warnings),
    }


def _status_history(details, warnings: list[str]) -> list[dict]:
    history = []
    for block in details.find_all("div", class_="licenseStatusHst"):
        for table in block.find_all("table", class_="data"):
            header = table.find_previous("div", class_="groupingHeader")
            agency = None
            if header is not None and block in header.parents:
                agency = _value(header.find("span", class_="value"))
            for row in table.find_all("tr"):
                cells = [_value(cell) for cell in row.find_all("td", recursive=False)]
                if len(cells) < 3:
                    continue
                end_is_date = bool(cells[1]) and cells[1][0].isdigit()
                entry = {
                    "agency": agency,
                    "start_date": _date(cells[0], warnings),
                    "end_date": _date(cells[1], warnings) if end_is_date else None,
                    "end_status_label": None if end_is_date else cells[1],
                    "authorized_to_conduct_business": _yes_no(cells[2]),
                }
                if len(cells) > 3:
                    entry["temporary_authority_begin_date"] = _date(cells[3], warnings)
                history.append(entry)
    return history


def _yes_no(text: str | None) -> bool | None:
    return {"yes": True, "no": False}.get((text or "").lower())


def _expandable_rows(table, row_class: str, details_class: str, warnings: list[str]):
    for row in table.find_all("tr"):
        if row.find_parent("table") is not table:
            continue
        if row_class:
            if row_class not in row.get("class", []):
                continue
        elif details_class in row.get("class", []) or not row.find("td", recursive=False):
            continue
        cells = row.find_all("td", recursive=False)
        if len(cells) < 4:
            continue
        details = row.find_next_sibling("tr")
        if details is None or details_class not in details.get("class", []):
            details = None
            warnings.append(f"Missing details for: {_text(cells[0])}")
        yield cells, details


def _find_table(soup, heading: str):
    for header in soup.find_all("th"):
        if _text(header).startswith(heading):
            return header.find_parent("table")
    return None


def _find_section_table(soup, heading_terms: tuple[str, ...]):
    """Find the first data table following a section heading matching heading_terms."""
    for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "div", "p", "caption"]):
        if heading.find_parent("div", class_="summary"):
            continue
        if heading.name == "div" and not any(
            cls in ("groupingHeader", "sectionHeader", "sectionTitle", "header")
            for cls in heading.get("class", [])
        ):
            continue
        if heading.name == "p" and heading.find("table"):
            continue
        label = _text(heading).lower()
        if any(term in label for term in heading_terms):
            if heading.name == "caption":
                return heading.find_parent("table")
            table = heading.find_next("table")
            if table is not None and not table.find_parent("div", class_="summary"):
                return table
    return None


def _table_headers_and_rows(table):
    """Return (lowercase headers list, list of direct row td lists)."""
    headers: list[str] = []
    rows = []
    for row in table.find_all("tr"):
        if row.find_parent("table") is not table:
            continue
        ths = row.find_all("th", recursive=False)
        if ths and not headers:
            headers = [_text(th).lower() for th in ths]
            continue
        cells = row.find_all("td", recursive=False)
        if cells:
            rows.append(cells)
    return headers, rows


def _column_index(headers: list[str], predicates: tuple[str, ...], exclude: tuple[str, ...] = ()) -> int | None:
    for idx, header in enumerate(headers):
        if exclude and any(term in header for term in exclude):
            continue
        if any(term in header for term in predicates):
            return idx
    return None


def _cell_at(cells, index: int | None):
    if index is None or index >= len(cells):
        return None
    return cells[index]


def _federal_registrations(soup, warnings: list[str]) -> list[dict]:
    table = _find_table(soup, "Registration Name")
    if table is None:
        warnings.append("Federal registration section not found")
        return []
    records = []
    for cells, details in _expandable_rows(table, "", "viewRegistrationDetails", warnings):
        summary_status = _value(cells[1])
        record = {
            "regulator_name": None,
            "license_type": _value(cells[0]),
            "license_status": summary_status,
            "license_number": None,
            "issue_date": None,
            "original_issue_date": None,
            "expiration_date": None,
            "authorized_to_conduct_business": _yes_no(_value(cells[2])),
            "status_date": None,
            "renewed_through": None,
            "current_representation": [],
            "previous_representation": [],
            "status_history": [],
        }
        if details is not None:
            detail_data = _detail_fields(details, warnings)
            if detail_data.get("license_status") is None:
                detail_data["license_status"] = summary_status
            record.update(detail_data)
        records.append(record)
    return records


def _state_licenses(soup, warnings: list[str]) -> list[dict]:
    table = _find_table(soup, "Regulator")
    if table is None:
        row = soup.find("tr", class_="viewLicense")
        table = row.find_parent("table") if row else None
    if table is None:
        warnings.append("State license section not found")
        return []
    records = []
    for cells, details in _expandable_rows(table, "viewLicense", "viewLicenseDetails", warnings):
        record = {
            "regulator_name": _value(cells[0]),
            "regulator_url": _link(cells[0]),
            "license_type": _value(cells[1]),
            "license_status": None,
            "license_number": None,
            "issue_date": None,
            "original_issue_date": None,
            "expiration_date": None,
            "authorized_to_conduct_business": _yes_no(_value(cells[2])),
            "complaint_url": _link(cells[3]),
            "status_date": None,
            "renewed_through": None,
            "current_representation": [],
            "previous_representation": [],
            "status_history": [],
        }
        if details is not None:
            record.update(_detail_fields(details, warnings))
        records.append(record)
    return records


def _is_active_employment(status: str | None, end_date: str | None) -> bool:
    if end_date:
        return False
    if status:
        lower = status.lower()
        if any(term in lower for term in _INACTIVE_TERMS):
            return False
    return True


def _employment_relationships(
    soup,
    federal_registrations: list[dict],
    state_licenses: list[dict],
    warnings: list[str],
) -> list[dict]:
    """Extract standalone employment history and merge represented companies."""
    relationships: list[dict] = []
    seen: set[tuple] = set()

    def _add(entry: dict) -> None:
        identity = entry.get("company_nmls_id") or (entry.get("company_legal_name") or "").lower()
        key = (identity, entry.get("start_date"), entry.get("end_date"), entry.get("is_active"))
        if not identity or key in seen:
            return
        seen.add(key)
        relationships.append(entry)

    table = _find_section_table(soup, ("employment history",))
    if table is not None:
        headers, rows = _table_headers_and_rows(table)
        idx_company = _column_index(headers, ("company", "employer"), exclude=("nmls",))
        idx_nmls = _column_index(headers, ("nmls",))
        idx_status = _column_index(headers, ("authorization", "status"))
        idx_start = _column_index(headers, ("start", "from"))
        idx_end = _column_index(headers, ("end", "to"))
        for cells in rows:
            company_legal_name = _value(_cell_at(cells, idx_company))
            company_nmls_id = _value(_cell_at(cells, idx_nmls))
            authorization_status = _value(_cell_at(cells, idx_status))
            start_date = _date(_value(_cell_at(cells, idx_start)), warnings)
            end_raw = _value(_cell_at(cells, idx_end))
            end_date = _date(end_raw, warnings) if end_raw and end_raw[0].isdigit() else None
            is_active = _is_active_employment(authorization_status, end_date)
            if end_raw and not end_raw[0].isdigit() and any(term in end_raw.lower() for term in _INACTIVE_TERMS):
                is_active = False
            if not company_legal_name and not company_nmls_id:
                continue
            _add({
                "company_nmls_id": company_nmls_id,
                "company_legal_name": company_legal_name,
                "authorization_status": authorization_status,
                "is_active": is_active,
                "start_date": start_date,
                "end_date": end_date,
            })

    for license_record in federal_registrations + state_licenses:
        for group_key, active in (("current_representation", True), ("previous_representation", False)):
            for rep in license_record.get(group_key, []):
                _add({
                    "company_nmls_id": rep.get("company_nmls_id"),
                    "company_legal_name": rep.get("company_legal_name") or rep.get("company_name"),
                    "authorization_status": None,
                    "is_active": active,
                    "start_date": rep.get("start_date"),
                    "end_date": rep.get("end_date"),
                })

    return relationships


def _office_locations(soup) -> list[dict]:
    """Extract optional office location rows; return [] silently when absent."""
    table = _find_section_table(soup, ("office location", "office locations"))
    if table is None:
        return []
    headers, rows = _table_headers_and_rows(table)
    idx_company = _column_index(headers, ("company", "branch", "office name"), exclude=("nmls",))
    idx_nmls = _column_index(headers, ("nmls",))
    idx_street = _column_index(headers, ("street", "address"), exclude=("city", "state", "zip"))
    idx_city = _column_index(headers, ("city", "state", "zip"))
    idx_phone = _column_index(headers, ("phone",))

    locations: list[dict] = []
    for cells in rows:
        record = {
            "company_name": _value(_cell_at(cells, idx_company)),
            "company_nmls_id": _value(_cell_at(cells, idx_nmls)),
            "street_address": _value(_cell_at(cells, idx_street)),
            "city_state_zip": _value(_cell_at(cells, idx_city)),
            "phone": _value(_cell_at(cells, idx_phone)),
        }
        if any(val is not None for val in record.values()):
            locations.append(record)
    return locations


def _regulatory_actions(soup, warnings: list[str]) -> list[dict]:
    """Extract IndividualRegulatoryAction-aligned rows when a section table is present."""
    table = _find_section_table(soup, ("regulatory action", "regulatory actions"))
    if table is None:
        return []
    headers, rows = _table_headers_and_rows(table)
    idx_source = _column_index(headers, ("source",))
    idx_authority = _column_index(headers, ("authority", "regulator", "agency"))
    idx_type = _column_index(headers, ("action type", "type"))
    if idx_type is None:
        idx_type = _column_index(headers, ("action",), exclude=("source", "date", "summary"))
    idx_date = _column_index(headers, ("date",))
    idx_summary = _column_index(headers, ("summary", "description", "document", "details", "docket"))

    actions: list[dict] = []
    for cells in rows:
        row_text = " ".join(_text(cell) for cell in cells).strip().lower()
        if not row_text or row_text.startswith("none") or "no regulatory actions" in row_text:
            continue
        summary_cell = _cell_at(cells, idx_summary)
        source_url = _link(summary_cell)
        if source_url is None:
            for cell in cells:
                source_url = _link(cell)
                if source_url:
                    break
        record = {
            "action_source": _value(_cell_at(cells, idx_source)),
            "authority_type": _value(_cell_at(cells, idx_authority)),
            "action_type": _value(_cell_at(cells, idx_type)),
            "issue_date": _date(_value(_cell_at(cells, idx_date)), warnings),
            "summary": _value(summary_cell),
            "source_url": source_url,
        }
        if any(val is not None for val in record.values()):
            actions.append(record)
    return actions


def parse_entity_html(html: str, nmls_id: str) -> dict:
    """Extract structured data from an entity page, including collapsed details.

    Raises ValueError if the page is not the requested entity's page.
    """
    soup = BeautifulSoup(html, "html.parser")
    for tooltip in soup.select('span[id^="tt"]'):
        if not _text(tooltip):
            tooltip.decompose()

    summary = soup.find("div", class_="summary")
    name = summary.find("p", class_=["individual", "company"]) if summary else None
    if name is None:
        raise ValueError("Unsupported page: no individual or company summary found")
    fields = _summary_fields(summary)
    page_id = _value(fields.get("NMLS ID"))
    if page_id != nmls_id:
        raise ValueError(f"Page NMLS ID {page_id!r} does not match requested {nmls_id!r}")

    warnings = []
    entity_type = "COMPANY" if "company" in name["class"] else "INDIVIDUAL"
    record = {"entity_type": entity_type, "nmls_id": nmls_id, "warnings": warnings}
    actions = _value(fields.get("Regulatory Actions"))
    has_actions = actions is not None and not actions.lower().startswith("none")

    if entity_type == "INDIVIDUAL":
        display_name = _value(name)
        first_name, middle_name, last_name = _split_name(display_name)
        other_names = _value(fields.get("Other Names"))
        prior_other_names = _value(fields.get("Prior Other Names"))
        prior_legal_names = _value(fields.get("Prior Legal Names"))

        federal_registrations = _federal_registrations(soup, warnings)
        state_licenses = _state_licenses(soup, warnings)
        employment_relationships = _employment_relationships(
            soup, federal_registrations, state_licenses, warnings
        )
        office_locations = _office_locations(soup)
        regulatory_actions = _regulatory_actions(soup, warnings)
        if has_actions and not regulatory_actions:
            warnings.append("Regulatory action details are not extracted")

        record["individual"] = {
            "nmls_id": nmls_id,
            "first_name": first_name,
            "middle_name": middle_name,
            "last_name": last_name,
            "display_name": display_name,
            "phone": _value(fields.get("Phone")),
            "fax": _value(fields.get("Fax")),
            "other_names": other_names,
            "prior_other_names": prior_other_names,
            "prior_legal_names": prior_legal_names,
            "has_regulatory_actions": has_actions,
        }
        record["names"] = _individual_names(
            display_name, other_names, prior_other_names, prior_legal_names
        )
        record["federal_registrations"] = federal_registrations
        record["state_licenses"] = state_licenses
        record["employment_relationships"] = employment_relationships
        record["office_locations"] = office_locations
        record["regulatory_actions"] = regulatory_actions
    return record


def process_entity(page, nmls_id: str) -> dict:
    """Navigates, checks CAPTCHA, strictly enforces gate clearance, and parses entity HTML."""
    if ENTITY_TYPE not in ("INDIVIDUAL", "COMPANY"):
        raise ValueError(f"Unsupported entity type: {ENTITY_TYPE!r}")
    url = f"{BASE_URL}/{ENTITY_TYPE}/{nmls_id}"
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
    get_captcha_recognizer(OCR_ENGINE)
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
