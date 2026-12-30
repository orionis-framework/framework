'use strict';

const automation = 'orionis-framework-automation[bot]';
const targets = ['master', '1.x'];
const gate = 'Required PR suites';
const requiredJobs = [
  'quality',
  'Distributed storage, queues and HTTP rate limits',
  'Swagger UI, Live and DevTools',
  gate,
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

function matches(pr, repository, sha, base, baseSha) {
  return pr.state === 'open' && !pr.merged && !pr.draft && Boolean(pr.head.repo) &&
    pr.base.repo.full_name === `${repository.owner}/${repository.repo}` &&
    targets.includes(base) && pr.base.ref === base && pr.head.sha === sha &&
    Boolean(pr.base.sha) && pr.base.sha === baseSha;
}

async function findPull(github, repository, run) {
  // GitHub can omit the pull_requests array for forks. Never guess by SHA alone.
  let links = run.pull_requests;
  if (!links?.length) {
    if (!run.head_repository.owner?.login) return null;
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
  if (!matches(pr, repository, run.head_sha, link.base.ref, link.base.sha ?? pr.base.sha) ||
      pr.head.repo?.id !== run.head_repository.id || pr.head.ref !== run.head_branch) return null;
  return pr;
}

function jobsPassed(jobs, { includeGate = true } = {}) {
  for (const name of requiredJobs) {
    // The aggregate job is still running when it checks its own dependencies.
    if (!includeGate && name === gate) continue;
    const checks = jobs.filter((job) => job.name === name);
    if (checks.length !== 1 || checks[0].conclusion !== 'success') return false;
  }
  return true;
}

// Verify the suite independently of who opened the pull request.
async function verifyRun({ github, repository, run }) {
  if (run.event !== 'pull_request' || run.conclusion !== 'success' ||
      run.path !== '.github/workflows/test.yml' || !run.head_repository?.id ||
      !run.head_branch || !run.head_sha || !run.id || !run.run_attempt) return false;
  const { actions } = github.rest;
  const { data: workflow } = await actions.getWorkflow({
    ...repository, workflow_id: 'test.yml',
  });
  if (run.workflow_id !== workflow.id) return false;

  const jobs = await github.paginate(actions.listJobsForWorkflowRun, {
    ...repository, run_id: run.id, filter: 'latest', per_page: 100,
  });
  if (!jobsPassed(jobs)) return false;

  // A rerun keeps its run ID. Never mix this event with another attempt's jobs.
  const { data: latest } = await actions.getWorkflowRun({ ...repository, run_id: run.id });
  return latest.status === 'completed' && latest.conclusion === 'success' &&
    latest.run_attempt === run.run_attempt && latest.workflow_id === workflow.id &&
    latest.event === run.event && latest.path === run.path && latest.head_sha === run.head_sha &&
    latest.head_branch === run.head_branch && latest.head_repository?.id === run.head_repository.id;
}

async function authorized(github, repository, pr, actor) {
  // The only non-human author eligible for automatic merging is our internal sync.
  if (pr.user.type === 'Bot') {
    return pr.user.id === 375561620 && pr.user.login === automation &&
      pr.head.repo.full_name === pr.base.repo.full_name &&
      pr.head.ref === '1.x' && pr.base.ref === 'master';
  }
  if (pr.user.type !== 'User' || !(await isMaintainer(github, repository, pr.user.login))) {
    return false;
  }
  // An external update to a maintainer's fork must not inherit their authority.
  return actor === pr.user.login || isMaintainer(github, repository, actor);
}

async function inspectRun({ github, repository, run }) {
  if (!(await verifyRun({ github, repository, run }))) return null;
  const pr = await findPull(github, repository, run);
  const actor = run.actor?.login;
  if (!pr || !(await authorized(github, repository, pr, actor))) return null;
  return {
    number: pr.number, sha: pr.head.sha, base: pr.base.ref, baseSha: pr.base.sha,
    author: pr.user.id, actor,
  };
}

async function isCurrent(github, repository, candidate) {
  const { data: pr } = await github.rest.pulls.get({ ...repository, pull_number: candidate.number });
  if (!matches(pr, repository, candidate.sha, candidate.base, candidate.baseSha) ||
      pr.user.id !== candidate.author || !(await authorized(github, repository, pr, candidate.actor))) {
    return false;
  }
  // The PR response can lag a push to the target branch. Read its ref immediately before merging.
  const { data: ref } = await github.rest.git.getRef({ ...repository, ref: `heads/${candidate.base}` });
  return ref.object.sha === candidate.baseSha;
}

async function mergePull({ github, repository, candidate }) {
  if (!(await isCurrent(github, repository, candidate))) return false;
  try {
    const { data } = await github.rest.pulls.merge({
      ...repository, pull_number: candidate.number, sha: candidate.sha, merge_method: 'merge',
    });
    if (!data.merged) throw new Error(data.message || 'GitHub declined the merge.');
    return true;
  } catch (error) {
    if ([405, 409].includes(error.status) && !(await isCurrent(github, repository, candidate))) {
      return false;
    }
    throw error;
  }
}

module.exports = { inspectRun, jobsPassed, mergePull, requiredJobs, verifyRun };
