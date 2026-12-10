# Decision log

Each entry: date, decision, why, what changed. Newest at the bottom.

## 2026-10-29 — direction of the rework

1. **Keep Django; do not add a FastAPI service.**
   - *Why:* a second framework would duplicate authentication, configuration and deployment for a domain that
     does not need independent scaling. Django already gives the ORM, admin and migrations the project uses.
   - *Changed:* the AI coach will live in an `agent/` app inside the same project.

2. **Adopt Django Ninja for the API.**
   - *Why:* typed Pydantic schemas (already used here), automatic OpenAPI, async endpoints, without leaving Django.
   - *Changed:* nothing yet; the hand-written JSON views are replaced in a later pull request.

3. **The coach is a cascade: deterministic engine first, LLM second.**
   - *Why:* load calculation and progression must be exact and testable; a model is good at explaining and at
     judgement calls (conflicting signals, injuries, plateaus). Calling it only where the engine is unsure
     keeps cost and latency down and makes failure harmless — without an answer the engine's result stands.
   - *Changed:* nothing yet; specified in [`SPEC.md`](SPEC.md).

4. **Deload and plateau advice goes through a state machine with hysteresis.**
   - *Why:* a single bad session must not flip the recommendation back and forth.
   - *Changed:* nothing yet.

5. **Small pull requests, CI as a gate, tests before fixes.**
   - *Why:* the existing suite (~1.4k lines of integration and API tests) is the safety net for refactoring
     authentication and the service layer. Every bug gets a failing test first.
   - *Changed:* GitHub Actions workflow with lint, format check and tests.

6. **Documentation and code comments in English; README and licence are written last.**
   - *Why:* the project is a public portfolio piece, and the README should describe what is actually built.
   - *Changed:* nothing yet. No third-party code is copied into the repository; practices seen in other public
     projects are re-implemented independently.

7. **Repository hygiene fixes found during the audit.**
   - *Why:* `COPY . .` without a `.dockerignore` placed the local `.env` into the image; `pip install .` failed
     on the flat layout; the stylesheet existed only in the git-ignored `staticfiles/`, so a fresh clone had no
     styles.
   - *Changed:* `.dockerignore`; `[tool.setuptools] py-modules = []`; `static/css/base.css` is tracked.

## 2026-11-05 — uv and typed settings

8. **Manage dependencies with uv and a committed `uv.lock`; read configuration through `pydantic-settings`.**
   - *Why:* `pip install .` resolved fresh versions on every build, so CI and the image could differ from a
     developer's machine. `os.getenv` returned raw strings (`DEBUG=False` was truthy) and silently returned
     `None` for a missing `SECRET_KEY`.
   - *Changed:* `config/env.py` declares every variable with a type and fails at start-up when a required one
     is missing; `python-dotenv` is replaced by the `.env` support of `pydantic-settings`. Test dependencies
     moved to a `dev` dependency group. The Docker image installs from the lock file into `/opt/venv`, outside
     the directory docker-compose bind-mounts. CI runs `uv sync --locked`, so a stale lock file fails the build.
     Minimum Python is now 3.13, matching the image and CI.

## 2026-11-10 — Django auth and catalog permissions

9. **Use `django.contrib.auth` (`authenticate`, `login`, `request.user`, `login_required`) instead of a hand-rolled
   `session["user_id"]`.**
   - *Why:* the hand-rolled version ignored `is_active`, did not invalidate sessions on password change, did not
     use the configured password validators and duplicated the login check in about twenty views.
   - *Changed:* logout is POST-only (a GET could log a user out from an image tag); password change calls
     `update_session_auth_hash`; JSON endpoints answer 401 through `ApiLoginRequiredMixin` while HTML views
     redirect to the login page. `?next=` is honoured only for same-host URLs. Emails are unique and looked up
     case-insensitively (`UniqueConstraint(Lower("email"))`, `get_by_natural_key` with `iexact`), because rows
     created before normalisation kept the capitals of their domain.

