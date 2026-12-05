# Evolving RIA with OpenSpec for PR Review and Testing

## Context and Goal

Our team has built RIA (Release Integrity Agent), which analyzes outage risk for a submitted pull request and returns one of three merge recommendations: **NO_GO**, **WARNING**, or **GO**. The goal is to extend RIA with independent review and stronger test evidence, not to replace human review or turn a language model's opinion into an unverified merge gate.

Because RIA evaluates changes to an existing codebase, the work is primarily brownfield and delta-oriented. OpenSpec is a promising fit: its living specifications can describe expected current behavior, while change deltas capture what a PR intends to alter. RIA can use these artifacts as review context and trace test evidence to behavior. OpenSpec itself does not review code, execute tests, run CI, or issue reliable merge verdicts; RIA and the repository's existing CI must provide those capabilities.

## Proposed RIA Capabilities

For each PR revision, RIA should:

1. Identify changed files, behavior, dependencies, and affected OpenSpec domains.
2. Compare the PR diff with its OpenSpec change delta and relevant living specifications.
3. Independently review the implementation and outage risks.
4. Find and assess existing tests for the changed behavior before proposing new ones.
5. Add focused adversarial tests when important risks or scenarios are not covered.
6. Execute the applicable test suites and CI build in a reproducible, isolated environment using Testcontainers where containerized dependencies are needed.
7. Diagnose failures and attempt only bounded, auditable self-healing.
8. Re-run affected tests and required CI checks after any test or build fix.
9. Return an evidence-backed NO_GO, WARNING, or GO recommendation with a concise, human-review-friendly PR summary.

## Recommended PR Workflow

```text
PR opened or updated
  -> Pin PR head SHA and collect diff, metadata, CI state, and OpenSpec context
  -> Check that the intended change is represented by a delta or explain the gap
  -> Independent reviewer analyzes code, scenarios, tests, and outage risks
  -> Review existing tests and map them to changed behavior
  -> Propose and add focused tests for uncovered behavior and realistic adversarial cases
  -> Run tests in isolated CI/Testcontainers environment and run the CI build pipeline
  -> Classify failures; attempt bounded, reviewable self-healing if permitted
  -> Re-run checks against the exact final candidate SHA
  -> Publish evidence, limitations, and RIA verdict on the PR
  -> Human reviews the PR and decides whether to merge
```

The verdict must apply to the exact commit SHA tested. If the PR changes after testing, invalidate the prior result and rerun the affected checks. Keep OpenSpec verification separate from executable test results: a structural/spec check may show that scenarios are documented, but only test and build output establishes what actually passed.

### OpenSpec context in a PR

RIA should use:

- The PR description and diff as the authoritative proposed code change
- The relevant OpenSpec delta as the intended behavior change, when available
- Existing living specs as the baseline for behavior that should remain
- Repository tests and CI configuration as the source of executable checks

Do not assume every PR will contain an unarchived OpenSpec change directory. Define a team policy for how RIA locates the delta (for example, PR metadata, a branch convention, or an explicit link). If the delta is absent, stale, or does not describe the diff, report the traceability gap. Whether that gap is WARNING or NO_GO should be a repository policy decision based on risk, not an invented agent assumption.

## Independent Review and Model Separation

Use a reviewer/testing model different from the coding agent's model to reduce shared blind spots. Keep the reviewer in a separate session with a distinct review prompt and the PR diff, relevant specifications, test history, and CI evidence. Use a second provider as an additional independence measure for high-risk changes when practical; model diversity alone does not guarantee correctness.

The review agent should have no merge or approval permission. Test-writing and repair permissions should be scoped to a PR branch or patch, with all changes visible in the diff. The agent should reason from observable behavior and failure evidence rather than accepting the implementation agent's explanation.

## Test Review and Adversarial Augmentation

Before creating tests, RIA should inspect the existing suite and report which tests already cover each changed behavior. It should distinguish coverage from mere proximity: a nearby test does not count unless its assertions exercise the behavior and relevant failure modes.

