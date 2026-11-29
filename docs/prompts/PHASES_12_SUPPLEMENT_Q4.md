# PHASES_12_SUPPLEMENT_Q4.md: answer to Phase 35 question 4 (how `taxtool_rehearsal` is created and dropped)

Save this file as `docs/prompts/PHASES_12_SUPPLEMENT_Q4.md`. It **supplements** `PHASES_12.md`; it does not replace it, and `PHASES_12.md` is not edited. It answers one open question: Phase 35, question 4, which was asked again in Phase 37 ("how was `partsdb_rehearsal` created and dropped?"). With this answer, the question no longer blocks Phase 39. `CLAUDE.md` and every standing rule of `PHASES_12.md` still apply in full. This file contains no secrets, no addresses and no user names other than the service user `homeapps`.

How to use: in the current Phase 37 session (or at the start of the Phase 39 session) say: "Read `docs/prompts/PHASES_12_SUPPLEMENT_Q4.md`. It answers Phase 35 question 4. Record the answer as it says, then continue with the phase you are in."

## 1. What parts-db actually did (the evidence)

Source: the Parts-DB Claude Code session for Phase PD4 on 2026-11-08 (session `ecedfc41-3ea6-4d89-8c8d-886cef3e6a97`), including the owner's terminal output pasted into it. Parts-DB's ADR 0003 names `partsdb_rehearsal` but does not record these commands; this section is the record.

- **Who and how.** The app's role has no `CREATEDB`, so the PD4 session stopped and asked the owner. The owner created the database by hand, from the Mac, as `homeapps`, using the platform superuser inside the `postgres` container (`podman exec … psql -U postgres`; the superuser connects through the container's local socket, so no password is typed or shown). There is **no** `make` target for this in `cornil-gateway` (the owner first tried `make partsdb_rehearsal`: "No rule to make target").
- **Create command, exactly as run:**

  ```
  ssh homeapps@cornil.fritz.box 'podman exec postgres psql -U postgres -d postgres -X -v ON_ERROR_STOP=1 -c "CREATE DATABASE partsdb_rehearsal OWNER partsdb" -c "REVOKE ALL ON DATABASE partsdb_rehearsal FROM PUBLIC"'
  ```

  Output: `CREATE DATABASE`, `REVOKE`. A listing query then showed `partsdb` and `partsdb_rehearsal`, both owned by `partsdb`.
- **Use.** The app session ran its usual one-off `podman run` as role `partsdb` with `DJANGO_DB_NAME=partsdb_rehearsal` (network `db`, password from the Podman secret): `migrate`, export piped into `loaddata`, sequence reset, `data_fingerprint`. The first attempt (plain `dumpdata`) failed on the hashes. The second attempt (`dump_exact`) was loaded **into the same, already filled database**, and passed.
- **Drop.** The owner dropped `partsdb_rehearsal` about 30 minutes after creating it, after the real cutover and the owner's checks, and reported "I have dropped the partsdb_rehearsal". **The drop command was not recorded, and no listing afterwards proved it was gone.**
- **Lifetime.** Created 13:17 and dropped about 13:49 on the same day, so it never existed when the nightly `pg-dump` ran.

## 2. Was it safe? (assessment)

The method is sound. It uses the platform's own access path (`pg-lib.sh` does the same `podman exec … psql -U postgres`), the database is owned by the app's role, and `REVOKE ALL … FROM PUBLIC` matches what `make pg-create-app` does for real app databases. Copy it, with these four gaps closed for the tax data:

1. **Record and verify the drop.** Use the exact command below, with a listing before and after.
2. **Never reload into a used rehearsal database.** If any rehearsal step has to be repeated, drop `taxtool_rehearsal` and create it again empty first. Every attempt starts from 0 tables.
3. **Keep it out of the nightly dump.** `cornil-gateway`'s `pg-dump.sh` dumps **every** database except `postgres`, templates, `drill_*`, `*_old_*` and `*_restoring_*`. If `taxtool_rehearsal` still existed when the nightly dump ran, a full copy of the financial data would land in `/u01/data/backups/postgres/taxtool_rehearsal/`, be kept 14 days and 12 months, and go to the NAS through restic, all outside this plan. So create and drop it **inside one maintenance window, well before the next `pg-dump.timer` run**. If it is ever left overnight, stop and tell the owner. Removing such a dump folder is the owner's decision, made in a `cornil-gateway` session.
4. **Match the platform's create statement.** Add `ENCODING 'UTF8'`, as `pg-create-app.yml` does.

## 3. The answer to question 4 (record this)

The owner runs the platform-side commands below by hand as **[OWNER]** steps. The app session gives them, waits, and never runs them itself. The database is named exactly `taxtool_rehearsal` and owned by `taxtool`. It is created just before the Phase 39 rehearsal and dropped right after it, before the cutover, in the same window. It is the only database this plan may drop.

