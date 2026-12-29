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


def _company_summary_html(
    nmls_id="3030",
    legal_name="Acme Lending, LLC",
    trade_names="Acme Home Loans; Acme Mortgage",
    prior_other_trade_names="None",
    prior_legal_names="None",
    phone="(555) 123-4567",
    fax="Not Provided",
    website='<a href="https://acmelending.example">acmelending.example</a>',
    street_address="100 Main St, Austin, TX 78701",
    mailing_address="PO Box 1, Austin, TX 78701",
    toll_free="(800) 555-0199",
    email='<a href="mailto:info@acmelending.example">info@acmelending.example</a>',
    sponsored_mlos="1,234",
    fiscal_year_end="12/31",
    formed_in="Delaware, United States",
    date_formed="05/01/2010",
    stock_symbol="Not Provided",
    business_structure="Limited Liability Company",
    regulatory_actions="None",
    extra_rows="",
):
    return f"""
    <div class="summary">
      <p class="company">{legal_name}<span id="tt1"></span></p>
      <table>
        <tr><td class="label">NMLS ID:</td><td>{nmls_id}</td></tr>
        <tr><td class="label">Other Trade Names:</td><td>{trade_names}</td></tr>
        <tr><td class="label">Prior Other Trade Names:</td><td>{prior_other_trade_names}</td></tr>
        <tr><td class="label">Prior Legal Names:</td><td>{prior_legal_names}</td></tr>
        <tr><td class="label">Phone:</td><td>{phone}</td></tr>
        <tr><td class="label">Fax:</td><td>{fax}</td></tr>
        <tr><td class="label">Website:</td><td>{website}</td></tr>
        <tr><td class="label">Street Address:</td><td>{street_address}</td></tr>
        <tr><td class="label">Mailing Address:</td><td>{mailing_address}</td></tr>
        <tr><td class="label">Toll-Free Number:</td><td>{toll_free}</td></tr>
        <tr><td class="label">Email:</td><td>{email}</td></tr>
        <tr><td class="label">Sponsored MLOs:</td><td>{sponsored_mlos}</td></tr>
        <tr><td class="label">Fiscal Year End:</td><td>{fiscal_year_end}</td></tr>
        <tr><td class="label">Formed in:</td><td>{formed_in}</td></tr>
        <tr><td class="label">Date Formed:</td><td>{date_formed}</td></tr>
        <tr><td class="label">Stock Symbol:</td><td>{stock_symbol}</td></tr>
        <tr><td class="label">Business Structure:</td><td>{business_structure}</td></tr>
        <tr><td class="label">Regulatory Actions:</td><td>{regulatory_actions}</td></tr>
        {extra_rows}
      </table>
    </div>
    """


class CompanyNormalizationHelpersTests(unittest.TestCase):
    def test_int_parses_valid_and_comma_formatted_and_warns_on_invalid(self):
        warnings = []
        self.assertEqual(scraping._int("42", "Count", warnings), 42)
        self.assertEqual(scraping._int("1,234", "Count", warnings), 1234)
        self.assertIsNone(scraping._int(None, "Count", warnings))
        self.assertIsNone(scraping._int("  ", "Count", warnings))
        self.assertEqual(warnings, [])

        self.assertIsNone(scraping._int("N/A", "Sponsored MLOs", warnings))
        self.assertEqual(warnings, ["Unrecognized integer for Sponsored MLOs: N/A"])

    def test_absolute_url_resolves_relative_and_filters_fragments(self):
        self.assertEqual(
            scraping._absolute_url("/EntityDetails.aspx/Branches/3030"),
            "https://www.nmlsconsumeraccess.org/EntityDetails.aspx/Branches/3030",
        )
        self.assertEqual(
            scraping._absolute_url("https://example.org/order.pdf"),
            "https://example.org/order.pdf",
        )
        self.assertIsNone(scraping._absolute_url("#details"))
        self.assertIsNone(scraping._absolute_url("javascript:void(0)"))
        self.assertIsNone(scraping._absolute_url(""))
        self.assertIsNone(scraping._absolute_url(None))

    def test_split_company_name_list_preserves_corporate_suffixes(self):
        self.assertEqual(
            scraping._split_company_name_list("Acme, LLC, Beta Lending, Inc."),
            ["Acme, LLC", "Beta Lending, Inc."],
        )
        self.assertEqual(
            scraping._split_company_name_list("Alpha; Beta\nGamma;"),
            ["Alpha", "Beta", "Gamma"],
        )
        self.assertEqual(scraping._split_company_name_list("Solo Lending"), ["Solo Lending"])
        self.assertEqual(scraping._split_company_name_list(None), [])

    def test_company_names_uses_allowed_types_and_deduplicates(self):
        names = scraping._company_names(
            "Acme Home Loans; Acme Mortgage; Acme Home Loans",
            "Old Trade, LLC, Older Trade, Inc.",
            "Original Lending Corp.\nOriginal Lending Corp.",
        )
        self.assertEqual(
            names,
            [
                {"name": "Acme Home Loans", "name_type": "OTHER_TRADE"},
                {"name": "Acme Mortgage", "name_type": "OTHER_TRADE"},
                {"name": "Old Trade, LLC", "name_type": "PRIOR_OTHER_TRADE"},
                {"name": "Older Trade, Inc.", "name_type": "PRIOR_OTHER_TRADE"},
                {"name": "Original Lending Corp.", "name_type": "PRIOR_LEGAL"},
            ],
        )
        self.assertTrue(all(item["name_type"] != "LEGAL" for item in names))
        self.assertEqual(scraping._company_names(None, None, None), [])


