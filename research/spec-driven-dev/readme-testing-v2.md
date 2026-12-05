# OpenSpec for Independent PR Review and Enhanced Testing

OpenSpec is a good fit for this use case because it maintains a readable baseline of existing behavior and expresses a pull request's requested changes as an explicit delta. However, OpenSpec does not execute tests or provide an independent reviewer by itself. Those controls must be supplied by CI, a separate review agent, and repository policy.

## Recommended Workflow

```text
PR created or updated
  -> Detect changed files and affected OpenSpec domains
  -> Coding agent implements the change
  -> Independent review/testing agent analyzes the PR and delta
  -> Existing tests and new adversarial tests execute in CI
  -> Failures are classified, diagnosed, and optionally healed
  -> Human-readable verification report is published to the PR
  -> Human reviewer decides whether to approve
```

The model used for PR review and testing should be different from the model used to implement the code. Independence means a separate model and prompt, but it does not require a separate vendor in every environment. Prefer a second model, session, or provider for high-risk changes. Regardless of vendor, the reviewer must receive the PR diff and specifications and must not receive editing authority over the implementation.

## Review Objectives

The independent reviewer should:

1. Identify the behavior changed by the PR.
2. Map changed code to existing OpenSpec scenarios.
3. Review existing test cases associated with those scenarios.
4. Detect missing, weak, redundant, or contradictory tests.
5. Add tests for:
   - Boundary values and invalid inputs
   - Unspecified or ambiguous behavior
   - Error handling and partial failures
   - Authentication and authorization decisions
   - Concurrency and idempotency
   - Retry, timeout, cancellation, and stale data
   - Backward compatibility
   - Security-sensitive misuse and resource exhaustion
6. Produce adversarial cases only where they are realistic and reproducible.
7. Run the relevant baseline, targeted, integration, and full regression suites.
8. Distinguish an implementation defect from a test defect or environment failure.

## OpenSpec Change Structure

Keep the implementation and verification work explicit in the change:

```text
openspec/
  specs/
    <domain>/
      spec.md
  changes/
    <change-name>/
      proposal.md
      spec.md
      tasks.md
      test-plan.md
      verification.md
```

The change-specific delta should identify acceptance scenarios and their test mapping. A test mapping should refer to stable test IDs or runner node IDs rather than relying on free-text descriptions.

Example:

| Scenario | Risk | Test | Type | Status |
| --- | --- | --- | --- | --- |
| REQ-001-S1: Reject expired credentials | Security | `tests/auth/test_token.py::test_expired_token` | Unit | Passing |
| REQ-001-S2: Refresh expired credentials once | Boundary | `tests/auth/test_refresh.py::test_single_refresh_retry` | Integration | Added |
| REQ-002-S1: Preserve stored profile | Regression | `tests/profile/test_update.py::test_preserves_profile_fields` | Integration | Existing |
| REQ-002-S2: Reject oversized payload | Availability | `tests/profile/test_payload.py::test_rejects_oversized_payload` | Unit | Added |

Use scenario IDs in test names or metadata so reports can show exactly which requirement a test covers.

## Self-Healing Test Boundaries

"Self-healing" should be limited to repairing test defects, reducing nondeterminism, or rerunning after an actionable diagnosis. It must not be allowed to weaken assertions or hide a product failure.

A safe loop is:

```text
Test fails
  -> Capture the PR diff, test code, stack trace, and minimal logs
  -> Independent agent diagnoses whether the failure is code, test, or environment
  -> Agent proposes a narrowly scoped fix
  -> Fix is committed only in a reviewer-visible branch or patch
  -> Mutation and required CI checks run again
  -> Human reviewer approves or rejects the healing change
```

The agent must not:

- Change expected results to match implementation output
- Remove failing assertions or scenarios
- Add broad retries around nondeterministic behavior without investigation
- Weaken type, schema, authorization, or data-integrity checks
- Update snapshots or fixtures without a diff review
- Reclassify a product defect as an environment failure
- Push directly to the protected branch

Before a test change is accepted, separate intent-preserving fixes from test improvements:

| Failure type | Permitted action | Requires |
| --- | --- | --- |
| Locator or API drift | Update locators or typed contracts | PR diff and reviewer confirmation |
| Flaky timing | Replace sleep or race with synchronization | Determinism evidence |
| Stale fixture | Correct fixture to represent the specification | Fixture diff |
| Environment issue | Retry once with captured infrastructure diagnostics | CI classification |
| Product defect | Keep test failing and send details to the implementation agent | No healing of the assertion |
| Assertion defect | Fix assertion or replace with observable behavior | Independent review |

## Independent Testing Agent

Use a dedicated agent profile that has read access to the repository and test environment but does not implement the original feature. Give it:

