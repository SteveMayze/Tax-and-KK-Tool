"""ADR 0045 (owner's Q4): PDF upload messages say whether a file was recognised. Synthetic PDFs only."""
import datetime
from decimal import Decimal as D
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


class LayoutFailureTests(SimpleTestCase):
    def broken_layout(self):
        real = pdf_text.extract_pages

        def extract(raw, layout=False):
            if layout:
                raise pdf_text.PdfError('no layout text')
            return real(raw)
        return mock.patch.object(pdf_text, 'extract_pages', extract)

    def test_a_failed_layout_extraction_is_named_when_no_reader_claims_the_file(self):            # Q4 (c)
        with self.broken_layout():
            outcome = sr.read_statement(make_pdf(LETTER))
        self.assertIsNone(outcome.reader_id)
        self.assertIn('The layout text of this PDF could not be extracted, so these types could not be checked: ', outcome.error)
        self.assertIn('MECU account statement', outcome.error.split('could not be checked')[1])
        self.assertNotIn('Revolut', outcome.error.split('could not be checked')[1])         # a plain-text reader still checked the file

    def test_a_successful_layout_extraction_adds_nothing(self):
        self.assertNotIn('layout text', sr.read_statement(make_pdf(LETTER)).error)

def refused_mecu():
    """A MECU statement that its reader recognises and then refuses: a booking type it does not read (G12)."""
    return make_pdf([[line.replace('International Payment From', 'Mystery Booking') for line in intl_statement()[0]]])


class RecognisedButRefusedTests(UploadDirMixin, TestCase):
    PROVIDER = FakeRateProvider({})

    def test_one_recognised_file_says_recognised_and_gives_the_reason_first(self):                 # Q4 (a)
        with self.assertRaises(svc.ImportFileError) as caught:
            pdf_imports.stage_pdf_batch([('m.pdf', refused_mecu())], self.PROVIDER)
        message = str(caught.exception)
        self.assertTrue(message.startswith('This MECU account statement was recognised but not imported: A booking is a type'), message)
        self.assertIn('("Mystery Booking")', message)
        self.assertNotIn('not recognised', message)

    def test_several_files_name_each_outcome(self):                                                # Q4 (a)
        with self.assertRaises(svc.ImportFileError) as caught:
            pdf_imports.stage_pdf_batch([('m.pdf', refused_mecu()), ('letter.pdf', make_pdf(LETTER))], self.PROVIDER)
        message = str(caught.exception)
        self.assertTrue(message.startswith('None of the 2 PDFs could be staged.'), message)
        self.assertIn('m.pdf: recognised as MECU account statement but not imported: A booking is a type', message)
        self.assertIn('letter.pdf: This is not recognised as a statement this importer can read. Supported:', message)

    def test_a_refused_file_next_to_a_staged_one_is_a_warning_naming_the_reader(self):            # Q4 (a)
        provider = FakeRateProvider({('AUD', datetime.date(2025, 3, 31)): D('0.6')})
        batch = pdf_imports.stage_pdf_batch([('good.pdf', make_pdf(intl_statement())), ('m.pdf', refused_mecu())], provider)
        self.assertTrue(any(w.startswith('Not staged: m.pdf (recognised as MECU account statement but not imported:') for w in batch.warnings),
                        batch.warnings)

    def test_an_unrecognised_single_file_keeps_the_not_recognised_wording(self):
        with self.assertRaisesRegex(svc.ImportFileError, '^This PDF was not recognised, so nothing was staged. This is not recognised'):
            pdf_imports.stage_pdf_batch([('letter.pdf', make_pdf(LETTER))], self.PROVIDER)

    def test_german_wording(self):
        with translation.override('de'), self.assertRaises(svc.ImportFileError) as caught:
            pdf_imports.stage_pdf_batch([('m.pdf', refused_mecu())], self.PROVIDER)
        self.assertTrue(str(caught.exception).startswith('Erkannt als Kontoauszug von MECU, aber nicht importiert:'), str(caught.exception))
