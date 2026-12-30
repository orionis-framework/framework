'use strict';

const assert = require('node:assert/strict');
const { test } = require('node:test');
const { inspectRun, mergePull, requiredJobs } = require('./merge-maintainer-pr.cjs');

const repository = { owner: 'orionis-framework', repo: 'framework' };
const upstream = { id: 80, full_name: 'orionis-framework/framework', owner: { login: repository.owner } };
const fork = { id: 81, full_name: 'developer/framework', owner: { login: 'developer' } };
const bot = { id: 375561620, login: 'orionis-framework-automation[bot]', type: 'Bot' };
const sha = 'a'.repeat(40);
const otherSha = 'b'.repeat(40);
const workflowId = 154109006;

function fixture({ base = '1.x', role = 'maintain', source = upstream, sync = false } = {}) {
  const pr = {
    number: 17,
    state: 'open',
    draft: false,
    merged: false,
    user: sync ? { ...bot } : { id: 42, login: 'developer', type: 'User' },
    base: { ref: base, repo: upstream },
    head: { ref: sync ? '1.x' : 'feature', sha, repo: { ...source } },
  };
  const run = {
    id: 900,
    run_attempt: 1,
    event: 'pull_request',
    conclusion: 'success',
    path: '.github/workflows/test.yml',
    workflow_id: workflowId,
    actor: { login: pr.user.login },
    head_repository: { ...source },
    head_branch: pr.head.ref,
    head_sha: sha,
    pull_requests: [{ number: pr.number, head: { sha }, base: { ref: base } }],
  };
  const jobs = requiredJobs.map((name) => ({ name, conclusion: 'success' }));
  const merges = [];
  const actions = {
    async getWorkflow(input) {
      assert.deepEqual(input, { ...repository, workflow_id: 'test.yml' });
      return { data: { id: workflowId } };
    },
    async listJobsForWorkflowRun(input) {
      assert.equal(input.run_id, run.id);
      assert.equal(input.filter, 'latest');
      return jobs;
    },
  };
  const pulls = {
    async list(input) {
      assert.equal(input.state, 'open');
      assert.equal(input.head, `${source.owner.login}:${pr.head.ref}`);
      return [pr];
    },
    async get({ pull_number }) {
      assert.equal(pull_number, pr.number);
      return { data: structuredClone(pr) };
    },
    async merge(input) {
      merges.push(input);
      return { data: { merged: true } };
    },
  };
  const repos = {
    async getCollaboratorPermissionLevel({ username }) {
      return { data: { role_name: username === pr.user.login ? role : 'none' } };
    },
  };
  const github = {
    rest: { actions, pulls, repos },
    async paginate(list, options) {
      assert.equal(options.owner, repository.owner);
      assert.equal(options.repo, repository.repo);
      assert.ok(list === actions.listJobsForWorkflowRun || list === pulls.list);
      return list(options);
    },
  };
  const inspect = () => inspectRun({ github, repository, run });
  const merge = (candidate) => mergePull({ github, repository, candidate });
  return { run, pr, jobs, merges, pulls, repos, inspect, merge };
}

for (const [label, options] of [
  ['maintainer targeting 1.x', {}],
  ['administrator targeting master', { base: 'master', role: 'admin' }],
  ['internal 1.x synchronization', { base: 'master', sync: true, role: 'none' }],
]) {
  test(`merge a tested ${label} using the exact head SHA`, async () => {
    const api = fixture(options);
    const candidate = await api.inspect();
    assert.deepEqual(candidate, { number: 17, sha, base: api.pr.base.ref, author: api.pr.user.id });
    assert.deepEqual(api.merges, []);
    assert.equal(await api.merge(candidate), true);
    assert.deepEqual(api.merges, [{ ...repository, pull_number: 17, sha, merge_method: 'merge' }]);
  });
}

test('resolve a maintainer fork when the event has no linked pull requests', async () => {
  const api = fixture({ source: fork });
  api.run.pull_requests = [];
  const candidate = await api.inspect();
  assert.deepEqual(candidate, { number: 17, sha, base: '1.x', author: 42 });
});

test('decline ambiguous fork requests and updates from non-maintainers', async () => {
  const api = fixture({ source: fork });
  api.run.pull_requests = [];
  api.pulls.list = async () => [api.pr, { ...api.pr, number: 18, base: { ref: 'master' } }];
  assert.equal(await api.inspect(), null);
  const updated = fixture({ source: fork });
  updated.run.actor.login = 'outside-collaborator';
  assert.equal(await updated.inspect(), null);
});

