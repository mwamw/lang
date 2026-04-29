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
  return String(value || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function setText(id, value) {
  const node = $(id);
  if (node) node.textContent = value;
}

function scoreMap(run) {
  return (run.match_scores || []).reduce((acc, score) => {
    acc[score.job_id] = score;
    return acc;
  }, {});
}

function jobMap(run) {
  return (run.raw_jobs || []).reduce((acc, job) => {
    acc[job.id] = job;
    return acc;
  }, {});
}

function setRunning(isRunning) {
  state.running = isRunning;
  const button = $("#runDemo");
  const badge = $("#liveBadge");
  if (button) {
    button.disabled = isRunning;
    button.textContent = isRunning ? "Agent 执行中..." : "运行当前数据";
  }
  if (badge) {
    badge.textContent = isRunning ? "执行中" : "空闲";
    badge.className = `badge ${isRunning ? "live" : "idle"}`;
  }
}

async function loadSamples() {
  try {
    const response = await fetch("/samples");
    state.samples = await response.json();
    state.profile = state.samples.profile;
    state.jobs = state.samples.jobs;
    updateInputStatus("已加载示例数据");
  } catch (err) {
    console.error("加载示例失败", err);
  }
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
    renderTimeline();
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

  const btn = $("#parseResume");
  const originalText = btn.textContent;
  btn.disabled = true;
  btn.textContent = "正在解析简历...";
  updateProfileStatus("正在通过大模型分析简历，请稍候...");

  try {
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
      const errorBody = await response.json();
      const msg = errorBody.detail || "简历解析失败";
      updateProfileStatus(msg);
      pushTimeline({ step: "解析错误", message: msg, type: "error" });
      return;
    }

    state.profile = await response.json();
    updateInputStatus("已从简历文本生成资料");
  } catch (error) {
    const msg = error.message || "请求异常";
    updateProfileStatus(msg);
    pushTimeline({ step: "请求错误", message: msg, type: "error" });
  } finally {
    btn.disabled = false;
    btn.textContent = originalText;
  }
}

async function parseJobText() {
  const text = $("#jobText").value.trim();
  if (!text) {
    updateJobsStatus("请先粘贴岗位文本");
    return;
  }

  const btn = $("#parseJob");
  const originalText = btn.textContent;
  btn.disabled = true;
  btn.textContent = "正在解析岗位...";
  updateJobsStatus("正在分析岗位需求，请稍候...");

  try {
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
      const errorBody = await response.json();
      const msg = errorBody.detail || "岗位解析失败";
      updateJobsStatus(msg);
      pushTimeline({ step: "解析错误", message: msg, type: "error" });
      return;
    }

    const job = await response.json();
    state.jobs = [job];
    updateInputStatus("已从岗位文本生成需求");
  } catch (error) {
    const msg = error.message || "请求异常";
    updateJobsStatus(msg);
    pushTimeline({ step: "请求错误", message: msg, type: "error" });
  } finally {
    btn.disabled = false;
    btn.textContent = originalText;
  }
}

function updateProfileStatus(message) {
  const detail = state.profile ? `${message}：${state.profile.name || "候选人"}` : message;
  setText("#profileStatus", detail);
  const btn = $("#viewProfileBtn");
  if (btn) btn.style.display = state.profile ? "inline-block" : "none";
}

function updateJobsStatus(message) {
  const detail = state.jobs.length ? `${message}：${state.jobs.length} 个岗位` : message;
  setText("#jobsStatus", detail);
  const btn = $("#viewJobsBtn");
  if (btn) btn.style.display = state.jobs.length ? "inline-block" : "none";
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
  const dataLine = block.split("\n").find((line) => line.startsWith("data:"));
  if (!dataLine) return;

  const eventLine = block.split("\n").find((line) => line.startsWith("event:"));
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
  try {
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
  } catch (err) {
    console.error("刷新历史失败", err);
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
  if (!timeline) return;
  setText("#eventCount", `${state.timeline.length} 个事件`);
  if (!state.timeline.length && !state.running) {
    timeline.innerHTML = `<li class="empty">点击“运行示例流程”后，这里会实时显示节点进度。</li>`;
    return;
  }

  let html = state.timeline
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

  if (state.running) {
    html += `<li class="running">
        <span class="dot"></span>
        <div>
          <strong>Agent 思考中</strong>
          <p>正在分析和处理数据<span class="loading-dots"></span></p>
        </div>
      </li>`;
  }

  timeline.innerHTML = html;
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
  const container = $("#packetRows");
  if (!container) return;
  if (!packets.length) {
    container.innerHTML = `<tr><td colspan="5" class="placeholder">暂无申请包</td></tr>`;
    return;
  }

  container.innerHTML = packets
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
  const container = $("#resumeList");
  if (!container) return;
  if (!packets.length) {
    container.innerHTML = `<article class="item empty">暂无申请包。请先运行一次工作流。</article>`;
    return;
  }

  container.innerHTML = packets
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
  const container = $("#panelList");
  if (!container) return;
  if (!feedback.length) {
    container.innerHTML = `<article class="item empty">暂无评审结果。</article>`;
    return;
  }

  container.innerHTML = feedback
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
  const container = $("#memoryList");
  if (!container) return;
  if (!records.length) {
    container.innerHTML = `<article class="item empty">暂无记忆记录。</article>`;
    return;
  }

  container.innerHTML = records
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

// Bind everything
bindNavigation();
if ($("#loadSample")) $("#loadSample").addEventListener("click", loadSamples);
if ($("#runDemo")) $("#runDemo").addEventListener("click", runCurrentCampaign);
if ($("#refreshRuns")) $("#refreshRuns").addEventListener("click", () => refreshRuns(true));
if ($("#profileFile")) $("#profileFile").addEventListener("change", handleProfileFile);
if ($("#jobsFile")) $("#jobsFile").addEventListener("change", handleJobsFile);
if ($("#parseResume")) $("#parseResume").addEventListener("click", parseResumeText);
if ($("#parseJob")) $("#parseJob").addEventListener("click", parseJobText);

let currentEditTarget = null;

function openJsonModal(target) {
  currentEditTarget = target;
  const data = target === 'profile' ? state.profile : state.jobs;
  $("#jsonEditor").value = JSON.stringify(data, null, 2);
  $("#modalTitle").textContent = target === 'profile' ? "编辑候选人资料 (JSON)" : "编辑岗位需求 (JSON)";
  $("#jsonError").style.display = "none";
  $("#jsonModal").style.display = "flex";
}

function closeJsonModal() {
  $("#jsonModal").style.display = "none";
}

function saveJsonModal() {
  try {
    const text = $("#jsonEditor").value;
    const parsed = JSON.parse(text);
    if (currentEditTarget === 'profile') {
      state.profile = parsed;
      updateInputStatus("已手动修改资料");
    } else {
      state.jobs = Array.isArray(parsed) ? parsed : [parsed];
      updateInputStatus("已手动修改需求");
    }
    closeJsonModal();
  } catch (error) {
    $("#jsonError").style.display = "block";
    $("#jsonError").textContent = "JSON 格式错误：" + error.message;
  }
}

if ($("#viewProfileBtn")) $("#viewProfileBtn").addEventListener("click", () => openJsonModal('profile'));
if ($("#viewJobsBtn")) $("#viewJobsBtn").addEventListener("click", () => openJsonModal('jobs'));
if ($("#closeModal")) $("#closeModal").addEventListener("click", closeJsonModal);
if ($("#saveJsonBtn")) $("#saveJsonBtn").addEventListener("click", saveJsonModal);

// Initial load
refreshRuns(true);
