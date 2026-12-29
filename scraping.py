import time
import random
import re
from functools import lru_cache
from datetime import datetime
from io import BytesIO
from typing import Callable
from urllib.parse import urljoin

from PIL import Image, ImageEnhance, ImageOps
from bs4 import BeautifulSoup, Comment, Tag
from patchright.sync_api import sync_playwright

from persist_entity import _redact_error, format_save_summary, persist_entity

TARGET_IDS = ["1012304"]  # Add more IDs here for your learning run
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


_NMLS_ORIGIN = "https://www.nmlsconsumeraccess.org"


def _int(text: str | None, label: str, warnings: list[str]) -> int | None:
    if not text:
        return None
    cleaned = text.replace(",", "").strip()
    if not cleaned:
        return None
    try:
        return int(cleaned)
    except ValueError:
        warnings.append(f"Unrecognized integer for {label}: {text}")
        return None


def _absolute_url(href: str | None) -> str | None:
    if not href:
        return None
    cleaned = href.strip()
    if not cleaned or cleaned.startswith("#") or cleaned.lower().startswith("javascript:"):
        return None
    return urljoin(_NMLS_ORIGIN, cleaned)


def _abs_link(node) -> str | None:
    link = node.find("a", href=True) if node else None
    return _absolute_url(link["href"]) if link else None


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


_COMPANY_SUFFIXES = {
    "inc", "inc.",
    "llc", "l.l.c.",
    "corp", "corp.", "corporation",
    "ltd", "ltd.", "limited",
    "co", "co.", "company",
    "lp", "l.p.",
    "llp", "l.l.p.",
    "n.a.", "na",
    "pc", "p.c.",
    "pllc", "p.l.l.c.",
}


def _split_company_name_list(raw: str | None) -> list[str]:
    """Split semicolon-, newline-, or comma-delimited company names while keeping corporate suffixes."""
    if not raw:
        return []
    if ";" in raw or "\n" in raw or "\r" in raw:
        parts = [part.strip() for chunk in raw.splitlines() for part in chunk.split(";")]
        return [part for part in parts if part]
    if "," in raw:
        raw_parts = [part.strip() for part in raw.split(",") if part.strip()]
        merged: list[str] = []
        for part in raw_parts:
            if merged and part.lower() in _COMPANY_SUFFIXES:
                merged[-1] = f"{merged[-1]}, {part}"
            else:
                merged.append(part)
        return merged
    return [raw.strip()] if raw.strip() else []


