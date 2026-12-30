'use strict';

const assert = require('node:assert/strict');
const { mkdir, mkdtemp, readFile, rm, writeFile } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { test } = require('node:test');
const publish = require('./publish-http-results.cjs');

const source = join(__dirname, '../../benchmarks/results');
const files = [
  'environment.json', 'summary.json', 'summary.csv', 'summary.md',
  ...[1, 2, 3, 4].map((count) => 'throughput-' + count + '-workers.svg'),
];
const repo = { owner: 'orionis-framework', repo: 'framework' };
const url = 'https://github.com/orionis-framework/framework';
const newer = 'a'.repeat(40);

async function fixture(t) {
  const directory = await mkdtemp(join(tmpdir(), 'orionis-http-publish-'));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const write = (name, text) => writeFile(join(directory, name), text);
  const originals = {};
  for (const name of files) {
    originals[name] = await readFile(join(source, name), 'utf8');
    await write(name, originals[name]);
  }
  const env = JSON.parse(originals['environment.json']);
  const revision = env.commit;
  const context = { repo, runId: Number(env.run_url.split('/').pop()), serverUrl: 'https://github.com' };
  const warnings = [];
  const notices = [];
  const links = [];
  const core = {
    warning: (message) => warnings.push(message),
    notice: (message) => notices.push(message),
    summary: { addLink: (_, href) => ({ write: () => links.push(href) }) },
  };
  const git = {
    getRef: t.mock.fn(async () => ({ data: { object: { sha: revision } } })),
    getCommit: t.mock.fn(async () => ({ data: { tree: { sha: 'base' } } })),
    createTree: t.mock.fn(async () => ({ data: { sha: 'updated' } })),
    createCommit: t.mock.fn(async () => ({ data: { sha: 'published' } })),
    updateRef: t.mock.fn(async () => {}),
  };
  const run = (options) => publish({ github: { rest: { git } }, context, core, revision, directory, ...options });
  return { run, directory, revision, git, write, originals, warnings, notices, links };
}

test('publish only the eight public reports from a complete comparison, without forcing the ref', async (t) => {
  const { run, git, write, originals, revision, links } = await fixture(t);
  await write('diagnostics.json', '{}');
  await write('commands.json', '[]');
  await run();
  assert.deepEqual(git.getCommit.mock.calls[0].arguments[0], { ...repo, commit_sha: revision });
  const tree = files.map((name) => ({
    path: 'benchmarks/results/' + name, mode: '100644', type: 'blob', content: originals[name],
  }));
  assert.deepEqual(git.createTree.mock.calls[0].arguments[0], { ...repo, base_tree: 'base', tree });
  const commit = git.createCommit.mock.calls[0].arguments[0];
  assert.deepEqual(commit.parents, [revision]);
  assert.equal(commit.tree, 'updated');
  assert.ok(commit.message.includes(JSON.parse(originals['environment.json']).run_url));
  assert.deepEqual(git.updateRef.mock.calls[0].arguments[0], {
    ...repo, ref: 'heads/1.x', sha: 'published', force: false,
  });
  assert.deepEqual(links, [url + '/tree/1.x/benchmarks/results']);
});

test('reject incomplete metadata, dirty trees and measurements from another run or revision', async (t) => {
  const { run, git, write, originals } = await fixture(t);
  await assert.rejects(run({ revision: 'abc' }), /commit SHA/);
  const env = JSON.parse(originals['environment.json']);
  for (const change of [
    { dirty: true }, { dirty: null }, { commit: newer }, { run_url: 'another run' },
    { recorded_at: 'invalid' }, { versions: {} }, { logical_cpus: 0 }, { uv_lock_sha256: '' },
  ]) {
    await write('environment.json', JSON.stringify({ ...env, ...change }));
    await assert.rejects(run(), /environment/);
  }
  assert.equal(git.getCommit.mock.callCount(), 0);
});

test('reject invalid schema, incomplete or duplicate configurations and failed metrics', async (t) => {
  const { run, git, write, originals } = await fixture(t);
  for (const mutate of [
    (s) => { s.schema_version = 1; },
    (s) => { s.error = 'failed'; },
    (s) => { s.settings.workers.pop(); },
    (s) => { s.settings.frameworks[0] = 'other'; },
    (s) => { s.results.pop(); },
    (s) => { s.results[1] = s.results[0]; },
    (s) => { s.results[0].interface = 'other'; },
    (s) => { s.results[0].workers = '1'; },
    (s) => { s.results[0].framework = 'other'; },
    (s) => { s.results[0].status = 'failed'; },
    (s) => { s.results[0].requests = 0; },
    (s) => { s.results[0].errors = 1; },
    (s) => { s.results[0].requests_per_second = -1; },
    (s) => { s.results[0].mean_latency_ms = null; },
    (s) => { s.results[0].p95_latency_ms = -1; },
    (s) => { delete s.results[0].p99_latency_ms; },
  ]) {
    const summary = JSON.parse(originals['summary.json']);
    mutate(summary);
    await write('summary.json', JSON.stringify(summary));
    await assert.rejects(run(), /matrix|configuration|framework|metrics/, mutate.toString());
  }
  assert.equal(git.createTree.mock.callCount(), 0);
});

test('reject malformed, missing, oversized and inconsistent public files before writing', async (t) => {
  const { run, directory, git, write, originals } = await fixture(t);
  for (const [name, content] of [
    ['summary.json', '{'], ['summary.md', ''], ['summary.md', 'x'.repeat(2 * 1024 * 1024 + 1)],
    ['summary.csv', originals['summary.csv'].replace('orionis-asgi', 'other')],
    ['summary.md', originals['summary.md'].replace('orionis-rsgi', 'other')],
    ['throughput-1-workers.svg', originals['throughput-2-workers.svg']],
  ]) {
    await write(name, content);
    await assert.rejects(run());
    await write(name, originals[name]);
  }
  const path = join(directory, 'throughput-4-workers.svg');
  await rm(path);
  await assert.rejects(run(), { code: 'ENOENT' });
  await mkdir(path);
  await assert.rejects(run(), /Invalid report/);
  assert.equal(git.createTree.mock.callCount(), 0);
});

test('skip stale measurements and identical trees without creating a commit', async (t) => {
  const { run, git, warnings, notices } = await fixture(t);
  git.getRef.mock.mockImplementationOnce(async () => ({ data: { object: { sha: newer } } }));
  await run();
  assert.equal(warnings.length, 1);
  assert.equal(git.createTree.mock.callCount(), 0);
  git.createTree.mock.mockImplementationOnce(async () => ({ data: { sha: 'base' } }));
  await run();
  assert.equal(notices.length, 1);
  assert.equal(git.createCommit.mock.callCount(), 0);
});

for (const status of [409, 422, 403]) {
  test('warn only for a confirmed concurrent update on HTTP ' + status, async (t) => {
    const { run, git, warnings, links } = await fixture(t);
    const error = Object.assign(new Error('update failed'), { status });
    git.updateRef.mock.mockImplementation(async () => { throw error; });
    await assert.rejects(run(), (caught) => caught === error);
    assert.equal(warnings.length, 0);
    if (status === 403) {
      assert.equal(git.getRef.mock.callCount(), 1);
    } else {
      assert.equal(git.getRef.mock.callCount(), 2);
      git.getRef.mock.mockImplementationOnce(async () => ({ data: { object: { sha: newer } } }), 3);
      await run();
      assert.equal(git.getRef.mock.callCount(), 4);
      assert.equal(warnings.length, 1);
      assert.equal(git.updateRef.mock.callCount(), 2);
    }
    assert.deepEqual(links, []);
  });
}
