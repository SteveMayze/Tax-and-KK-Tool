"""ADR 0045 (owner's Q4): PDF upload messages say whether a file was recognised. Synthetic PDFs only."""
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.utils import translation

from core.services import imports as svc
from core.services import pdf_imports, pdf_text
from core.services import statement_readers as sr
from core.services.rates import FakeRateProvider

from .test_mecu_account import intl_statement
from .test_pdf_imports import UploadDirMixin
from .test_pdf_support import make_pdf

LETTER = [['A letter about nothing in particular.']]


class SupportedTypesTests(SimpleTestCase):
    def test_every_reader_has_a_label_and_the_no_reader_message_lists_them_all(self):            # Q4 (b)
        self.assertTrue(all(str(r.label) for r in sr.READERS))
        error = sr.read_statement(make_pdf(LETTER)).error
        self.assertTrue(error.startswith('This is not recognised as a statement this importer can read. Supported: '), error)
        for reader in sr.READERS:
            self.assertIn(str(reader.label), error)

    def test_the_labels_are_translated_into_german(self):                                        # Q4 (b)
        with translation.override('de'):
            error = sr.read_statement(make_pdf(LETTER)).error
            labels = [str(r.label) for r in sr.READERS]
        self.assertIn('Kontoauszug von MECU', error)
        self.assertNotIn('MECU account statement', error)
        self.assertEqual(len(set(labels)), len(labels))

    def test_the_new_notices_are_translated_into_german(self):                                    # ADR 0045
        with translation.override('de'):
            notices = sr.read_statement(make_pdf(intl_statement())).result.notices
        self.assertIn('Auslandsüberweisungsgebühr von 20.00 AUD am 2025-03-12', ' '.join(notices))
        self.assertTrue(any(n.startswith('1 gesendete Auslandszahlung') for n in notices), notices)
