'use strict';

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

module.exports = async function closeInactive({ github, repository, core, now = Date.now() }) {
  const cutoff = now - inactivityLimit;
  const { pulls, issues } = github.rest;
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
      await issues.createComment({ ...repository, issue_number: number, body: message });
      core.info(`Closed inactive pull request #${number}.`);
    } catch (error) {
      failures.push(number);
      core.error(`Could not ${operation} #${number}: ${error.message}`);
    }
  }
  if (failures.length) {
    throw new Error(`Failed to process pull requests: ${failures.join(', ')}.`);
  }
};
