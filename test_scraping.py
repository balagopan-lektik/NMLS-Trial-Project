import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import scraping


class RecognizerTests(unittest.TestCase):
    def setUp(self):
        scraping.get_captcha_recognizer.cache_clear()
        self.addCleanup(scraping.get_captcha_recognizer.cache_clear)

    def test_default_ddddocr_recognizes_bytes_and_reuses_model(self):
        model = Mock()
        model.classification.return_value = "ABC123"
        module = SimpleNamespace(DdddOcr=Mock(return_value=model))

        with patch.dict(sys.modules, {"ddddocr": module}):
            self.assertEqual(scraping.OCR_ENGINE, "ddddocr")
            recognizer = scraping.get_captcha_recognizer(scraping.OCR_ENGINE)
            self.assertEqual(recognizer(b"image"), "ABC123")
            self.assertIs(recognizer, scraping.get_captcha_recognizer("ddddocr"))

        module.DdddOcr.assert_called_once_with(show_ad=False)
        model.classification.assert_called_once_with(b"image")

    def test_easyocr_preserves_preprocessing_and_settings(self):
        reader = Mock()
        reader.readtext.return_value = ["AB", "12"]
        easyocr = SimpleNamespace(Reader=Mock(return_value=reader))
        numpy = SimpleNamespace(array=Mock(return_value="pixels"))
        processed = Mock()

        with patch.dict(sys.modules, {"easyocr": easyocr, "numpy": numpy}):
            with patch.object(scraping, "preprocess_captcha_image", return_value=processed) as preprocess:
                recognizer = scraping.get_captcha_recognizer("easyocr")
                self.assertEqual(recognizer(b"image"), "AB12")

        easyocr.Reader.assert_called_once_with(["en"], gpu=False)
        preprocess.assert_called_once_with(b"image")
        numpy.array.assert_called_once_with(processed)
        reader.readtext.assert_called_once_with(
            "pixels",
            detail=0,
            allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789",
            paragraph=False,
            contrast_ths=0.1,
            adjust_contrast=0.5,
        )

    def test_unknown_engine_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsupported OCR engine"):
            scraping.get_captcha_recognizer("unknown")

    def test_unknown_engine_stops_before_browser_launch(self):
        with patch.object(scraping, "OCR_ENGINE", "unknown"):
            with patch.object(scraping, "sync_playwright") as browser:
                with self.assertRaisesRegex(ValueError, "Unsupported OCR engine"):
                    scraping.main()
        browser.assert_not_called()


def locator(visible=True, count=1):
    result = Mock()
    result.first = result
    result.count.return_value = count
    result.is_visible.return_value = visible
    return result


