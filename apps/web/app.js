const state = {
  latest: null,
  samples: null,
  profile: null,
  jobs: [],
  timeline: [],
  running: false,
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

const LABELS = {
  high: "高",
  medium: "中",
  low: "低",
  approved: "已批准",
  needs_approval: "待审批",
  draft: "草稿",
  ats: "ATS 机筛",
  recruiter: "招聘专员",
  hiring_manager: "招聘经理",
  skeptical_engineer: "挑剔工程师",
  preference: "偏好",
  weakness: "技能缺口",
  application: "申请",
  feedback: "反馈",
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function setText(id, value) {
  const node = $(id);
  if (node) node.textContent = value;
}

function scoreMap(run) {
  return Object.fromEntries((run.match_scores || []).map((score) => [score.job_id, score]));
}

function jobMap(run) {
  return Object.fromEntries((run.raw_jobs || []).map((job) => [job.id, job]));
}

function setRunning(isRunning) {
  state.running = isRunning;
  const button = $("#runDemo");
  const badge = $("#liveBadge");
  button.disabled = isRunning;
  button.textContent = isRunning ? "Agent 执行中..." : "运行当前数据";
  badge.textContent = isRunning ? "执行中" : "空闲";
  badge.className = `badge ${isRunning ? "live" : "idle"}`;
}

async function loadSamples() {
  const response = await fetch("/samples");
  state.samples = await response.json();
  state.profile = state.samples.profile;
  state.jobs = state.samples.jobs;
  updateInputStatus("已加载示例数据");
}

async function runCurrentCampaign() {
  if (state.running) return;
  if (!state.profile || !state.jobs.length) {
    pushTimeline({
      step: "缺少输入",
      message: "请先上传候选人资料和岗位需求，或点击“加载示例数据”。",
      type: "error",
    });
    return;
  }

  state.latest = null;
  state.timeline = [];
  setRunning(true);
  setText("#latestRun", "运行中");
  setText("#runStatus", "Agent 工作流已经启动，正在等待第一个节点返回。");
  renderTimeline();
  renderMetrics(null);

  try {
    const response = await fetch("/runs/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        profile: state.profile,
        jobs: state.jobs,
        approve_all: true,
      }),
    });

    if (!response.ok || !response.body) {
      throw new Error(`请求失败：${response.status}`);
    }

    await readEventStream(response.body);
    await refreshRuns(false);
  } catch (error) {
    pushTimeline({
      step: "执行失败",
      message: error.message || "未知错误",
      type: "error",
    });
    setText("#runStatus", "执行失败，请检查后端日志或 LLM 配置。");
  } finally {
    setRunning(false);
  }
}

async function loadJsonFile(file) {
  const text = await file.text();
  return JSON.parse(text);
}

async function handleProfileFile(event) {
  const file = event.target.files?.[0];
  if (!file) return;
  try {
    state.profile = await loadJsonFile(file);
    updateInputStatus("已上传候选人资料");
  } catch (error) {
    updateProfileStatus("Profile JSON 解析失败");
    pushTimeline({ step: "输入错误", message: error.message, type: "error" });
  }
}

async function handleJobsFile(event) {
  const file = event.target.files?.[0];
  if (!file) return;
  try {
    const payload = await loadJsonFile(file);
    state.jobs = Array.isArray(payload) ? payload : payload.jobs || [];
    updateInputStatus("已上传岗位需求");
  } catch (error) {
    updateJobsStatus("Jobs JSON 解析失败");
    pushTimeline({ step: "输入错误", message: error.message, type: "error" });
  }
}

async function parseResumeText() {
  const text = $("#resumeText").value.trim();
  if (!text) {
    updateProfileStatus("请先粘贴简历文本");
    return;
  }

  const response = await fetch("/parse/resume", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text,
      name: $("#candidateName").value.trim() || "候选人",
      target_role: $("#targetRole").value.trim() || "AI Engineer",
    }),
  });

  if (!response.ok) {
    updateProfileStatus("简历解析失败");
    return;
  }

  state.profile = await response.json();
  updateInputStatus("已从简历文本生成资料");
}

async function parseJobText() {
  const text = $("#jobText").value.trim();
  if (!text) {
    updateJobsStatus("请先粘贴岗位文本");
    return;
  }

  const response = await fetch("/parse/job", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text,
      company: $("#companyName").value.trim() || "Unknown",
      title: $("#jobTitle").value.trim() || "Imported Role",
    }),
  });

  if (!response.ok) {
    updateJobsStatus("岗位解析失败");
    return;
  }

  const job = await response.json();
  state.jobs = [job];
  updateInputStatus("已从岗位文本生成需求");
}

