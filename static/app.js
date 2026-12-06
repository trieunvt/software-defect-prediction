/* No UI framework: each page maps directly to an approved workflow. */
const $ = (selector, root = document) => root.querySelector(selector);
const state = {user: null, schema: null, examples: [], accounts: [], offsets: {history: 0, feedback: 0, logs: 0}};
const pages = {
  User: {overview: "Overview", predict: "New prediction", history: "My history", account: "My account"},
  Admin: {accounts: "Accounts", logs: "System log", account: "My account"},
  "Data Scientist": {performance: "Performance", model: "Model", data: "Dataset & feedback", account: "My account"}
};
const escape = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const pct = (v) => v == null ? "—" : (100 * v).toFixed(1) + "%";
const date = (value) => value ? new Date(value).toLocaleString(undefined, {dateStyle: "medium", timeStyle: "short"}) : "—";
const badge = (label, defective = false) => '<span class="badge ' + (defective ? "red" : "green") + '">' + escape(label) + "</span>";
const empty = (message) => '<div class="empty-state"><p>' + escape(message) + "</p></div>";

async function api(path, options = {}) {
  const response = await fetch(path, {...options, headers: options.body instanceof FormData ? {} : {"Content-Type": "application/json"}});
  if (response.status === 401 && state.user) {
    signoutView();
    throw new Error("Your session has ended. Please sign in again.");
  }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = payload.detail;
    throw new Error(Array.isArray(detail) ? detail.map(e => e.loc.slice(1).join(".") + ": " + e.msg).join("; ") : detail || "The request could not be completed.");
  }
  return payload;
}
function message(text, error = false) {
  const element = $("#page-message");
  element.hidden = !text; element.textContent = text; element.classList.toggle("error", error);
  if (error) element.scrollIntoView({block: "nearest", behavior: "smooth"});
}
async function busy(button, action) {
  const original = button.textContent;
  button.disabled = true; button.textContent = "Please wait…";
  try { return await action(); }
  catch (error) { message(error.message, true); }
  finally { button.disabled = false; button.textContent = original; }
}
function summary(target, entries) {
  $(target).innerHTML = entries.map(([title, value]) => '<div class="summary-item"><dt>' + escape(title) + "</dt><dd>" + escape(value) + "</dd></div>").join("");
}
function pagination(target, total, type, loader, limit = 20) {
  const offset = state.offsets[type];
  const container = $(target);
  container.innerHTML = '<span>' + (total ? offset + 1 : 0) + "–" + Math.min(offset + limit, total) + " of " + total + '</span><button data-prev>Previous</button><button data-next>Next</button>';
  const previous = $("[data-prev]", container), next = $("[data-next]", container);
  previous.disabled = offset === 0; next.disabled = offset + limit >= total;
  previous.onclick = () => { state.offsets[type] = Math.max(0, offset - limit); loader().catch(e => message(e.message, true)); };
  next.onclick = () => { state.offsets[type] = offset + limit; loader().catch(e => message(e.message, true)); };
}
function signoutView() {
  state.user = null; state.schema = null; state.accounts = []; state.examples = [];
  state.batch = null; state.drift = null; state.modelVersion = null;
  state.offsets = {history: 0, feedback: 0, logs: 0};
  $("#workspace").hidden = true; $("#login-view").hidden = false;
  $("#login-password").value = "";
  $("#history-detail").hidden = true;
  $("#history-detail").replaceChildren();
  $("#prediction-result").innerHTML = '<h2>Waiting for metrics</h2><p class="muted">Complete the form and run a prediction.</p>';
  $("#prediction-form").reset();
  $("#batch-form").reset(); $("#batch-preview").replaceChildren();
  $("#password-form").reset();
  $("#account-editor").hidden = true;
}
function enterWorkspace(user) {
  state.user = user;
  $("#login-notice").hidden = true;
  $("#login-error").textContent = "";
  $("#login-view").hidden = true; $("#workspace").hidden = false;
  $("#session-name").textContent = user.name; $("#session-role").textContent = user.role;
  $("#navigation").innerHTML = Object.entries(pages[user.role]).map(([key, label]) => '<a href="#' + key + '">' + label + "</a>").join("");
  const current = location.hash.slice(1);
  const target = current in pages[user.role] ? current : Object.keys(pages[user.role])[0];
  if (location.hash === "#" + target) route();
  else location.hash = target;
}
async function route() {
  if (!state.user) return;
  const allowed = pages[state.user.role];
  let page = location.hash.slice(1);
  if (!(page in allowed)) { location.hash = Object.keys(allowed)[0]; return; }
  document.querySelectorAll(".page").forEach(el => { el.hidden = el.id !== "page-" + page; });
  document.querySelectorAll("#navigation a").forEach(el => el.classList.toggle("active", el.hash === "#" + page));
  $("#page-label").textContent = allowed[page];
  document.title = allowed[page] + " · ModuleScope";
  message(""); window.scrollTo(0, 0);
  const loaders = {overview: loadOverview, predict: loadPredict, history: loadHistory, accounts: loadAccounts,
    logs: loadLogs, model: loadModel, performance: loadPerformance, data: loadData, account: async () => { $("#password-form").reset(); }};
  try { await loaders[page](); } catch (error) { message(error.message, true); }
}

