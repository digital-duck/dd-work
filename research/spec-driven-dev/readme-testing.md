

## How Each Tool Handles Testing & Verification


Testing / Verification Layer	GitHub Spec Kit	OpenSpec
Spec-to-Code Audit	/speckit-converge audits the codebase against spec.md, plan.md, and tasks.md, appending any missing items as new tasks until it reports Converged.	/opsx:verify checks implementation completeness and whether tests cover each scenario in your change's delta specs before archiving.
Unit Tests	Driven by rules in constitution.md (e.g., mandatory TDD or coverage thresholds) and explicit test tasks generated in tasks.md.	Driven by scenario-level acceptance criteria inside delta spec.md files (ADDED / MODIFIED scenarios) and tasks.md.
Integration Tests	Backed by plan.md artifacts—specifically generated API contracts and data models—which give agents clear boundaries to write contract and integration tests.	Backed by delta specs across affected domains (e.g., specs/api/, specs/db/), ensuring cross-module changes satisfy updated scenarios.
Regression Tests	Relies on constitution.md mandates to run existing suites, plus its bundled bug-fixing extension (which separates diagnosis, repair, and verification reports).	Naturally suited for regression because living specs in openspec/specs/ document all historical behavior; delta specs prevent accidental REMOVED or broken scenarios.


## Practical Strategy Across the Test Pyramid