For uncovered or weakly covered behavior, consider focused tests for:

- Boundary values, malformed input, and invalid state transitions
- Error handling, partial failures, retries, timeouts, and cancellation
- Authentication, authorization, and privilege boundaries
- Concurrency, idempotency, duplicate requests, and ordering
- Persistence, transaction boundaries, and data migration compatibility
- Backward compatibility and unchanged behavior in affected neighboring flows
- Resource exhaustion or security-sensitive misuse where applicable

Adversarial tests should be tied to a concrete scenario or risk, deterministic, and maintainable. Avoid speculative test volume. If expected behavior is ambiguous, RIA should surface a question or uncertainty instead of encoding an arbitrary interpretation as an assertion.

Map OpenSpec scenarios, tests, and results in a compact traceability table:

| Scenario / behavior | Risk | Existing or added test | Test level | Result |
| --- | --- | --- | --- | --- |
| REQ-001-S1: Reject expired credentials | Security | `tests/auth/test_token.py::test_expired_token` | Unit | PASS |
| REQ-001-S2: Refresh credentials at most once | Duplicate side effect | `tests/auth/test_refresh.py::test_single_refresh_retry` | Integration | ADDED / PASS |
| REQ-002-S1: Preserve stored profile fields | Regression | `tests/profile/test_update.py::test_preserves_profile_fields` | Integration | PASS |
| REQ-002-S2: Reject oversized payload | Availability | `tests/profile/test_payload.py::test_rejects_oversized_payload` | Unit | FAIL |

Use stable test identifiers or runner node IDs where possible. Record uncovered scenarios explicitly rather than implying full coverage.

## Containerized Test and CI Execution

Run the applicable tests and CI build in a reproducible, isolated environment. Use Testcontainers for integration dependencies such as databases, queues, and caches when supported by the repository. Unit tests should remain fast and isolated; they may run in the same containerized CI job without needing to start a dependency container for each test.

RIA should:

- Use the repository's documented test and build commands rather than inventing commands
- Pin the PR head SHA, dependency versions, container images, and relevant configuration
- Avoid connecting to production services or using production data
- Capture command, exit code, duration, test counts, skipped tests, and concise failure output
- Preserve artifacts such as test reports, build logs, and container diagnostics
- Separate infrastructure failures from product/test failures
- Report checks that could not run, and why

The CI build pipeline remains the authoritative source for required repository checks. RIA may trigger or observe CI according to existing permissions, but its summary must not claim a check passed unless it has the corresponding result for the tested SHA.

## Bounded Self-Healing

Self-healing should improve the candidate PR without hiding a product defect or turning a failed check into a success-shaped result. Treat each proposed repair as a new, reviewable change and rerun the relevant checks on the resulting SHA.

RIA may propose narrow repairs such as:

- Correcting a test fixture that demonstrably contradicts the specification
- Replacing a flaky sleep with deterministic synchronization
- Updating a test locator after a verified interface change
- Fixing a test harness or CI configuration issue with clear evidence

RIA must not:

- Remove scenarios, weaken assertions, or change expected behavior merely to make tests pass
- Add broad retries that conceal flaky or failing behavior
- Regenerate snapshots or fixtures without presenting the diff and rationale
- Classify a product failure as an infrastructure failure without evidence
- Modify production code silently under the guise of healing tests
- Push directly to a protected branch or merge its own changes

If a test exposes a product defect, RIA should preserve the failing test and evidence. It may propose a product fix in a distinct, clearly labeled patch or follow-up PR if team policy allows, but the original failure must remain visible and the final candidate must be re-reviewed and retested. A human must approve healing changes before merge.

