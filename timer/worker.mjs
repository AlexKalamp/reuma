// Backup timer, a Cloudflare Worker. GitHub can start scheduled jobs late or skip them, so this
// asks GitHub to start each job half an hour or so after its own schedule. A second run is
// harmless: the jobs save a record once and exit if it is there.
//
// Cron: "47 * * * *". Cloudflare counts in UTC, so it wakes every hour and checks Athens time here.
// Secret: GITHUB_TOKEN, a fine-grained token for this repository with Actions: write only.

const REPO = "AlexKalamp/reuma";
const JOBS = {
  "morning.yml": [7, 8, 9, 10],
  "afternoon.yml": [14, 16],
  "evening.yml": [20, 22],
};

export function workflowAt(time) {
  const hour = Number(
    new Intl.DateTimeFormat("en-GB", {
      hour: "2-digit",
      hourCycle: "h23",
      timeZone: "Europe/Athens",
    }).format(time),
  );
  return Object.keys(JOBS).find((name) => JOBS[name].includes(hour));
}

export default {
  async scheduled(controller, env) {
    const workflow = workflowAt(controller.scheduledTime);
    if (!workflow) return;
    if (!env.GITHUB_TOKEN) throw new Error("GITHUB_TOKEN is not set");
    const response = await fetch(
      `https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`,
      {
        method: "POST",
        headers: {
          Accept: "application/vnd.github+json",
          Authorization: `Bearer ${env.GITHUB_TOKEN}`,
          "User-Agent": "backup-timer",
          "X-GitHub-Api-Version": "2026-03-10",
        },
        body: JSON.stringify({ ref: "main", inputs: { rehearsal: "false" } }),
      },
    );
    if (!response.ok) throw new Error(`GitHub refused to start ${workflow}: ${response.status}`);
    console.log(`Started ${workflow}`);
  },
};
