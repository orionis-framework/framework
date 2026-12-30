'use strict';

const { setTimeout: delay } = require('node:timers/promises');

const inactivityLimit = 30 * 24 * 60 * 60 * 1000;
const message = [
  'Thank you for contributing to Orionis!',
  'This pull request went more than 30 days without an update, so the time allowed for ' +
    'acceptance has expired. We have closed it without merging.',
  'You are welcome to reopen it when you are ready to continue.',
].join('\n\n');

function isInactive(pr, cutoff) {
  return pr.state === 'open' && !pr.merged && !pr.merged_at && Date.parse(pr.updated_at) < cutoff;
}

async function thankContributor(github, request, updatedAt, pause) {
  const { issues } = github.rest;
  // A reopened PR can reach the inactivity limit again after an earlier closure.
  const body = `${message}\n\n<!-- orionis-inactive:${Date.parse(updatedAt)} -->`;
  const maxAttempts = 2;
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      await issues.createComment({ ...request, body });
      return;
    } catch (error) {
      if (error.status && error.status < 500 && error.status !== 408) throw error;
      // A lost response can mean GitHub already posted the comment. Never retry blindly.
      await pause(1000);
      const pages = github.paginate.iterator(issues.listComments, { ...request, per_page: 100 });
      for await (const { data } of pages) {
        if (data.some((item) => item.user?.login === 'github-actions[bot]' && item.body === body)) {
          return;
        }
      }
      if (attempt === maxAttempts) throw error;
    }
  }
}

module.exports = async function closeInactive({
  github, repository, core, now = Date.now(), pause = delay,
}) {
  const cutoff = now - inactivityLimit;
  const { pulls } = github.rest;
  const candidates = new Set();

  // Collect every page before closing anything, or the open list will shrink under us.
  for await (const { data } of github.paginate.iterator(pulls.list, {
    ...repository,
    state: 'open',
    per_page: 100,
  })) {
    for (const pr of data) {
      if (isInactive(pr, cutoff)) candidates.add(pr.number);
    }
  }

  const failures = [];
  for (const number of candidates) {
    const request = { ...repository, pull_number: number };
    let operation = 'recheck';
    try {
      const { data: current } = await pulls.get(request);
      if (!isInactive(current, cutoff)) continue;

      operation = 'close';
      const { data: closed } = await pulls.update({ ...request, state: 'closed' });
      if (closed.merged || closed.merged_at) continue;
      if (closed.state !== 'closed') throw new Error('GitHub did not confirm closure.');

      operation = 'post the thank-you comment on';
      await thankContributor(github, { ...repository, issue_number: number }, current.updated_at, pause);
      core.info(`Closed inactive pull request #${number}.`);
    } catch (error) {
      failures.push(number);
      const url = `https://github.com/${repository.owner}/${repository.repo}/pull/${number}`;
      core.error(`Could not ${operation} ${url}: ${error.message}`);
    }
  }
  if (failures.length) {
    throw new Error(`Failed to process pull requests: ${failures.join(', ')}.`);
  }
};
