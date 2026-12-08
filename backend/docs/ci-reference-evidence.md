# Reference and NLP integrity

The two-stage `DatumLex CI` workflow in `.github/workflows/testes.yml`
replaces the former separate reference/NLP workflow. The complete PostgreSQL
regression retains the existing idempotency, cache, Unicode quotation/offset,
source identity, immutable history, transactional rejection and concurrent review
tests, including legal chat. Synthetic fixtures are engineering evidence, not
legal approval or proof of corpus completeness.

The required check names remain stable:

- `Test 1 - Reference idempotency`
- `Test 3 - NLP evidence integrity`

Both now aggregate the single Commit Build and PostgreSQL/frontend and Windows
Secondary Builds. They run with `always()` and fail unless every mandatory
prerequisite succeeds, including when a prerequisite is skipped or cancelled.
The tests execute in those stages instead of duplicate independent workflows.

See [CI operation and review](../../docs/operations/CONTINUOUS-INTEGRATION.md)
for reproducible commands, exact inherited lint debt, branch protections,
test evidence, safe demonstrations and the pre-merge Render risk.

No deployment credentials, real warehouse data or source collection are used.
Hosted execution and actual protected-merge demonstrations remain pending
authorized publication; local gate tests do not prove remote enforcement.
