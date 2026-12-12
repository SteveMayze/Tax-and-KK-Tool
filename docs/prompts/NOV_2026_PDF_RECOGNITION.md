# NOV_2026_PDF_RECOGNITION.md: November 2026 MECU and E*TRADE statements refused

Save this file as `docs/prompts/NOV_2026_PDF_RECOGNITION.md`. This is a fix with one stop point after the investigation. It is not a phase of the PHASES files. Do not edit or overwrite any existing `docs/prompts/*.md` file.

## Symptom (reported by the owner, 2026-12-12)
The owner uploaded the November 2026 statements on the production Imports page (`main` at `aa4a522`). The MECU statement and the E*TRADE client statement both fail with a message that begins "This PDF was not recognised, so nothing was staged." The files are in `local/samples/Nov-Statements/`; copies are also in `local/samples/MECU/` and `local/samples/ETrade/`.

## Findings from a read-only review (2026-12-12; reproduce them, do not take them on trust)
Each file was run through `statement_readers.read_statement` on `main` with the pinned `pypdf==6.21.1`. The October-or-earlier files of the same institution were used as controls. Only structure was recorded.

1. **The files open and are recognised.** Plain and layout extraction both succeed, every recognition marker is present, and exactly one reader claims each file (`mecu_account`, `etrade_client`). The controls still stage. Opening, layout mode, pypdf, the environment and the PostgreSQL cutover are **not** the cause.
2. **MECU (`mecu_account`)** refuses during parsing: `A booking is a type this importer does not read ("# -")`. The November statement contains bookings that earlier statements did not:
   - a two-line entry whose description has **no type word**: it begins with a long reference number, followed by ` - ` and free text, and the continuation line carries **three** amounts (the last is the running balance). It looks like an incoming international transfer, possibly with a foreign-currency figure;
   - single-line entries starting `International Payment From ...` and `International Transfer Fee ...`.
   None of these match `NOT_INCOME`. The first one cannot match by prefix at all. The parser stops at the first of them, so the others were never reached; check the rest of the statement after the fix.
3. **E*TRADE (`etrade_client`)** refuses during parsing: `The activity table has a type this importer does not read ("Funds Transferred")`. This is a new activity type (cash leaving the account); `NOT_IMPORTED` lists only `Bought`, `Sold`, `Journal`.
4. **Both refusals are correct, given the "refuse rather than guess" rule.** What is missing is an owner decision that these bookings are not income. The owner's first impression was that the files were not recognised, and the messages caused that:
   - `pdf_imports.stage_pdf_batch` puts the prefix **"This PDF was not recognised, so nothing was staged."** in front of every refusal, including statements that a reader **did** recognise and then refused. The real reason is buried in the middle of the sentence.
   - When no reader claims a file, the fallback message in `statement_readers.read_statement` still lists only "Australian dividend or distribution advice, Revolut Flexible Cash Funds statement", although eleven readers exist.
   - When layout extraction fails, `read_statement` sets `layout_pages = []` without saying so. That did not happen here, but it would produce the same misleading message.
5. **Side observations (not part of the fix; report on them only):**
   - The error in the owner's screenshot (the "not recognised ... Australian dividend ..." text) matches `Nov-Statements/`. That is a statement from an institution with **no reader** (a UK card or current account), so "not recognised" is right for it. Only the outdated list of types is wrong.
   - `local/samples/MECU/` jumps from statement (September) to (November). The October statement is not in the samples. The continuity warning should report the gap.
   - Locally, two November RVB statements are refused for booking types (`Basislastschrift`, `Echtzeit-Gutschrift`). This is probably because `DJANGO_JOINT_RENTAL_ACCOUNT` is not set locally, so joint-account statements fall through to `rvb_account`. Verify this with the setting configured as in production (from the git-ignored environment, never printed), and report it. Do not change the RVB readers in this task.

## Ground rules (from CLAUDE.md and the PHASES standing rules; all still apply)
1. Read first: `CLAUDE.md`, `docs/imports.md`, ADR 0014, 0015, 0018, 0022, 0033, 0044, and the code `core/services/pdf_imports.py`, `statement_readers.py`, `pdf_text.py`, `mecu_account.py`, `etrade_client.py`, `amounts.py`, `pdf_inventory.py`, `tools/pdf_inventory.py`, with their tests. Check `git status` and `git log` before changing anything.
2. **Privacy (highest priority).** `local/samples/` holds the owner's real statements. You may read them only to learn their structure. Reports, commit messages, docs, ADRs, test names, fixtures and logs must contain **no amounts, names, addresses, account numbers, reference numbers, statement numbers, security names or dates taken from the samples**. Describe structure only: label text of type words, line counts, number of amounts per line, True/False results. Any diagnostic script stays under `local/` (git-ignored) and prints only that, with digits masked and free text replaced by its shape. Never dump page text to the terminal. Before every commit, review the staged files for anything copied from a sample.
3. Never send documents to an external service. No real network in tests. Synthetic test data only (`make_pdf` in the test suite; invented names such as "EXAMPLE CREDIT UNION", "EXAMPLE BROKER", invented reference numbers).
4. **Refuse rather than guess.** Do not weaken recognition or reconciliation. A newly accepted non-income booking must still take part in the running-balance proof (MECU) and in the cash-flow, sweep and summary totals (E*TRADE). If the statement does not reconcile with the booking counted, the statement is refused. Any type that is still unknown keeps refusing the statement.
5. Never invent a classification. Whether a booking is income is the owner's decision (questions below). Until it is answered, implement nothing for that booking.
6. Work on a new branch `fix/nov-2026-statements` from `main`. Make small commits that each match a tested change. Report actual test results, not expected ones.