10. **`Exercise.owner` (nullable FK): `null` is a system exercise, otherwise a private one. Staff (`is_staff`)
    manage system exercises; users manage only their own.**
    - *Why:* the shared catalog was writable by any logged-in user. A separate model for private exercises
      would have duplicated every query and serializer.
    - *Rules:* users see system exercises plus their own (`Exercise.objects.visible_to`). An exercise that is
      invisible to the user is a 404, one that is visible but not theirs to change is a 403. Exercises created
      by staff are always system exercises. Plans accept only visible exercises; sets of a plan and sessions
      can be touched only through the plan's creator.
    - *Migration:* every exercise that existed before `0004_exercise_owner` becomes a system exercise
      (`owner = NULL`).
    - *Deleting:* `ExerciseSet.exercise` is `PROTECT`. An exercise that is part of a plan cannot be deleted (HTML
      shows "used in N plans", the API answers 409) instead of silently disappearing from every user's plans;
      per-set history in PR 3 depends on that.
    - *Privacy:* the exercise detail page lists only the viewer's own plans.

## 2026-11-11 — agent-first working rules

11. **Work by slices with a spec, an invariants list, a read-only reviewer and rules enforced by tests, as in `helpdesk-ai-drafts`.**
    - *Why:* the repository is a portfolio piece that must show how it was built; rules that a test enforces do not depend on anyone remembering them.
    - *Changed:* `CLAUDE.md`; `.claude/` with the `reviewer` subagent, a read-only Bash hook and the skills `spec-slice`, `invariants-check`, `report`; SPEC gets Invariants (I1-I9) and Slices (S0-S8); `tests/test_no_comments.py`, `tests/test_repositories_hold_no_logic.py` and `tests/test_reviewer_readonly_hook.py`.
    - *Differences from helpdesk:* commits carried no `Co-Authored-By` trailer until 2026-11-27; since then they end with the agent's trailer so GitHub shows who co-authored them, and pull request descriptions still carry none. The agent stages by explicit path and commits locally, as in helpdesk; the owner pushes.

12. **The no-comments guard skips `migrations/`.**
    - *Why:* Django generates migration files with header comments on every `makemigrations`; stripping them by hand is churn that the next generated migration undoes.
    - *Where the reasons went:* `env_ignore_empty=True` makes an empty variable count as unset, because docker-compose passes `DEBUG: ${DEBUG}`, an empty string when the variable is unset, and `DEBUG` stays a real `bool`; list settings use `NoDecode` because the value is a plain comma-separated string, not JSON; emails are matched case-insensitively because rows created before normalisation kept the capitals of their domain (decision 9).

13. **Subagents run on the strongest model (Opus 5.5).**
    - *Why:* a review or research subagent starts with a fresh context and is trusted to find what the main session missed; a weaker model there makes the check cheaper but less useful.
    - *Changed:* `model: opus` in `.claude/agents/reviewer.md`; a rule in `CLAUDE.md` for every other subagent.