class CompanyEntityParsingTests(unittest.TestCase):
    def test_validation_rejects_mismatched_company_id(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            scraping.parse_entity_html(_company_summary_html(nmls_id="999"), "3030")

    def test_company_summary_fields_placeholders_long_trade_name_and_no_page_title(self):
        long_trade = "; ".join(f"Acme Trade Name Variant {i}" for i in range(1, 15))
        self.assertGreater(len(long_trade), 255)
        html = _company_summary_html(
            trade_names=long_trade,
            prior_other_trade_names="Old Acme",
            prior_legal_names="Acme Former Corp.",
        )
        record = scraping.parse_entity_html(html, "3030")
        self.assertEqual(
            set(record.keys()),
            {"entity_type", "nmls_id", "company", "names", "licenses", "regulatory_actions", "warnings"},
        )
        self.assertEqual(record["entity_type"], "COMPANY")
        self.assertEqual(record["nmls_id"], "3030")
        company = record["company"]
        self.assertNotIn("page_title", company)
        self.assertEqual(company["nmls_id"], "3030")
        self.assertEqual(company["legal_name"], "Acme Lending, LLC")
        self.assertEqual(company["trade_name"], long_trade)
        self.assertEqual(company["phone"], "(555) 123-4567")
        self.assertIsNone(company["fax"])
        self.assertEqual(company["website"], "https://acmelending.example")
        self.assertEqual(company["street_address"], "100 Main St, Austin, TX 78701")
        self.assertEqual(company["mailing_address"], "PO Box 1, Austin, TX 78701")
        self.assertEqual(company["toll_free_number"], "(800) 555-0199")
        self.assertEqual(company["email"], "info@acmelending.example")
        self.assertEqual(company["sponsored_mlos"], 1234)
        self.assertEqual(company["fiscal_year_end"], "12/31")
        self.assertEqual(company["formed_in"], "Delaware, United States")
        self.assertEqual(company["date_formed"], "2010-05-01")
        self.assertIsNone(company["stock_symbol"])
        self.assertEqual(company["business_structure"], "Limited Liability Company")
        self.assertFalse(company["has_regulatory_actions"])
        self.assertIsNone(company["active_branch_count"])
        self.assertIsNone(company["inactive_branch_count"])
        self.assertIsNone(company["branches_url"])
        self.assertEqual(
            record["names"][-2:],
            [
                {"name": "Old Acme", "name_type": "PRIOR_OTHER_TRADE"},
                {"name": "Acme Former Corp.", "name_type": "PRIOR_LEGAL"},
            ],
        )
        self.assertFalse(any("branch" in w.lower() for w in record["warnings"]))

    def test_company_branch_summary_and_malformed_summary_warnings(self):
        html = f"""
        <html><body>
          {_company_summary_html(date_formed="bad-date", sponsored_mlos="many")}
          <h2>Branch Locations</h2>
          <div>
            Active: 1,050 | Inactive: 120
            <a href="/EntityDetails.aspx/Branches/3030">View Branches</a>
          </div>
        </body></html>
        """
        record = scraping.parse_entity_html(html, "3030")
        self.assertEqual(record["company"]["active_branch_count"], 1050)
        self.assertEqual(record["company"]["inactive_branch_count"], 120)
        self.assertEqual(
            record["company"]["branches_url"],
            "https://www.nmlsconsumeraccess.org/EntityDetails.aspx/Branches/3030",
        )
        self.assertIsNone(record["company"]["date_formed"])
        self.assertIsNone(record["company"]["sponsored_mlos"])
        self.assertIn("Unrecognized date: bad-date", record["warnings"])
        self.assertIn("Unrecognized integer for Sponsored MLOs: many", record["warnings"])

    def test_company_active_and_inactive_licenses_with_nested_records(self):
        html = f"""
        <html><body>
          {_company_summary_html()}
          <h2>Active State Licenses/Registrations</h2>
          <table>
            <tr>
              <th>Regulator</th><th>License Type</th><th>Authorized</th><th>Complaint</th>
            </tr>
            <tr class="viewLicense">
              <td><a href="https://dfpi.ca.gov">California DFPI</a></td>
              <td>Mortgage Lender License</td>
              <td>Yes</td>
              <td><a href="/complaints/ca">File Complaint</a></td>
            </tr>
            <tr id="licenseDetails_123456" class="viewLicenseDetails" style="display:none">
              <td colspan="4">
                <span class="label">License/Registration #:</span> ML-100<br/>
                <span class="label">Original Issue Date:</span> 03/01/2015<br/>
                <span class="label">Status:</span> Approved<br/>
                <span class="label">Status Date:</span> 01/15/2024<br/>
                <span class="label">Renewed Through:</span> 2026<br/>
                <span class="label">Other Trade Names:</span> Acme Home Loans, Acme, LLC, Acme Home Loans<br/>
                <div class="registredAgent">
                  <span class="label">Registred Agent:</span><br/>
                  <span class="label">Company:</span> Registered Agent Inc.<br/>
                  <span class="label">Name:</span> John Agent<br/>
                  <span class="label">Title:</span> Vice President<br/>
                  <span class="label">Address:</span> 200 Capitol Ave, Sacramento, CA 95814<br/>
                  <span class="label">Phone:</span> (916) 555-0100<br/>
                  <span class="label">Fax:</span> Not Provided<br/>
                </div>
                <div class="licenseStatusHst">
                  <table class="data">
                    <tr><td>03/01/2015</td><td>Present</td><td>Yes</td></tr>
                  </table>
                </div>
              </td>
            </tr>
          </table>
          <h2>Inactive State Licenses/Registrations</h2>
          <table>
            <tr>
              <th>Regulator</th><th>License Type</th><th>Authorized</th><th>Complaint</th>
            </tr>
            <tr class="viewLicense">
              <td>Alaska DCCED</td>
              <td>Broker License</td>
              <td>No</td>
              <td></td>
            </tr>
            <tr id="licenseDetails_654321" class="viewLicenseDetails" style="display:none">
              <td colspan="4">
                <span class="label">License/Registration #:</span> AK-3030<br/>
                <span class="label">Original Issue Date:</span> 01/10/2012<br/>
                <span class="label">Status:</span> Surrendered<br/>
                <span class="label">Status Date:</span> 06/30/2020<br/>
                <span class="label">Renewed Through:</span> 2020<br/>
                <div class="licenseStatusHst">
                  <table class="data">
                    <tr><td>01/10/2012</td><td>06/30/2020</td><td>Yes</td></tr>
                    <tr><td>07/01/2020</td><td>Not Currently Authorized</td><td>No</td></tr>
                  </table>
                </div>
              </td>
            </tr>
          </table>
        </body></html>
        """
        record = scraping.parse_entity_html(html, "3030")
        self.assertEqual(record["warnings"], [])
        self.assertEqual(len(record["licenses"]), 2)

        active_lic = record["licenses"][0]
        self.assertEqual(active_lic["nmls_license_record_id"], 123456)
        self.assertTrue(active_lic["is_active"])
        self.assertTrue(active_lic["authorized_to_conduct_business"])
        self.assertEqual(active_lic["license_name"], "Mortgage Lender License")
        self.assertEqual(active_lic["license_number"], "ML-100")
        self.assertEqual(active_lic["original_issue_date"], "2015-03-01")
        self.assertEqual(active_lic["license_status"], "Approved")
        self.assertEqual(active_lic["status_date"], "2024-01-15")
        self.assertEqual(active_lic["renewed_through"], 2026)
        self.assertEqual(
            active_lic["regulator"],
            {
                "name": "California DFPI",
                "home_url": "https://dfpi.ca.gov",
                "complaint_url": "https://www.nmlsconsumeraccess.org/complaints/ca",
            },
        )
        self.assertEqual(
            active_lic["resident_agent"],
            {
                "company_name": "Registered Agent Inc.",
                "agent_name": "John Agent",
                "title": "Vice President",
                "address": "200 Capitol Ave, Sacramento, CA 95814",
                "phone": "(916) 555-0100",
                "fax": None,
            },
        )
        self.assertEqual(active_lic["trade_names"], ["Acme Home Loans", "Acme, LLC"])
        self.assertEqual(
            active_lic["status_history"],
            [
                {
                    "start_date": "2015-03-01",
                    "end_date": None,
                    "end_status_label": "Present",
                    "authorized_to_conduct_business": True,
                }
            ],
        )

        inactive_lic = record["licenses"][1]
        self.assertEqual(inactive_lic["nmls_license_record_id"], 654321)
        self.assertFalse(inactive_lic["is_active"])
        self.assertFalse(inactive_lic["authorized_to_conduct_business"])
        self.assertIsNone(inactive_lic["resident_agent"])
        self.assertEqual(inactive_lic["trade_names"], [])
        self.assertEqual(
            inactive_lic["status_history"],
            [
                {
                    "start_date": "2012-01-10",
                    "end_date": "2020-06-30",
                    "end_status_label": None,
                    "authorized_to_conduct_business": True,
                },
                {
                    "start_date": "2020-07-01",
                    "end_date": None,
                    "end_status_label": "Not Currently Authorized",
                    "authorized_to_conduct_business": False,
                },
            ],
        )

    def test_company_license_missing_sections_details_and_record_id_warnings(self):
        missing = scraping.parse_entity_html(_company_summary_html(), "3030")
        self.assertEqual(missing["licenses"], [])
        self.assertIn("State license section not found", missing["warnings"])

        html_incomplete = f"""
        <html><body>
          {_company_summary_html()}
          <table>
            <tr>
              <th>Regulator</th><th>License Type</th><th>Authorized</th><th>Complaint</th>
            </tr>
            <tr class="viewLicense">
              <td>Texas SML</td><td>Lender</td><td>Yes</td><td></td>
            </tr>
          </table>
          <table>
            <tr>
              <th>Regulator</th><th>License Type</th><th>Authorized</th><th>Complaint</th>
            </tr>
            <tr class="viewLicense">
              <td>Nevada MLD</td><td>Broker</td><td>No</td><td></td>
            </tr>
            <tr class="viewLicenseDetails">
              <td colspan="4">
                <span class="label">Renewed Through:</span> next-year<br/>
              </td>
            </tr>
          </table>
        </body></html>
        """
        incomplete = scraping.parse_entity_html(html_incomplete, "3030")
        self.assertIsNone(incomplete["licenses"][0]["nmls_license_record_id"])
        self.assertIn("Missing details for: Lender", incomplete["warnings"])
        self.assertIn("Missing NMLS license record ID for: Lender", incomplete["warnings"])
        self.assertIsNone(incomplete["licenses"][1]["renewed_through"])
        self.assertIn("Missing NMLS license record ID for: Broker", incomplete["warnings"])
        self.assertIn("Unrecognized integer for Renewed Through: next-year", incomplete["warnings"])

    def test_company_regulatory_actions_all_three_branches(self):
        html_with_actions = f"""
        <html><body>
          {_company_summary_html(regulatory_actions="Yes")}
          <h2>Regulatory Actions</h2>
          <table>
            <tr>
              <th>Regulator</th><th>Action Type</th><th>Date</th><th>Multi-State Action ID</th><th>Docket Number</th><th>Document</th>
            </tr>
            <tr>
              <td><a href="/regulators/tx">Texas SML</a></td>
              <td>Consent Order</td>
              <td>08/15/2022</td>
              <td>MS-2022-01</td>
              <td>DKT-99</td>
              <td><a href="/orders/99.pdf">Final Order</a></td>
            </tr>
          </table>
        </body></html>
        """
        extracted = scraping.parse_entity_html(html_with_actions, "3030")
        self.assertTrue(extracted["company"]["has_regulatory_actions"])
        self.assertEqual(
            extracted["regulatory_actions"],
            [
                {
                    "regulator_name": "Texas SML",
                    "regulator_url": "https://www.nmlsconsumeraccess.org/regulators/tx",
                    "action_type": "Consent Order",
                    "action_date": "2022-08-15",
                    "multi_state_action_id": "MS-2022-01",
                    "docket_number": "DKT-99",
                    "document_title": "Final Order",
                    "document_url": "https://www.nmlsconsumeraccess.org/orders/99.pdf",
                }
            ],
        )
        self.assertNotIn("Regulatory action details are not extracted", extracted["warnings"])

        unextractable = scraping.parse_entity_html(
            _company_summary_html(regulatory_actions="2 Actions"), "3030"
        )
        self.assertTrue(unextractable["company"]["has_regulatory_actions"])
        self.assertEqual(unextractable["regulatory_actions"], [])
        self.assertIn("Regulatory action details are not extracted", unextractable["warnings"])

        none_actions = scraping.parse_entity_html(
            _company_summary_html(regulatory_actions="None"), "3030"
        )
        self.assertFalse(none_actions["company"]["has_regulatory_actions"])
        self.assertEqual(none_actions["regulatory_actions"], [])
        self.assertNotIn("Regulatory action details are not extracted", none_actions["warnings"])


class PersistenceWiringTests(unittest.TestCase):
    def _mock_playwright(self):
        browser = MagicMock()
        browser.new_page.return_value = MagicMock()
        playwright = MagicMock()
        playwright.chromium.launch.return_value = browser
        cm = MagicMock()
        cm.__enter__.return_value = playwright
        cm.__exit__.return_value = False
        return cm

    def test_main_prints_save_summary_on_success(self):
        import io
        from contextlib import redirect_stdout

        record = {"entity_type": "COMPANY", "nmls_id": "3030", "warnings": []}
        summary = {
            "entity_type": "COMPANY",
            "nmls_id": "3030",
            "status": "saved",
            "inserted": {"companies": 1},
            "updated": {},
            "unchanged": {},
            "skipped": {},
            "warnings": ["Skipped 1 incomplete row"],
        }
        buf = io.StringIO()
        with (
            patch.object(scraping, "TARGET_IDS", ["3030"]),
            patch.object(scraping, "get_captcha_recognizer"),
            patch.object(scraping, "sync_playwright", return_value=self._mock_playwright()),
            patch.object(scraping, "process_entity", return_value=record),
            patch.object(scraping, "persist_entity", return_value=summary) as persist_mock,
            redirect_stdout(buf),
        ):
            scraping.main()

        persist_mock.assert_called_once_with(record)
        output = buf.getvalue()
        self.assertIn("Persistence saved for COMPANY 3030", output)
        self.assertIn("companies=1", output)
        self.assertIn("Skipped 1 incomplete row", output)

    def test_main_reports_redacted_error_without_claiming_saved_on_failure(self):
        import io
        from contextlib import redirect_stdout

        record = {"entity_type": "INDIVIDUAL", "nmls_id": "102286", "warnings": []}
        buf = io.StringIO()
        with (
            patch.object(scraping, "TARGET_IDS", ["102286"]),
            patch.object(scraping, "get_captcha_recognizer"),
            patch.object(scraping, "sync_playwright", return_value=self._mock_playwright()),
            patch.object(scraping, "process_entity", return_value=record),
            patch.object(
                scraping,
                "persist_entity",
                side_effect=RuntimeError("failed postgresql://user:secretpw@db/nmls"),
            ),
            redirect_stdout(buf),
        ):
            scraping.main()

        output = buf.getvalue()
        self.assertIn("FAILED to persist INDIVIDUAL 102286", output)
        self.assertNotIn("secretpw", output)
        self.assertNotIn("Persistence saved", output)


if __name__ == "__main__":
    unittest.main()
