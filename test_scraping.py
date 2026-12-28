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
            with patch.object(scraping, "expand_dropdowns"):
                with patch.object(scraping, "parse_entity_html", return_value={"nmls_id": "123"}) as parse:
                    self.assertEqual(scraping.process_entity(self.page, "123"), {"nmls_id": "123"})
        parse.assert_called_once_with("<html></html>", "123")


if __name__ == "__main__":
    unittest.main()