class CaptchaFlowTests(unittest.TestCase):
    def setUp(self):
        self.image = locator()
        self.image.screenshot.return_value = b"captured"
        self.input = locator()
        self.submit = locator()
        self.terms = locator(count=0)
        self.page = MagicMock()
        self.page.locator.side_effect = [self.image, self.input, self.submit, self.terms]
        self.recognize = Mock(return_value=" answer ")

    def test_terms_are_checked_before_submission_for_both_engines(self):
        for engine in ("ddddocr", "easyocr"):
            for already_checked in (False, True):
                with self.subTest(engine=engine, already_checked=already_checked):
                    self.setUp()
                    self.terms.count.return_value = 1
                    self.terms.is_checked.return_value = already_checked
                    self.image.is_visible.side_effect = [True, False]
                    actions = Mock()
                    actions.attach_mock(self.terms, "terms")
                    actions.attach_mock(self.submit, "submit")
                    with patch.object(scraping, "OCR_ENGINE", engine):
                        with patch.object(scraping, "get_captcha_recognizer", return_value=self.recognize):
                            self.assertTrue(scraping.solve_captcha(self.page))
                    self.terms.check.assert_called_once()
                    self.assertLess(
                        actions.mock_calls.index(unittest.mock.call.terms.check()),
                        actions.mock_calls.index(unittest.mock.call.submit.click()),
                    )

    def test_uncheckable_terms_stop_submission_and_entity_parsing(self):
        self.terms.count.return_value = 1
        self.terms.check.side_effect = RuntimeError("checkbox unavailable")
        self.page.locator.side_effect = [self.image, self.image, self.input, self.submit, self.terms]
        with patch.object(scraping, "get_captcha_recognizer", return_value=self.recognize):
            with patch.object(scraping, "parse_entity_html") as parse:
                with patch("builtins.print") as output:
                    self.assertIsNone(scraping.process_entity(self.page, "123"))
        self.submit.click.assert_not_called()
        parse.assert_not_called()
        self.assertTrue(any("checkbox unavailable" in str(call) for call in output.call_args_list))

    def test_selected_result_is_submitted_and_cleared_challenge_succeeds(self):
        self.image.is_visible.side_effect = [True, False]
        with patch.object(scraping, "get_captcha_recognizer", return_value=self.recognize) as select:
            self.assertTrue(scraping.solve_captcha(self.page))
        select.assert_called_once_with(scraping.OCR_ENGINE)
        self.recognize.assert_called_once_with(b"captured")
        self.input.fill.assert_called_once_with("answer")
        self.submit.click.assert_called_once()

    def test_remaining_challenge_fails(self):
        with patch.object(scraping, "get_captcha_recognizer", return_value=self.recognize):
            self.assertFalse(scraping.solve_captcha(self.page))
        self.submit.click.assert_called_once()

    def test_missing_or_hidden_controls_fail_without_submission(self):
        for control in ("input", "submit"):
            for missing in (True, False):
                with self.subTest(control=control, missing=missing):
                    self.setUp()
                    selected = getattr(self, control)
                    if missing:
                        selected.count.return_value = 0
                    else:
                        selected.is_visible.return_value = False
                    with patch.object(scraping, "get_captcha_recognizer", return_value=self.recognize):
                        self.assertFalse(scraping.solve_captcha(self.page))
                    self.input.fill.assert_not_called()
                    self.submit.click.assert_not_called()

    def test_empty_or_failed_recognition_does_not_submit(self):
        for result in ("  ", RuntimeError("recognition failed")):
            with self.subTest(result=result):
                self.setUp()
                if isinstance(result, Exception):
                    self.recognize.side_effect = result
                else:
                    self.recognize.return_value = result
                with patch.object(scraping, "get_captcha_recognizer", return_value=self.recognize):
                    self.assertFalse(scraping.solve_captcha(self.page))
                self.submit.click.assert_not_called()

    def test_initialization_failure_does_not_submit(self):
        with patch.object(scraping, "get_captcha_recognizer", side_effect=RuntimeError("initialization failed")):
            self.assertFalse(scraping.solve_captcha(self.page))
        self.image.screenshot.assert_not_called()
        self.submit.click.assert_not_called()

    def test_failed_challenge_stops_entity_parsing(self):
        self.page.locator.side_effect = [self.image]
        with patch.object(scraping, "solve_captcha", return_value=False):
            with patch.object(scraping, "parse_entity_html") as parse:
                self.assertIsNone(scraping.process_entity(self.page, "123"))
        parse.assert_not_called()

    def test_cleared_challenge_allows_entity_parsing(self):
        self.page.locator.side_effect = [self.image]
        self.page.content.return_value = "<html></html>"
        with patch.object(scraping, "solve_captcha", return_value=True):
            with patch.object(scraping, "parse_entity_html", return_value={"nmls_id": "123"}) as parse:
                self.assertEqual(scraping.process_entity(self.page, "123"), {"nmls_id": "123"})
        parse.assert_called_once_with("<html></html>", "123")


