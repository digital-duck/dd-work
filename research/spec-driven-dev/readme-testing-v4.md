# Evolving RIA with OpenSpec for PR Review and Testing

## Context and Goal

Our team has built RIA (Release Integrity Agent), which analyzes outage risk for a submitted pull request and returns one of three merge recommendations: **NO_GO**, **WARNING**, or **GO**. The goal is to extend RIA with independent review and stronger test evidence, not to replace human review or turn a language model's opinion into an unverified merge gate.

Because RIA evaluates changes to an existing codebase, the work is primarily brownfield and delta-oriented. OpenSpec is a promising fit: its living specifications can describe expected current behavior, while change deltas capture what a PR intends to alter. RIA can use these artifacts as review context and trace test evidence to behavior. OpenSpec itself does not review code, execute tests, run CI, or issue reliable merge verdicts; RIA and the repository's existing CI must provide those capabilities.

## Bootstrapping Living Specifications from Past PRs

Analyzing up to 10 past PRs can help create an initial map of important behaviors, affected components, test conventions, and recurring outage or regression risks. Treat this as a focused discovery exercise, not as enough evidence to automatically define the complete or authoritative specification for a codebase.

Select a representative sample rather than simply taking the latest 10 PRs. Where possible, include:

- Routine feature changes and bug fixes
- Changes that crossed component or service boundaries
- Database, API, configuration, or deployment changes
- A PR associated with an incident, rollback, or escaped regression
- A refactor or dependency upgrade that required compatibility checks

For each PR, compare its Jira ticket or drafted requirements, PR description and diff, code review comments, tests, CI results, and any known production outcome. Record which evidence supports each behavior. A merged implementation is historical evidence, not proof that its behavior was intended or correct; rejected, reverted, or incident-related PRs can be equally useful for learning what must be prevented.

Use the findings to draft a small set of capability-level living specifications and examples of expected behavior. Have domain owners review and correct these drafts, then validate them against current code and tests before using them as a baseline for RIA verdicts. Mark uncertain or inferred behavior explicitly. Expand the specification incrementally as RIA encounters new areas; do not make a missing historical example look like proof that a behavior is unsupported.

For a practical first pass, prioritize a handful of high-risk or representative PRs, then use the remaining PRs to check whether the draft generalizes. Measure usefulness by whether the resulting scenarios help RIA find relevant existing tests and meaningful regressions, not by whether every historical detail has been documented.

## Proposed RIA Capabilities

For each PR revision, RIA should:

1. Identify the source coding workflow: the home-grown Jira-to-PR agent or Devin, and collect its ticket/spec and PR context.
2. Identify changed files, behavior, dependencies, and affected OpenSpec domains.
3. Compare the PR diff with its OpenSpec change delta and relevant living specifications.
4. Independently review the implementation and outage risks.
5. Find and assess existing tests for the changed behavior before proposing new ones.
6. Add focused adversarial tests when important risks or scenarios are not covered.
7. Execute applicable test suites and the CI build in a reproducible, isolated environment using Testcontainers where containerized dependencies are needed.
8. Diagnose failures and attempt only bounded, auditable self-healing.
9. Re-run affected tests and required CI checks after any test or build fix.
10. Persist the RIA run, evidence references, verdict, and subsequent human decision in an access-controlled store.
11. Link PRs and releases to relevant records in the existing release and incident database.
12. Return an evidence-backed NO_GO, WARNING, or GO recommendation with a concise, human-review-friendly PR summary.

## Recommended PR Workflow

```mermaid
flowchart TD
    A([PR opened or updated]) --> B[Identify authoring workflow: Jira-to-PR agent or Devin<br/>Pin PR head SHA]
    B --> C[Collect Jira or requirements context, diff, OpenSpec context, CI state, and related release/incident records]
    C --> D{Matching OpenSpec delta?}
    D -- Yes --> E[Compare PR diff with delta and living specifications]
    D -- No or stale --> F[Record traceability gap and apply repository policy]
    E --> G[Independent RIA reviewer analyzes code, scenarios, tests, and outage risks]
    F --> G
    G --> H[Review existing tests and map them to changed behavior]
    H --> I{Coverage sufficient?}
    I -- No --> J[Add focused tests for uncovered behavior and realistic adversarial risks]
    I -- Yes --> K[Run relevant tests in isolated CI environment]
    J --> K
    K --> L[Use Testcontainers for required integration dependencies and run CI build]
    L --> M{Required checks pass?}
    M -- Yes --> N[Evaluate findings, evidence, and limitations]
    M -- No --> O{Failure classification}
    O -- Product defect --> P[Preserve failing test and evidence]
    O -- Repairable test or harness issue --> Q[Propose a bounded, visible repair]
    Q --> R[Re-run checks against the updated candidate SHA]
    R --> K
    O -- Infrastructure issue --> S[Use bounded retry policy or report unavailable evidence]
    P --> T[Assign evidence-based NO_GO, WARNING, or GO]
    N --> T
    S --> T
    T --> U[Persist RIA run, verdict, evidence references, and linked record IDs]
    U --> V[Publish human-friendly PR summary and linked evidence]
    V --> W[Human reviews and decides whether to merge]
    W --> X[Capture human decision, feedback, rationale, and any override]
    X --> Y[Link subsequent release outcome and incident records]
```

