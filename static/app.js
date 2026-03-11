const $ = (s) => document.querySelector(s);

async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || 'Request failed');
  return data;
}

function formJSON(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function renderApplications(items) {
  const el = $('#applications');
  if (!items.length) {
    el.innerHTML = `<div class="item">No applications yet. Create one to unlock Prepare, Perform, and Observe.</div>`;
    return;
  }
  el.innerHTML = items.map(a => `
    <div class="item">
      <strong>#${a.id} ${a.company_name} — ${a.job_title}</strong><br/>
      <span class="badge b-ok">Alignment ${a.alignment_score}%</span>
      <span class="badge b-warn">Readiness ${a.readiness_score}%</span>
      <div>Skill gaps: ${(a.skill_gaps || []).join(', ') || 'None'}</div>
      <div>Strengths: ${(a.strengths || []).join(', ') || 'N/A'}</div>
      <div>Missing keywords: ${(a.missing_keywords || []).join(', ') || 'N/A'}</div>
    </div>`).join('');
}

async function refreshMe() {
  const me = await api('/api/me');
  if (!me.authenticated) {
    $('#auth-state').textContent = 'Signed out';
    return;
  }
  $('#auth-state').textContent = `${me.user.email} · onboarded: ${me.profile?.onboarding_complete ? 'yes' : 'no'}`;
  try {
    const apps = await api('/api/applications');
    renderApplications(apps);
  } catch {
    renderApplications([]);
  }
}

$('#signup-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    await api('/api/auth/signup', { method: 'POST', body: JSON.stringify(formJSON(e.target)) });
    alert('Account created. Please sign in.');
    e.target.reset();
  } catch (err) { alert(err.message); }
});

$('#login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    await api('/api/auth/login', { method: 'POST', body: JSON.stringify(formJSON(e.target)) });
    await refreshMe();
  } catch (err) { alert(err.message); }
});

$('#logout').addEventListener('click', async () => {
  await api('/api/auth/logout', { method: 'POST' });
  await refreshMe();
});

$('#onboarding-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    await api('/api/onboarding', { method: 'POST', body: JSON.stringify(formJSON(e.target)) });
    alert('Onboarding saved.');
    await refreshMe();
  } catch (err) { alert(err.message); }
});

$('#application-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    await api('/api/applications', { method: 'POST', body: JSON.stringify(formJSON(e.target)) });
    e.target.reset();
    await refreshMe();
  } catch (err) { alert(err.message); }
});

$('#load-prepare').addEventListener('click', async () => {
  const appId = $('#prepare-app-id').value;
  try {
    const data = await api(`/api/applications/${appId}/prepare`);
    $('#prepare-output').textContent = JSON.stringify(data, null, 2);
  } catch (err) { alert(err.message); }
});

$('#answer-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    const data = await api('/api/answers', { method: 'POST', body: JSON.stringify(formJSON(e.target)) });
    $('#prepare-output').textContent = JSON.stringify(data, null, 2);
  } catch (err) { alert(err.message); }
});

$('#session-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    const payload = formJSON(e.target);
    payload.characters = ['Skeptic', 'Friendly Champion', 'Silent Observer'];
    const data = await api('/api/sessions', { method: 'POST', body: JSON.stringify(payload) });
    $('#debrief').textContent = JSON.stringify(data, null, 2);
  } catch (err) { alert(err.message); }
});

$('#load-history').addEventListener('click', async () => {
  try {
    const data = await api('/api/sessions/history');
    $('#history-output').textContent = JSON.stringify(data, null, 2);
  } catch (err) { alert(err.message); }
});

$('#load-observe').addEventListener('click', async () => {
  try {
    const sessionId = $('#observe-session-id').value;
    const data = await api(`/api/observe/${sessionId}`);
    $('#observe-output').textContent = JSON.stringify(data, null, 2);
  } catch (err) { alert(err.message); }
});

$('#load-metrics').addEventListener('click', async () => {
  try {
    const data = await api('/api/metrics');
    $('#metrics-output').textContent = JSON.stringify(data, null, 2);
  } catch (err) { alert(err.message); }
});

$('#flashcard-next').addEventListener('click', () => {
  alert('Flashcard mode cue: prioritize low-confidence answers (1-2 stars), then rehearse 3-star, then 4-5 star maintenance.');
});

refreshMe();