function updateProfileStatus(message) {
  const detail = state.profile ? `${message}：${state.profile.name || "候选人"}` : message;
  setText("#profileStatus", detail);
}

function updateJobsStatus(message) {
  const detail = state.jobs.length ? `${message}：${state.jobs.length} 个岗位` : message;
  setText("#jobsStatus", detail);
}

function updateInputStatus(message) {
  updateProfileStatus(state.profile ? message : "未加载");
  updateJobsStatus(state.jobs.length ? message : "未加载");
  const jobs = state.jobs.length;
  const profileName = state.profile?.name || "未加载候选人";
  setText("#runStatus", `${message}。当前候选人：${profileName}，岗位数：${jobs}。`);
  renderMetricsFromProgress({ jobs, packets: 0, top_score: 0, questions: 0 });
}

async function readEventStream(body) {
  const reader = body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";
    parts.forEach(handleSseBlock);
  }

  if (buffer.trim()) handleSseBlock(buffer);
}

function handleSseBlock(block) {
  const eventLine = block.split("\n").find((line) => line.startsWith("event:"));
  const dataLine = block.split("\n").find((line) => line.startsWith("data:"));
  if (!dataLine) return;

  const event = eventLine ? eventLine.replace("event:", "").trim() : "message";
  const payload = JSON.parse(dataLine.replace("data:", "").trim());

  if (event === "start" || event === "progress") {
    pushTimeline({ ...payload, type: event });
    renderMetricsFromProgress(payload.metrics || {});
    setText("#runStatus", payload.message);
  }

  if (event === "final") {
    state.latest = payload.result;
    pushTimeline({ step: payload.step, message: payload.message, type: "final" });
    setText("#latestRun", payload.run_id);
    setText("#runStatus", "工作流完成，已生成申请包和评审结果。");
    render();
  }

  if (event === "error") {
    pushTimeline({ ...payload, type: "error" });
    setText("#runStatus", payload.message);
  }
}

function pushTimeline(item) {
  state.timeline.push({
    step: item.step || "Agent 节点",
    message: item.message || "",
    type: item.type || "progress",
    at: new Date().toLocaleTimeString("zh-CN", { hour12: false }),
  });
  renderTimeline();
}

async function refreshRuns(loadLatest = true) {
  const response = await fetch("/runs");
  const runs = await response.json();
  if (runs.length && loadLatest && !state.latest) {
    const latest = await fetch(`/runs/${runs[0].id}`);
    state.latest = await latest.json();
    setText("#latestRun", state.latest.run_id || runs[0].id);
    setText("#runStatus", "已加载最近一次历史运行。");
    state.timeline = (state.latest.audit_log || []).map((message, index) => ({
      step: `历史事件 ${index + 1}`,
      message,
      type: "history",
      at: "历史",
    }));
    render();
  }
}

function renderMetrics(run) {
  if (!run) {
    setText("#metricJobs", "0");
    setText("#metricPackets", "0");
    setText("#metricTop", "0.00");
    setText("#metricQuestions", "0");
    return;
  }
  const top = Math.max(0, ...(run.match_scores || []).map((score) => score.score));
  setText("#metricJobs", String(run.raw_jobs?.length || 0));
  setText("#metricPackets", String(run.application_packets?.length || 0));
  setText("#metricTop", top.toFixed(2));
  setText("#metricQuestions", String(run.interview_questions?.length || 0));
}

function renderMetricsFromProgress(metrics) {
  setText("#metricJobs", String(metrics.jobs || 0));
  setText("#metricPackets", String(metrics.packets || 0));
  setText("#metricTop", Number(metrics.top_score || 0).toFixed(2));
  setText("#metricQuestions", String(metrics.questions || 0));
}

function renderTimeline() {
  const timeline = $("#timeline");
  setText("#eventCount", `${state.timeline.length} 个事件`);
  if (!state.timeline.length) {
    timeline.innerHTML = `<li class="empty">点击“运行示例流程”后，这里会实时显示节点进度。</li>`;
    return;
  }

  timeline.innerHTML = state.timeline
    .map(
      (item) => `<li class="${escapeHtml(item.type)}">
        <span class="dot"></span>
        <div>
          <strong>${escapeHtml(item.step)}</strong>
          <p>${escapeHtml(item.message)}</p>
          <time>${escapeHtml(item.at)}</time>
        </div>
      </li>`,
    )
    .join("");
  timeline.scrollTop = timeline.scrollHeight;
}

