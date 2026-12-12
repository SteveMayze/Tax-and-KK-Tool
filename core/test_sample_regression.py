"""Phase 24: the Phase 14 samples (Australian dividend advices, Revolut fund statements) must give exactly the rows they gave
before the later readers existed. Reads the owner's real statements when they are present (never committed); prints and asserts
no amounts. The older local tests of core/test_pdf_imports.py look in a folder that no longer exists, so this one covers it."""
from pathlib import Path
from unittest import skipUnless

from django.test import SimpleTestCase

from core.test_pdf_support import assert_private_equal, masked
from core.services import dividend_statements as ds
from core.services import interest_statements as it
from core.services import pdf_text
from core.services import statement_readers as sr
from core.services.imports import COLUMNS

SAMPLES = Path(__file__).resolve().parent.parent / 'local' / 'samples'
FOLDERS = [SAMPLES / 'Securities', SAMPLES / 'Revolut']


@skipUnless(any(f.is_dir() for f in FOLDERS), 'owner-supplied Phase 14 samples are not present (they are never committed)')
class Phase14SamplesStayIdenticalTests(SimpleTestCase):
    def test_the_registry_gives_the_same_row_and_provenance_as_the_phase_14_readers_or_refuses_the_same_files(self):
        compared = refused = 0
        for folder in FOLDERS:
            for path in sorted(folder.rglob('*.pdf')):
                raw = path.read_bytes()
                try:
                    pages = pdf_text.extract_pages(raw)
                    statement = it.parse(pages) if it.recognises(pages) else ds.parse(pages)
                    old = (statement.row_data(COLUMNS), {k: tuple(v) for k, v in statement.provenance_items().items()})
                except Exception:
                    old = None
                outcome = sr.read_statement(raw)
                new = None if outcome.result is None else (outcome.result.rows[0].data,
                                                           {k: tuple(v) for k, v in outcome.result.rows[0].provenance.items()})
                assert_private_equal(self, old, new, masked(path.name[:12]))
                compared += 1
                refused += old is None
        print(f'\nPhase 14 samples: {compared} files identical through the registry ({refused} refused as before)')
        self.assertTrue(compared)


@skipUnless((SAMPLES / 'Securities').is_dir(), 'owner-supplied Securities samples are not present (they are never committed)')
class SecuritiesRefusalsAreIntendedTests(SimpleTestCase):
    """Fix of 2026-11-05 (ADR 0039): every Securities advice is staged, or refused for a known reason. Prints counts only."""
    INTENDED = ('scheme of arrangement', 'bonus share plan')

    def test_each_file_is_staged_or_refused_for_an_intended_reason(self):
        staged = blocked = 0
        reasons = {}
        for path in sorted((SAMPLES / 'Securities').rglob('*.pdf')):
            outcome = sr.read_statement(path.read_bytes())
            if outcome.result is not None and outcome.result.rows:
                staged += 1
                blocked += bool(outcome.result.rows[0].data.get('_structural'))     # staged, but needs the owner's input
                continue
            reason = next((r for r in self.INTENDED if r in (outcome.error or '')), None)
            self.assertIsNotNone(reason, f'{masked(path.name[:10])}: refused for a reason that is not intended')
            reasons[reason] = reasons.get(reason, 0) + 1
        print(f'\nSecurities samples: {staged} staged ({blocked} blocked until the owner enters the organisation), refused for intended reasons: {reasons}')
        self.assertTrue(staged)
