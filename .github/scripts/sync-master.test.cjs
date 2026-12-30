'use strict';

const assert = require('node:assert/strict');
const { test } = require('node:test');
const proposeRelease = require('./sync-master.cjs');

const repository = { owner: 'orionis-framework', repo: 'framework' };
const pr = { number: 18 };

function fixture(t, { open = [], diff = { ahead_by: 1, files: [{}] }, status } = {}) {
  const pulls = {
    list: t.mock.fn(async (params) => {
      assert.deepEqual(params, {
        ...repository, state: 'open', base: 'master', head: 'orionis-framework:1.x',
      });
      return { data: open.splice(0, 1).filter(Boolean) };
    }),
    create: t.mock.fn(async (params) => {
      assert.equal(params.head, '1.x');
      assert.equal(params.base, 'master');
      if (status) throw Object.assign(new Error('Cannot open request'), { status });
      return { data: pr };
    }),
  };
  const compare = t.mock.fn(async ({ basehead }) => {
    assert.equal(basehead, 'master...1.x');
    return { data: diff };
  });
  const github = { rest: { pulls, repos: { compareCommitsWithBasehead: compare } } };
  return { run: () => proposeRelease({ github, repository }), pulls, compare };
}

test('open a synchronization request only for release changes', async (t) => {
  const { run, pulls } = fixture(t);
  assert.deepEqual(await run(), pr);
  assert.equal(pulls.create.mock.callCount(), 1);
  for (const diff of [{ ahead_by: 0, files: [{}] }, { ahead_by: 2, files: [] }]) {
    const unchanged = fixture(t, { diff });
    assert.equal(await unchanged.run(), null);
    assert.equal(unchanged.pulls.create.mock.callCount(), 0);
  }
});

test('reuse an open request without comparing or writing', async (t) => {
  const { run, pulls, compare } = fixture(t, { open: [pr] });
  assert.deepEqual(await run(), pr);
  assert.equal(compare.mock.callCount(), 0);
  assert.equal(pulls.create.mock.callCount(), 0);
});

test('accept a concurrent request without masking validation or permission failures', async (t) => {
  const race = fixture(t, { open: [null, pr], status: 422 });
  assert.deepEqual(await race.run(), pr);
  assert.equal(race.pulls.list.mock.callCount(), 2);
  for (const status of [403, 422]) {
    const unavailable = fixture(t, { status });
    await assert.rejects(unavailable.run(), { status });
    assert.equal(unavailable.pulls.list.mock.callCount(), status === 422 ? 2 : 1);
  }
});