| Failure class | RIA action | Evidence / control |
| --- | --- | --- |
| Product behavior defect | Preserve failure; report or propose a separate fix | Failing assertion, logs, scenario mapping |
| Test assertion defect | Propose an intent-preserving correction | Specification and before/after diff; human review |
| Flaky test | Diagnose and replace nondeterministic synchronization | Repeated-run evidence |
| Stale fixture or locator | Propose a narrowly scoped update | Observable interface change and fixture diff |
| Container or infrastructure failure | Retry only under bounded policy; classify separately | Container/CI diagnostics and retry history |
| CI configuration defect | Propose a visible configuration patch | Reproduction and exact changed check |

## RIA Verdict and Evidence

Use consistent definitions. The following is a starting point; final thresholds and whether a condition blocks merging should be encoded in team policy:

- **NO_GO** — A required check fails, a reproducible high-impact defect or unacceptable outage risk is found, or a required policy gate is unmet.
- **WARNING** — No confirmed blocking defect is established, but material risk remains, important evidence is unavailable, or a human decision is needed.
- **GO** — Required checks passed for the exact candidate SHA, no blocking issue was found within the stated review scope, and evidence is sufficient under repository policy.

GO is not a guarantee of correctness. RIA must state review scope, limitations, unrun checks, and unresolved assumptions. The verdict should be derived from structured findings and check results, not generated as free-form model prose. A model's confidence score alone must never determine the outcome.

## Human-Review-Friendly PR Summary

Keep the top-level result concise and link to detailed artifacts:

```markdown
## RIA Release Integrity Review

**Verdict:** WARNING
**Tested SHA:** `<commit-sha>`
**Risk:** Medium
**Scope:** PR diff, OpenSpec delta `changes/<change-name>`, auth and profile test suites

### Findings
| Severity | Finding | Evidence |
| --- | --- | --- |
| High | Refresh can be attempted twice after a timeout | `test_single_refresh_retry` failed; [log](<artifact-link>) |
| Medium | No test covers stale profile updates | Scenario `REQ-002-S3`; test added and passing |

### Verification
- Existing tests reviewed: 18
- Tests added: 2; tests changed: 1
- Results: 47 passed, 1 failed, 0 skipped
- Containerized dependencies: PostgreSQL 16
- CI build: passed for `<commit-sha>`
- Self-healing: 1 fixture correction proposed; human approval required
- Not run: browser E2E suite (reason: unavailable in this workflow)

### Human decision
- Confirm expected behavior for concurrent profile updates.

**Recommendation:** Do not merge until the failing refresh case is resolved.
```

The report should link to the test diff, full CI output, container diagnostics, and machine-readable test report. Keep full logs out of the PR body. Use the same verdict terminology in the PR comment, check status, dashboard, and audit record.

## Adoption Criteria

Pilot RIA's OpenSpec integration on representative brownfield PRs and assess:

- Whether RIA locates the correct delta and living specifications
- Whether existing test coverage is mapped accurately
- Whether added adversarial tests find meaningful gaps without excessive noise
- Whether containerized execution is repeatable and isolated
- Whether CI results are tied to the exact tested SHA
- Whether self-healing preserves intent and remains human-reviewable
- Whether verdicts match evidence and team-defined policy
- Whether reviewers can understand the conclusion and key evidence quickly

Do not make autonomous merging part of the pilot. Establish precision, traceability, and safe repair behavior before considering broader automation.

## Appendix A: OpenSpec vs. GitHub Spec Kit for RIA

Both tools support spec-driven development, but their primary workflows solve different problems. RIA's immediate job is to evaluate incremental PRs in a brownfield codebase, so the comparison should focus on how each tool helps RIA find the intended behavior and trace it to test evidence.

| RIA consideration | OpenSpec | GitHub Spec Kit |
| --- | --- | --- |
| Change orientation | Change deltas against living specifications | Feature-oriented specification, plan, and task artifacts |
| Brownfield PR fit | Natural fit when current behavior is represented in maintained specs | Can be used, but its feature workflow may be heavier for small incremental PRs |
| PR-to-requirement traceability | Delta scenarios can describe additions, modifications, and removals | Feature specifications and tasks can provide detailed requirements and implementation traceability |
| Review and test input | RIA can compare the PR diff with the delta and existing specs | RIA can compare the PR diff with feature spec, plan, tasks, and project principles |
| Regression context | Living specs can help identify behavior that should remain unchanged | Existing feature artifacts may not form a single current-state baseline unless maintained |
| Workflow overhead | Generally shorter change loop; still requires disciplined spec maintenance | More explicit planning stages and artifacts; can be useful for larger or cross-cutting changes |
| What the tool does not replace | Independent code review, test execution, CI, verdict policy | Independent code review, test execution, CI, verdict policy |