The verdict must apply to the exact commit SHA tested. If the PR changes after testing, invalidate the prior result and rerun the affected checks. Keep OpenSpec verification separate from executable test results: a structural/spec check may show that scenarios are documented, but only test and build output establishes what actually passed. RIA should evaluate equivalent evidence regardless of whether the PR came from the Jira-to-PR agent or Devin, while retaining the source workflow for analysis of recurring gaps.

### OpenSpec context in a PR

RIA should use:

- The PR description and diff as the authoritative proposed code change
- The originating Jira ticket and drafted specification for the home-grown agent, or equivalent requirements/context supplied for Devin-authored PRs
- The relevant OpenSpec delta as the intended behavior change, when available
- Existing living specs as the baseline for behavior that should remain
- Repository tests and CI configuration as the source of executable checks

Do not assume every PR will contain an unarchived OpenSpec change directory. Define a team policy for how RIA locates the delta (for example, PR metadata, a branch convention, or an explicit link). If the delta is absent, stale, or does not describe the diff, report the traceability gap. Whether that gap is WARNING or NO_GO should be a repository policy decision based on risk, not an invented agent assumption.

## Independent Review and Model Separation

Use a reviewer/testing model different from the model that produced the PR to reduce shared blind spots. Since PRs can come from either the home-grown Jira-to-PR agent or Devin, record the authoring system and model when available, and route RIA to a different model. If the authoring model is unknown or cannot be distinguished, disclose that limitation; use a different provider for high-risk PRs where practical. Keep RIA in a separate session with a distinct review prompt and the PR diff, Jira/spec context, relevant OpenSpec specifications, test history, and CI evidence. Model diversity reduces correlated errors but does not guarantee correctness.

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
**Authoring workflow:** Jira-to-PR agent
**Source ticket/spec:** `<Jira-key or link>`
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

## Persistent RIA Record, Human Feedback, and Operational Links

RIA should create a durable, queryable record for every evaluation, including incomplete runs and reruns. This record supports auditability, trend analysis, incident learning, and future calibration. It is distinct from the concise PR summary: the PR comment presents the result, while the persistent record retains structured decision and evidence metadata.

### RIA decision record

At minimum, persist:

- Stable RIA run ID; PR/repository identifiers; authoring workflow; and event timestamps
- PR head SHA, base SHA, and, for release checks, immutable artifact digest and target environment
- OpenSpec change and spec revision identifiers, Jira or equivalent requirement reference, and linked release/incident record IDs
- Reviewer model/provider/version when available, prompt or policy version, and tool/runner versions
- Checks attempted, commands or check identifiers, status, duration, and test/build counts
- Structured findings with severity, affected scenario, evidence references, and disposition
- RIA verdict, policy version, limitations, and reason codes
- Self-healing proposals and patches, resulting candidate SHA, rerun results, and approval state
- Human decision and feedback as separate fields/events; never overwrite RIA's original verdict

Use append-only or versioned records so reruns and human actions preserve the history rather than silently replacing it. Store large logs and reports in an approved artifact store and persist stable references, hashes, retention metadata, and access controls in the RIA record. Minimize copied source, secrets, personal data, and production data; define retention, deletion, and access policies with the system owners.

### Human feedback and decision capture

Capture the human outcome separately from RIA's recommendation:

- Decision: approve, reject, defer, or override
- Whether the reviewer agrees with the verdict and each material finding
- Reason code and optional rationale for disagreement, override, or exception
- Reviewer identity/role and timestamp, subject to organizational audit and privacy policy
- Links to required approvals, ticket decisions, or follow-up work