function render() {
  const run = state.latest;
  renderTimeline();
  renderMetrics(run);
  if (!run) return;

  const scores = scoreMap(run);
  const jobs = jobMap(run);
  const packets = run.application_packets || [];

  renderPacketRows(packets, jobs, scores);
  renderResumes(packets);
  renderPanel(run.recruiter_feedback || []);
  renderMemory(run.memory_records || []);
}

function renderPacketRows(packets, jobs, scores) {
  if (!packets.length) {
    $("#packetRows").innerHTML = `<tr><td colspan="5" class="placeholder">暂无申请包</td></tr>`;
    return;
  }

  $("#packetRows").innerHTML = packets
    .map((packet) => {
      const job = jobs[packet.job_id] || {};
      const score = scores[packet.job_id]?.score || 0;
      const warningCount = packet.resume?.warnings?.length || 0;
      return `<tr>
        <td><strong>${escapeHtml(job.title || packet.job_id)}</strong><br><span>${escapeHtml(job.company || "")}</span></td>
        <td class="score">${score.toFixed(2)}</td>
        <td>${escapeHtml(LABELS[packet.plan.priority] || packet.plan.priority)}</td>
        <td>${escapeHtml(LABELS[packet.status] || packet.status)}</td>
        <td class="${warningCount ? "warning" : ""}">${warningCount}</td>
      </tr>`;
    })
    .join("");
}

function renderResumes(packets) {
  if (!packets.length) {
    $("#resumeList").innerHTML = `<article class="item empty">暂无申请包。请先运行一次工作流。</article>`;
    return;
  }

  $("#resumeList").innerHTML = packets
    .map((packet) => {
      const bullets = (packet.resume.bullets || [])
        .map(
          (bullet) => `<li>${escapeHtml(bullet.text)}<br><span>${bullet.evidence_ids.length} 个证据链接</span></li>`,
        )
        .join("");
      const keywords = (packet.resume.ats_keywords || [])
        .map((keyword) => `<span class="pill">${escapeHtml(keyword)}</span>`)
        .join("");
      const warnings = (packet.resume.warnings || [])
        .map((warning) => `<p class="warning">${escapeHtml(warning)}</p>`)
        .join("");
      return `<article class="item">
        <h3>${escapeHtml(packet.job_id)}</h3>
        <p>${escapeHtml(packet.resume.summary)}</p>
        <div class="pill-row">${keywords}</div>
        ${warnings}
        <ul>${bullets}</ul>
      </article>`;
    })
    .join("");
}

function renderPanel(feedback) {
  if (!feedback.length) {
    $("#panelList").innerHTML = `<article class="item empty">暂无评审结果。</article>`;
    return;
  }

  $("#panelList").innerHTML = feedback
    .map(
      (item) => `<article class="item">
        <h3>${escapeHtml(LABELS[item.persona] || item.persona)} <span class="score">${Number(item.score || 0).toFixed(2)}</span></h3>
        <p>结论：${escapeHtml(LABELS[item.decision] || item.decision)}</p>
        <ul>${[...(item.strengths || []), ...(item.concerns || [])].map((line) => `<li>${escapeHtml(line)}</li>`).join("")}</ul>
      </article>`,
    )
    .join("");
}

function renderMemory(records) {
  if (!records.length) {
    $("#memoryList").innerHTML = `<article class="item empty">暂无记忆记录。</article>`;
    return;
  }

  $("#memoryList").innerHTML = records
    .slice(-24)
    .map(
      (record) => `<article class="item">
        <strong>${escapeHtml(LABELS[record.kind] || record.kind)}：${escapeHtml(record.key)}</strong>
        <p>${escapeHtml(record.value)}</p>
      </article>`,
    )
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
$("#loadSample").addEventListener("click", loadSamples);
$("#runDemo").addEventListener("click", runCurrentCampaign);
$("#refreshRuns").addEventListener("click", () => refreshRuns(true));
$("#profileFile").addEventListener("change", handleProfileFile);
$("#jobsFile").addEventListener("change", handleJobsFile);
$("#parseResume").addEventListener("click", parseResumeText);
$("#parseJob").addEventListener("click", parseJobText);
refreshRuns(true);
