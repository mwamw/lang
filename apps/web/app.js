const state = {
  latest: null,
  samples: null,
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function scoreMap(run) {
  return Object.fromEntries((run.match_scores || []).map((score) => [score.job_id, score]));
}

function jobMap(run) {
  return Object.fromEntries((run.raw_jobs || []).map((job) => [job.id, job]));
}

function setText(id, value) {
  const node = $(id);
  if (node) node.textContent = value;
}

async function loadSamples() {
  const response = await fetch("/samples");
  state.samples = await response.json();
}

async function runSampleCampaign() {
  if (!state.samples) await loadSamples();
  setText("#runStatus", "Running graph...");
  const response = await fetch("/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      profile: state.samples.profile,
      jobs: state.samples.jobs,
      approve_all: true,
    }),
  });
  state.latest = await response.json();
  render();
  await refreshRuns();
}

async function refreshRuns() {
  const response = await fetch("/runs");
  const runs = await response.json();
  if (runs.length && !state.latest) {
    const latest = await fetch(`/runs/${runs[0].id}`);
    state.latest = await latest.json();
    render();
  }
}

function render() {
  const run = state.latest;
  if (!run) return;
  const scores = scoreMap(run);
  const jobs = jobMap(run);
  const packets = run.application_packets || [];
  const top = Math.max(0, ...(run.match_scores || []).map((score) => score.score));

  setText("#latestRun", run.run_id || "Unsaved run");
  setText("#metricJobs", String(run.raw_jobs?.length || 0));
  setText("#metricPackets", String(packets.length));
  setText("#metricTop", top.toFixed(2));
  setText("#metricQuestions", String(run.interview_questions?.length || 0));
  setText("#runStatus", `${run.audit_log?.length || 0} graph events recorded`);

  $("#packetRows").innerHTML = packets
    .map((packet) => {
      const job = jobs[packet.job_id] || {};
      const score = scores[packet.job_id]?.score || 0;
      return `<tr>
        <td><strong>${job.title || packet.job_id}</strong><br><span>${job.company || ""}</span></td>
        <td class="score">${score.toFixed(2)}</td>
        <td>${packet.plan.priority}</td>
        <td>${packet.status}</td>
        <td class="${packet.resume.warnings.length ? "warning" : ""}">${packet.resume.warnings.length}</td>
      </tr>`;
    })
    .join("");

  $("#resumeList").innerHTML = packets
    .map((packet) => {
      const bullets = packet.resume.bullets
        .map((bullet) => `<li>${bullet.text}<br><span>${bullet.evidence_ids.length} evidence links</span></li>`)
        .join("");
      const keywords = packet.resume.ats_keywords.map((keyword) => `<span class="pill">${keyword}</span>`).join("");
      return `<article class="item">
        <h3>${packet.job_id}</h3>
        <p>${packet.resume.summary}</p>
        <div>${keywords}</div>
        <ul>${bullets}</ul>
      </article>`;
    })
    .join("");

  $("#panelList").innerHTML = (run.recruiter_feedback || [])
    .map((feedback) => `<article class="item">
      <h3>${feedback.persona} <span class="score">${feedback.score.toFixed(2)}</span></h3>
      <p>${feedback.decision}</p>
      <ul>${[...feedback.strengths, ...feedback.concerns].map((item) => `<li>${item}</li>`).join("")}</ul>
    </article>`)
    .join("");

  $("#memoryList").innerHTML = (run.memory_records || [])
    .slice(-24)
    .map((record) => `<article class="item">
      <strong>${record.kind}: ${record.key}</strong>
      <p>${record.value}</p>
    </article>`)
    .join("");
}

function bindNavigation() {
  $$(".nav-item").forEach((button) => {
    button.addEventListener("click", () => {
      $$(".nav-item").forEach((item) => item.classList.remove("active"));
      $$(".view").forEach((view) => view.classList.remove("active"));
      button.classList.add("active");
      $(`#${button.dataset.view}`).classList.add("active");
    });
  });
}

bindNavigation();
$("#runDemo").addEventListener("click", runSampleCampaign);
$("#refreshRuns").addEventListener("click", refreshRuns);
refreshRuns();