Keep the feedback associated with the exact PR SHA and RIA run. A new PR revision must get a new evaluation record; do not carry a previous approval forward automatically. Feedback may inform later policy or model evaluation, but must not silently change a gate threshold or train/update a model without a governed review and validation process.

### Linkage to release and incident systems

Integrate with the existing release/incident database through stable identifiers and documented APIs. Where practical, RIA should read relevant history—such as prior releases, rollbacks, incidents, affected services, and remediation links—and attach references to its decision record rather than copying entire records or creating a competing source of truth.

For each linked entity, record its system, record type, stable ID or URL, relationship to the PR/release, and the time the information was retrieved. At release time, link the release record to the exact artifact digest and the RIA release-gate run. When an incident is later associated with a change, add that outcome as a new linked event; do not rewrite the original decision evidence.

Define behavior for unavailable or stale integrations: record the failed lookup and freshness, apply explicit policy to determine WARNING or NO_GO, and never imply that no related incidents exist merely because the database could not be queried. Use least-privilege credentials, auditable access, bounded retries, and idempotent writes so retries cannot create duplicate decisions or links.

## Adoption Criteria

Pilot RIA's OpenSpec integration on representative brownfield PRs and assess:

- Whether a curated sample of up to 10 past PRs produces accurate, owner-reviewed living specifications
- Whether inferred behaviors are clearly distinguished from confirmed requirements
- Whether RIA can consume PRs from both the Jira-to-PR agent and Devin consistently
- Whether RIA uses a review/testing model independent of the model that authored each PR
- Whether RIA locates the correct delta and living specifications
- Whether existing test coverage is mapped accurately
- Whether added adversarial tests find meaningful gaps without excessive noise
- Whether containerized execution is repeatable and isolated
- Whether CI results are tied to the exact tested SHA
- Whether self-healing preserves intent and remains human-reviewable
- Whether verdicts match evidence and team-defined policy
- Whether every RIA run, rerun, human decision, and override is durably linked to the exact PR SHA
- Whether release and incident records can be linked and retrieved reliably without duplicating their source of truth
- Whether access, retention, privacy, and audit requirements for stored evidence are met
- Whether human feedback can be analyzed without silently changing gate behavior
- Whether reviewers can understand the conclusion and key evidence quickly

Do not make autonomous merging part of the pilot. Establish precision, traceability, and safe repair behavior before considering broader automation.

## Appendix A: OpenSpec vs. GitHub Spec Kit for RIA

Both tools support spec-driven development, but their primary workflows solve different problems. RIA's immediate job is to evaluate incremental PRs in a brownfield codebase, so the comparison should focus on how each tool helps RIA find the intended behavior and trace it to test evidence.

| RIA consideration | OpenSpec | GitHub Spec Kit |
| --- | --- | --- |
| Change orientation | Change deltas against living specifications | Feature-oriented specification, plan, and task artifacts |
| Brownfield PR fit | Natural fit when current behavior is represented in maintained specs | Can be used, but its feature workflow may be heavier for small incremental PRs |
| Multiple coding agents | A shared delta convention can give both the Jira-to-PR agent and Devin a common change record | Both agents can use feature artifacts, but the team must ensure they produce and update them consistently |
| PR-to-requirement traceability | Delta scenarios can describe additions, modifications, and removals | Feature specifications and tasks can provide detailed requirements and implementation traceability |
| Review and test input | RIA can compare the PR diff with the delta and existing specs | RIA can compare the PR diff with feature spec, plan, tasks, and project principles |
| Regression context | Living specs can help identify behavior that should remain unchanged | Existing feature artifacts may not form a single current-state baseline unless maintained |
| Workflow overhead | Generally shorter change loop; still requires disciplined spec maintenance | More explicit planning stages and artifacts; can be useful for larger or cross-cutting changes |
| What the tool does not replace | Independent code review, test execution, CI, verdict policy | Independent code review, test execution, CI, verdict policy |

### Recommendation for RIA

Start with OpenSpec for RIA's brownfield, PR-delta workflow if the team can keep the living specifications accurate and define a reliable way to associate each PR with its change delta. Agree on a lightweight handoff that works for both coding workflows: the Jira-to-PR agent should link its Jira ticket/spec to the OpenSpec change, while Devin-authored PRs should provide equivalent requirement context and a linked change delta. RIA should still verify the diff against both rather than trusting that either authoring agent kept them synchronized.