### Recommendation for RIA

Start with OpenSpec for RIA's brownfield, PR-delta workflow if the team can keep the living specifications accurate and define a reliable way to associate each PR with its change delta. This gives RIA a practical baseline for distinguishing intended changes from regressions.

Spec Kit remains a reasonable choice for greenfield projects or large initiatives where upfront feature planning, architecture decisions, and task decomposition are valuable. The choice should be validated in a pilot; neither tool guarantees accurate reviews or passing tests. RIA still needs explicit test execution, evidence capture, verdict rules, and human oversight.

## Appendix B: Testing Levels and RIA Evidence

Testing levels provide different evidence. No single level replaces the others. RIA should select tests based on changed behavior and risk, run the repository's required suite, and report both coverage and gaps.

| Level | What it checks | Typical examples | RIA use |
| --- | --- | --- | --- |
| Static analysis and type checks | Structural, typing, formatting, and common defect rules without executing the application | Linters, type checkers, SAST rules | Run required checks; report tool and result |
| Unit | A small function or component in isolation | Validation, boundary conditions, state transitions | Fast feedback; useful for focused adversarial inputs |
| Component | A module with selected collaborators, often using controlled substitutes | Service logic with a fake clock or stubbed external API | Verify component behavior without full infrastructure |
| Contract | Compatibility at an API, event, or service boundary | OpenAPI schema validation, consumer/provider contracts | Detect request/response or event-schema drift |
| Integration | Real interaction across components or infrastructure boundaries | Service plus database, queue, cache, or filesystem | Prefer real dependencies through Testcontainers where practical |
| Regression | Previously supported behavior still works after a change | Existing tests for affected and neighboring flows | Review existing tests, map affected behavior, and run relevant suites |
| End-to-end (E2E) | A user-visible workflow across deployed or near-production components | Browser checkout, service workflow, CLI scenario | Run in a controlled environment; report environment limitations and artifacts |
| Performance and resilience | Behavior under load, contention, failure, or recovery | Load tests, failover, retry and timeout scenarios | Trigger for changes with material availability or latency risk |
| Mutation testing | Whether tests detect representative code mutations | Mutated conditions or return values | Use selectively to assess assertion strength; not a substitute for risk analysis |
| Adversarial testing | Robustness against realistic malformed, hostile, boundary, or unexpected inputs | Authorization bypass attempts, duplicate messages, oversized payloads | Add focused cases tied to threat, outage, or failure scenarios |

### Practical execution order

1. Run static analysis, type checks, and focused unit/component tests for fast feedback.
2. Run contract and integration tests with isolated dependencies; use Testcontainers for supported stateful services.
3. Run regression tests for affected areas and the repository's required full suite.
4. Run relevant E2E, performance, or resilience checks when the change's risk warrants them and the required environment is available.
5. Optionally run mutation testing on changed or high-risk modules; report scope and surviving mutations rather than presenting a single score as proof.

Testcontainers is an execution mechanism for real dependencies, not a testing level. A unit test may not need a container, while an integration test often benefits from one. "All tests ran in containers" should not be confused with "all tests required containerized dependencies."

## Appendix C: OpenSpec `tasks.md` Templates

These templates are designed for an implementation agent to work alongside RIA's independent review/testing workflow. The implementation agent adds or updates tests with the code; RIA independently inspects coverage, executes checks, and reports evidence. Adapt paths, markers, and commands to the repository's actual conventions.

### Python / pytest

