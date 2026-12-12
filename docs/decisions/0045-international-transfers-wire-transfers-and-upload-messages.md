# ADR 0045: International transfers, wire transfers and transfer fees; clearer PDF upload messages

Status: accepted (branch `fix/nov-2026-statements`, 2026-12-12). Amends ADR 0022 (MECU) and ADR 0018 (E*TRADE); extends ADR 0015 (reader registry). Prompt: `docs/prompts/NOV_2026_PDF_RECOGNITION.md`.

## Context
The November 2026 MECU and E*TRADE statements were refused on upload with "This PDF was not recognised, so nothing was staged." Both files were recognised (exactly one reader claimed each) and then refused, correctly under "refuse rather than guess", for bookings the readers did not know:
- MECU: an incoming "International Payment From ..." credit; an outgoing payment whose description is only "# <reference> - <text>", wrapped onto a second line that carries three figures (the middle one moves the balance, the last is the balance); an "International Transfer Fee" debit on the same day as the outgoing payment.
- E*TRADE: a "Funds Transferred" (wire out) line, a "Service Fee" line on the same day, and an "Automatic Redemption" row in the sweep table that the sweep check did not count.

The message put "not recognised" first, so the owner thought the files were not recognised. The no-reader message listed two of eleven readers. The investigation used structure only (label words, counts, True/False); no figure from the statements is in code, tests or docs.

## Decision (owner's answers of 2026-12-12)
- **Transfers are not income** (Q1, Q3a): they are transfers between the owner's own accounts.
  - **M11** MECU outgoing payment: description matches `# <digits> - `, at least two lines, the last line exactly three figures, proved as a debit by the running balance. The first figure is not read. Any other shape or a credit refuses the statement.
  - **M13** MECU "International Payment From": must be a credit.
  - **E10** E*TRADE "Funds Transferred": in `NOT_IMPORTED`, must be a debit.
  - Not staged; MECU gives one count notice per kind, E*TRADE the usual "<type> on <date> is not imported." notice.
- **Transfer fees are not income, and the owner wants them tracked for tax purposes** (Q2, Q3b). The app holds income payments only (gross = net + withholding + expenses, gross never zero), and a fee has no income payment to attach to. Asked to choose, the owner picked **"notice now, feature later"**: **M12** (MECU "International Transfer Fee", must be a debit) and **E11** (E*TRADE "Service Fee", in `NOT_IMPORTED`, must be a debit) each give a notice with the date, currency and amount, kept in the batch's warnings (import history). Nothing is staged and no total changes. Staging fees as negative payments was rejected because it would lower the year, month and report gross totals. A separate expense record kept out of income totals is a later phase. Whether a fee is deductible is not decided and no rule is implemented.
- **E12** The E*TRADE sweep check adds "Automatic Redemption" rows (negative) to the "Automatic Investment" rows (Q3c). The check still refuses when the sum differs from the net.
- **Every accepted booking stays in the reconciliation**: the MECU running-balance and closing-balance proofs, the E*TRADE cash-flow total, sweep, income summary and tax total. Unknown types still refuse the statement.
- **Messages** (Q4):
  - (a) a refusal by a reader that recognised the file reads "This <label> was recognised but not imported: <reason>" (several files: "<file>: recognised as <label> but not imported: <reason>"; first line "None of the n PDFs could be staged.");
  - (b) `Reader.label` (translated) and `statement_readers.supported_types()` replace the fixed list in the no-reader message;
  - (c) when layout extraction failed and no reader claimed the file, the message names the layout-mode statement types that could not be checked.

## Consequences
No schema change, no migration. Existing payments are not touched. Fees appear only as notices in the review and the import history until an expense feature exists; the owner can still enter a fee by hand. New corner-case ids: M11 to M13 (continuing `PDF_PARSERS_PLAN_2.md`) and E10 to E12 (continuing `PDF_PARSERS_PLAN.md`). German wording added to `core/locale/de`.