def _company_names(
    other_trade_names: str | None,
    prior_other_trade_names: str | None,
    prior_legal_names: str | None,
) -> list[dict]:
    """Build CompanyName-aligned records restricted to OTHER_TRADE, PRIOR_OTHER_TRADE, PRIOR_LEGAL."""
    records: list[dict] = []
    seen: set[tuple[str, str]] = set()
    groups = (
        ("OTHER_TRADE", _split_company_name_list(other_trade_names)),
        ("PRIOR_OTHER_TRADE", _split_company_name_list(prior_other_trade_names)),
        ("PRIOR_LEGAL", _split_company_name_list(prior_legal_names)),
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


def _normalize_label(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _summary_field(fields: dict, *candidates: str):
    normalized = {_normalize_label(key): value for key, value in fields.items()}
    for candidate in candidates:
        match = normalized.get(_normalize_label(candidate))
        if match is not None:
            return match
    return None


def _company_branch_summary(soup, fields: dict, warnings: list[str]) -> dict:
    """Extract active/inactive branch counts and branches URL when present."""
    active_node = _summary_field(fields, "Active Branches", "Active Branch Count", "Active Branch Locations")
    inactive_node = _summary_field(fields, "Inactive Branches", "Inactive Branch Count", "Inactive Branch Locations")

    active_count = _int(_value(active_node), "Active Branches", warnings)
    inactive_count = _int(_value(inactive_node), "Inactive Branches", warnings)

    branches_node = _summary_field(fields, "Branches", "Branch Locations", "Branches Link")
    branches_url = _abs_link(branches_node)
    branch_link = soup.find("a", href=re.compile(r"/branches/", re.IGNORECASE))
    if branches_url is None and branch_link is not None:
        branches_url = _absolute_url(branch_link.get("href"))

    if active_count is None or inactive_count is None:
        candidate_texts: list[str] = []
        if branches_node is not None:
            candidate_texts.append(_text(branches_node))
        if branch_link is not None:
            container = branch_link.find_parent(["tr", "div", "section", "p"])
            if container is not None:
                candidate_texts.append(_text(container))
        for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "div", "caption"]):
            if heading.name == "div" and not any(
                cls in ("groupingHeader", "sectionHeader", "sectionTitle", "header")
                for cls in heading.get("class", [])
            ):
                continue
            label = _text(heading).lower()
            if "branch" in label:
                candidate_texts.append(_text(heading))
                sibling = heading.find_next_sibling(["div", "p", "table"])
                if sibling is not None:
                    candidate_texts.append(_text(sibling))

        for text in candidate_texts:
            if not text:
                continue
            if inactive_count is None:
                m = re.search(r"\binactive(?:\s+branches?)?\s*[:\-]?\s*([\d,]+)", text, re.IGNORECASE)
                if not m:
                    m = re.search(r"([\d,]+)\s+inactive(?:\s+branches?)?\b", text, re.IGNORECASE)
                if m:
                    inactive_count = _int(m.group(1), "Inactive Branches", warnings)
            if active_count is None:
                m = re.search(r"\bactive(?:\s+branches?)?\s*[:\-]?\s*([\d,]+)", text, re.IGNORECASE)
                if not m:
                    m = re.search(r"([\d,]+)\s+active(?:\s+branches?)?\b", text, re.IGNORECASE)
                if m:
                    active_count = _int(m.group(1), "Active Branches", warnings)

    return {
        "active_branch_count": active_count,
        "inactive_branch_count": inactive_count,
        "branches_url": branches_url,
    }


def _company_summary(
    soup,
    fields: dict,
    nmls_id: str,
    legal_name: str | None,
    has_actions: bool,
    warnings: list[str],
) -> tuple[dict, dict]:
    """Extract Company model-aligned summary fields and raw alternate name fields."""
    other_trade_names = _value(_summary_field(fields, "Other Trade Names", "Trade Names", "Trade Name"))
    prior_other_trade_names = _value(
        _summary_field(fields, "Prior Other Trade Names", "Prior Trade Names")
    )
    prior_legal_names = _value(_summary_field(fields, "Prior Legal Names"))

    website_node = _summary_field(fields, "Website", "Web Site")
    website = _abs_link(website_node) or _value(website_node)

    email_node = _summary_field(fields, "Email", "E-mail", "Email Address")
    email = _value(email_node)

    branch_summary = _company_branch_summary(soup, fields, warnings)

    company = {
        "nmls_id": nmls_id,
        "legal_name": legal_name,
        "trade_name": other_trade_names,
        "phone": _value(_summary_field(fields, "Phone", "Phone Number")),
        "fax": _value(_summary_field(fields, "Fax", "Fax Number")),
        "website": website,
        "street_address": _value(_summary_field(fields, "Street Address", "Main Street Address")),
        "mailing_address": _value(_summary_field(fields, "Mailing Address")),
        "toll_free_number": _value(
            _summary_field(fields, "Toll-Free Number", "Toll Free Number", "Toll-Free", "Toll Free")
        ),
        "email": email,
        "sponsored_mlos": _int(
            _value(_summary_field(fields, "Sponsored MLOs", "Sponsored MLO", "Sponsored Mortgage Loan Originators")),
            "Sponsored MLOs",
            warnings,
        ),
        "fiscal_year_end": _value(_summary_field(fields, "Fiscal Year End")),
        "formed_in": _value(_summary_field(fields, "Formed in", "Formed In", "State/Country of Formation")),
        "date_formed": _date(_value(_summary_field(fields, "Date Formed", "Formation Date")), warnings),
        "stock_symbol": _value(_summary_field(fields, "Stock Symbol", "Ticker Symbol")),
        "business_structure": _value(_summary_field(fields, "Business Structure", "Business Structure/Type")),
        "has_regulatory_actions": has_actions,
        **branch_summary,
    }
    raw_names = {
        "other_trade_names": other_trade_names,
        "prior_other_trade_names": prior_other_trade_names,
        "prior_legal_names": prior_legal_names,
    }
    return company, raw_names


