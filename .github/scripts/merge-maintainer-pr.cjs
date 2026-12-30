'use strict';

const automation = 'orionis-framework-automation[bot]';
const targets = ['master', '1.x'];
const requiredJobs = [
  'quality',
  'Distributed storage, queues and HTTP rate limits',
  'Swagger UI, Live and DevTools',
  'Required PR suites',
  ...['ubuntu-latest', 'windows-latest'].flatMap((os) =>
    ['Public suites', 'Without optional providers', 'Inertia vue', 'Inertia react', 'Inertia svelte']
      .map((suite) => `platforms / ${suite} (${os})`),
  ),
];

async function isMaintainer(github, repository, username) {
  if (!username) return false;
  try {
    const { data } = await github.rest.repos.getCollaboratorPermissionLevel({
      ...repository, username,
    });
    // The legacy 'permission' field maps maintain to write.
    return ['admin', 'maintain'].includes(data.role_name);
  } catch (error) {
    if (error.status === 404) return false;
    throw error;
  }
}

function matches(pr, repository, sha, base) {
  return pr.state === 'open' && !pr.merged && !pr.draft &&
    pr.base.repo.full_name === `${repository.owner}/${repository.repo}` &&
    targets.includes(base) && pr.base.ref === base && pr.head.sha === sha;
}

async function findPull(github, repository, run) {
  // GitHub can omit the pull_requests array for forks. Never guess by SHA alone.
  let links = run.pull_requests;
  if (!links?.length) {
    links = await github.paginate(github.rest.pulls.list, {
      ...repository, state: 'open', per_page: 100,
      head: `${run.head_repository.owner.login}:${run.head_branch}`,
    });
  }
  const matching = links.filter((item) =>
    targets.includes(item.base.ref) && item.head.sha === run.head_sha);
  if (matching.length !== 1) return null;
  const [link] = matching;
  const { data: pr } = await github.rest.pulls.get({ ...repository, pull_number: link.number });
  if (!matches(pr, repository, run.head_sha, link.base.ref) ||
      pr.head.repo?.id !== run.head_repository.id || pr.head.ref !== run.head_branch) return null;
  return pr;
}

async function inspectRun({ github, repository, run }) {
  if (run.event !== 'pull_request' || run.conclusion !== 'success' ||
      run.path !== '.github/workflows/test.yml' || !run.head_repository?.id ||
      !run.head_branch || !run.head_sha) return null;
  const { data: workflow } = await github.rest.actions.getWorkflow({
    ...repository, workflow_id: 'test.yml',
  });
  if (run.workflow_id !== workflow.id) return null;

  const pr = await findPull(github, repository, run);
  if (!pr) return null;
  // The only non-human author eligible for automatic merging is our internal sync.
  const sync = pr.user.type === 'Bot' && pr.user.id === 375561620 &&
    pr.user.login === automation && pr.head.repo.full_name === pr.base.repo.full_name &&
    pr.head.ref === '1.x' && pr.base.ref === 'master';
  if (!sync) {
    if (pr.user.type !== 'User' || !(await isMaintainer(github, repository, pr.user.login))) {
      return null;
    }
    // An external update to a maintainer's fork must not inherit their authority.
    if (run.actor?.login !== pr.user.login &&
        !(await isMaintainer(github, repository, run.actor?.login))) return null;
  }

  const jobs = await github.paginate(github.rest.actions.listJobsForWorkflowRun, {
    ...repository, run_id: run.id, filter: 'latest', per_page: 100,
  });
  for (const name of requiredJobs) {
    const checks = jobs.filter((job) => job.name === name);
    if (checks.length !== 1 || checks[0].conclusion !== 'success') return null;
  }
  return { number: pr.number, sha: pr.head.sha, base: pr.base.ref, author: pr.user.id };
}

async function mergePull({ github, repository, candidate }) {
  const request = { ...repository, pull_number: candidate.number };
  const { data: pr } = await github.rest.pulls.get(request);
  if (!matches(pr, repository, candidate.sha, candidate.base) ||
      pr.user.id !== candidate.author) return false;
  const { data } = await github.rest.pulls.merge({
    ...request, sha: candidate.sha, merge_method: 'merge',
  });
  if (!data.merged) throw new Error(data.message || 'GitHub declined the merge.');
  return true;
}

module.exports = { inspectRun, mergePull, requiredJobs };