Because both tools are fundamentally spec-and-workflow orchestrators rather than test execution engines, you get the best results by pairing their strengths with explicit testing gates: [1] (https://www.testmuai.com/blog/spec-driven-development-tools/)
1. Enforce Testing Standards Globally in Spec Kit:
	• Put your non-negotiable testing rules in constitution.md (for example: "Every new endpoint requires contract and integration tests; all existing unit/integration suites must pass before marking tasks complete").
	• Use /speckit-checklist and /speckit-analyze before coding to catch missing edge cases in your requirements.
	• Run /speckit-implement and /speckit-converge in a loop—keeping in mind that converge checks completeness against the spec, so you still need your agent or CI to execute the actual test runner and verify passing outputs. (Community extensions like spec-kit-spectest or spec-kit-verify-tasks can add structured test plans and execution checks if you want deeper automation.) [1] (https://github.com/datastone-inc/spec-kit-verify-tasks), [2] (https://www.youtube.com/watch?v=E9BtrF3Urnc), [3] (https://github.com/github/spec-kit), [4] (https://qtrl.ai/blog/spec-kit-vs-kiro-vs-openspec), [5] (https://blog.vibecoder.me/github-spec-kit-practical-guide), [6] (https://www.testmuai.com/blog/spec-driven-development-tools/), [7] (https://dev.to/promptmaster/your-agent-said-done-spec-kits-converge-step-checks-the-code-instead-543j), [8] (https://github.com/Quratulain-bilal/spec-kit-spectest)
2. Use OpenSpec's Living Specs as Your Regression Guardrail:
	• When modifying an existing codebase, write Given/When/Then scenarios inside your delta specs (ADDED, MODIFIED, REMOVED) so the agent knows both what new behavior to test and what existing behavior must remain intact.
	• Run /opsx:verify before /opsx:archive. Note that /opsx:verify checks whether tests exist for each scenario rather than executing them—so instruct your agent to run your test suite and report results before archiving.
	• Keep openspec/specs/ synced (/opsx:sync) so your living specs stay an accurate baseline for future regression checks. [1] (https://github.com/Fission-AI/OpenSpec/blob/main/docs/commands.md), [2] (https://www.youtube.com/watch?v=9MImID9o8MQ), [3] (https://playbook.sparkfabrik.com/ai-development/openspec-reference), [4] (https://www.testmuai.com/blog/spec-driven-development-tools/), [5] (https://dev.to/recca0120/openspec-make-ai-coding-assistants-follow-a-spec-not-just-guess-22dp)
3. Keep E2E and CI Gates Outside the Spec Layer:
	• Neither tool natively manages browser state, staging environments, or flaky E2E runs. Treat Spec Kit's converge and OpenSpec's verify as pre-PR quality gates, and let your standard CI pipeline run the full unit, integration, and E2E regression suites. [1] (https://dev.to/promptmaster/your-agent-said-done-spec-kits-converge-step-checks-the-code-instead-543j), [2] (https://www.testmuai.com/blog/spec-driven-development-tools/), [3] (https://blog.vibecoder.me/github-spec-kit-practical-guide), [4] (https://github.com/Fission-AI/OpenSpec/blob/main/docs/commands.md)

Here are copy-pasteable openspec/changes/<change-name>/tasks.md templates tailored for Python/pytest and TypeScript/Vitest, followed by a guide to test frameworks that pair well with AI-assisted enterprise SDLCs across Python, Java, JS/TS, and SQL.


## Sample tasks.md

1. OpenSpec tasks.md Template: Python / pytest

Designed so /opsx:apply writes tests alongside code and executes targeted pytest runs before /opsx:verify.
markdown


```markdown
# Tasks: <Change Name>

## Execution Rules for Agent
- Run `pytest` after each phase; do not advance to the next phase with failing tests.
- Every scenario ID in `specs/<domain>/spec.md` must map to a `pytest` function containing the Scenario ID in its docstring or marker (e.g., `@pytest.mark.scenario("REQ-001-S1")`).
- Keep unit tests isolated (no network or live DB) and mark DB/API tests with `@pytest.mark.integration`.

## Phase 1: Baseline & Red-Phase Tests
- [ ] Run existing baseline suite to confirm green state: `pytest -m "not slow"`
- [ ] Create/update unit tests in `tests/unit/<domain>/test_<module>.py` covering `REQ-001-S1`, `REQ-001-S2`
- [ ] Create/update integration tests in `tests/integration/<domain>/test_<feature>_api.py` covering `REQ-002-S1`, `REQ-002-S2`
- [ ] Run new tests to verify they fail for the expected reason (red phase): `pytest tests/unit/<domain>/ tests/integration/<domain>/`

## Phase 2: Implementation
- [ ] Implement domain logic in `src/<package>/<module>.py`
- [ ] Update API/service boundary and schema validation (Pydantic / FastAPI / etc.)
- [ ] Apply database migration or SQL query updates (if applicable)

## Phase 3: Verification & Regression Gate
- [ ] Run targeted unit and integration tests with coverage:
      `pytest tests/unit/<domain>/ tests/integration/<domain>/ --cov=src/<package> --cov-report=term-missing`
- [ ] Run full regression suite to ensure no downstream breakage: `pytest`
- [ ] Update the Verification & Test Mapping table in `specs/<domain>/spec.md` with exact `nodeid` paths
- [ ] Ready for `/opsx:verify` and `/opsx:archive`
```

2. OpenSpec tasks.md Template: TypeScript / Vitest

Designed for fast, deterministic vitest run execution (avoiding watch mode so agents don't hang in interactive terminals).

```markdown
# Tasks: <Change Name>

## Execution Rules for Agent
- Always invoke Vitest in CI/single-run mode (`npx vitest run`), never interactive watch mode.
- Include the delta spec Scenario ID in each `it(...)` / `test(...)` description (e.g., `it('[REQ-001-S1] rejects expired tokens', ...)`).
- Enforce strict TypeScript type-checking (`tsc --noEmit`) alongside test execution.

## Phase 1: Baseline & Red-Phase Tests
- [ ] Verify clean baseline: `npm run typecheck && npx vitest run`
- [ ] Add unit tests in `src/<domain>/__tests__/<module>.unit.test.ts` for `REQ-001-S1`, `REQ-001-S2`
- [ ] Add integration/contract tests in `src/<domain>/__tests__/<feature>.int.test.ts` for `REQ-002-S1`, `REQ-002-S2`
- [ ] Confirm red-phase failure on new specs: `npx vitest run src/<domain>/__tests__/`

## Phase 2: Implementation
- [ ] Implement core TypeScript module changes in `src/<domain>/<module>.ts`
- [ ] Update API handlers, Zod/OpenAPI schemas, or UI state hooks
- [ ] Remove obsolete code and tests for any `REMOVED` requirements in `spec.md`

## Phase 3: Verification & Regression Gate
- [ ] Run scoped tests with coverage threshold check:
      `npx vitest run src/<domain>/__tests__/ --coverage`
- [ ] Run full typecheck, linter, and regression suite:
      `npm run typecheck && npm run lint && npx vitest run`
- [ ] Update the Verification & Test Mapping table in `specs/<domain>/spec.md` with exact file + test names
- [ ] Ready for `/opsx:verify` and `/opsx:archive`
```

3. Enterprise Test Frameworks Adapted for AI-Assisted SDLC

In an AI-assisted workflow, agents excel at generating boilerplate test cases, but they also tend to hallucinate mocks, write brittle assertions, or overfit tests to their own buggy code. Choosing frameworks with strong declarative contracts, real ephemeral environments, and deterministic CLI output prevents those failure modes.

Cross-Stack Framework Picks

• Python (pytest + Hypothesis + Testcontainers):
	• pytest: Concise fixture dependency injection and rich failure diffs give LLM agents high-signal context when self-healing failing tests.
	• Hypothesis (Property-Based Testing): Instead of asking an agent to invent 10 edge-case inputs, feed your spec invariants into Hypothesis to fuzz hundreds of boundary cases automatically.
	• Testcontainers (Python): Spins up real Dockerized Postgres/Redis/Kafka instances during integration tests so agents don't invent inaccurate SQL mocks.
• Java (JUnit 5 + ArchUnit + Testcontainers + RestAssured):
	• JUnit 5 + AssertJ: Parameterized tests (@ParameterizedTest with @CsvSource or @MethodSource) map cleanly 1-to-1 to OpenSpec scenario tables.
	• ArchUnit: Acts as executable constitution.md rules for Java—enforcing layering, package boundaries, and dependency rules in CI so AI-generated PRs cannot violate enterprise architecture.
	• Testcontainers (Java): Industry standard for testing Spring Boot / Micronaut services against real relational databases and message brokers.
• JavaScript / TypeScript (Vitest + MSW + Playwright):
	• Vitest: Near-instant startup, native TypeScript/ESM support, and structured JSON/console reporters make iterative agent test loops fast and low-token.
	• MSW (Mock Service Worker): Intercepts HTTP/GraphQL calls at the network layer using realistic OpenAPI/typed handlers rather than fragile function-level mocks.
	• Playwright: Provides deterministic auto-waiting, trace viewer artifacts, and accessible role-based locators (getByRole, getByTestId) that drastically reduce flaky AI-generated E2E tests.
• SQL & Data Layer (dbt tests / SQLGlot + pgTAP or tSQLt):
	• dbt Data Tests / Great Expectations: Expresses spec rules (not_null, unique, accepted_values, relationships) declaratively in YAML—matching spec-driven workflows directly.
	• pgTAP (PostgreSQL) / tSQLt (SQL Server): XUnit-style frameworks inside the database engine for testing stored procedures, triggers, and complex CTEs with automatic transaction rollback.

Four AI-Specific Testing Guardrails for Enterprise Teams

1. Contract-First Verification (Pact or OpenAPI Schema Validators): When an agent updates a Python or Java backend and a TypeScript frontend separately, consumer-driven contract tests catch schema drift before integration environments break.
2. Mutation Testing (mutmut for Python, PITest for Java, Stryker for JS/TS): AI agents often write high-coverage tests with weak assertions. Running mutation testing in nightly CI measures whether generated tests actually catch injected bugs.
3. Ephemeral Real Dependencies Over Mocks: Standardizing on Testcontainers across Python, Java, and Node/TS eliminates the #1 AI testing failure mode: tests passing against hallucinated mock behavior while failing against real SQL dialects.
4. Structured Machine-Readable Output: Configure runners to output compact failure summaries (e.g., pytest --tb=short -q, vitest run --reporter=dot, mvn test -Dsurefire.printSummary=true) so agent context windows aren't flooded with stack-trace noise.
If you'd like to build out the rest of your multi-language setup, let me know:
• Whether you want a Java / JUnit 5 + Testcontainers OpenSpec tasks.md template as well
• If you'd like a CI/CD verification pipeline example (e.g., GitHub Actions or GitLab CI) that enforces Spec Kit / OpenSpec gates alongside mutation or contract testing