14. **The reviewer's Bash hook is a per-command allowlist of flags, and fails closed.**
    - *Why:* the first version denied a list of dangerous flags, which stuck short options (`-Orm`, `-oout.txt`), abbreviated long options (`--open=`, `--untrack`) and options that write (`--log-file`, `--pastebin`) walked past. The reviewer has no Write tool, so the hook is the only barrier against injected text in the repository.
    - *Changed:* every command has the flags it may take, nothing else; `ruff format` is checked on parsed tokens, not the raw string; `docker compose` is limited to `ps` and `config --quiet|--services|--no-interpolate` because plain `config` prints secrets from `.env`; `pytest` needs `--tb=short|line|no` because a long traceback prints the database DSN with its password; `DB_HOST=localhost` is the one allowed environment prefix; an unreadable call or an exception in the hook blocks instead of passing. In `.claude/settings.json` the agent may `git add` and `git commit -m` (it never pushes), so the deny rules carry the protection: the exact spellings of `git add .`, `-A`, `-f`, `git branch -D`, `git switch -C`, `git commit --amend` and `docker compose down|run|exec`, plus mid-pattern forms such as `git add * -f*` for reordered flags. Whether the installed Claude Code honours `*` in the middle of a rule is not verified; if it does not, `git add -v -f .env` is the known gap, and `.env` is also ignored by git. The hook also rejects `{ } ( ) * ? [ ] !` and a leading `~`, because the shell expands them after the hook has approved the text, and pytest `@file` arguments, which load options from a file. If `python3` is missing the hook exits with 127, which Claude Code does not treat as a block; CI runs the hook tests, so a broken script is caught there.
    - *Also:* `tests/test_no_comments.py` scans every Python file outside `migrations/` and only accepts real tool directives; `tests/test_repositories_hold_no_logic.py` rejects `try` and also finds nested or `repositories/` modules.

## 2026-11-24 — data model for the coach (S1)

15. **Per-set logs, closed muscle and equipment lists, archived exercises.**
    - *Why:* the engine (S3) needs what was actually lifted, not a session duration; a free-text `type` cannot be
      grouped; an exercise used in a plan or a log could never leave the catalog.
    - *Rules:*
      - `SetLog` stores `rpe` from the start because e1RM from reps and weight alone ignores how close to failure
        a set was; adding the column later would cost another migration. RPE accepts any number from 6 to 10,
        `null` when unknown.
      - Muscle and equipment are `TextChoices` on `Exercise`, not tables: the lists are small and closed, so a
        join would add queries without adding data. `type` is kept as it is; mapping free text to muscles would
        have been a lossy guess, so existing rows get `other`.
      - An exercise with logged sets is protected from deletion (409 "archive it instead"). Archiving sets
        `archived_at`; visibility (I6) is unchanged. Archived exercises are hidden from the plan picker and refused
        when added to a plan (409); sets already in a plan, and logging in a session, keep working.
      - `limit_choices_to` on the user foreign keys is removed; it filtered on `User.status`, which is dropped in a separate pull request because it needs a migration in another app (see decision 17).
      - `WorkoutSession.duration_minutes` is unchanged: it is still set to 0 at start and computed at finish.
    - *Migration:* `tracker.0006_set_logs_exercise_metadata_archive`, the only one of the pull request. Existing exercises get `other` and keep their data.
    - *Not in this slice:* HTTP routes for logging sets and for archiving or unarchiving an exercise (S2 adds them
      through Django Ninja, each with its I6 404 and 403 cases); `tracker.service.set_log` and
      `archive_exercise` / `unarchive_exercise` are what those routes will call. Until then the "archive it
      instead" message of a refused delete points at an action only the service layer offers.
    - *Input limits:* `reps` 1 to 1000, `weight_kg` finite and zero or more, `exercise_id` an integer; two
      concurrent logs of the same set number answer 409 instead of failing with a database error.