_AGENT_HEADING_TERMS = (
    "resident agent",
    "registered agent",
    "registred agent",
    "service of process",
)
_LICENSE_RECORD_ID_RE = re.compile(r"licenseDetails_(\d+)", re.IGNORECASE)


def _extract_license_record_id(row, details) -> int | None:
    for node in (details, row):
        if node is None:
            continue
        for attr in ("id", "data-license-id"):
            val = node.get(attr)
            if not val:
                continue
            if attr == "data-license-id" and str(val).strip().isdigit():
                return int(str(val).strip())
            match = _LICENSE_RECORD_ID_RE.search(str(val))
            if match:
                return int(match.group(1))
        for desc in node.find_all(True):
            for attr in ("id", "href", "onclick", "data-license-id"):
                val = desc.get(attr)
                if not val:
                    continue
                if attr == "data-license-id" and str(val).strip().isdigit():
                    return int(str(val).strip())
                match = _LICENSE_RECORD_ID_RE.search(str(val))
                if match:
                    return int(match.group(1))
    return None


def _map_agent_label(label: str) -> str | None:
    norm = _normalize_label(label)
    if norm in ("company", "company name", "entity name"):
        return "company_name"
    if norm in ("name", "agent name", "individual name"):
        return "agent_name"
    if norm == "title":
        return "title"
    if norm in ("address", "street address"):
        return "address"
    if norm in ("phone", "phone number"):
        return "phone"
    if norm in ("fax", "fax number"):
        return "fax"
    return None


def _extract_resident_agent(details) -> tuple[dict | None, set[int]]:
    """Extract ResidentAgent-aligned dict and set of consumed label node ids."""
    consumed_ids: set[int] = set()
    agent = {
        "company_name": None,
        "agent_name": None,
        "title": None,
        "address": None,
        "phone": None,
        "fax": None,
    }

    container = None
    for el in details.find_all(["div", "table", "section"]):
        if el.find_parent("div", class_="licenseStatusHst"):
            continue
        classes = " ".join(el.get("class", [])).lower()
        el_id = (el.get("id") or "").lower()
        if any(term in classes or term in el_id for term in ("residentagent", "registeredagent", "registredagent")):
            container = el
            break

    if container is None:
        for heading in details.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "div", "caption", "p", "th", "td"]):
            if heading.find_parent("div", class_="licenseStatusHst"):
                continue
            if heading.name == "div" and not any(
                cls in ("groupingHeader", "sectionHeader", "sectionTitle", "header")
                for cls in heading.get("class", [])
            ):
                continue
            if heading.name in ("div", "td", "p") and heading.find("table"):
                continue
            text = _text(heading).lower()
            if any(term in text for term in _AGENT_HEADING_TERMS):
                if heading.name in ("caption", "th"):
                    container = heading.find_parent("table")
                else:
                    next_tbl = heading.find_next_sibling(["table", "div"])
                    container = next_tbl if next_tbl is not None else heading.parent
                break

    if container is not None:
        for td_label in container.find_all("td", class_="label"):
            val_td = td_label.find_next_sibling("td")
            key = _map_agent_label(_text(td_label))
            if key and val_td is not None:
                agent[key] = _value(val_td)
                consumed_ids.add(id(td_label))
        for label_span in container.find_all("span", class_="label"):
            key = _map_agent_label(_text(label_span))
            if key is None:
                continue
            parts = []
            for sibling in label_span.next_siblings:
                if isinstance(sibling, Tag):
                    if sibling.name == "br" or "label" in sibling.get("class", []):
                        break
                    parts.append(sibling.get_text())
                elif not isinstance(sibling, Comment):
                    parts.append(str(sibling))
            agent[key] = _value("".join(parts))
            consumed_ids.add(id(label_span))
    else:
        in_agent = False
        for label_span in details.find_all("span", class_="label"):
            if label_span.find_parent("div", class_="licenseStatusHst"):
                continue
            label_text = _text(label_span).rstrip(": ")
            if any(term in label_text.lower() for term in _AGENT_HEADING_TERMS):
                in_agent = True
                consumed_ids.add(id(label_span))
                continue
            if not in_agent:
                continue
            key = _map_agent_label(label_text)
            if key is None:
                break
            parts = []
            for sibling in label_span.next_siblings:
                if isinstance(sibling, Tag):
                    if sibling.name == "br" or "label" in sibling.get("class", []):
                        break
                    parts.append(sibling.get_text())
                elif not isinstance(sibling, Comment):
                    parts.append(str(sibling))
            agent[key] = _value("".join(parts))
            consumed_ids.add(id(label_span))

    if any(val is not None for val in agent.values()):
        return agent, consumed_ids
    return None, consumed_ids