The up-to-10-PR analysis is useful for bootstrapping the first living specs, but it does not by itself establish a complete source of truth. Review the resulting specs with domain owners and compare them with current code, Jira requirements, tests, and operational evidence before using them to influence NO_GO decisions. Spec Kit remains a reasonable choice for greenfield projects or large initiatives where upfront feature planning, architecture decisions, and task decomposition are valuable. The choice should be validated in a pilot; neither tool guarantees accurate reviews or passing tests. RIA still needs explicit test execution, evidence capture, verdict rules, and human oversight.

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

These templates support PRs from either the home-grown Jira-to-PR agent or Devin. The coding agent records the Jira ticket or equivalent requirement context and links it to the OpenSpec change. RIA then reviews the resulting diff and tests using a different model; it does not treat the coding agent's own test report as independent verification.

The paths and commands below are examples. Align them with the repository's actual layout, test markers, CI commands, and OpenSpec version. In OpenSpec, change-specific scenarios belong in the change delta (commonly under `openspec/changes/<change-name>/specs/<domain>/spec.md`); the living baseline is commonly under `openspec/specs/<domain>/spec.md`.

### Python / pytest

```markdown
# Tasks: <Change Name>

## Change Context
- Jira ticket: <JIRA-KEY or link>
- Requirement/specification: <link or path>
- OpenSpec change: `openspec/changes/<change-name>/`
- Authoring workflow: <Jira-to-PR agent or Devin>
- Record the authoring model/version when available so RIA can select an independent reviewer.

## Coding Agent Rules
- Implement only behavior supported by the ticket/specification and OpenSpec delta; flag ambiguous requirements instead of guessing.
- Do not claim RIA or independent verification is complete.
- Do not weaken assertions or change expected behavior merely to make the implementation pass.
- Keep unit tests isolated from network and live services.
- Use Testcontainers for integration tests that need real database, queue, or cache dependencies where supported.

## Phase 1: Baseline and Test Review
- [ ] Run the existing baseline suite and record the command and result: `pytest -m "not slow"`.
- [ ] Review existing tests for the changed behavior and note relevant pytest node IDs.
- [ ] Map affected and new scenarios from `openspec/changes/<change-name>/specs/<domain>/spec.md` to tests.
- [ ] Add or update unit tests in `tests/unit/<domain>/test_<module>.py` for `REQ-001-S1` and `REQ-001-S2`.
- [ ] Add or update integration tests in `tests/integration/<domain>/test_<feature>_api.py` for `REQ-002-S1` and `REQ-002-S2`.
- [ ] Confirm new behavior tests fail for the expected reason before implementation, where a red-phase run is practical.

## Phase 2: Implementation
- [ ] Implement domain logic in `src/<package>/<module>.py`.
- [ ] Update API/service boundaries and schema validation, such as Pydantic or FastAPI models.
- [ ] Apply database migrations or SQL query updates if applicable.
- [ ] Update the OpenSpec delta and living spec only when the intended behavior changes.

## Phase 3: Coding-Agent Verification
- [ ] Run focused unit tests:
  `pytest tests/unit/<domain>/`
- [ ] Run integration tests with the repository's Testcontainers configuration:
  `pytest tests/integration/<domain>/`
- [ ] Run the full required test suite and build/lint/type checks using repository CI commands.
- [ ] Update the scenario-to-test mapping with exact pytest node IDs and results.
- [ ] Include commands, commit SHA, pass/fail/skip counts, and links to full reports in the PR.

## Phase 4: Independent RIA Verification
- [ ] RIA uses a model different from the authoring model and reviews the diff, Jira/spec context, OpenSpec delta, living specs, and existing tests.
- [ ] RIA identifies coverage gaps and proposes focused adversarial tests tied to scenarios or risks.
- [ ] RIA executes applicable tests and CI checks against the exact candidate SHA; use Testcontainers for required integration dependencies.
- [ ] Any self-healing change is visible, narrowly scoped, and rerun against its updated SHA; product failures and assertions must not be hidden or weakened.
- [ ] RIA publishes its evidence-backed verdict and human-readable PR summary; a human reviewer decides whether to merge.
```

### TypeScript / Vitest