Each command is run on the Mac and reaches the server over SSH as `homeapps`. `podman exec -i postgres psql -U postgres` runs the PostgreSQL client inside the `postgres` container as the superuser. The SQL is fed in on standard input, so no nested quoting is needed.

**0. Pre-check (read-only).** Lists every rehearsal database and the dump folders.

```
ssh homeapps@cornil.fritz.box 'podman exec -i postgres psql -U postgres -d postgres -X -At' <<'SQL'
select datname, pg_get_userbyid(datdba) from pg_database where datname like '%rehearsal%' order by 1;
SQL
ssh homeapps@cornil.fritz.box 'ls /u01/data/backups/postgres/; systemctl --user list-timers pg-dump.timer --no-pager'
```

- **Normal:** the first command prints nothing. The folder list shows only `partsdb` and `taxtool`. The timer line shows the next nightly dump time; the whole rehearsal must finish before it.
- **If `partsdb_rehearsal` is listed:** the parts-db drop did not happen. That is not this app's database, so the session reports it, and the owner drops it with step 3 below, changing the name.

**1. Create** (Phase 39 step 2, just before the rehearsal):

```
ssh homeapps@cornil.fritz.box 'podman exec -i postgres psql -U postgres -d postgres -X -v ON_ERROR_STOP=1' <<'SQL'
CREATE DATABASE taxtool_rehearsal OWNER taxtool ENCODING 'UTF8';
REVOKE ALL ON DATABASE taxtool_rehearsal FROM PUBLIC;
SQL
```

- **Normal output:** `CREATE DATABASE`, then `REVOKE`. Then run the step 0 listing: it must show `taxtool_rehearsal|taxtool`.
- **If it fails:** `already exists` means a leftover from an earlier attempt. Drop it with step 3, then create it again. Any other error: stop and report.

**2. Use.** The app session connects as role `taxtool` with `DJANGO_DB_NAME=taxtool_rehearsal`, with the same one-off run flags as Phase 38 (network `db`, secret `taxtool-db-password`). It first shows that the database has 0 tables, then runs the Phase 39 step 2 checks. It never connects to `taxtool` during the rehearsal.

**3. Drop** (right after the rehearsal checks, with the owner's go, before the cutover). First make sure none of the app's one-off containers is still running (`podman ps` as `homeapps`). Then:

```
ssh homeapps@cornil.fritz.box 'podman exec -i postgres psql -U postgres -d postgres -X -v ON_ERROR_STOP=1' <<'SQL'
DROP DATABASE taxtool_rehearsal;
SQL
```

- **Normal output:** `DROP DATABASE`.
- **Before pressing Enter:** read the line. It must say `taxtool_rehearsal`, never `taxtool`.
- **No `IF EXISTS`:** with it, a typo would silently do nothing.
- **No `WITH (FORCE)`:** if PostgreSQL says the database "is being accessed by other users", a one-off container is still running. Wait for it or stop it, then repeat.

**4. Verify the drop** (read-only):

```
ssh homeapps@cornil.fritz.box 'podman exec -i postgres psql -U postgres -d postgres -X -At' <<'SQL'
select datname, pg_get_userbyid(datdba) from pg_database where datname like 'taxtool%' order by 1;
SQL
```

- **Normal:** exactly one line, `taxtool|taxtool`.
- **Anything else:** stop, no cutover.

**Repeat rule:** if the rehearsal fails and is tried again, run 3, 4, 1, 0 again first.

## 4. What the session does with this answer

- **Now (Phase 37):**
  - Record the answer in `docs/u01-postgres-findings.md`, in the question 4 row ("Answered: see `docs/prompts/PHASES_12_SUPPLEMENT_Q4.md`"), and in ADR 0035 as an owner decision, with the date of the owner's confirmation.
  - Nothing changes on the server for this question in Phase 37.
  - In the end-of-phase report, note that Parts-DB ADR 0003 does not record the commands. Do not edit the Parts-DB repo.
- **Phase 39 step 2:**
  - Use sections 3.0 to 3.4 as the **[OWNER]** steps for creating and dropping `taxtool_rehearsal`.
  - In the report, show the listings before creating, after creating and after dropping, plus the create and drop times against the next `pg-dump.timer` run.
  - The other Phase 39 start conditions are unchanged and still have to be met.
- **Unchanged:**
  - No `cornil-gateway` change is needed. The alternative in question 4, a `make pg-scratch-db` target, is not chosen; the owner may still ask for it later in a gateway session.
  - The app role stays `NOCREATEDB`.
  - `taxtool` itself is never dropped or reset by this plan.

Acceptance for this supplement: question 4 recorded as answered in the findings and ADR 0035; Phase 39 step 2 uses these commands; the before, after-create and after-drop listings are shown with real output; the rehearsal database never exists when a nightly dump runs; no other database created or dropped; no secret in any output.