class EntitySelectionTests(unittest.TestCase):
    def test_selects_individual_and_company_urls(self):
        for entity_type in ("INDIVIDUAL", "COMPANY"):
            with self.subTest(entity_type=entity_type):
                page = MagicMock()
                page.locator.return_value.count.return_value = 0
                page.content.return_value = "<html></html>"
                with patch.object(scraping, "ENTITY_TYPE", entity_type):
                    with patch.object(scraping, "parse_entity_html", return_value={"nmls_id": "123"}):
                        self.assertEqual(scraping.process_entity(page, "123"), {"nmls_id": "123"})
                page.goto.assert_called_once_with(
                    f"https://www.nmlsconsumeraccess.org/EntityDetails.aspx/{entity_type}/123",
                    wait_until="domcontentloaded",
                    timeout=30000,
                )

    def test_rejects_unknown_entity_type(self):
        page = MagicMock()
        with patch.object(scraping, "ENTITY_TYPE", "BRANCH"):
            with self.assertRaisesRegex(ValueError, "Unsupported entity type"):
                scraping.process_entity(page, "123")
        page.goto.assert_not_called()


def _summary_html(
    nmls_id="2738527",
    full_name="Jane Q. Doe",
    entity_class="individual",
    phone="(555) 123-4567",
    fax="Not Provided",
    other_names="None",
    prior_other_names="None",
    prior_legal_names="None",
    regulatory_actions="None",
):
    return f"""
    <div class="summary">
      <p class="{entity_class}">{full_name}<span id="tt1"></span></p>
      <table>
        <tr><td class="label">NMLS ID:</td><td>{nmls_id}</td></tr>
        <tr><td class="label">Phone:</td><td>{phone}</td></tr>
        <tr><td class="label">Fax:</td><td>{fax}</td></tr>
        <tr><td class="label">Other Names:</td><td>{other_names}</td></tr>
        <tr><td class="label">Prior Other Names:</td><td>{prior_other_names}</td></tr>
        <tr><td class="label">Prior Legal Names:</td><td>{prior_legal_names}</td></tr>
        <tr><td class="label">Regulatory Actions:</td><td>{regulatory_actions}</td></tr>
      </table>
    </div>
    """