- The PR diff
- Relevant OpenSpec specifications and deltas
- Baseline test results
- Repository test commands and environment constraints
- Instructions to prefer existing tests and infrastructure
- Permission to create test files and a repair patch
- No permission to merge or approve

Keep implementation and testing prompts separate. The testing prompt should ask for observable behavior and adversarial coverage, not merely ask whether code "looks correct."

## Human-Review-Friendly PR Output

Publish a compact summary with links and stable evidence:

```markdown
## Verification Summary

**Result:** Changes blocked
**Risk:** High
**Affected scenarios:** REQ-001-S1, REQ-001-S2, REQ-002-S1

### Failures
| Check | Result | Why it matters |
| --- | --- | --- |
| Expired credential refresh | FAIL | A replay may mint two credentials |
| Existing profile update | PASS | Stored fields remain unchanged |
| Oversized payload | ADDED / PASS | Returns before database access |

### Tests Added
- `test_expired_token_double_refresh`
- `test_profile_update_rejects_oversized_payload`
- `test_profile_update_preserves_unknown_fields`

### Test Healing
- 2 repaired stale locators
- 0 weakened assertions
- 1 fixture update requiring reviewer confirmation

### Required Human Decision
- Confirm whether unknown profile fields should remain forward-compatible.
```

Include enough detail for reviewers to reproduce the result, but avoid dumping full logs into the PR. Attach or link machine-readable reports for automation and retain concise diffs for human review.

Recommended evidence:

- Targeted test command and commit SHA
- Pass, fail, skipped, and flaky counts
- Affected scenario mapping
- Failure line and minimal stack trace
- Added or modified test diff
- Mutation score only when used for final risk assessment
- Environment and dependency versions
- A link to the complete machine-readable log

## CI Pipeline Shape

```text
baseline tests
  -> targeted test selection
  -> independent PR review agent
  -> add/update tests
  -> adversarial tests
  -> full relevant suite
  -> mutation testing on changed modules
  -> contract testing for external boundaries
  -> publish verification report
  -> enforce approval or merge policy
```

Do not make speculative AI-added tests a separate merge gate before a human or deterministic mutation result confirms their value. Initially require that:

- Existing suites remain green
- Added tests map to a clear scenario or known risk
- No product behavior is masked
- High-risk findings are reviewed manually
- PR-specific test artifacts are reproducible in CI

## Testing Tool Choices

The frameworks below support deterministic execution and useful failure diagnostics. Framework choice is secondary to isolation and repeatability.

- **Python:** pytest, Hypothesis, Testcontainers
- **Java:** JUnit 5, AssertJ, Testcontainers, RestAssured, ArchUnit
- **JavaScript/TypeScript:** Vitest, MSW, Playwright
- **SQL/Data:** dbt tests, pgTAP, tSQLt, SQLGlot
- **API contracts:** OpenAPI validators or Pact
- **Mutation testing:** mutmut, PITest, or Stryker

Prefer real dependencies for integration boundaries where practical. Mocks are appropriate for deterministic unit tests, but a mock should implement documented behavior and be validated by contract or integration tests.

## Acceptance Criteria

Adopt this workflow only when the PR verification result demonstrates:

- Existing relevant tests were identified and run
- Missing scenarios received tests, with rationale
- Adversarial tests are reproducible and tied to a risk
- Test-healing changes are visible and cannot weaken assertions
- A different review/testing model analyzed the implementation
- The full test report is understandable in under two minutes
- Merge policy is enforced independently of the agent's prose conclusion

## Appendix: OpenSpec `tasks.md` Templates

These templates are designed for an implementation agent to work in tandem with the independent review/testing workflow. The implementation agent should add or update tests alongside the code, while the separate review/testing agent verifies coverage, executes suites, and inspects healing changes.

### Python / pytest

```markdown
# Tasks: <Change Name>

## Execution Rules for Agent
- Run `pytest` after each phase; do not advance to the next phase with failing tests.
- Every scenario ID in `specs/<domain>/spec.md` must map to a `pytest` function containing the Scenario ID in its docstring or marker, for example `@pytest.mark.scenario("REQ-001-S1")`.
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
- [ ] Update the verification and test-mapping table in `specs/<domain>/spec.md` with exact pytest node IDs.
- [ ] Add any identified adversarial tests with a link to the associated risk and scenario.
- [ ] Ready for independent `/opsx:verify` and `/opsx:archive` only after test results are published.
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
- [ ] Update the verification and test-mapping table in `specs/<domain>/spec.md` with exact file and test names.
- [ ] Add any identified adversarial tests with a link to the associated risk and scenario.
- [ ] Ready for independent `/opsx:verify` and `/opsx:archive` only after test results are published.
```