```markdown
# Tasks: <Change Name>

## Change Context
- Jira ticket: <JIRA-KEY or link>
- Requirement/specification: <link or path>
- OpenSpec change: `openspec/changes/<change-name>/`
- Authoring workflow: <Jira-to-PR agent or Devin>
- Record the authoring model/version when available so RIA can select an independent reviewer.

## Coding Agent Rules
- Implement only behavior supported by the ticket/specification and OpenSpec delta; flag ambiguous requirements instead of guessing.
- Always run Vitest in CI/single-run mode (`npx vitest run`), never interactive watch mode.
- Include the scenario ID in each relevant `it(...)` or `test(...)` description, for example `it('[REQ-001-S1] rejects expired tokens', ...)`.
- Enforce strict TypeScript type checking with `tsc --noEmit`.
- Do not weaken assertions or update snapshots merely to make the implementation pass.
- Use Testcontainers for integration tests that need real database, queue, or cache dependencies where supported.

## Phase 1: Baseline and Test Review
- [ ] Verify the existing baseline and record command/results:
  `npm run typecheck && npx vitest run`
- [ ] Review existing tests for the changed behavior and note relevant test names.
- [ ] Map affected and new scenarios from `openspec/changes/<change-name>/specs/<domain>/spec.md` to tests.
- [ ] Add unit tests in `src/<domain>/__tests__/` for `REQ-001-S1` and `REQ-001-S2`.
- [ ] Add integration or contract tests in the repository's established test locations for `REQ-002-S1` and `REQ-002-S2`.
- [ ] Confirm new behavior tests fail for the expected reason before implementation, where a red-phase run is practical.

## Phase 2: Implementation
- [ ] Implement the core TypeScript module in `src/<domain>/<module>.ts`.
- [ ] Update API handlers, Zod/OpenAPI schemas, or UI state hooks.
- [ ] Remove obsolete code and tests only for requirements explicitly marked `REMOVED` in the delta spec.
- [ ] Update the OpenSpec delta and living spec only when the intended behavior changes.

## Phase 3: Coding-Agent Verification
- [ ] Run scoped tests in single-run mode:
  `npx vitest run src/<domain>/__tests__/`
- [ ] Run integration tests with the repository's Testcontainers configuration.
- [ ] Run the full typecheck, linter, regression suite, and CI build using repository commands:
  `npm run typecheck && npm run lint && npx vitest run`
- [ ] Update the scenario-to-test mapping with exact test names and results.
- [ ] Include commands, commit SHA, pass/fail/skip counts, and links to full reports in the PR.

## Phase 4: Independent RIA Verification
- [ ] RIA uses a model different from the authoring model and reviews the diff, requirements context, OpenSpec delta, living specs, and existing tests.
- [ ] RIA identifies coverage gaps and proposes focused adversarial tests tied to scenarios or risks.
- [ ] RIA executes applicable tests and CI checks against the exact candidate SHA; use Testcontainers for required integration dependencies.
- [ ] Any self-healing change is visible, narrowly scoped, and rerun against its updated SHA; product failures and assertions must not be hidden or weakened.
- [ ] RIA publishes its evidence-backed verdict and human-readable PR summary; a human reviewer decides whether to merge.
```

### Java / JUnit 5

```markdown
# Tasks: <Change Name>

## Change Context
- Jira ticket: <JIRA-KEY or link>
- Requirement/specification: <link or path>
- OpenSpec change: `openspec/changes/<change-name>/`
- Authoring workflow: <Jira-to-PR agent or Devin>
- Record the authoring model/version when available so RIA can select an independent reviewer.

## Coding Agent Rules
- Implement only behavior supported by the ticket/specification and OpenSpec delta; flag ambiguous requirements instead of guessing.
- Map each scenario to a JUnit test and include its ID in `@DisplayName`, for example `@DisplayName("[REQ-001-S1] rejects expired credentials")`.
- Keep unit tests isolated; use Testcontainers for integration tests that require real databases, queues, or other supported dependencies.
- Do not weaken assertions or change expected behavior merely to make the implementation pass.

## Phase 1: Baseline and Test Review
- [ ] Run the existing baseline and record command/results, for example: `./mvnw test` (or the repository's Gradle equivalent).
- [ ] Review existing tests for changed behavior and record relevant test class/method names.
- [ ] Map affected and new scenarios from `openspec/changes/<change-name>/specs/<domain>/spec.md` to tests.
- [ ] Add or update unit tests for `REQ-001-S1` and `REQ-001-S2`.
- [ ] Add or update integration/contract tests for `REQ-002-S1` and `REQ-002-S2`.
- [ ] Confirm new behavior tests fail for the expected reason before implementation, where a red-phase run is practical.

## Phase 2: Implementation
- [ ] Implement the Java changes in the affected package.
- [ ] Update API contracts, persistence mappings, migrations, or configuration as required by the delta.
- [ ] Update the OpenSpec delta and living spec only when the intended behavior changes.

## Phase 3: Coding-Agent Verification
- [ ] Run focused unit tests, for example: `./mvnw -Dtest=<TestClass> test`.
- [ ] Run integration tests using the repository's Testcontainers configuration.
- [ ] Run the full required test, static-analysis, and build pipeline, for example: `./mvnw verify` (or the repository's Gradle/CI equivalent).
- [ ] Update the scenario-to-test mapping with exact test class/method names and results.
- [ ] Include commands, commit SHA, pass/fail/skip counts, and links to full reports in the PR.

## Phase 4: Independent RIA Verification
- [ ] RIA uses a model different from the authoring model and reviews the diff, requirements context, OpenSpec delta, living specs, and existing tests.
- [ ] RIA identifies coverage gaps and proposes focused adversarial tests tied to scenarios or risks.
- [ ] RIA executes applicable tests and CI checks against the exact candidate SHA; use Testcontainers for required integration dependencies.
- [ ] Any self-healing change is visible, narrowly scoped, and rerun against its updated SHA; product failures and assertions must not be hidden or weakened.
- [ ] RIA publishes its evidence-backed verdict and human-readable PR summary; a human reviewer decides whether to merge.
```