def _company_status_history(details, warnings: list[str]) -> list[dict]:
    """Extract CompanyLicenseStatusHistory-aligned rows."""
    history: list[dict] = []
    for block in details.find_all("div", class_="licenseStatusHst"):
        for table in block.find_all("table", class_="data"):
            for row in table.find_all("tr"):
                cells = [_value(cell) for cell in row.find_all("td", recursive=False)]
                if len(cells) < 3:
                    continue
                end_is_date = bool(cells[1]) and cells[1][0].isdigit()
                history.append({
                    "start_date": _date(cells[0], warnings),
                    "end_date": _date(cells[1], warnings) if end_is_date else None,
                    "end_status_label": None if end_is_date else cells[1],
                    "authorized_to_conduct_business": _yes_no(cells[2]),
                })
    return history


def _company_license_details(details, warnings: list[str]) -> dict:
    """Read collapsed company license detail fields, resident agent, trade names, and history."""
    resident_agent, consumed_ids = _extract_resident_agent(details)
    result = {
        "license_number": None,
        "original_issue_date": None,
        "license_status": None,
        "status_date": None,
        "renewed_through": None,
        "resident_agent": resident_agent,
        "trade_names": [],
        "status_history": _company_status_history(details, warnings),
    }
    trade_names: list[str] = []
    seen_trade_names: set[str] = set()

    for label_span in details.find_all("span", class_="label"):
        if id(label_span) in consumed_ids or label_span.find_parent("div", class_="licenseStatusHst"):
            continue
        parts = []
        for sibling in label_span.next_siblings:
            if isinstance(sibling, Tag):
                if sibling.name == "br" or "label" in sibling.get("class", []):
                    break
                parts.append(sibling.get_text())
            elif not isinstance(sibling, Comment):
                parts.append(str(sibling))
        label_norm = _normalize_label(_text(label_span))
        value = _value("".join(parts))

        if label_norm in ("license registration", "license number", "license"):
            if result["license_number"] is None:
                result["license_number"] = value
        elif label_norm == "original issue date":
            result["original_issue_date"] = _date(value, warnings)
        elif label_norm == "status":
            result["license_status"] = value
        elif label_norm == "status date":
            result["status_date"] = _date(value, warnings)
        elif label_norm == "renewed through":
            result["renewed_through"] = _int(value, "Renewed Through", warnings)
        elif label_norm in ("other trade names", "other trade name", "trade names", "trade name", "trade name s"):
            for item in _split_company_name_list(value):
                if item not in seen_trade_names:
                    seen_trade_names.add(item)
                    trade_names.append(item)

    result["trade_names"] = trade_names
    return result


