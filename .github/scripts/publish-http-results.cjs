'use strict';

const { lstat, readFile } = require('node:fs/promises');
const { join } = require('node:path');

const branch = '1.x';
const destination = 'benchmarks/results';
const frameworks = ['orionis-rsgi', 'orionis-asgi', 'fastapi', 'litestar', 'starlette'];
const workers = [1, 2, 3, 4];
const latencies = ['mean_latency_ms', 'p50_latency_ms', 'p95_latency_ms', 'p99_latency_ms'];
const chart = (count) => 'throughput-' + count + '-workers.svg';
const files = ['environment.json', 'summary.json', 'summary.csv', 'summary.md', ...workers.map(chart)];

function containsExactly(values, expected) {
  return Array.isArray(values) && values.length === expected.length &&
    expected.every((value) => values.includes(value));
}

function validateEnvironment(env, revision, runUrl) {
  const packages = ['orionis', 'granian', 'uvicorn', 'fastapi', 'litestar', 'starlette', 'oha'];
  const text = (value) => typeof value === 'string' && value.trim().length > 0;
  if (env?.commit !== revision || env.dirty !== false || env.run_url !== runUrl ||
      !text(env.recorded_at) || !Number.isFinite(Date.parse(env.recorded_at)) ||
      !text(env.cpu) || !text(env.python) || !text(env.os) || !text(env.architecture) ||
      !Number.isSafeInteger(env.logical_cpus) || env.logical_cpus < 1 ||
      !/^[0-9a-f]{64}$/.test(env.uv_lock_sha256) ||
      !packages.every((name) => text(env.versions?.[name]) &&
        !['not installed', 'not verified'].includes(env.versions[name]))) {
    throw new Error('Invalid environment or mismatched benchmark revision or run.');
  }
}

function validateSummary(summary) {
  if (summary?.schema_version !== 2 || 'error' in summary ||
      !containsExactly(summary.settings?.workers, workers) ||
      !containsExactly(summary.settings?.frameworks, frameworks) ||
      !Array.isArray(summary.results) || summary.results.length !== workers.length * frameworks.length) {
    throw new Error('Expected the complete HTTP comparison matrix in schema version 2.');
  }
  const seen = new Set();
  for (const row of summary.results) {
    if (!frameworks.includes(row?.framework) || !workers.includes(row.workers) ||
        row.interface !== (row.framework === 'orionis-rsgi' ? 'rsgi' : 'asgi')) {
      throw new Error('Unexpected framework, interface or worker count.');
    }
    const key = row.framework + '/' + row.workers;
    if (seen.has(key)) throw new Error('Duplicate benchmark configuration: ' + key);
    seen.add(key);
    if (row.status !== 'ok' || row.errors !== 0 ||
        !Number.isSafeInteger(row.requests) || row.requests < 1 ||
        !Number.isFinite(row.requests_per_second) || row.requests_per_second <= 0 ||
        !latencies.every((name) => Number.isFinite(row[name]) && row[name] >= 0) ||
        row.p50_latency_ms > row.p95_latency_ms || row.p95_latency_ms > row.p99_latency_ms) {
      throw new Error('Invalid benchmark metrics: ' + key);
    }
  }
}

function validateReports(reports, revision, runUrl) {
  validateEnvironment(JSON.parse(reports['environment.json']), revision, runUrl);
  const summary = JSON.parse(reports['summary.json']);
  validateSummary(summary);

  // The CSV generator emits only framework identifiers and numeric metrics.
  const columns = ['framework', 'interface', 'workers', 'status', 'requests_per_second',
    ...latencies, 'requests', 'errors'];
  const [header, ...rows] = reports['summary.csv'].trimEnd().split(/\r?\n/);
  const markdown = reports['summary.md'].trimEnd().split(/\r?\n/);
  if (header !== columns.join(',') || rows.length !== summary.results.length ||
      markdown[0] !== '# HTTP framework comparison' || markdown.length !== rows.length + 4) {
    throw new Error('Incomplete HTTP comparison tables.');
  }
  for (const [index, row] of summary.results.entries()) {
    const cells = rows[index].split(',');
    const matches = columns.every((name, i) => typeof row[name] === 'number'
      ? cells[i]?.trim() && Number(cells[i]) === row[name]
      : cells[i] === row[name]);
    const prefix = '| ' + [row.framework, row.interface, row.workers, row.status].join(' | ') + ' |';
    if (cells.length !== columns.length || !matches || !markdown[index + 4].startsWith(prefix)) {
      throw new Error('Benchmark tables disagree with summary.json.');
    }
  }
  for (const count of workers) {
    const svg = reports[chart(count)];
    const labels = Array.from(svg.matchAll(/<g data-framework="([^"]+)">/g), (match) => match[1]);
    const title = 'Throughput with ' + count + (count === 1 ? ' worker' : ' workers');
    if (!svg.startsWith('<svg ') || !svg.trimEnd().endsWith('</svg>') ||
        !svg.includes('<title id="title">' + title + '</title>') || !containsExactly(labels, frameworks)) {
      throw new Error('Invalid throughput chart: ' + chart(count));
    }
  }
}

async function readReports(directory) {
  if (!(await lstat(directory)).isDirectory()) throw new Error('Invalid artifact directory.');
  const reports = {};
  const decoder = new TextDecoder('utf-8', { fatal: true });
  // Never copy diagnostics, raw measurements or logs from the artifact into Git.
  for (const name of files) {
    const path = join(directory, name);
    const stat = await lstat(path);
    if (!stat.isFile() || !stat.size || stat.size > 2 * 1024 * 1024) {
      throw new Error('Invalid report: ' + name);
    }
    reports[name] = decoder.decode(await readFile(path));
  }
  return reports;
}

module.exports = async function publish({ github, context, core, revision, directory }) {
  if (!/^[0-9a-f]{40}$/.test(revision)) throw new Error('Invalid measured commit SHA.');
  const { owner, repo } = context.repo;
  const git = github.rest.git;
  const ref = 'heads/' + branch;
  const url = context.serverUrl + '/' + owner + '/' + repo;
  const runUrl = url + '/actions/runs/' + context.runId;
  async function advanced() {
    const { data } = await git.getRef({ owner, repo, ref });
    if (data.object.sha === revision) return false;
    core.warning('1.x advanced during the comparison. Retaining the measurements as an artifact only.');
    return true;
  }
  if (await advanced()) return;

  const reports = await readReports(directory);
  validateReports(reports, revision, runUrl);
  const { data: parent } = await git.getCommit({ owner, repo, commit_sha: revision });
  const tree = files.map((name) => ({
    path: destination + '/' + name, mode: '100644', type: 'blob', content: reports[name],
  }));
  const { data: updated } = await git.createTree({ owner, repo, base_tree: parent.tree.sha, tree });
  if (updated.sha === parent.tree.sha) {
    core.notice('The published reports are already up to date.');
    return;
  }
  const { data: commit } = await git.createCommit({
    owner, repo, tree: updated.sha, parents: [revision],
    message: 'Update HTTP benchmark results for ' + revision + '\n\n' + runUrl,
  });
  try {
    await git.updateRef({ owner, repo, ref, sha: commit.sha, force: false });
  } catch (error) {
    // A concurrent push can cause a non-fast-forward. Preserve genuine validation errors.
    if ([409, 422].includes(error.status) && await advanced()) return;
    throw error;
  }
  await core.summary.addLink('Published HTTP reports', url + '/tree/' + branch + '/' + destination).write();
};
