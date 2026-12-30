'use strict';

const assert = require('node:assert/strict');
const { test } = require('node:test');
const closeInactive = require('./close-inactive-prs.cjs');

const repository = { owner: 'orionis-framework', repo: 'framework' };
const now = Date.parse('2026-04-01T09:23:00Z');
const threshold = Date.parse('2026-03-02T09:23:00Z');

function pull(number, offset = -1) {
  return {
    number,
    state: 'open',
    created_at: '2025-10-01T00:00:00Z',
    updated_at: new Date(threshold + offset).toISOString(),
  };
}

function fixture(requests) {
  const checked = [];
  const closed = [];
  const comments = [];
  const errors = [];
  const pulls = {
    list: async () => requests.filter((pr) => pr.state === 'open'),
    async get({ pull_number }) {
      checked.push(pull_number);
      return { data: requests.find((pr) => pr.number === pull_number) };
    },
    async update(input) {
      const { pull_number } = input;
      assert.deepEqual(input, { ...repository, pull_number, state: 'closed' });
      closed.push(pull_number);
      const pr = requests.find((item) => item.number === pull_number);
      pr.state = 'closed';
      return { data: pr };
    },
  };
  const issues = {
    async createComment(input) {
      assert.equal(input.owner, repository.owner);
      assert.equal(input.repo, repository.repo);
      assert.ok(closed.includes(input.issue_number));
      comments.push(input);
    },
  };
  const paginate = {
    async *iterator(list, options) {
      assert.equal(list, pulls.list);
      assert.deepEqual(options, { ...repository, state: 'open', per_page: 100 });
      for (let start = 0; ; start += options.per_page) {
        const data = (await list()).slice(start, start + options.per_page);
        if (!data.length) return;
        yield { data };
      }
    },
  };
  const github = { rest: { pulls, issues }, paginate };
  const core = { info() {}, error: (message) => errors.push(message) };
  const run = () => closeInactive({ github, repository, core, now });
  return { run, checked, closed, comments, errors, pulls, issues };
}

test('use updated_at and require strictly more than 30 days, even on old drafts and forks', async () => {
  const api = fixture([
    { ...pull(1), draft: true, head: { repo: { fork: true } }, base: { ref: '1.x' } },
    pull(2, 0),
    pull(3, 1),
    { ...pull(4), updated_at: 'invalid' },
    { ...pull(5), updated_at: undefined },
    { ...pull(6), base: { ref: 'master' } },
  ]);
  await api.run();
  await api.run();
  assert.deepEqual(api.checked, [1, 6]);
  assert.deepEqual(api.closed, [1, 6]);
  assert.deepEqual(api.comments.map((item) => item.issue_number), [1, 6]);
  assert.match(api.comments[0].body, /Thank you.*more than 30 days.*acceptance.*without merging.*reopen/s);
});

test('collect all pages before closing so the shrinking list cannot skip a PR', async () => {
  const requests = Array.from({ length: 205 }, (_, i) => pull(i + 1));
  const api = fixture(requests);
  await api.run();
  assert.deepEqual(api.closed, requests.map((pr) => pr.number));
  assert.equal(api.comments.length, 205);
});

test('skip requests updated, closed or merged while enumerating candidates', async () => {
  const api = fixture([pull(1), pull(2), pull(3)]);
  const current = [
    pull(1, 1),
    { ...pull(2), state: 'closed' },
    { ...pull(3), merged_at: '2026-04-01T09:22:00Z' },
  ];
  api.pulls.get = async ({ pull_number }) => ({ data: current[pull_number - 1] });
  await api.run();
  assert.deepEqual(api.closed, []);
  assert.deepEqual(api.comments, []);
});

test('do not post a closure message when a merge wins the final race', async () => {
  const api = fixture([pull(1)]);
  api.pulls.update = async () => ({ data: { state: 'closed', merged: true } });
  await api.run();
  assert.deepEqual(api.comments, []);
});

test('make no changes when a later page cannot be listed', async () => {
  const api = fixture([pull(1)]);
  let first = true;
  api.pulls.list = async () => {
    if (!first) throw new Error('Listing failed');
    first = false;
    return [pull(1)];
  };
  await assert.rejects(api.run, /Listing failed/);
  assert.deepEqual(api.closed, []);
  assert.deepEqual(api.comments, []);
});

test('report individual errors and continue processing unaffected PRs', async () => {
  const api = fixture([pull(1), pull(2), pull(3), pull(4)]);
  const { get, update } = api.pulls;
  const { createComment } = api.issues;
  api.pulls.get = async (input) => {
    if (input.pull_number === 1) throw new Error('Read failed');
    return get(input);
  };
  api.pulls.update = async (input) => {
    if (input.pull_number === 2) throw new Error('Close failed');
    return update(input);
  };
  api.issues.createComment = async (input) => {
    if (input.issue_number === 3) throw new Error('Comment failed');
    return createComment(input);
  };
  await assert.rejects(api.run, /1, 2, 3/);
  assert.deepEqual(api.closed, [3, 4]);
  assert.deepEqual(api.comments.map((item) => item.issue_number), [4]);
  assert.equal(api.errors.length, 3);
});