### SQL / dbt and database-native tests

```markdown
# Tasks: <Change Name>

## Change Context
- Jira ticket: <JIRA-KEY or link>
- Requirement/specification: <link or path>
- OpenSpec change: `openspec/changes/<change-name>/`
- Authoring workflow: <Jira-to-PR agent or Devin>
- Data platform and SQL dialect: <platform, adapter, and dialect>
- Record the authoring model/version when available so RIA can select an independent reviewer.

## Coding Agent Rules
- Implement only behavior supported by the ticket/specification and OpenSpec delta; flag ambiguous metric or data semantics instead of guessing.
- Run tests against isolated, synthetic, or approved masked data; never use production data for PR tests.
- Use an isolated database/schema or ephemeral Testcontainers database where supported by the project's adapter and tooling.
- Do not change expected results or weaken assertions merely to make a model or query pass.

## Phase 1: Baseline and Test Review
- [ ] Identify affected models, tables, views, migrations, stored procedures, and downstream consumers.
- [ ] Run the existing baseline checks and record command/results, for example: `dbt build` (or the repository's documented SQL test command).
- [ ] Review existing schema, singular, and database-native tests for the changed behavior.
- [ ] Map affected and new scenarios from `openspec/changes/<change-name>/specs/<domain>/spec.md` to data tests or database-native test cases.
- [ ] Add or update tests for relevant invariants such as `not_null`, `unique`, accepted values, and relationships.
- [ ] Add focused cases for NULLs, duplicates, empty inputs, boundary timestamps, late-arriving or deleted records, and idempotent reruns where relevant.

## Phase 2: Implementation
- [ ] Update SQL models, migrations, procedures, or constraints required by the delta.
- [ ] Preserve documented grain, keys, filters, time boundaries, and backward-compatibility behavior.
- [ ] Update the OpenSpec delta and living spec only when the intended data behavior changes.

## Phase 3: Coding-Agent Verification
- [ ] Run focused model and test selections, for example: `dbt build --select <model-or-selector>`.
- [ ] Run database-native tests (for example, pgTAP or tSQLt) when the changed behavior uses them.
- [ ] Run the full required data/SQL test and CI build pipeline against the isolated test environment.
- [ ] Review compiled SQL or query plans when required by repository policy or material performance risk.
- [ ] Update the scenario-to-test mapping with exact model/test names and results.
- [ ] Include commands, commit SHA, test counts, environment/dialect, and links to full reports in the PR.

## Phase 4: Independent RIA Verification
- [ ] RIA uses a model different from the authoring model and reviews the diff, requirements context, OpenSpec delta, living specs, and existing data tests.
- [ ] RIA checks that adversarial cases are relevant to the data contract and do not encode invented business semantics.
- [ ] RIA executes applicable tests and CI checks against the exact candidate SHA using isolated dependencies/data.
- [ ] Any self-healing change is visible, narrowly scoped, and rerun against its updated SHA; data-quality failures and assertions must not be hidden or weakened.
- [ ] RIA publishes its evidence-backed verdict and human-readable PR summary; a human reviewer decides whether to merge.
```