async function loadOverview() {
  const [stats, records, queue] = await Promise.all([api("/api/stats"), api("/api/history?limit=4"), api("/api/review-queue")]);
  summary("#user-stats", [["Assessments", stats.predictions], ["Flagged defective", stats.defective],
    ["Feedback recorded", stats.reviewed], ["Awaiting feedback", stats.unreviewed]]);
  $("#recent-records").innerHTML = records.items.length ? records.items.map(p =>
    '<div class="recent-item"><div><a href="#history" data-open="' + p.prediction_id + '">' + escape(p.source_file) + "</a><small>" + date(p.timestamp) + "</small></div>" + badge(p.label, p.predicted_defects) + "</div>").join("") : empty("Your first assessment will appear here.");
  $("#review-queue").innerHTML = queue.items.length ? queue.items.map(p => '<div class="recent-item"><a href="#history" data-open="' + p.prediction_id + '">' + escape(p.source_file) + '</a><span class="badge">Review requested</span></div>').join("") : empty("No sampled modules are waiting for your review.");
  document.querySelectorAll("[data-open]").forEach(link => link.onclick = () => { state.detailId = link.dataset.open; });
}
async function loadPredict() {
  if (!state.schema) {
    const [schema, examples] = await Promise.all([api("/api/schema"), api("/api/examples")]);
    state.schema = schema; state.examples = examples.items;
    const groups = [...new Set(schema.features.map(f => f.group))];
    $("#metric-fields").innerHTML = groups.map(group => '<fieldset class="metric-group"><legend>' + group + '</legend><div class="metric-grid">' +
      schema.features.filter(f => f.group === group).map(f => '<div class="metric-field"><label for="metric-' + f.key + '">' + escape(f.label) + "<code>" + escape(f.column) + '</code></label><input id="metric-' + f.key + '" type="number" min="0" max="1000000000000" step="any" required inputmode="decimal"><span class="hint">' + escape(f.unit) + " · JM1 range " + f.observed_min + "–" + f.observed_max + "</span></div>").join("") + "</div></fieldset>").join("");
    $("#example-select").innerHTML = '<option value="">Select an example…</option>' + examples.items.map((e, i) => '<option value="' + i + '">JM1 — observed ' + e.label.toLowerCase() + "</option>").join("");
  }
}
function fillExample() {
  const index = $("#example-select").value;
  if (index === "") return;
  const sample = state.examples[Number(index)];
  state.schema.features.forEach(f => { $("#metric-" + f.key).value = sample.metrics[f.key]; });
  $("#source-file").value = "JM1 example — " + sample.label.toLowerCase();
}
function resultHtml(p, prefix) {
  const review = p.feedback;
  return '<h2>' + escape(p.source_file) + "</h2>" + badge(p.label === "Clean" ? "No defect predicted" : "Defect predicted", p.predicted_defects) +
    '<p class="score">' + pct(p.defect_probability) + '</p><p class="score-label">Estimated defect probability</p>' +
    '<meter class="score-line" min="0" max="1" value="' + p.defect_probability + '">' + pct(p.defect_probability) + "</meter>" +
    '<dl class="details"><div><dt>Decision threshold</dt><dd>' + pct(p.threshold) + "</dd></div><div><dt>Model version</dt><dd><code>" + escape(p.model_version) + "</code></dd></div><div><dt>Recorded</dt><dd>" + date(p.timestamp) + "</dd></div><div><dt>Record</dt><dd><code>" + escape(p.prediction_id) + "</code></dd></div></dl>" +
    (p.warnings?.length ? '<p class="notice small">' + p.warnings.map(escape).join("<br>") + "</p>" : "") +
    '<p class="small muted">Use this result to prioritize testing. It does not identify a particular fault or prove code correctness.</p>' +
    '<details><summary>View submitted metrics</summary><dl class="details">' + Object.entries(p.metrics).map(([key, value]) => "<div><dt><code>" + escape(key) + "</code></dt><dd>" + escape(value) + "</dd></div>").join("") + "</dl></details>" +
    explanationHtml(p.explanation) +
    '<form class="feedback-box" id="' + prefix + '-feedback"><h3>Was the prediction correct?</h3><p class="small muted">Confirm against the module’s actual behaviour or test results.</p>' +
    '<div class="button-group"><button type="button" data-correct="true">Correct</button><button type="button" data-correct="false">Incorrect</button></div>' +
    '<label for="' + prefix + '-note">Observation (optional)</label><textarea id="' + prefix + '-note" maxlength="500" placeholder="e.g. Confirmed by a failing unit test">' + escape(review?.note || "") + "</textarea>" +
    '<div class="form-footer"><span class="feedback-status">' + (review ? "Feedback recorded. You can update it." : "No feedback recorded yet.") + '</span><button class="primary" type="submit">Save feedback</button></div></form>';
}
function bindFeedback(p, prefix) {
  const form = $("#" + prefix + "-feedback");
  let correct = p.feedback?.correct;
  const buttons = form.querySelectorAll("[data-correct]");
  function choose(value) { correct = value; buttons.forEach(b => { b.classList.toggle("selected", (b.dataset.correct === "true") === correct); b.setAttribute("aria-pressed", String((b.dataset.correct === "true") === correct)); }); }
  if (correct !== undefined) choose(correct);
  buttons.forEach(b => b.onclick = () => choose(b.dataset.correct === "true"));
  form.onsubmit = (event) => {
    event.preventDefault();
    if (correct === undefined) { message("Select Correct or Incorrect before saving feedback.", true); return; }
    busy($('button[type="submit"]', form), async () => {
      const feedback = await api("/api/feedback", {method: "POST", body: JSON.stringify({prediction_id: p.prediction_id, correct, note: $("#" + prefix + "-note").value})});
      p.feedback = feedback;
      $(".feedback-status", form).textContent = "Feedback saved.";
      message("Feedback saved with the original metrics and model version.");
    });
  };
}
async function submitPrediction(event) {
  event.preventDefault();
  const metrics = Object.fromEntries(state.schema.features.map(f => [f.key, Number($("#metric-" + f.key).value)]));
  await busy($('#prediction-form button[type="submit"]'), async () => {
    const result = await api("/api/predict", {method: "POST", body: JSON.stringify({source_file: $("#source-file").value, metrics})});
    $("#prediction-result").innerHTML = resultHtml(result, "result"); bindFeedback(result, "result");
    message("Assessment saved to your history.");
    if (window.innerWidth < 850) $("#prediction-result").scrollIntoView({behavior: "smooth"});
  });
}
async function loadHistory() {
  const query = new URLSearchParams({offset: state.offsets.history, q: $("#history-search").value, label: $("#history-label").value});
  const data = await api("/api/history?" + query);
  $("#history-rows").innerHTML = data.items.length ? data.items.map(p => '<tr><td>' + escape(p.source_file) + "<small>" + escape(p.prediction_id) + "</small></td><td>" + date(p.timestamp) + "</td><td>" + badge(p.label, p.predicted_defects) + "</td><td>" + pct(p.defect_probability) + "</td><td><code>" + escape(p.model_version) + "</code></td><td>" + (p.feedback ? escape(p.feedback.correct ? "Correct" : "Incorrect") : "Not reviewed") + '</td><td><button data-detail="' + p.prediction_id + '">Open</button></td></tr>').join("") : '<tr><td colspan="7">' + empty("No matching assessments.") + "</td></tr>";
  document.querySelectorAll("[data-detail]").forEach(b => b.onclick = () => openDetail(b.dataset.detail).catch(e => message(e.message, true)));
  pagination("#history-pagination", data.total, "history", loadHistory);
  if (state.detailId) { const id = state.detailId; state.detailId = null; await openDetail(id); }
}
async function openDetail(id) {
  const p = await api("/api/history/" + encodeURIComponent(id));
  const detail = $("#history-detail"); detail.hidden = false; detail.innerHTML = resultHtml(p, "detail"); bindFeedback(p, "detail");
  detail.scrollIntoView({behavior: "smooth", block: "start"});
}
async function loadPerformance() {
  const select = $("#performance-version"), selected = select.value;
  const query = performanceQuery();
  const data = await api("/api/performance?" + query);
  select.innerHTML = '<option value="">All model versions</option>' + data.versions.map(v => "<option>" + escape(v) + "</option>").join("");
  select.value = selected;
  summary("#performance-stats", [["Reviewed", data.reviewed], ["Observed accuracy", pct(data.accuracy)], ["Precision", pct(data.precision)], ["Recall", pct(data.recall)], ["F1", pct(data.f1)]]);
  const cm = data.confusion_matrix;
  $("#confusion-matrix").innerHTML = '<table class="matrix"><thead><tr><th>Actual / predicted</th><th>Clean</th><th>Defective</th></tr></thead><tbody><tr><th>Clean</th><td class="diagonal">' + cm[0][0] + "</td><td>" + cm[0][1] + "</td></tr><tr><th>Defective</th><td>" + cm[1][0] + '</td><td class="diagonal">' + cm[1][1] + "</td></tr></tbody></table>";
  $("#performance-coverage").textContent = data.reviewed ? data.reviewed + " of " + data.total_predictions + " predictions have feedback. " + data.unreviewed + " are awaiting review." : "No feedback is available for this selection. Metrics will appear after users review predictions.";
  renderTrend(data.trend);
  $("#sample-coverage").textContent = "Review sample: " + data.review_sample_reviewed + " of " + data.review_sample_requested + " requested modules reviewed. Sample selection is independent of the predicted label. Voluntary feedback can still be biased.";
  query.delete("period");
  try {
    state.drift = await api("/api/drift?" + query);
    renderDrift();
  } catch (error) {
    $("#drift-summary").textContent = error.message;
    $("#drift-chart").replaceChildren(); $("#drift-table").replaceChildren(); $("#drift-feature").replaceChildren();
  }
}
async function loadModel() {
  const versions = await api("/api/model/versions");
  const model = versions.active; state.modelVersion = model.version;
  const values = [["Name", model.name], ["Algorithm", model.algorithm], ["Version", model.version], ["Source", model.source], ["Trained", date(model.trained_at)], ["Activated", date(model.activated_at)], ["Feature count", model.feature_count], ["Artifact", model.filename]];
  $("#model-details").innerHTML = values.map(([key, value]) => "<div><dt>" + escape(key) + "</dt><dd>" + escape(value) + "</dd></div>").join("");
  const evaluation = model.evaluation;
  $("#offline-metrics").innerHTML = evaluation ? '<dl class="dataset-counts">' + ["accuracy", "precision", "recall", "f1", "roc_auc"].map(key => "<div><dt>" + escape(key.replace("_", "-").toUpperCase()) + "</dt><dd>" + pct(evaluation[key]) + "</dd></div>").join("") + '</dl><p class="small muted">' + escape(evaluation.protocol || "Protocol not supplied by author") + "</p>" : empty("No offline evaluation supplied with this model.");
  renderVersions(versions);
  $("#feature-importance").textContent = "Measuring importance on the JM1 reference sample…";
  try {
    const importance = await api("/api/model/importance?version=" + encodeURIComponent(model.version));
    $("#feature-importance").innerHTML = '<p class="small">Model <code>' + escape(importance.version) + '</code> · ' + escape(importance.method) + ' · ' + importance.samples + ' observations</p>' + metricBars(importance.items.slice(0, 12), "importance") + '<p class="small muted">' + escape(importance.note) + "</p>";
  } catch (error) { $("#feature-importance").textContent = error.message; }
}
async function uploadModel(event) {
  event.preventDefault();
  const file = $("#model-file").files[0];
  if (!file || !file.name.toLowerCase().endsWith(".pkl")) { message("Select a .pkl model bundle.", true); return; }
  if (file.size > 50 * 1024 * 1024) { message("The model exceeds the 50 MB limit.", true); return; }
  const form = new FormData(); form.append("file", file);
  await busy($('#upload-form button[type="submit"]'), async () => {
    let result;
    try { result = await api("/api/model/upload", {method: "POST", body: form}); }
    catch (error) { await loadModel(); throw error; }
    $("#upload-message").textContent = "Candidate " + result.version + " passed validation. Inspect the results below, then confirm activation.";
    $("#upload-form").reset(); await loadModel(); message("Validation passed. The candidate is awaiting your activation decision.");
  });
}
async function loadData() {
  const dataset = await api("/api/dataset");
  const fields = [["Raw rows", dataset.raw_rows], ["Valid rows", dataset.valid_rows], ["Invalid rows", dataset.invalid_rows], ["Conflicting rows", dataset.conflicting_rows], ["Duplicates removed", dataset.duplicate_rows_removed], ["Training pool", dataset.training_pool_rows]];
  $("#dataset-profile").innerHTML = '<dl class="dataset-counts">' + fields.map(([key, value]) => "<div><dt>" + key + "</dt><dd>" + value.toLocaleString() + "</dd></div>").join("") + '</dl><p class="small muted">Conflicting feature vectors are excluded, and duplicate vectors are collapsed before the holdout split.</p>';
  await loadFeedback();
}
async function loadFeedback() {
  const data = await api("/api/feedback?offset=" + state.offsets.feedback);
  $("#feedback-rows").innerHTML = data.items.length ? data.items.map(r => "<tr><td>" + escape(r.source_file) + "</td><td><code>" + escape(r.model_version) + "</code></td><td>" + (r.predicted_defects ? "Defective" : "Clean") + "</td><td>" + (r.correct ? "Correct" : "Incorrect") + "</td><td>" + (r.actual_defects ? "Yes" : "No") + "</td><td>" + escape(r.note || "—") + "</td></tr>").join("") : '<tr><td colspan="6">' + empty("Feedback will appear after users review their predictions.") + "</td></tr>";
  pagination("#feedback-pagination", data.total, "feedback", loadFeedback);
}
async function download(path, filename, button) {
  await busy(button, async () => {
    const response = await fetch(path);
    if (!response.ok) { const data = await response.json(); throw new Error(data.detail || "Export failed."); }
    const url = URL.createObjectURL(await response.blob());
    const a = document.createElement("a"); a.href = url; a.download = filename; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    message(filename + " exported.");
  });
}
async function loadAccounts() {
  const data = await api("/api/users"); state.accounts = data.items;
  $("#account-rows").innerHTML = data.items.map(u => "<tr><td>" + escape(u.name) + "<small>" + escape(u.email) + "</small></td><td>" + escape(u.role) + "</td><td>" + badge(u.active ? "Active" : "Locked", !u.active) + "</td><td>" + (u.role === "Admin" ? '<span class="small muted">Administrator</span>' : '<div class="button-group"><button data-edit="' + u.id + '">Edit</button><button data-lock="' + u.id + '">' + (u.active ? "Lock" : "Unlock") + "</button></div>") + "</td></tr>").join("");
  document.querySelectorAll("[data-edit]").forEach(button => button.onclick = () => {
    const user = state.accounts.find(u => u.id === button.dataset.edit);
    const form = $("#edit-account-form");
    ["id", "name", "role"].forEach(key => { form.elements[key].value = user[key]; });
    form.elements.password.value = "";
    $("#account-editor").hidden = false; $("#account-editor").scrollIntoView({behavior: "smooth"});
  });
  document.querySelectorAll("[data-lock]").forEach(button => button.onclick = () => busy(button, async () => {
    const user = state.accounts.find(u => u.id === button.dataset.lock);
    await api("/api/users/" + user.id, {method: "PATCH", body: JSON.stringify({active: !user.active})});
    await loadAccounts(); message(user.active ? "Account locked. Existing sessions have been revoked." : "Account unlocked.");
  }));
}
async function createAccount(event) {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  await busy($('button[type="submit"]', event.target), async () => {
    await api("/api/users", {method: "POST", body: JSON.stringify(data)});
    event.target.reset(); await loadAccounts(); message("Account created.");
  });
}
async function editAccount(event) {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target)), id = data.id;
  delete data.id; if (!data.password) delete data.password;
  await busy($(".primary", event.target), async () => {
    await api("/api/users/" + id, {method: "PATCH", body: JSON.stringify(data)});
    $("#account-editor").hidden = true; await loadAccounts(); message("Account updated. Existing sessions have been revoked.");
  });
}
async function loadLogs() {
  const [monitoring, logs] = await Promise.all([api("/api/monitoring"), api("/api/logs?limit=20&offset=" + state.offsets.logs + "&kind=" + encodeURIComponent($("#log-kind").value))]);
  summary("#monitoring-stats", [["HTTP requests", monitoring.requests], ["Request errors", monitoring.errors], ["Mean response", monitoring.mean_response_ms + " ms"], ["Active accounts", monitoring.active_accounts]]);
  $("#log-rows").innerHTML = logs.items.map(e => "<tr><td>" + date(e.timestamp) + "</td><td>" + escape(e.kind) + "</td><td>" + escape(e.actor) + "</td><td>" + escape(e.message) + (e.version ? "<small>Model " + escape(e.version) + "</small>" : "") + "</td><td>" + (e.status || "—") + (e.duration_ms !== undefined ? "<small>" + e.duration_ms + " ms</small>" : "") + "</td></tr>").join("") || '<tr><td colspan="5">' + empty("No log entries.") + "</td></tr>";
  pagination("#logs-pagination", logs.total, "logs", loadLogs);
}

