const q = (s) => document.querySelector(s);

async function j(url, options = {}) {
  const r = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  return r.json();
}

async function loadProfile() {
  const p = await j("/api/profile");
  q("#profile").textContent = `Current: ${p.full_name} | Plan: ${p.plan} | Anxiety: ${p.anxiety_level}/10`;
  const f = q("#profile-form");
  ["full_name", "anxiety_level", "years_experience", "target_roles", "interview_date", "plan"].forEach((k) => f.elements[k].value = p[k] || "");
  f.elements.notifications_enabled.checked = !!p.notifications_enabled;
}

async function loadApps() {
  const apps = await j("/api/applications");
  q("#applications").innerHTML = apps.length
    ? apps.map(a => `<li>#${a.id} ${a.company} — ${a.role} (match ${a.match_score}%) skills: ${a.skills_json}</li>`).join("")
    : "<li>Empty state: create your first application.</li>";
}

q("#profile-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target;
  await j("/api/profile", { method: "POST", body: JSON.stringify(Object.fromEntries(new FormData(f).entries())) });
  await loadProfile();
});

q("#application-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = Object.fromEntries(new FormData(e.target).entries());
  const result = await j("/api/applications", { method: "POST", body: JSON.stringify(payload) });
  alert(`Application created. Match score ${result.match_score}%.`);
  e.target.reset();
  await loadApps();
});

q("#load-prepare").addEventListener("click", async () => {
  const id = q("#prepare-id").value;
  const data = await j(`/api/prepare/${id}`);
  q("#prepare-output").textContent = JSON.stringify(data, null, 2);
});

q("#answer-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await j("/api/answers", { method: "POST", body: JSON.stringify(Object.fromEntries(new FormData(e.target).entries())) });
  alert("Saved. Confidence tracked for flashcard repetition.");
  e.target.reset();
});

q("#perform-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const data = await j("/api/perform", { method: "POST", body: JSON.stringify(Object.fromEntries(new FormData(e.target).entries())) });
  q("#debrief").textContent = JSON.stringify(data.debrief, null, 2);
});

q("#load-observe").addEventListener("click", async () => {
  const id = q("#observe-id").value;
  const data = await j(`/api/observe/${id}`);
  q("#observe-output").textContent = JSON.stringify(data, null, 2);
});

q("#load-history").addEventListener("click", async () => {
  const data = await j("/api/history");
  q("#history-output").textContent = JSON.stringify(data, null, 2);
});

loadProfile();
loadApps();