def _company_license_tables(soup) -> list[tuple[Tag, bool]]:
    """Find company state license/registration tables paired with section is_active flag."""
    tables: list[tuple[Tag, bool]] = []
    seen: set[int] = set()

    def _is_detail_nested(table: Tag) -> bool:
        for parent in table.parents:
            if not isinstance(parent, Tag):
                continue
            parent_cls = " ".join(parent.get("class", [])).lower()
            parent_id = (parent.get("id") or "").lower()
            if "details" in parent_cls or "licensedetails_" in parent_id or "licensestatushst" in parent_cls:
                return True
        return False

    def _section_is_active(table: Tag) -> bool:
        attrs = " ".join([table.get("id") or "", " ".join(table.get("class", []))]).lower()
        if "inactive" in attrs or "nonactive" in attrs:
            return False
        if "active" in attrs:
            return True
        caption = table.find("caption")
        if caption is not None:
            cap_text = _text(caption).lower()
            if "inactive" in cap_text or "former" in cap_text:
                return False
            if "active" in cap_text:
                return True
        ancestors = set(table.parents)
        prev = table.find_previous(["h1", "h2", "h3", "h4", "h5", "h6", "div", "caption", "p"])
        while prev is not None:
            if (
                prev in ancestors
                or prev.find_parent("div", class_="summary")
                or prev.find_parent("table") is not None
            ):
                prev = prev.find_previous(["h1", "h2", "h3", "h4", "h5", "h6", "div", "caption", "p"])
                continue
            if prev.name == "div" and not any(
                cls in ("groupingHeader", "sectionHeader", "sectionTitle", "header")
                for cls in prev.get("class", [])
            ):
                prev = prev.find_previous(["h1", "h2", "h3", "h4", "h5", "h6", "div", "caption", "p"])
                continue
            label = _text(prev).lower()
            if label and any(term in label for term in ("license", "registration", "active", "inactive")):
                if "inactive" in label or "former" in label:
                    return False
                if "active" in label:
                    return True
                break
            prev = prev.find_previous(["h1", "h2", "h3", "h4", "h5", "h6", "div", "caption", "p"])
        return True

    for table in soup.find_all("table"):
        if table.find_parent("div", class_="summary") or _is_detail_nested(table):
            continue
        if id(table) in seen:
            continue
        headers, _ = _table_headers_and_rows(table)
        has_header_match = any("regulator" in h for h in headers) and any(
            term in h for h in headers for term in ("license", "registration", "type")
        )
        has_row_class = table.find("tr", class_="viewLicense") is not None
        if has_header_match or has_row_class:
            seen.add(id(table))
            tables.append((table, _section_is_active(table)))

    return tables


def _company_licenses(soup, warnings: list[str]) -> list[dict]:
    """Extract active and inactive CompanyLicense-aligned records with nested metadata."""
    tables = _company_license_tables(soup)
    if not tables:
        warnings.append("State license section not found")
        return []

    records: list[dict] = []
    for table, table_is_active in tables:
        headers, _ = _table_headers_and_rows(table)
        idx_regulator = _column_index(headers, ("regulator",)) if headers else 0
        idx_license = _column_index(headers, ("license", "registration", "type")) if headers else 1
        idx_authorized = _column_index(headers, ("authorized",)) if headers else 2
        idx_complaint = _column_index(headers, ("complaint",)) if headers else 3
        if idx_regulator is None:
            idx_regulator = 0
        if idx_license is None:
            idx_license = 1
        if idx_authorized is None and len(headers) > 2:
            idx_authorized = 2
        if idx_complaint is None and len(headers) > 3:
            idx_complaint = 3

        for row in table.find_all("tr"):
            if row.find_parent("table") is not table:
                continue
            row_classes = " ".join(row.get("class", [])).lower()
            row_id = row.get("id") or ""
            if "details" in row_classes or _LICENSE_RECORD_ID_RE.search(row_id):
                continue
            cells = row.find_all("td", recursive=False)
            if len(cells) < 2:
                continue

            row_is_active = table_is_active
            if "inactivelicense" in row_classes or "nonactive" in row_classes:
                row_is_active = False

            regulator_cell = _cell_at(cells, idx_regulator)
            license_cell = _cell_at(cells, idx_license)
            authorized_cell = _cell_at(cells, idx_authorized)
            complaint_cell = _cell_at(cells, idx_complaint)

            regulator_name = _value(regulator_cell)
            regulator_home_url = _abs_link(regulator_cell)
            license_name = _value(license_cell)
            authorized = _yes_no(_value(authorized_cell))
            complaint_url = _abs_link(complaint_cell)

            details = row.find_next_sibling("tr")
            is_details_row = False
            if details is not None:
                det_classes = " ".join(details.get("class", [])).lower()
                det_id = details.get("id") or ""
                if "details" in det_classes or _LICENSE_RECORD_ID_RE.search(det_id):
                    is_details_row = True
            if not is_details_row:
                details = None
                warnings.append(f"Missing details for: {license_name or regulator_name}")

            record_id = _extract_license_record_id(row, details)
            if record_id is None:
                warnings.append(f"Missing NMLS license record ID for: {license_name or regulator_name}")

            record = {
                "nmls_license_record_id": record_id,
                "license_name": license_name,
                "license_number": None,
                "authorized_to_conduct_business": authorized,
                "is_active": row_is_active,
                "original_issue_date": None,
                "license_status": None,
                "status_date": None,
                "renewed_through": None,
                "regulator": {
                    "name": regulator_name,
                    "home_url": regulator_home_url,
                    "complaint_url": complaint_url,
                },
                "resident_agent": None,
                "trade_names": [],
                "status_history": [],
            }
            if details is not None:
                record.update(_company_license_details(details, warnings))
            records.append(record)

    return records