test('treat missing collaborators as external and propagate unexpected permission errors', async () => {
  const api = fixture();
  api.repos.getCollaboratorPermissionLevel = async () => {
    throw Object.assign(new Error('Not found'), { status: 404 });
  };
  assert.equal(await api.inspect(), null);
  api.repos.getCollaboratorPermissionLevel = async () => {
    throw Object.assign(new Error('Forbidden'), { status: 403 });
  };
  await assert.rejects(api.inspect, /Forbidden/);
  assert.deepEqual(api.merges, []);
});

test('require the author to hold a maintainer role even if a maintainer ran CI', async () => {
  for (const role of ['write', 'triage', 'read', 'none']) {
    const api = fixture({ role, source: fork });
    api.pr.author_association = 'MEMBER';
    api.run.actor.login = 'maintainer';
    api.repos.getCollaboratorPermissionLevel = async ({ username }) => ({
      data: { role_name: username === 'maintainer' ? 'admin' : role, permission: 'write' },
    });
    assert.equal(await api.inspect(), null, role);
    assert.deepEqual(api.merges, []);
  }
});

test('reject other events, failed runs and workflows impersonating the test suite', async () => {
  for (const change of [
    { event: 'push' },
    { conclusion: 'cancelled' },
    { conclusion: 'failure' },
    { path: '.github/workflows/other.yml' },
    { workflow_id: workflowId + 1 },
  ]) {
    const api = fixture();
    Object.assign(api.run, change);
    assert.equal(await api.inspect(), null, JSON.stringify(change));
  }
});

test('require all mandatory jobs and leave macOS optional', async () => {
  assert.equal(new Set(requiredJobs).size, 14);
  assert.ok(requiredJobs.includes('Required PR suites'));
  assert.ok(requiredJobs.includes('quality'));
  assert.ok(!requiredJobs.some((name) => /macos/i.test(name)));
  for (const conclusion of ['skipped', 'cancelled', 'failure', null, 'missing']) {
    const api = fixture();
    const job = api.jobs.shift();
    if (conclusion !== 'missing') api.jobs.push({ ...job, conclusion });
    assert.equal(await api.inspect(), null, String(conclusion));
  }
  const duplicate = fixture();
  duplicate.jobs.push({ ...duplicate.jobs[0] });
  assert.equal(await duplicate.inspect(), null);
});

test('reject stale heads, different source branches, mismatched repositories and invalid bases', async () => {
  for (const update of [
    (pr) => { pr.head.sha = otherSha; },
    (pr) => { pr.head.ref = 'other'; },
    (pr) => { pr.head.repo = fork; },
    (pr) => { pr.base.repo = fork; },
    (pr) => { pr.draft = true; },
    (pr) => { pr.state = 'closed'; },
  ]) {
    const api = fixture();
    update(api.pr);
    assert.equal(await api.inspect(), null, update.toString());
  }
  assert.equal(await fixture({ base: 'development' }).inspect(), null);
});

test('limit bot privileges to the known application and its internal 1.x to master PR', async () => {
  for (const change of [{ id: 1 }, { login: 'another[bot]' }, { type: 'User' }]) {
    const api = fixture({ base: 'master', sync: true, role: 'none' });
    Object.assign(api.pr.user, change);
    assert.equal(await api.inspect(), null, JSON.stringify(change));
  }
  const external = fixture({ base: 'master', sync: true, source: fork, role: 'none' });
  assert.equal(await external.inspect(), null);
  assert.equal(await fixture({ sync: true, role: 'none' }).inspect(), null);
});

test('recheck the exact candidate after inspecting CI and before writing', async () => {
  for (const update of [
    (pr) => { pr.head.sha = otherSha; },
    (pr) => { pr.base.ref = 'master'; },
    (pr) => { pr.user.id++; },
    (pr) => { pr.draft = true; },
    (pr) => { pr.state = 'closed'; },
    (pr) => { pr.merged = true; },
  ]) {
    const api = fixture();
    const candidate = await api.inspect();
    assert.ok(candidate);
    update(api.pr);
    assert.equal(await api.merge(candidate), false);
    assert.deepEqual(api.merges, [], update.toString());
  }
});

test('report a declined merge without retrying on a different SHA', async () => {
  const api = fixture();
  const candidate = await api.inspect();
  let attempts = 0;
  api.pulls.merge = async (input) => {
    attempts++;
    assert.equal(input.sha, sha);
    return { data: { merged: false, message: 'Branch protection blocked this merge' } };
  };
  await assert.rejects(api.merge(candidate), /Branch protection/);
  assert.equal(attempts, 1);
});
