'use strict';

// GitHub automatically includes later pushes in an existing branch PR.
module.exports = async function proposeRelease({ github, repository }) {
  const { owner, repo } = repository;
  const head = '1.x';
  const base = 'master';
  const { pulls, repos } = github.rest;
  async function findOpen() {
    const { data } = await pulls.list({ owner, repo, state: 'open', base, head: `${owner}:${head}` });
    return data[0];
  }

  const existing = await findOpen();
  if (existing) return existing;
  const { data: diff } = await repos.compareCommitsWithBasehead({
    owner, repo, basehead: `${base}...${head}`, per_page: 1,
  });
  if (!diff.ahead_by || !diff.files?.length) return null;
  try {
    const { data } = await pulls.create({
      owner, repo, head, base,
      title: 'Sync Orionis 1.x into master',
      body: 'This pull request tracks the current 1.x release line. It merges automatically after the mandatory suites pass. Later pushes update the same pull request.',
    });
    return data;
  } catch (error) {
    // A maintainer may have opened the same PR during the comparison.
    if (error.status !== 422) throw error;
    const concurrent = await findOpen();
    if (!concurrent) throw error;
    return concurrent;
  }
};