$("#login-form").onsubmit = async (event) => {
  event.preventDefault(); const button = $('button[type="submit"]', event.target);
  button.disabled = true; $("#login-error").textContent = "";
  try { const user = await api("/api/auth/login", {method: "POST", body: JSON.stringify({email: $("#login-email").value, password: $("#login-password").value})}); $("#login-password").value = ""; enterWorkspace(user); }
  catch (error) { $("#login-error").textContent = error.message; }
  finally { button.disabled = false; }
};
$("#logout").onclick = async () => { try { await api("/api/auth/logout", {method: "POST"}); } catch {} signoutView(); };
$("#password-form").onsubmit = async (event) => {
  event.preventDefault();
  if ($("#new-password").value !== $("#confirm-password").value) {
    message("The new passwords do not match.", true); return;
  }
  await busy($('button[type="submit"]', event.target), async () => {
    await api("/api/auth/password", {method: "POST", body: JSON.stringify({
      current_password: $("#current-password").value, new_password: $("#new-password").value
    })});
    signoutView();
    $("#login-error").textContent = "";
    $("#login-notice").hidden = false;
    $("#login-notice").textContent = "Password updated. Sign in with your new password.";
  });
};
$("#prediction-form").onsubmit = submitPrediction;
$("#example-select").onchange = fillExample;
$("#clear-metrics").onclick = () => { state.schema.features.forEach(f => { $("#metric-" + f.key).value = ""; }); $("#example-select").value = ""; };
$("#history-filter").onsubmit = (e) => { e.preventDefault(); state.offsets.history = 0; loadHistory().catch(e => message(e.message, true)); };
$("#refresh-performance").onclick = () => loadPerformance().catch(e => message(e.message, true));
$("#performance-version").onchange = () => loadPerformance().catch(e => message(e.message, true));
$("#upload-form").onsubmit = uploadModel;
$("#export-feedback").onclick = (e) => download("/api/export/feedbacks.csv", "feedbacks.csv", e.currentTarget);
$("#export-history").onclick = (e) => download("/api/export/history.csv", "history.csv", e.currentTarget);
$("#account-form").onsubmit = createAccount;
$("#edit-account-form").onsubmit = editAccount;
$("#cancel-account-edit").onclick = () => { $("#account-editor").hidden = true; };
$("#refresh-accounts").onclick = () => loadAccounts().catch(e => message(e.message, true));
$("#refresh-logs").onclick = () => { state.offsets.logs = 0; loadLogs().catch(e => message(e.message, true)); };
$("#log-kind").onchange = () => { state.offsets.logs = 0; loadLogs().catch(e => message(e.message, true)); };
function metricBars(items, key, risk = false) {
  const maximum = Math.max(.00001, ...items.map(item => Math.abs(item[key])));
  const axis = risk ? 260 : 450, extent = risk ? 70 : 140, right = risk ? 410 : 710;
  return '<svg class="metric-chart" viewBox="0 0 ' + (risk ? 420 : 720) + ' ' + (items.length * 30 + 15) + '" role="img" aria-label="Metric effects in percentage points"><line x1="' + axis + '" x2="' + axis + '" y1="0" y2="' + (items.length * 30) + '" stroke="#bac6ce"/>' + items.map((item, i) => {
    const value = item[key], length = Math.abs(value) / maximum * extent, y = i * 30;
    const color = risk ? (value > 0 ? "#994a3c" : "#326a52") : "#255776";
    return '<g><title>' + escape(item.label) + ': ' + (value * 100).toFixed(3) + ' percentage points</title><text x="0" y="' + (y + 17) + '" fill="#253441" font-size="12">' + escape(item.label) + '</text><rect x="' + (value < 0 ? axis - length : axis) + '" y="' + (y + 4) + '" width="' + length + '" height="18" fill="' + color + '"/><text x="' + right + '" y="' + (y + 17) + '" text-anchor="end" fill="#64717c" font-size="12">' + (value > 0 ? "+" : "") + (value * 100).toFixed(2) + ' pp</text></g>';
  }).join("") + "</svg>";
}
function explanationHtml(explanation) {
  if (!explanation) return '<p class="small muted">Open this record to inspect its explanation with the recorded model version.</p>';
  if (!explanation.available) return '<p class="notice small">' + escape(explanation.note) + "</p>";
  return '<details class="explanation" open><summary>Which metrics changed this estimate?</summary><p class="small">' + escape(explanation.method) + ' · Model <code>' + escape(explanation.version) + '</code></p><p class="small muted">' + escape(explanation.note) + '</p>' + metricBars(explanation.items.slice(0, 6), "delta", true) + '<div class="table-wrap"><table><thead><tr><th>Metric</th><th>Input</th><th>Reference median</th><th>Effect</th></tr></thead><tbody>' + explanation.items.slice(0, 6).map(item => '<tr><td>' + escape(item.column) + '</td><td>' + item.value + '</td><td>' + item.reference.toFixed(2) + '</td><td>' + (item.delta * 100).toFixed(2) + ' pp</td></tr>').join("") + '</tbody></table></div><p class="small muted">Reference: ' + escape(explanation.reference_source) + '</p></details>';
}
function renderVersions(data) {
  $("#model-candidates").innerHTML = data.candidates.length ? data.candidates.map(c => '<div class="candidate-record"><div class="panel-title"><div><strong>' + escape(c.filename) + '</strong><p class="small"><code>' + escape(c.version || c.id) + '</code> · ' + date(c.created_at) + '</p></div><span class="badge">' + escape(c.status) + '</span></div>' + (c.validation ? '<p class="small">' + c.validation.probes + ' probes · ' + c.validation.batch_ms + ' ms / ' + c.validation.batch_budget_ms + ' ms budget</p><p class="small muted">' + escape(c.validation.checks.join("; ")) + '</p><p class="small">Reference F1: ' + pct(c.validation.evaluation.f1) + ' · Recall: ' + pct(c.validation.evaluation.recall) + '</p><p class="small muted">' + escape(c.validation.evaluation_basis) + '</p>' : '<p class="error">' + escape(c.reason || "Validation in progress") + '</p>') + (c.status === "validated" ? '<div class="button-group"><button class="primary" data-activate="' + c.id + '">Activate candidate</button><button data-discard="' + c.id + '">Discard</button></div>' : "") + '</div>').join("") : empty("No uploaded candidates yet.");
  $("#model-archives").innerHTML = data.archives.length ? '<table><thead><tr><th>Version</th><th>Artifact size</th><th>Action</th></tr></thead><tbody>' + data.archives.map(a => '<tr><td><code>' + escape(a.version) + '</code></td><td>' + (a.bytes / 1024 / 1024).toFixed(1) + ' MB</td><td><button data-rollback="' + a.version + '">Restore this version</button></td></tr>').join("") + '</tbody></table>' : empty("A previous version appears here after a model change.");
  document.querySelectorAll("[data-activate], [data-rollback], [data-discard]").forEach(button => button.onclick = () => busy(button, async () => {
    const action = button.dataset.activate ? "activate" : button.dataset.rollback ? "rollback" : "discard";
    if (!window.confirm(action === "activate" ? "Activate this candidate after reviewing its validation results?" : action === "rollback" ? "Restore archived version " + button.dataset.rollback + "?" : "Discard this pending candidate?")) return;
    const path = action === "rollback" ? "/api/model/versions/" + button.dataset.rollback + "/rollback" : "/api/model/candidates/" + (button.dataset.activate || button.dataset.discard) + (action === "activate" ? "/activate" : "");
    await api(path, {method: action === "discard" ? "DELETE" : "POST", ...(action !== "discard" ? {body: JSON.stringify({expected_version: state.modelVersion, confirmed: true})} : {})});
    await loadModel(); message(action === "rollback" ? "Archived model restored. History retains each original version." : action === "activate" ? "Candidate activated." : "Candidate discarded.");
  }));
}
function performanceQuery() {
  const q = new URLSearchParams({version: $("#performance-version").value, period: $("#performance-period").value});
  if ($("#performance-start").value) q.set("start", $("#performance-start").value);
  if ($("#performance-end").value) q.set("end", $("#performance-end").value);
  return q;
}
function renderTrend(trend) {
  const points = trend.points, eligible = points.filter(p => !p.small_sample);
  const periods = [...new Set(points.map(p => p.period))], versions = [...new Set(points.map(p => p.version))];
  const colors = ["#255776", "#326a52", "#994a3c", "#7d6b40"];
  const x = p => 50 + periods.indexOf(p.period) * 600 / Math.max(1, periods.length - 1);
  const y = p => 180 - p.f1 * 150;
  const chart = eligible.length ? '<svg class="trend-chart" viewBox="0 0 720 230" role="img" aria-label="F1 by period and model version"><text x="8" y="15" font-size="12">F1</text>' + [0, .5, 1].map(value => '<line x1="45" x2="680" y1="' + (180 - value * 150) + '" y2="' + (180 - value * 150) + '" stroke="#dce2e6"/><text x="4" y="' + (184 - value * 150) + '" font-size="10">' + (value * 100) + '%</text>').join("") + versions.map((version, i) => {
    const group = eligible.filter(p => p.version === version);
    return '<polyline fill="none" stroke="' + colors[i % 4] + '" stroke-width="2" points="' + group.map(p => x(p) + "," + y(p)).join(" ") + '"/>' + group.map(p => '<circle cx="' + x(p) + '" cy="' + y(p) + '" r="5" fill="' + colors[i % 4] + '"><title>' + escape(p.period + " / " + p.version) + ': F1 ' + pct(p.f1) + ', ' + p.reviewed + ' reviews</title></circle>').join("");
  }).join("") + periods.map((period, i) => '<text x="' + (50 + i * 600 / Math.max(1, periods.length - 1)) + '" y="210" font-size="10" text-anchor="middle">' + period + '</text>').join("") + '</svg>' : empty("At least 5 reviewed modules in a period are needed to plot a score. Counts remain visible below.");
  $("#performance-trend").innerHTML = chart + '<div class="table-wrap"><table><thead><tr><th>Period</th><th>Version</th><th>Predictions</th><th>Reviewed</th><th>Review coverage</th><th>Accuracy</th><th>Recall</th><th>F1</th><th>Evidence</th></tr></thead><tbody>' + points.map(p => '<tr><td>' + p.period + '</td><td><code>' + escape(p.version) + '</code></td><td>' + p.total + '</td><td>' + p.reviewed + '</td><td>' + pct(p.coverage) + '</td><td>' + pct(p.accuracy) + '</td><td>' + pct(p.recall) + '</td><td>' + pct(p.f1) + '</td><td>' + (p.small_sample ? "Small sample" : "5+ reviewed") + '</td></tr>').join("") + '</tbody></table></div>';
}
function renderDrift() {
  const data = state.drift, select = $("#drift-feature"), chosen = select.value;
  $("#drift-summary").innerHTML = '<p>Model <code>' + escape(data.version) + '</code>: ' + data.count + ' submitted modules / ' + data.reference_count + ' reference observations.</p><p class="small muted">' + escape(data.reference_source) + '</p><p class="notice small">' + (data.sufficient_data ? escape(data.note) : 'Fewer than 30 observations: distributions are shown, but PSI and change flags are withheld.') + '</p>';
  select.innerHTML = data.items.map(item => '<option value="' + item.key + '">' + escape(item.label) + '</option>').join("");
  if (data.items.some(item => item.key === chosen)) select.value = chosen;
  $("#drift-table").innerHTML = '<table><thead><tr><th>Metric</th><th>Reference median</th><th>Current median</th><th>Outside reference range</th><th>PSI</th></tr></thead><tbody>' + data.items.map(item => '<tr><td>' + escape(item.column) + '</td><td>' + item.reference_median.toFixed(2) + '</td><td>' + (item.current_median == null ? "-" : item.current_median.toFixed(2)) + '</td><td>' + pct(item.outside_rate) + '</td><td>' + (item.psi == null ? "Insufficient data" : item.psi.toFixed(3) + (item.psi >= .2 ? " · inspect" : "")) + '</td></tr>').join("") + '</tbody></table>';
  select.onchange = renderDriftChart; renderDriftChart();
}
function renderDriftChart() {
  const item = state.drift.items.find(i => i.key === $("#drift-feature").value);
  if (!item) return;
  const scale = Math.max(.01, ...item.reference, ...item.current), width = 620 / item.reference.length;
  $("#drift-chart").innerHTML = '<p class="small">Blue: reference. Green: current inputs. Bins are fixed reference quantiles; values outside the range enter the outer bins.</p><svg class="trend-chart" viewBox="0 0 720 205" role="img" aria-label="Reference and current metric distributions">' + item.reference.map((value, i) => '<g><title>' + escape(item.column) + ' bin ' + (i + 1) + ': reference ' + pct(value) + ', current ' + pct(item.current[i]) + '</title><rect x="' + (45 + i * width) + '" y="' + (170 - value / scale * 140) + '" width="' + width * .35 + '" height="' + (value / scale * 140) + '" fill="#255776"/><rect x="' + (45 + i * width + width * .4) + '" y="' + (170 - item.current[i] / scale * 140) + '" width="' + width * .35 + '" height="' + (item.current[i] / scale * 140) + '" fill="#326a52"/><text x="' + (45 + i * width) + '" y="190" font-size="11">' + (i + 1) + '</text></g>').join("") + '</svg>';
}
async function previewCsv(event) {
  event.preventDefault();
  const form = new FormData(); form.append("file", $("#batch-file").files[0]);
  await busy($('#batch-form button[type="submit"]'), async () => {
    state.batch = await api("/api/batch/preview", {method: "POST", body: form});
    renderBatch(state.batch); message("Preview ready. Check every row before confirming predictions.");
  });
}
function renderBatch(batch) {
  const results = batch.results || [];
  $("#batch-preview").innerHTML = '<h3>' + (results.length ? "Completed import" : "Preview") + '</h3><p>' + batch.valid_rows + ' valid rows, ' + batch.invalid_rows + ' invalid rows · Model <code>' + escape(batch.version) + '</code></p><div class="table-wrap"><table><thead><tr><th>CSV row</th><th>Module</th><th>Status</th><th>Details</th></tr></thead><tbody>' + batch.items.map(row => '<tr><td>' + row.row + '</td><td>' + escape(row.source_file) + '</td><td>' + (row.errors.length ? "Invalid" : "Valid") + '</td><td>' + escape([...row.errors, ...row.warnings].join(" ") || "Ready") + '</td></tr>').join("") + '</tbody></table></div>' + (results.length ? '<p>Saved ' + results.length + ' assessments to your personal history. These rows have no confirmed defect labels until reviewed.</p><div class="button-group"><button id="batch-download">Download results CSV</button><a href="#history" class="button">Open my history</a></div>' : '<label class="check-label"><input id="batch-confirm" type="checkbox">I reviewed all rows and want to assess them using this model version.</label><button class="primary" id="batch-run" ' + (batch.invalid_rows ? "disabled" : "") + '>Run ' + batch.valid_rows + ' predictions</button>');
  if (results.length) $("#batch-download").onclick = e => download("/api/batch/" + batch.id + "/results.csv", "batch-results.csv", e.currentTarget);
  else $("#batch-run").onclick = e => busy(e.currentTarget, async () => {
    if (!$("#batch-confirm").checked) throw new Error("Confirm that you reviewed the CSV before running.");
    state.batch = await api("/api/batch/" + batch.id + "/run", {method: "POST", body: JSON.stringify({expected_version: batch.version, confirmed: true})});
    renderBatch(state.batch); message("Batch completed and saved to your history.");
  });
}
$("#batch-form").onsubmit = previewCsv;
$("#batch-template").onclick = e => download("/api/batch/template.csv", "jm1-metrics-template.csv", e.currentTarget);
window.addEventListener("hashchange", route);
(async function initialize() {
  try { enterWorkspace(await api("/api/auth/me")); }
  catch {
    const health = await api("/api/health").catch(() => null);
    if (health?.setup_required) $("#setup-notice").hidden = false;
  }
})();