def _company_regulatory_actions(soup, warnings: list[str]) -> list[dict]:
    """Extract CompanyRegulatoryAction-aligned rows when a section table is present."""
    table = _find_section_table(soup, ("regulatory action", "regulatory actions"))
    if table is None:
        return []
    headers, rows = _table_headers_and_rows(table)
    idx_regulator = _column_index(headers, ("regulator", "authority", "agency"))
    idx_type = _column_index(headers, ("action type", "type"))
    if idx_type is None:
        idx_type = _column_index(
            headers,
            ("action",),
            exclude=("date", "id", "multi", "regulator", "authority", "document"),
        )
    idx_date = _column_index(headers, ("date",))
    idx_multi = _column_index(headers, ("multi-state", "multi state", "multistate"))
    idx_docket = _column_index(headers, ("docket", "case"))
    idx_doc = _column_index(headers, ("document", "order", "summary", "description", "details"))

    actions: list[dict] = []
    for cells in rows:
        row_text = " ".join(_text(cell) for cell in cells).strip().lower()
        if not row_text or row_text.startswith("none") or "no regulatory actions" in row_text:
            continue
        regulator_cell = _cell_at(cells, idx_regulator)
        doc_cell = _cell_at(cells, idx_doc)
        record = {
            "regulator_name": _value(regulator_cell),
            "regulator_url": _abs_link(regulator_cell),
            "action_type": _value(_cell_at(cells, idx_type)),
            "action_date": _date(_value(_cell_at(cells, idx_date)), warnings),
            "multi_state_action_id": _value(_cell_at(cells, idx_multi)),
            "docket_number": _value(_cell_at(cells, idx_docket)),
            "document_title": _value(doc_cell),
            "document_url": _abs_link(doc_cell),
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
    elif entity_type == "COMPANY":
        legal_name = _value(name)
        company, raw_names = _company_summary(
            soup, fields, nmls_id, legal_name, has_actions, warnings
        )
        names = _company_names(
            raw_names["other_trade_names"],
            raw_names["prior_other_trade_names"],
            raw_names["prior_legal_names"],
        )
        licenses = _company_licenses(soup, warnings)
        regulatory_actions = _company_regulatory_actions(soup, warnings)
        if has_actions and not regulatory_actions:
            warnings.append("Regulatory action details are not extracted")

        record["company"] = company
        record["names"] = names
        record["licenses"] = licenses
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
        for i in range(3):
            if captcha_present_init:
                solved = solve_captcha(page)
                if not solved and i == 2:
                    print(f"ABORTING scraping for ID {nmls_id}: CAPTCHA challenge gate could not be bypassed.")
                    page.screenshot(path=f"gate_blocked_{nmls_id}.png")
                    return None
                page.wait_for_load_state("networkidle")
                captcha_present_init = page.locator("img[id*='captcha' i], img[alt*='captcha' i]").count() > 0
            elif solved:
                break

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
                print("="*50)
                try:
                    save_summary = persist_entity(record)
                except Exception as exc:
                    redacted = _redact_error(exc)
                    print(f"FAILED to persist {record.get('entity_type')} {nmls_id}: {redacted}\n")
                else:
                    print(format_save_summary(save_summary) + "\n")
            else:
                print(f"Skipped parsing for ID {nmls_id} due to gate block or error.\n")

            if idx < len(TARGET_IDS) - 1:
                delay = random.uniform(2.0, 5.0)
                time.sleep(delay)

        browser.close()


if __name__ == "__main__":
    main()
