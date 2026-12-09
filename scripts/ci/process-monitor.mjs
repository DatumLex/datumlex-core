// Read-only process evidence. Thresholds warn and never veto an exception.
import { mkdir, writeFile, appendFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'

export function workingDays(start, end) {
  let days = 0
  let cursor = new Date(start)
  const stop = new Date(end)
  if (!Number.isFinite(+cursor) || !Number.isFinite(+stop)) throw new Error('Invalid timestamp')
  while (cursor < stop) {
    const boundary = new Date(cursor)
    boundary.setUTCHours(24, 0, 0, 0)
    const next = new Date(Math.min(+boundary, +stop))
    if (![0, 6].includes(cursor.getUTCDay())) days += (next - cursor) / 86400000
    cursor = next
  }
  return days
}

export function reviewState(reviews, author) {
  const latest = new Map()
  for (const review of [...reviews].sort((a, b) => (a.submitted_at || '').localeCompare(b.submitted_at || ''))) {
    if (review.user?.login === author || review.state === 'COMMENTED' || review.state === 'PENDING') continue
    latest.set(review.user?.login, review.state)
  }
  return {
    approvals: [...latest.values()].filter(state => state === 'APPROVED').length,
    changesRequested: [...latest.values()].includes('CHANGES_REQUESTED'),
  }
}

export function inspectPull(pull, reviews, now, limits = { lines: 500, days: 1 }) {
  const review = reviewState(reviews, pull.user?.login)
  const age = workingDays(pull.created_at, pull.merged_at || pull.closed_at || now)
  const body = pull.body || ''
  const issues = [...new Set(body.match(/(?:[\w.-]+\/[\w.-]+)?#\d+|https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/issues\/\d+/g) || [])]
  const alerts = []
  const independent = reviews.filter(entry => entry.user?.login !== pull.user?.login && entry.submitted_at)
    .sort((a, b) => a.submitted_at.localeCompare(b.submitted_at))
  if (pull.additions + pull.deletions > limits.lines) alerts.push('large-change')
  if (pull.state === 'open' && !pull.draft && age > limits.days) alerts.push('overdue')
  if (pull.state === 'open' && !pull.draft && !review.approvals) alerts.push('review-pending')
  if (pull.mergeable === false) alerts.push('integration-conflict')
  if (pull.state === 'open' && !issues.length) alerts.push('task-link-missing')
  return {
    number: pull.number, author: pull.user?.login, state: pull.state, draft: pull.draft,
    created_at: pull.created_at, merged_at: pull.merged_at, closed_at: pull.closed_at,
    head_sha: pull.head?.sha, base: pull.base?.ref, lines: pull.additions + pull.deletions,
    files: pull.changed_files, age_working_days: +age.toFixed(3),
    review, requested_reviewers: (pull.requested_reviewers || []).map(user => user.login),
    first_independent_review_hours: independent.length ? (Date.parse(independent[0].submitted_at) - Date.parse(pull.created_at)) / 3600000 : null,
    mergeable: pull.mergeable, linked_issues: issues,
    readiness_section_present: /(?:readiness|definition of ready|\bDoR\b)/i.test(body),
    evidence_section_present: /(?:validation|evidence|definition of done|\bDoD\b)/i.test(body),
    alerts,
  }
}

export function summarize(pulls, runs) {
  const merged = pulls.filter(pull => pull.merged_at)
  const durations = merged.map(pull => (Date.parse(pull.merged_at) - Date.parse(pull.created_at)) / 3600000).sort((a, b) => a - b)
  const sizes = merged.map(pull => pull.lines).sort((a, b) => a - b)
  const quantile = (values, ratio) => values.length ? values[Math.max(0, Math.ceil(values.length * ratio) - 1)] : null
  const completed = runs.filter(run => run.status === 'completed' && !['cancelled', 'skipped', 'neutral'].includes(run.conclusion))
  const byDay = {}
  for (const pull of merged) {
    const key = pull.merged_at.slice(0, 10)
    const entry = byDay[key] ||= { merges: 0, authors: [] }
    entry.merges++
    if (!entry.authors.includes(pull.author)) entry.authors.push(pull.author)
  }
  return {
    merged_prs: merged.length, open_prs: pulls.filter(pull => pull.state === 'open').length,
    pr_duration_hours: { median: quantile(durations, 0.5), p90: quantile(durations, 0.9) },
    pr_size_lines: { median: quantile(sizes, 0.5), p90: quantile(sizes, 0.9) },
    merges_without_recorded_approval: merged.filter(pull => !pull.review.approvals).length,
    integration_conflicts: pulls.filter(pull => pull.mergeable === false).length,
    completed_ci_runs: completed.length,
    ci_failure_rate: completed.length ? completed.filter(run => ['failure', 'timed_out', 'action_required', 'startup_failure'].includes(run.conclusion)).length / completed.length : null,
    merges_by_utc_day: byDay,
  }
}

export async function collect(api, since, now, options = {}) {
  const excluded = new Set(options.excludedPRs || [])
  const excludedShas = new Set()
  const pulls = []
  let pullsComplete = false
  // Explicit bounds and a completeness flag prevent a partial sample being called a full audit.
  for (let page = 1; page <= 10; page++) {
    const batch = await api(`/pulls?state=all&base=main&sort=updated&direction=desc&per_page=100&page=${page}`)
    for (const item of batch) {
      if (excluded.has(item.number)) {
        for (const sha of [item.head?.sha, item.merge_commit_sha]) if (sha) excludedShas.add(sha)
        continue
      }
      if (item.state !== 'open' && Date.parse(item.updated_at) < Date.parse(since)) continue
      const pull = await api(`/pulls/${item.number}`)
      const reviews = []
      for (let reviewPage = 1; ; reviewPage++) {
        const entries = await api(`/pulls/${item.number}/reviews?per_page=100&page=${reviewPage}`)
        reviews.push(...entries)
        if (entries.length < 100) break
      }
      pulls.push(inspectPull(pull, reviews, now))
    }
    if (batch.length < 100) {
      pullsComplete = true
      break
    }
  }
  const runs = []
  let omittedRuns = 0
  let runsComplete = false
  for (let page = 1; page <= 10; page++) {
    const batch = await api(`/actions/workflows/testes.yml/runs?per_page=100&page=${page}&created=${encodeURIComponent('>=' + since.slice(0, 10))}`)
    for (const run of batch.workflow_runs) {
      const associations = run.pull_requests || []
      if (associations.some(pull => excluded.has(pull.number)) || excludedShas.has(run.head_sha)
          || (run.event === 'pull_request' && associations.length === 0 && excluded.size)) {
        omittedRuns++
        continue
      }
      const jobs = await api(`/actions/runs/${run.id}/jobs?per_page=100&filter=latest`)
      runs.push({ id: run.id, event: run.event, sha: run.head_sha, status: run.status,
        conclusion: run.conclusion, created_at: run.created_at, started_at: run.run_started_at,
        updated_at: run.updated_at,
        jobs: jobs.jobs.map(job => ({ name: job.name, conclusion: job.conclusion,
          started_at: job.started_at, completed_at: job.completed_at,
          duration_seconds: job.completed_at && job.started_at ? (Date.parse(job.completed_at) - Date.parse(job.started_at)) / 1000 : null })),
        jobs_complete: jobs.total_count <= 100,
      })
    }
    if (batch.workflow_runs.length < 100) { runsComplete = true; break }
  }
  const cohort = pulls.filter(pull => pull.merged_at && pull.merged_at >= since)
  return { collected_at: now, since, excluded_pull_requests: [...excluded], omitted_run_count: omittedRuns,
    completeness: { pulls: pullsComplete, runs: runsComplete },
    metrics: summarize([...cohort, ...pulls.filter(pull => pull.state === 'open')], runs), pulls, runs,
    limitations: ['Read-only GitHub evidence; no external reviews or PO acceptance inferred.',
      'Review states are current snapshots and can change after merge; they do not prove policy compliance at merge time.',
      'Excluded PRs and associated runs are omitted before aggregation; unassociated PR runs are omitted when exclusions apply.',
      'Age uses UTC weekdays, excluding weekends but not local holidays.',
      'Unknown mergeability remains unknown; approval counts do not replace branch protection.',
      'Historical comparisons use explicit date cohorts, not retrospective sprint attribution.',
      'Run update time is retained separately; job start/end measure execution, not queue time.',
      'Deployment and recovery metrics remain pending the separately authorized CD phase.'] }
}

async function main() {
  const now = new Date().toISOString()
  const since = process.env.MONITOR_SINCE || new Date(Date.now() - 100 * 86400000).toISOString()
  const repo = process.env.GITHUB_REPOSITORY
  const token = process.env.GH_TOKEN
  if (!repo || !token || !/^[\w.-]+\/[\w.-]+$/.test(repo)) throw new Error('Repository and read-only token required')
  const api = async path => {
    const response = await fetch(`https://api.github.com/repos/${repo}${path}`, {
      headers: { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
    })
    if (!response.ok) throw new Error(`GitHub API ${response.status} for ${path}`)
    return response.json()
  }
  const excludedPRs = (process.env.MONITOR_EXCLUDED_PRS || '').split(',').filter(Boolean).map(value => {
    if (!/^[1-9][0-9]*$/.test(value)) throw new Error('Invalid excluded PR number')
    return Number(value)
  })
  const report = await collect(api, since, now, { excludedPRs })
  await mkdir('output/ci', { recursive: true })
  await writeFile('output/ci/process.json', JSON.stringify(report, null, 2) + '\n')
  const summary = ['# Integration process evidence', `Collected: ${now}`, `Window starts: ${since}`, '',
    '| PR | Lines | Weekdays open | Recorded approvals | Alerts |', '|---|---:|---:|---:|---|',
    ...report.pulls.filter(pull => pull.state === 'open').map(pull =>
      `| #${pull.number} | ${pull.lines} | ${pull.age_working_days} | ${pull.review.approvals} | ${pull.alerts.join(', ') || 'none'} |`),
    '', '## Measured cohort', '```json', JSON.stringify(report.metrics, null, 2), '```',
    '', ...report.limitations.map(value => `- ${value}`),
    '- A section heading or issue link is evidence of presence only, not DoR/DoD acceptance.'].join('\n') + '\n'
  await writeFile('output/ci/process.md', summary)
  if (process.env.GITHUB_STEP_SUMMARY) await appendFile(process.env.GITHUB_STEP_SUMMARY, summary)
  for (const pull of report.pulls.filter(pull => pull.state === 'open')) {
    if (pull.alerts.length) console.log(`::warning title=PR ${pull.number} process alert::${pull.alerts.join(', ')}. Exceptions require a documented team decision.`)
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(error.message); process.exitCode = 1 })
}