## Step 1: Verify and ask (no change to tracked code). Then STOP.
1. Reproduce findings 1 to 3 with `python tools/pdf_inventory.py local/samples/Nov-Statements`, the MECU and ETrade folders, and a diagnostic script under `local/`. Say where your results differ from this file.
2. MECU: list **every** booking type in the November statement that the current reader does not handle, not only the first. To do this, collect unknown entries instead of stopping at the first, in the diagnostic only. For each, report: type words (or "no type word: reference + ' - ' + text"), number of lines, number of amounts on its last line, and direction (credit or debit) from the running balance. Check whether `TAIL` reads the three-amount line correctly: which figure ends up as the amount, and does the balance proof still hold? Check whether the reference-only entry is the receiving side of `International Payment From ...` (same date, same amount) or a separate booking.
3. E*TRADE: report where `Funds Transferred` appears (cash-flow table, sweep table, account summary) and whether the totals reconcile if it is treated like `Journal`.
4. Write down the proposed rule for each new type and its corner-case id (continue the M series of `PDF_PARSERS_PLAN_2.md` and the E*TRADE ids of ADR 0018), and the tests you will add. **Stop and wait for "go".**

## Questions for the owner (ask them in your first reply, together with the Step 1 results)
- **Q1 (MECU).** Are the international-transfer bookings (incoming `International Payment From`, the reference-only booking, and the debit `International Transfer Fee`) transfers between your own accounts and a bank fee, and so not income? Default: yes. Treat them as not income: they count in the balance proof and are not staged. A reference-only booking is accepted only when it matches the structure confirmed in Step 1 (for example paired with an `International Payment From` booking of the same date and amount); otherwise it still refuses. Each one adds a notice with the count and type only.
- **Q2 (MECU).** Should an international transfer fee be noted as a possible expense? Default: no. It is noted only as a notice, and rental or other costs remain deferred as the owner decided earlier.
- **Q3 (E*TRADE).** Is `Funds Transferred` money leaving the account (for example to your bank), and so not income? Default: yes. Add it to `NOT_IMPORTED`; it stays in the reconciliation and gives a notice (count only).
- **Q4 (messages).** Change the error messages as follows? Default: yes to all three, each a separate commit with a test.
  - (a) A statement that a reader recognised but refused says "This <reader label> statement was recognised but not imported: <reason>", instead of "not recognised".
  - (b) The no-reader message lists the supported statement types from the registry, not a fixed list. Add a human label to each `Reader` and translate it into German.
  - (c) When layout extraction failed and no reader claimed the file, the message says so instead of hiding it.

## Step 2 (only after "go"): Fix
- Implement the agreed rules. Use synthetic PDFs that copy the new structure: the same label words, the line wrap, three amounts on the continuation line, a reference-only description, and a `Funds Transferred` row in all E*TRADE tables, all with invented figures worked out in the test file. Add one test per new corner-case id, a negative test (the same booking shape with a balance that does not reconcile is still refused), and at least one test through the real chain: PDF bytes, `pdf_text`, reader, `pdf_imports` staging, review, commit. Existing tests stay unchanged and green.
- Through the optional local test over `local/samples/`, the November MECU and E*TRADE files are staged or reported as "nothing to import", and every earlier file gives the same result as before. Hand-checked expected figures go only into the git-ignored `local/samples/expected/`.
- Update `docs/imports.md`, the Imports section of `CLAUDE.md`, the German translation (`makemessages`/`compilemessages`), and add an ADR (next free number) that amends ADR 0018 and 0022. Never delete an old ADR.
- End report: what was done, commits, tests with real results, deviations, open questions, side observations from finding 5, and what was not verified. Deployment is a separate step the owner starts (`make deploy PORT=8890`). Then STOP.

## How to start
Start Claude Code in the repository root with:

```
Read CLAUDE.md and docs/prompts/NOV_2026_PDF_RECOGNITION.md, then the ADRs and code it lists. Create the branch fix/nov-2026-statements. Do Step 1 only: reproduce the findings for the November 2026 MECU and E*TRADE statements in local/samples, list every unhandled booking type, and ask the four owner questions in your first reply together with your results. Then stop and wait for "go". The sample PDFs are private: report structure, type words and True/False results only, never amounts, names, account, reference or statement numbers, or page text.
```
