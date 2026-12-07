import assert from 'node:assert/strict'
import { test } from 'node:test'
import { collect, inspectPull, reviewState, summarize, workingDays } from '../process-monitor.mjs'

const now = '2026-12-07T12:00:00Z'
const pull = {
  number: 7, user: { login: 'author' }, state: 'open', draft: false,
  created_at: '2026-12-03T12:00:00Z', additions: 501, deletions: 0,
  changed_files: 2, mergeable: false, body: 'Refs #209\nDoR\nValidation: pending',
}

test('weekends are excluded from advisory PR age', () => {
  assert.equal(workingDays('2026-12-04T12:00:00Z', now), 1)
  assert.equal(workingDays(now, '2026-12-04T12:00:00Z'), 0)
})

test('large, overdue and conflicting PRs emit advisory evidence', () => {
  const result = inspectPull(pull, [], now)
  assert.deepEqual(result.alerts, ['large-change', 'overdue', 'review-pending', 'integration-conflict'])
  assert.deepEqual(result.linked_issues, ['#209'])
  assert.equal(result.readiness_section_present, true)
  assert.equal(result.evidence_section_present, true)
})

test('draft and unknown mergeability do not invent review or conflict failures', () => {
  const result = inspectPull({ ...pull, draft: true, mergeable: null, additions: 1 }, [], now)
  assert.deepEqual(result.alerts, [])
})

test('author approval and dismissed reviews do not count as independent approval', () => {
  const reviews = [
    { user: { login: 'pending-peer' }, state: 'PENDING', submitted_at: null },
    { user: { login: 'author' }, state: 'APPROVED', submitted_at: '2026-12-01' },
    { user: { login: 'peer' }, state: 'APPROVED', submitted_at: '2026-12-01' },
    { user: { login: 'peer' }, state: 'DISMISSED', submitted_at: '2026-12-02' },
  ]
  assert.equal(reviewState(reviews, 'author').approvals, 0)
})

test('no samples returns unknown metrics rather than a zero failure rate', () => {
  const result = summarize([], [])
  assert.equal(result.ci_failure_rate, null)
  assert.equal(result.pr_duration_hours.median, null)
})

test('failed run denominator excludes cancelled runs', () => {
  const runs = ['success', 'failure', 'cancelled'].map(conclusion => ({ status: 'completed', conclusion }))
  assert.equal(summarize([], runs).ci_failure_rate, 0.5)
})

test('API collection paginates reviews and records actual job duration', async () => {
  const api = async path => {
    if (path.startsWith('/pulls?')) return [{ ...pull, updated_at: now }]
    if (path === '/pulls/7') return pull
    if (path.includes('/reviews?')) return []
    if (path.includes('/actions/workflows/')) return { workflow_runs: [
      { id: 9, status: 'completed', conclusion: 'failure', head_sha: 'fixture-sha', created_at: now },
    ] }
    if (path.includes('/actions/runs/9/jobs')) return { total_count: 1, jobs: [
      { name: 'Commit Build', conclusion: 'failure', started_at: '2026-12-07T12:00:00Z', completed_at: '2026-12-07T12:02:00Z' },
    ] }
    throw new Error('Unexpected API request: ' + path)
  }
  const result = await collect(api, '2026-12-01T00:00:00Z', now)
  assert.equal(result.runs[0].jobs[0].duration_seconds, 120)
  assert.deepEqual(result.completeness, { pulls: true, runs: true })
})
