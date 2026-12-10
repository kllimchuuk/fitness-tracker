# Specification

Source of truth for architecture. A change to anything in "Fixed decisions" is a decision and goes into
[`DECISIONS.md`](DECISIONS.md), not just into code.

Version: 2026-12-10.

## Goal

A backend that lets a person plan workouts, log what they actually did, and track body weight; and, on top of
that data, an AI coach that proposes and adapts training plans.

The coach has one job: given a user's history and goal, answer "what should I do next, and why". Numbers
(estimated 1RM, next load, volume) come from deterministic code. The language model decides and explains only
where the numbers are not enough.

The coach is personal and evidence-based. It knows the athlete's profile (goal, experience, schedule, equipment,
body weight, exercise restrictions) and full training history, and every piece of advice cites a reviewed entry of
the evidence base (DECISIONS 20). It never cites a source that is not in that base.

## Users

A single kind of end user: a person who trains and wants a plan that follows their real results. Staff users
(`is_staff`) maintain the shared exercise catalog.

## Fixed decisions

| Question | Decision |
| --- | --- |
| Web framework | Django only. No second framework or service in this repository |
| API | Django Ninja (typed, OpenAPI) replaces the hand-written `JsonResponse` endpoints |
| Streaming | An async Django view with server-sent events, served under ASGI |
| Training logic | Deterministic engine in plain Python (no ORM inside), unit-tested on its own |
| LLM role | A second opinion called only when the engine is uncertain (cascade); never on the request's critical path without a fallback |
| LLM contract | Strict JSON validated by Pydantic; one retry with the error message; invalid or missing answers are counted, never silently replaced |
| Reproducibility | Every LLM answer is cached by a hash of prompt version, model, provider and input; prompts are versioned files |
| Evidence | Advice cites entries of a curated evidence base kept in the repository as JSON files validated by Pydantic; the owner approves every entry; the model may cite only entries that exist |
| Secrets | Only in `.env` (or the host's secret store); never in the repository or in an image |
| Changes | Small pull requests from `main`, CI must pass |

## Scope

In scope: exercise catalog, workout plans, workout sessions with per-set logs, weight tracking, authentication,
the athlete profile, the evidence base, the training engine, the AI coach, a JSON API, an MCP server, background
reports.

## What the system deliberately does not do

- It is not medical advice. It does not diagnose, treat injuries or recommend supplements or medication. An
  injury is stored only as a restriction (an exercise that must stay out of plans), never as a medical record.
- No personal identifiers (email, name) are sent to a language model. The model sees an anonymised training
  description only.
- It does not let the model write to the database unconfirmed: proposed plan changes are validated and
  applied only after the user accepts them.
- No wearable or third-party fitness account integrations.
- No payments, no social features.

## Current state and known gaps

Written honestly so that each item can be closed by a pull request and then removed from this list.

- The repository layer is a thin wrapper, views and services still call `objects.` directly in places (about 20 uses), and the services mix function and class styles.

## Data model (S1)

- `SetLog`: one row per performed set of a session: `session`, `exercise` (`RESTRICT`), `set_number` (unique per
  session and exercise), `reps` (at least 1), `weight_kg` (zero or more), `rpe` (optional, 6 to 10), `logged_at`.
  The database enforces the ranges with check constraints. Sets are logged only in the user's own active session.
- `WorkoutSession.plan` is `RESTRICT`: a plan that has sessions cannot be deleted (HTML redirects to the plan with
  "Workout plan has logged sessions"), so the set history the engine reads is never lost with a plan.
- `Exercise.primary_muscle` and `Exercise.equipment` are closed choice lists with `other` as the default;
  `Exercise.type` stays a free-text category.
- `Exercise.archived_at` (nullable): an archived exercise stays visible and loggable, but cannot be added to a plan.

## Target architecture

```
Django project
├── authentication/   users, login
├── tracker/          catalog, plans, sessions, weight  (views → service → repository, Pydantic schemas)
├── api/              Django Ninja routers (typed, OpenAPI)
└── agent/
    ├── schemas.py    frozen Pydantic contracts with a schema version
    ├── engine/       deterministic training logic (e1RM, progression, plateau / deload state machine)
    ├── evidence/     reviewed JSON entries (claim, source, strength of evidence) and their Pydantic loader
    ├── llm/          provider client, rate limiting, response cache, versioned prompts
    ├── cascade.py    when the engine asks the model
    ├── guardrails.py validators every proposed plan must pass
    └── evals/        reproducible evaluation: fixed splits, thresholds chosen on validation only
```

## Invariants

Each one has an acceptance test; a change that touches one keeps its test green. Checklist for reviews: `.claude/skills/invariants-check`.

| ID | Invariant | Acceptance test |
| --- | --- | --- |
| I1 | The engine in `agent/engine/` is plain Python: no ORM, network, clock or randomness | Engine unit tests run with no database; an import check forbids `django` and HTTP clients there |
| I2 | A model call has a timeout and a fallback; without an answer the engine's result stands | A fake client that times out and one that raises both yield the engine's recommendation |
| I3 | The answer is strict JSON validated by Pydantic; one retry carries the error; invalid answers are counted | A fake returning bad JSON twice leaves the counter at 1 failure and no state change |
| I4 | No email, name or user id appears in a prompt, a log line or the cache | A built prompt for a seeded user contains none of the user's identifiers |
| I5 | A plan change is applied only after the guardrails pass and the user accepts it | A proposal never changes `ExerciseSet` until the accept call |
| I6 | System plus own exercises are visible; invisible is 404, visible but not yours is 403 | Existing `test_exercise_permissions.py` plus one case per new route |
| I7 | Authentication is `django.contrib.auth`; JSON answers 401 (an anonymous write without a CSRF token answers 403 first, DECISIONS 19), HTML redirects; logout is POST-only | Existing login tests |
| I8 | The cache key hashes prompt version, model, provider and input | Changing any one of them misses the cache |
| I9 | Secrets only in `.env` | `config/env.py` fails at start-up when a required one is missing |

## Slices

One branch and one pull request per slice, merged with a merge commit.

| Slice | Content | Status |
| --- | --- | --- |
| S0 | CI, hygiene, uv and typed settings, Django auth, exercise ownership, agent configuration (`CLAUDE.md`, `.claude/`) | done |
| S1 | Data model: per-set results, muscle groups and equipment, archived exercises | done |
| S1b | Drop `User.status` (`is_staff` stays the only admin marker); one `authentication` migration | done |
| S2 | Django Ninja API with OpenAPI (`/api/v1/`), SSE view of a session's set logs | done |
| S3 | Training engine: e1RM, double progression, plateau and deload state machine; every rule names an evidence entry | planned |
| S3b | Athlete profile: goal, experience, days per week, equipment, age band, exercise restrictions (body weight already exists) | planned |
| S3c | Evidence base: entry format, validation, first 15 to 20 owner-approved entries | planned |
| S4 | LLM client: rate limit, response cache, versioned prompts, fakes | planned |
| S5 | Cascade and guardrails | planned |
| S6 | Evaluation: frozen split, bootstrap confidence intervals, cost report | planned |
| S7 | MCP server, weekly report task, CSV import | planned |
| S8 | README, licence (MIT), final review | planned |

## Quality bar

- CI runs lint, format check and the full test suite on every pull request.
- Tests never touch the network; HTTP, clock and sleep are injected into the LLM client and replaced by fakes.
- The agent ships with an evaluation report that states results and costs, including the unfavourable ones.