16. **A token-parsing guard for the main session, and the three known gaps of the reviewer hook closed.**
    - *Why:* the deny rules in `.claude/settings.json` match spellings, so `git add -vf ./.env`, `git commit --amen` and `git switch --discard` walked past them. The reviewer hook let `ruff format . # --check` run as a real format (the shell drops the comment, the hook saw the flag), and `git diff /dev/null .env` or `git blame --contents .env` printed the secrets file.
    - *Changed:* `.claude/hooks/main_session_guard.py` splits a command into simple commands, strips wrappers (`env`, `sudo`, `bash -c`, `xargs`, `$(...)`, backticks) and git's global options, then judges the real subcommand: `push`, `reset`, `rebase`, `clean` and aliases are blocked; `git add` accepts only plain file paths (no directories, globs, pathspec magic, `..`) and none of `-A -u -f -p -i -e` or their abbreviated long forms; `git commit` refuses `--amend`, `-a` and `--no-verify` in any spelling; `-f`, `--force*`, `--discard-changes` are refused for `branch`, `switch` and `checkout` including abbreviations; `docker compose down|run|exec|rm|kill` and volume or system commands are refused; any argument that names a `.env*` file other than `.env.example` is refused. `git push` moves from `ask` to `deny` in `settings.json`, matching `CLAUDE.md`. The reviewer hook now rejects `#`, absolute paths, `..` components, `--contents` and any `.env*` argument. Both hooks have a test file with the known bypasses.
    - *Nature of the guard:* a best-effort denylist that reads the command text. It is not a sandbox and does not claim that every spelling is caught; whatever it misses falls to Claude Code's permission prompt (`settings.json` sets no `defaultMode`). It was reviewed twice by the `reviewer` subagent; each round found spellings the previous one missed, which is why the list below is stated as classes, not as a promise.
    - *Closed (each has a test in `tests/test_main_session_guard.py`):* abbreviated and clustered options (`--amen`, `-vf`, `-mm --amend`); pathspecs on `git commit`; synonyms and wrappers (`git stage`, `env`, `sudo`, `exec`, `command`, `time`, `noglob`, shell keywords, `function`, `eval`, `source`, `bash -c`, `xargs` and `find -exec` with a literal `git`, `docker` or shell); redirects, `2>&1` and line continuations no longer hide or fake a subcommand; text fed into a shell (`| sh`, `| /bin/sh`, `<<<`, `<(...)`); aliases and rebase through `-c`, `--config-env`, `GIT_CONFIG_*` (prefix or `export`) and `git config`; `.env` spelled with a glob, braces, `$'...'` or other capitals; the `docker-compose` binary.
    - *Heredocs:* the body of a heredoc with a quoted delimiter runs nothing, so it is skipped (writing documents with `cat <<'EOF'` is routine). A `<<` inside quotes, after `#`, after a backslash or inside `$(( ))` is not a heredoc. A body fed to `bash`, `sh`, `eval` or `source` is parsed as commands. A body with an unquoted delimiter is scanned for `$(...)`. An unterminated heredoc or a delimiter the guard cannot read (`<<'E'OF`) is blocked. A body fed to `python` is not analysed.
    - *Still open:* a shell that expands a variable or command into a flag or program (`git add $FLAG`, `$(echo git) push`) is not seen, because the guard reads text, not the shell's result; an unparsable `$(...)` is blocked only when a line starts a `git` or `docker` command; `bash script.sh` and `python -c` run code the guard cannot read; `git add` judges a directory by the working directory and `-C`, not by a `cd` earlier in the same command; backticks or `$(` inside single quotes, such as a commit message that quotes a command, are still scanned and can block it (put such text in a quoted heredoc); a runner that starts a shell with an indirect name is not followed. `CLAUDE.md`'s "unless the owner asks" for `git rebase` needs the owner to edit the hook, because the guard blocks it unconditionally and `.claude/settings.json` denies it (decision 17). The hook needs `python3`; if it is missing Claude Code does not treat exit 127 as a block (CI runs the hook tests, so a broken script is caught there).

