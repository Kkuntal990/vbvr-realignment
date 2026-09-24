async function saveVerdict(f, c, verdict, note, suggested, savedEl) {
  if (!state.db) return;
  const k = key(f.family, c.sample);
  const body = {
    family: f.family, sample: c.sample, verdict, note: note.trim(),
    suggested: verdict === "edit" && suggested.trim() !== c.prompt ? suggested.trim() : "",
    prompt_id: c.prompt_id, version: DATA.version, at: new Date().toISOString(),
  };
  savedEl.textContent = "saving…";
  try {
    await state.db.collection("verdicts").doc(k).set(body);
    state.verdicts[k] = body;
    savedEl.textContent = "saved";
    renderTop(); renderRail();
    const card = document.getElementById(`clip-${k}`);
    if (card) {
      card.querySelectorAll(".vbtn").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.v === verdict)));
      const sw = card.querySelector(".suggest");
      if (sw) sw.parentElement.hidden = verdict !== "edit";
    }
  } catch (e) {
    if (e && e.code === "invalid_argument") { state.canWrite = false; savedEl.textContent = "You have view-only access; verdicts were not saved."; }
    else savedEl.textContent = "Not saved: " + ((e && e.message) || "try again");
  }
}

async function saveFamNote(fam, note) {
  if (!state.db) return;
  try {
    await state.db.collection("family_notes").doc(fam).set({ family: fam, note: note.trim(), version: DATA.version, at: new Date().toISOString() });
  } catch (e) { alertInline("Family note not saved: " + ((e && e.message) || "try again")); }
}

function alertInline(msg) {
  const b = h("div", { class: "banner", text: msg });
  $("#main").prepend(b);
  setTimeout(() => b.remove(), 6000);
}

function boot() {
  try { const last = localStorage.getItem("np-fam"); if (last && FAMS.some(f => f.family === last)) state.fam = last; } catch (e) {}
  document.querySelectorAll(".chip").forEach(b => b.addEventListener("click", () => {
    state.filter = b.dataset.f; renderTop(); renderRail();
    if (!FAMS.filter(matches).some(f => f.family === state.fam)) { const first = FAMS.find(matches); if (first) go(first.family); }
  }));
  $("#railSelect").addEventListener("change", e => go(e.target.value));
  document.addEventListener("keydown", e => {
    if (e.target.closest("textarea, input, select")) return;
    if (e.key === "]") step(1);
    if (e.key === "[") step(-1);
  });
  renderTop(); renderRail(); renderFamily();
  connect();
}

// Clips are matched to uploaded assets by their unique byte size; a writer's view
// caches the resulting id map in the db so view-only readers get the videos too.
async function resolveVideos(db) {
  const want = {};
  FAMS.forEach(f => f.clips.forEach(c => { if (c.bytes) want[c.bytes] = key(f.family, c.sample); }));
  let assets = null;
  try { assets = await window.claude.use("assets"); } catch (e) {}
  if (assets) {
    try {
      const res = await assets.list();
      const ids = {};
      res.assets.forEach(a => {
        const k = want[a.sizeBytes];
        if (k && String(a.contentType).startsWith("video/")) { DATA.videos[k] = a.url; ids[k] = a.id; }
      });
      if (db) {
        const cur = await db.doc("meta/videos").get();
        const same = cur.exists && JSON.stringify(cur.data().ids) === JSON.stringify(ids);
        if (!same) await db.doc("meta/videos").set({ ids, count: Object.keys(ids).length });
      }
    } catch (e) {}
  } else if (db) {
    try {
      const snap = await db.doc("meta/videos").get();
      if (snap.exists) for (const [k, id] of Object.entries(snap.data().ids || {})) DATA.videos[k] = "/_blob/" + id;
    } catch (e) {}
  }
  renderFamily();
}

async function connect() {
  const db = window.claude && window.claude.use ? await window.claude.use("db") : null;
  if (!db) { state.canWrite = false; renderFamily(); if (window.claude && window.claude.use) resolveVideos(null); return; }
  state.db = db;
  db.collection("verdicts").limit(1000).onSnapshot(snap => {
    const next = {};
    snap.docs.forEach(d => { next[d.id] = d.data(); });
    state.verdicts = next;
    renderTop(); renderRail();
    const f = FAMS.find(x => x.family === state.fam);
    if (f) f.clips.forEach(c => {
      const k = key(f.family, c.sample), v = next[k] || {}, card = document.getElementById(`clip-${k}`);
      if (!card) return;
      card.querySelectorAll(".vbtn").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.v === v.verdict)));
    });
  }, () => {});
  db.collection("family_notes").limit(200).onSnapshot(snap => {
    const next = {};
    snap.docs.forEach(d => { next[d.id] = d.data(); });
    state.notes = next;
    const ta = document.getElementById(`famnote-${state.fam}`);
    if (ta && document.activeElement !== ta) ta.value = (next[state.fam] || {}).note || "";
  }, () => {});
  renderFamily();
  resolveVideos(db);
}

boot();