```markdown
# Tasks: <Change Name>

## Execution Rules for Agent
- Run `pytest` after each phase; do not advance to the next phase with failing tests.
- Every scenario ID in the change spec must map to a pytest function containing the Scenario ID in its docstring or marker, for example `@pytest.mark.scenario("REQ-001-S1")`.
- Keep unit tests isolated, with no network or live database access.
- Mark database and API tests with `@pytest.mark.integration`.
- Do not weaken an assertion or change an expected result to make the implementation pass.

## Phase 1: Baseline and Red-Phase Tests
- [ ] Run the existing baseline suite and record the clean state: `pytest -m "not slow"`
- [ ] Review existing tests mapped to the changed OpenSpec scenarios.
- [ ] Add or update unit tests in `tests/unit/<domain>/test_<module>.py` for `REQ-001-S1` and `REQ-001-S2`.
- [ ] Add or update integration tests in `tests/integration/<domain>/test_<feature>_api.py` for `REQ-002-S1` and `REQ-002-S2`.
- [ ] Run new tests and confirm the red phase fails for the expected product gap: `pytest tests/unit/<domain>/ tests/integration/<domain>/`

## Phase 2: Implementation
- [ ] Implement domain logic in `src/<package>/<module>.py`.
- [ ] Update API and service boundaries and schema validation, such as Pydantic or FastAPI models.
- [ ] Apply database migration or SQL query updates if applicable.

## Phase 3: Verification and Regression Gate
- [ ] Run targeted unit and integration tests with coverage:
  `pytest tests/unit/<domain>/ tests/integration/<domain>/ --cov=src/<package> --cov-report=term-missing`
- [ ] Run the full regression suite: `pytest`
- [ ] Update the verification and test-mapping table in the change documentation with exact pytest node IDs.
- [ ] Add identified adversarial tests with a link to the associated risk and scenario.
- [ ] Publish test results and artifacts for independent RIA review.
- [ ] Ready for `/opsx:verify` and `/opsx:archive` only after required checks and human review.
```

### TypeScript / Vitest

```markdown
# Tasks: <Change Name>

## Execution Rules for Agent
- Always run Vitest in CI/single-run mode (`npx vitest run`); never use interactive watch mode.
- Include the delta spec Scenario ID in each `it(...)` or `test(...)` description, for example `it('[REQ-001-S1] rejects expired tokens', ...)`.
- Enforce strict TypeScript type checking with `tsc --noEmit`.
- Do not weaken an assertion or update snapshots to make the implementation pass.

## Phase 1: Baseline and Red-Phase Tests
- [ ] Verify the existing baseline:
  `npm run typecheck && npx vitest run`
- [ ] Review existing tests mapped to the changed OpenSpec scenarios.
- [ ] Add unit tests in `src/<domain>/__tests__/` for `REQ-001-S1` and `REQ-001-S2`.
- [ ] Add integration or contract tests in `src/<domain>/__tests__/` for `REQ-002-S1` and `REQ-002-S2`.
- [ ] Confirm the red phase fails for the expected product gap:
  `npx vitest run src/<domain>/__tests__/`

## Phase 2: Implementation
- [ ] Implement the core TypeScript module in `src/<domain>/<module>.ts`.
- [ ] Update API handlers, Zod or OpenAPI schemas, or UI state hooks.
- [ ] Remove obsolete code and tests for requirements marked `REMOVED` in the delta spec.

## Phase 3: Verification and Regression Gate
- [ ] Run scoped tests with coverage:
  `npx vitest run src/<domain>/__tests__/ --coverage`
- [ ] Run the full typecheck, linter, and regression suite:
  `npm run typecheck && npm run lint && npx vitest run`
- [ ] Update the verification and test-mapping table in the change documentation with exact file and test names.
- [ ] Add identified adversarial tests with a link to the associated risk and scenario.
- [ ] Publish test results and artifacts for independent RIA review.
- [ ] Ready for `/opsx:verify` and `/opsx:archive` only after required checks and human review.
```