17. **A plan with sessions cannot be deleted (`WorkoutSession.plan` is `RESTRICT`).**
    - *Why:* `CASCADE` removed every session of the plan and, through them, every `SetLog`; the engine (S3) reads that history, so deleting an outdated plan silently destroyed it. Same reasoning as `ExerciseSet.exercise` and `SetLog.exercise` (decision 10, 15). The owner approved the option on 2026-11-27.
    - *Changed:* the `RESTRICT` change (on `WorkoutSession.plan` and `SetLog.exercise`) is part of `tracker.0006_set_logs_exercise_metadata_archive`, because a pull request carries exactly one migration; `tracker.service.workout_plan.delete_workout_plan` answers 409 "Workout plan has logged sessions" and the HTML view redirects to the plan with that message. Deleting a user still removes their plans and sessions together.
    - *Also:* `Bash(git rebase:*)` moved from `ask` to `deny` in `.claude/settings.json`, matching the main-session guard; a rebase is done by the owner.
    - *Not in this slice:* archiving a plan; the message does not offer it yet, and S2 decides whether plans get `archived_at` like exercises.
    - *Migrations rule:* from 2026-11-27 a pull request carries exactly one migration. Removing `User.status` needs a migration in `authentication`, so it left the S1 pull request and is done in `chore/drop-user-status` (owner decision, 2026-11-27); `is_staff` becomes the only admin marker there.
    - *Why `RESTRICT`, not `PROTECT`:* the reviewer found that `PROTECT` also refuses a user's own deletion, because the user's plans, sessions and sets are deleted by the same cascade and Django raises as soon as it meets a `PROTECT` row. `RESTRICT` refuses only a delete that reaches the row from outside the cascade (a plan, or an exercise, on its own) and lets the cascade from the user through. Tests: `tests/integration/tracker/test_user_deletion.py`. `ExerciseSet.exercise` (decision 10) stays `PROTECT`; that case was not touched here.

## 2026-11-30 — dropping `User.status` (S1b)

18. **`User.status` is removed; `is_staff` is the only admin marker.**
    - *Why:* `status` (`ADMIN` or `CUSTOMER`) was a second source of truth next to `is_staff`, and nothing read it for access decisions; two markers can disagree. It was split from S1 because a pull request carries one migration and this one belongs to `authentication` (decision 17).
    - *Changed:* `authentication.0006_remove_user_status`; the field, its choices, the admin columns and filter, the profile page card and the factory default are gone. Existing values are dropped with the column.
    - *Test:* `tests/integration/authentication/test_no_user_status.py`.

## 2026-12-02 — Django Ninja API and SSE (S2)