class IndividualNameParsingTests(unittest.TestCase):
    def test_split_name_variants_and_suffixes(self):
        cases = [
            (None, (None, None, None)),
            ("", (None, None, None)),
            ("Madonna", ("Madonna", None, None)),
            ("Jane Doe", ("Jane", None, "Doe")),
            ("Jane Q. Doe", ("Jane", "Q.", "Doe")),
            ("Mary Ann Van Helsing", ("Mary", "Ann Van", "Helsing")),
            ("John Doe Jr.", ("John", None, "Doe Jr.")),
            ("John Q. Doe, III", ("John", "Q.", "Doe III")),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(scraping._split_name(raw), expected)

    def test_individual_names_handles_delimiters_suffixes_and_deduplication(self):
        names = scraping._individual_names(
            "Jane Q. Doe",
            "J. Doe; Jane Doe; J. Doe",
            "John Doe, Jr., Johnny D.",
            "Jane Smith\nJane Smith",
        )
        self.assertEqual(
            names,
            [
                {"name": "Jane Q. Doe", "name_type": "LEGAL"},
                {"name": "J. Doe", "name_type": "OTHER"},
                {"name": "Jane Doe", "name_type": "OTHER"},
                {"name": "John Doe, Jr.", "name_type": "PRIOR_OTHER"},
                {"name": "Johnny D.", "name_type": "PRIOR_OTHER"},
                {"name": "Jane Smith", "name_type": "PRIOR_LEGAL"},
            ],
        )

    def test_individual_names_only_legal_when_alternates_absent(self):
        self.assertEqual(
            scraping._individual_names("Jane Doe", None, None, None),
            [{"name": "Jane Doe", "name_type": "LEGAL"}],
        )


class IndividualEntityParsingTests(unittest.TestCase):
    def test_validation_rejects_missing_summary_and_mismatched_id(self):
        with self.assertRaisesRegex(ValueError, "Unsupported page"):
            scraping.parse_entity_html("<html><body><p>Error</p></body></html>", "123")
        with self.assertRaisesRegex(ValueError, "does not match"):
            scraping.parse_entity_html(_summary_html(nmls_id="999"), "123")

    def test_company_page_keeps_minimal_stub(self):
        html = _summary_html(nmls_id="555", full_name="Acme Lending", entity_class="company")
        record = scraping.parse_entity_html(html, "555")
        self.assertEqual(record, {"entity_type": "COMPANY", "nmls_id": "555", "warnings": []})

    def test_summary_fields_normalization_and_tooltip_stripping(self):
        html = _summary_html(
            other_names="J. Doe; Janie Doe",
            prior_other_names="None",
            prior_legal_names="Jane Smith",
        )
        record = scraping.parse_entity_html(html, "2738527")
        self.assertEqual(record["entity_type"], "INDIVIDUAL")
        self.assertEqual(record["nmls_id"], "2738527")
        self.assertEqual(
            record["individual"],
            {
                "nmls_id": "2738527",
                "first_name": "Jane",
                "middle_name": "Q.",
                "last_name": "Doe",
                "display_name": "Jane Q. Doe",
                "phone": "(555) 123-4567",
                "fax": None,
                "other_names": "J. Doe; Janie Doe",
                "prior_other_names": None,
                "prior_legal_names": "Jane Smith",
                "has_regulatory_actions": False,
            },
        )
        self.assertEqual(
            record["names"],
            [
                {"name": "Jane Q. Doe", "name_type": "LEGAL"},
                {"name": "J. Doe", "name_type": "OTHER"},
                {"name": "Janie Doe", "name_type": "OTHER"},
                {"name": "Jane Smith", "name_type": "PRIOR_LEGAL"},
            ],
        )
        self.assertEqual(record["office_locations"], [])
        self.assertEqual(record["regulatory_actions"], [])

    def test_full_collapsed_federal_registrations_and_state_licenses(self):
        html = f"""
        <html><body>
          {_summary_html()}
          <table>
            <tr>
              <th>Registration Name</th><th>Status</th><th>Authorized</th><th>Actions</th>
            </tr>
            <tr>
              <td>Federal MLO Registration</td><td>Active</td><td>Yes</td><td><a href="#details">View</a></td>
            </tr>
            <tr class="viewRegistrationDetails" style="display:none">
              <td colspan="4">
                <span class="label">License/Registration #:</span> FED-100<br/>
                <span class="label">Original Issue Date:</span> 01/15/2020<br/>
                <span class="label">Status:</span> Active - Registered<br/>
                <span class="label">Status Date:</span> 02/01/2024<br/>
                <span class="label">Renewed Through:</span> 2026<br/>
                <table>
                  <tr>
                    <td>
                      <span class="label">Company:</span> First Bank<br/>
                      <span class="label">Company Legal Name:</span> First Bank NA<br/>
                      <span class="label">NMLS ID:</span> 4001<br/>
                      <span class="label">Primary Federal Regulator:</span> <a href="https://occ.gov">OCC</a><br/>
                      <span class="label">Start Date:</span> 01/15/2020<br/>
                    </td>
                  </tr>
                  <tr class="nonActiveSponsorRow">
                    <td>
                      <span class="label">Company:</span> Old Bank<br/>
                      <span class="label">Company Legal Name:</span> Old Bank LLC<br/>
                      <span class="label">NMLS ID:</span> 3002<br/>
                      <span class="label">Start Date:</span> 03/01/2018<br/>
                      <span class="label">End Date:</span> 12/31/2019<br/>
                    </td>
                  </tr>
                </table>
                <div class="licenseStatusHst">
                  <div class="groupingHeader"><span class="value">Federal Agency</span></div>
                  <table class="data">
                    <tr><td>01/15/2020</td><td>Present</td><td>Yes</td></tr>
                  </table>
                </div>
              </td>
            </tr>
          </table>
          <table>
            <tr>
              <th>Regulator</th><th>License Name</th><th>Authorized</th><th>Complaint</th>
            </tr>
            <tr class="viewLicense">
              <td><a href="https://state.gov/reg">California DFPI</a></td>
              <td>Mortgage Loan Originator</td>
              <td>Yes</td>
              <td><a href="https://state.gov/complaint">File Complaint</a></td>
            </tr>
            <tr class="viewLicenseDetails" style="display:none">
              <td colspan="4">
                <span class="label">License/Registration #:</span> CA-MLO-42<br/>
                <span class="label">Issue Date:</span> 06/01/2021<br/>
                <span class="label">Original Issue Date:</span> 05/10/2021<br/>
                <span class="label">Expiration Date:</span> 12/31/2026<br/>
                <span class="label">Status:</span> Approved<br/>
                <span class="label">Status Date:</span> 06/05/2021<br/>
                <span class="label">Renewed Through:</span> 2026<br/>
                <div class="licenseStatusHst">
                  <div class="groupingHeader"><span class="value">California DFPI</span></div>
                  <table class="data">
                    <tr><td>05/10/2021</td><td>06/01/2021</td><td>No</td><td>05/12/2021</td></tr>
                  </table>
                </div>
              </td>
            </tr>
          </table>
        </body></html>
        """
        record = scraping.parse_entity_html(html, "2738527")
        self.assertEqual(record["warnings"], [])

        fed = record["federal_registrations"][0]
        self.assertEqual(fed["license_type"], "Federal MLO Registration")
        self.assertEqual(fed["license_status"], "Active - Registered")
        self.assertEqual(fed["license_number"], "FED-100")
        self.assertEqual(fed["original_issue_date"], "2020-01-15")
        self.assertEqual(fed["status_date"], "2024-02-01")
        self.assertEqual(fed["renewed_through"], "2026")
        self.assertTrue(fed["authorized_to_conduct_business"])
        self.assertEqual(fed["current_representation"][0]["company_nmls_id"], "4001")
        self.assertEqual(fed["current_representation"][0]["regulator_url"], "https://occ.gov")
        self.assertEqual(fed["previous_representation"][0]["company_nmls_id"], "3002")
        self.assertEqual(fed["previous_representation"][0]["end_date"], "2019-12-31")
        self.assertEqual(
            fed["status_history"],
            [
                {
                    "agency": "Federal Agency",
                    "start_date": "2020-01-15",
                    "end_date": None,
                    "end_status_label": "Present",
                    "authorized_to_conduct_business": True,
                }
            ],
        )

        state = record["state_licenses"][0]
        self.assertEqual(state["regulator_name"], "California DFPI")
        self.assertEqual(state["regulator_url"], "https://state.gov/reg")
        self.assertEqual(state["complaint_url"], "https://state.gov/complaint")
        self.assertEqual(state["license_type"], "Mortgage Loan Originator")
        self.assertEqual(state["license_number"], "CA-MLO-42")
        self.assertEqual(state["issue_date"], "2021-06-01")
        self.assertEqual(state["original_issue_date"], "2021-05-10")
        self.assertEqual(state["expiration_date"], "2026-12-31")
        self.assertEqual(
            state["status_history"][0]["temporary_authority_begin_date"],
            "2021-05-12",
        )

        # Fallback employment_relationships populated from representations
        self.assertEqual(
            record["employment_relationships"],
            [
                {
                    "company_nmls_id": "4001",
                    "company_legal_name": "First Bank NA",
                    "authorization_status": None,
                    "is_active": True,
                    "start_date": "2020-01-15",
                    "end_date": None,
                },
                {
                    "company_nmls_id": "3002",
                    "company_legal_name": "Old Bank LLC",
                    "authorization_status": None,
                    "is_active": False,
                    "start_date": "2018-03-01",
                    "end_date": "2019-12-31",
                },
            ],
        )

    def test_warnings_for_missing_sections_details_bad_date_and_missing_rep_id(self):
        html = f"""
        <html><body>
          {_summary_html()}
          <table>
            <tr>
              <th>Registration Name</th><th>Status</th><th>Authorized</th><th>Actions</th>
            </tr>
            <tr>
              <td>Federal Reg Only</td><td>Pending</td><td>No</td><td></td>
            </tr>
          </table>
        </body></html>
        """
        record = scraping.parse_entity_html(html, "2738527")
        self.assertIn("Missing details for: Federal Reg Only", record["warnings"])
        self.assertIn("State license section not found", record["warnings"])
        self.assertEqual(record["federal_registrations"][0]["license_status"], "Pending")

        missing_both = scraping.parse_entity_html(_summary_html(), "2738527")
        self.assertIn("Federal registration section not found", missing_both["warnings"])
        self.assertIn("State license section not found", missing_both["warnings"])

        bad_detail_html = f"""
        <html><body>
          {_summary_html()}
          <table>
            <tr>
              <th>Regulator</th><th>License Name</th><th>Authorized</th><th>Complaint</th>
            </tr>
            <tr class="viewLicense">
              <td>Texas</td><td>MLO</td><td>Yes</td><td></td>
            </tr>
            <tr class="viewLicenseDetails">
              <td colspan="4">
                <span class="label">Original Issue Date:</span> not-a-date<br/>
                <table>
                  <tr><td><span class="label">Company:</span> Mystery Corp<br/></td></tr>
                </table>
              </td>
            </tr>
          </table>
        </body></html>
        """
        bad = scraping.parse_entity_html(bad_detail_html, "2738527")
        self.assertIsNone(bad["state_licenses"][0]["original_issue_date"])
        self.assertIsNone(bad["state_licenses"][0]["current_representation"][0]["company_nmls_id"])
        self.assertIn("Unrecognized date: not-a-date", bad["warnings"])
        self.assertIn("Represented company without NMLS ID: Mystery Corp", bad["warnings"])

    def test_employment_history_merges_and_deduplicates_with_representations(self):
        html = f"""
        <html><body>
          {_summary_html()}
          <h2>Employment History</h2>
          <table>
            <tr>
              <th>Company Name</th><th>NMLS ID</th><th>Authorization Status</th><th>Start Date</th><th>End Date</th>
            </tr>
            <tr>
              <td>First Bank NA</td><td>4001</td><td>Approved</td><td>01/15/2020</td><td>Present</td>
            </tr>
            <tr>
              <td>Prior Lending</td><td>9009</td><td>Inactive</td><td>01/01/2017</td><td>12/31/2018</td>
            </tr>
          </table>
          <table>
            <tr>
              <th>Registration Name</th><th>Status</th><th>Authorized</th><th>Actions</th>
            </tr>
            <tr><td>Fed Reg</td><td>Active</td><td>Yes</td><td></td></tr>
            <tr class="viewRegistrationDetails">
              <td colspan="4">
                <table>
                  <tr>
                    <td>
                      <span class="label">Company:</span> First Bank<br/>
                      <span class="label">Company Legal Name:</span> First Bank NA<br/>
                      <span class="label">NMLS ID:</span> 4001<br/>
                      <span class="label">Start Date:</span> 01/15/2020<br/>
                    </td>
                  </tr>
                  <tr>
                    <td>
                      <span class="label">Company:</span> Second Bank<br/>
                      <span class="label">Company Legal Name:</span> Second Bank Corp<br/>
                      <span class="label">NMLS ID:</span> 5005<br/>
                      <span class="label">Start Date:</span> 02/01/2022<br/>
                    </td>
                  </tr>
                </table>
              </td>
            </tr>
          </table>
        </body></html>
        """
        record = scraping.parse_entity_html(html, "2738527")
        self.assertEqual(
            record["employment_relationships"],
            [
                {
                    "company_nmls_id": "4001",
                    "company_legal_name": "First Bank NA",
                    "authorization_status": "Approved",
                    "is_active": True,
                    "start_date": "2020-01-15",
                    "end_date": None,
                },
                {
                    "company_nmls_id": "9009",
                    "company_legal_name": "Prior Lending",
                    "authorization_status": "Inactive",
                    "is_active": False,
                    "start_date": "2017-01-01",
                    "end_date": "2018-12-31",
                },
                {
                    "company_nmls_id": "5005",
                    "company_legal_name": "Second Bank Corp",
                    "authorization_status": None,
                    "is_active": True,
                    "start_date": "2022-02-01",
                    "end_date": None,
                },
            ],
        )

    def test_office_locations_extracted_and_missing_values_normalized(self):
        html = f"""
        <html><body>
          {_summary_html()}
          <h3>Office Locations</h3>
          <table>
            <tr>
              <th>Company Name</th><th>NMLS ID</th><th>Street Address</th><th>City, State, Zip</th><th>Phone</th>
            </tr>
            <tr>
              <td>First Bank NA</td><td>4001</td><td>100 Main St</td><td>Austin, TX 78701</td><td>Not Provided</td>
            </tr>
            <tr>
              <td></td><td></td><td></td><td></td><td></td>
            </tr>
          </table>
        </body></html>
        """
        record = scraping.parse_entity_html(html, "2738527")
        self.assertEqual(
            record["office_locations"],
            [
                {
                    "company_name": "First Bank NA",
                    "company_nmls_id": "4001",
                    "street_address": "100 Main St",
                    "city_state_zip": "Austin, TX 78701",
                    "phone": None,
                }
            ],
        )
        self.assertFalse(any("office" in w.lower() for w in record["warnings"]))

    def test_regulatory_actions_all_three_branches(self):
        # 1. Extracted rows
        html_with_actions = f"""
        <html><body>
          {_summary_html(regulatory_actions="Yes")}
          <h2>Regulatory Actions</h2>
          <table>
            <tr>
              <th>Source</th><th>Authority</th><th>Action Type</th><th>Issue Date</th><th>Summary</th>
            </tr>
            <tr>
              <td>State</td><td>California DFPI</td><td>Consent Order</td><td>04/10/2023</td>
              <td><a href="https://example.org/order.pdf">Order #123</a></td>
            </tr>
          </table>
        </body></html>
        """
        extracted = scraping.parse_entity_html(html_with_actions, "2738527")
        self.assertTrue(extracted["individual"]["has_regulatory_actions"])
        self.assertEqual(
            extracted["regulatory_actions"],
            [
                {
                    "action_source": "State",
                    "authority_type": "California DFPI",
                    "action_type": "Consent Order",
                    "issue_date": "2023-04-10",
                    "summary": "Order #123",
                    "source_url": "https://example.org/order.pdf",
                }
            ],
        )
        self.assertNotIn("Regulatory action details are not extracted", extracted["warnings"])

        # 2. Indicated in summary but unextractable
        unextractable = scraping.parse_entity_html(
            _summary_html(regulatory_actions="1 Action"), "2738527"
        )
        self.assertTrue(unextractable["individual"]["has_regulatory_actions"])
        self.assertEqual(unextractable["regulatory_actions"], [])
        self.assertIn("Regulatory action details are not extracted", unextractable["warnings"])

        # 3. None
        none_actions = scraping.parse_entity_html(
            _summary_html(regulatory_actions="None"), "2738527"
        )
        self.assertFalse(none_actions["individual"]["has_regulatory_actions"])
        self.assertEqual(none_actions["regulatory_actions"], [])
        self.assertNotIn("Regulatory action details are not extracted", none_actions["warnings"])


if __name__ == "__main__":
    unittest.main()