19. **S2 is one pull request: `django-ninja` and `uvicorn` are added, the JSON API lives at `/api/v1/`, one SSE route streams set logs.**
    - *Why:* decision 2 already adopts Django Ninja; the owner chose one pull request for the whole slice (2026-12-02) instead of splitting it, and chose live set logs as the SSE content and a clean replacement of the old URLs.
    - *Dependencies:* `django-ninja` (typed routes, OpenAPI, Pydantic 2 schemas, already the stack's validation library) and `uvicorn` (an ASGI server; SSE needs a streaming response, which WSGI under gunicorn does not deliver). The container runs `uvicorn config.asgi:application` instead of `gunicorn config.wsgi:application`; nothing else referenced `gunicorn`, so it is removed from the dependencies.
    - *URL scheme:* `/api/v1/` through one `NinjaAPI` in `api/`; the hand-written `/api/exercises/...` views and the `PATCH` and `DELETE` JSON branches on the session views are removed, not aliased. The HTML views keep their URLs.
    - *Auth:* session authentication (`django.contrib.auth`), a Ninja auth callable that answers 401 JSON (I7); no tokens.
    - *Errors:* `ServiceError` is mapped to HTTP in one handler of the `NinjaAPI`; I6 holds per route (invisible is 404, visible but not yours is 403).
    - *Routes:* exercises (list, create, detail, put, patch, delete, archive, unarchive), sessions (complete, delete, list set logs, log a set), SSE `GET /api/v1/sessions/{id}/events` for the user's own session.
    - *Not in this slice:* weight JSON routes (weight entries have no JSON endpoint today and no consumer); token authentication.
    - *Contract changes:* request bodies are typed Pydantic schemas with every field optional, so a missing or null field is still answered by the service with 400 and its message; a body that fails validation (wrong type, bad JSON) is mapped to 400 by one handler, not Ninja's default 422, which keeps the status codes the old endpoints had. `ServiceError` is mapped in one handler and its message is returned as `detail`. Exercise responses now carry the full `ExerciseSchema` (muscle, equipment, `archived_at`), a superset of the old list rows. Changing a session's status moves into `WorkoutSessionService.change_status` so the route holds no logic.
    - *SSE:* `open_set_log_stream` (service) checks the session belongs to the user (404 before the stream starts), then polls for new `SetLog` rows by id and ends with an `end` event once the session is no longer active. The sleep and the poll interval are injected, so tests run without waiting. Polling is a deliberate first version; a push channel is not worth a new dependency for one route.
    - *Auth on SSE:* an async auth callable reads `request.auser()`, because the session user is lazy and a sync lookup in an async route raises.
    - *Tests:* `tests/api/` (routes, I6 and I7 cases per route, OpenAPI paths, the old URLs gone, the stream).
    - *After review:* `SetLogIn` is strict, so `"8"`, `true` and `1.0` are refused with 400 as the S1 input limits require. CSRF is enforced by Ninja's session auth on writes (`tests/api/test_csrf_api.py`); an anonymous write without a token therefore answers 403 before 401, as Django's own middleware did for the old endpoints, and 401 holds for reads and for writes that carry a token. The SSE stream ends after 300 polls (about five minutes at the default interval) with `event: end` and `{"reason":"limit"}`, so an idle stream cannot hold a database connection and a thread for ever; the route honours `Last-Event-ID`, so a client that reconnects receives only newer sets. Whether plans get `archived_at` (decision 17) is left to a later slice. `list_exercises` still queries `Exercise.objects` in the service like the rest of that file; a repository for exercises is left to the slice that moves the remaining uses.
    - *After the GitHub review:* services are plain classes; abstract interfaces (`ABC` plus an implementation) belong to the repositories only, so `WorkoutSessionService` and `WeightTrackerService` lost their `ABC` and `Impl` pairs, and `tests/test_services_are_concrete.py` fails if one comes back. The exercise list query moved into `tracker/repository/exercise.py` (four methods, so the service picks the filter and the repository holds no `if`). `open_set_log_stream` is split into `parse_last_event_id`, `set_log_event`, `end_event` and the `SetLogStream` class. Still open, listed in SPEC: other `objects.` calls in services (for example `WorkoutPlan.objects` in `start_session`).

## 2026-12-10 — personal, evidence-based coach (S3, S3b, S3c)

20. **The coach is personal and cites a curated evidence base; two slices are added before the model arrives.**
    - *Why:* the owner wants an app that knows the athlete and the science of training, tracks progress and advises on that basis (owner decision, 2026-12-10), not a plain logger. A model asked for studies invents them, so the sources must exist before the model is allowed to cite anything.
    - *Evidence base:* JSON files in `agent/evidence/`, loaded and validated by Pydantic (no new dependency; YAML would need one). An entry has an id, a claim, a source (title, authors, year, DOI or PubMed link), the type of evidence (meta-analysis, trial, review, expert consensus) and a note on limits. The owner approves every entry; an entry is never written from memory, only from a source that was opened and read.
    - *Use:* each engine rule (S3) names the entry it rests on. From S5 the guardrails reject a model answer that cites an id missing from the base (I3 counts it as invalid).
    - *Profile (S3b):* goal (strength, muscle, general), experience (beginner, intermediate, advanced), days per week, equipment, age band, exercise restrictions. Body weight stays in the weight tracker. An injury is a restriction on an exercise, never a diagnosis.
    - *Privacy:* the service knows the profile, the model sees only an anonymised description of it (I4); the age is an age band, not a birth date.
    - *Order:* S3 engine, S3b profile, S3c evidence base, then S4 and S5 with the model. S3b needs one migration, in its own pull request.
    - *Not decided here:* the engine formulas and thresholds (e1RM formula, plateau window, deload rule); they are a separate "Decision needed" at the start of S3, each with its evidence entry.
