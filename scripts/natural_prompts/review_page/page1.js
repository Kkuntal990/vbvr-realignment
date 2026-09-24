const DATA = window.__DATA__;
const FAMS = DATA.families;
const state = { fam: FAMS[0] ? FAMS[0].family : null, filter: "all", verdicts: {}, notes: {}, db: null, canWrite: true };
const $ = (sel, el = document) => el.querySelector(sel);
const h = (tag, attrs = {}, ...kids) => {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "text") el.textContent = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined) el.append(kid);
  return el;
};
const key = (f, s) => `${f}_${s}`;
const SEVERE = new Set(["render_unusable", "render_wrong_outcome", "render_missing_element", "source_inconsistent"]);
const STATUS_TEXT = { pass: "passed review", fixed: "revised · re-check passed", open: "issue still open", unreviewed: "not reviewed", pending: "not written yet" };

function famStats(f) {
  const vs = f.clips.map(c => (state.verdicts[key(f.family, c.sample)] || {}).verdict || null);
  const flagged = f.clips.filter(c => c.flags.length).length;
  const open = f.clips.filter(c => c.review_status === "open").length;
  return { vs, flagged, open };
}

function matches(f) {
  const s = famStats(f);
  switch (state.filter) {
    case "flagged": return s.flagged > 0;
    case "open": return s.open > 0;
    case "todo": return s.vs.some(v => !v);
    case "edit": return s.vs.includes("edit");
    case "video": return s.vs.includes("video");
    default: return true;
  }
}

function renderTop() {
  const all = FAMS.flatMap(f => f.clips.map(c => (state.verdicts[key(f.family, c.sample)] || {}).verdict));
  const n = all.length;
  const count = v => all.filter(x => x === v).length;
  const flagged = FAMS.reduce((a, f) => a + f.clips.filter(c => c.flags.length).length, 0);
  $("#stats").replaceChildren(
    h("span", { class: "stat" }, h("b", { text: String(n - all.filter(Boolean).length) }), " to review"),
    h("span", { class: "stat" }, h("b", { text: String(count("approve")) }), " approved"),
    h("span", { class: "stat" }, h("b", { text: String(count("edit")) }), " need edits"),
    h("span", { class: "stat" }, h("b", { text: String(count("video")) }), " video problems"),
    h("span", { class: "stat" }, h("b", { text: String(flagged) }), " clips with render flags"),
  );
  for (const b of document.querySelectorAll(".chip")) b.setAttribute("aria-pressed", String(b.dataset.f === state.filter));
}

function renderRail() {
  const list = FAMS.filter(matches);
  $("#rail").replaceChildren(...list.map(f => {
    const s = famStats(f);
    return h("button", { class: "fam", "aria-current": String(f.family === state.fam), onclick: () => go(f.family) },
      h("span", { class: "id", text: f.family }),
      h("span", { class: "flagn", text: s.flagged ? `${s.flagged} flagged` : "" }),
      h("span", { class: "dots", "aria-hidden": "true" }, ...s.vs.map(v => h("span", { class: "dot " + (v || "") }))));
  }));
  const sel = $("#railSelect");
  sel.replaceChildren(...list.map(f => h("option", { value: f.family, selected: f.family === state.fam, text: `${f.family} · ${famStats(f).vs.filter(Boolean).length}/5 reviewed` })));
  if (!list.length) $("#rail").append(h("p", { class: "empty", text: "No families match." }));
}

function go(fam) {
  state.fam = fam;
  try { localStorage.setItem("np-fam", fam); } catch (e) {}
  renderRail();
  renderFamily();
  window.scrollTo({ top: 0 });
}

function step(d) {
  const list = FAMS.filter(matches).map(f => f.family);
  const i = list.indexOf(state.fam);
  const next = list[Math.min(list.length - 1, Math.max(0, (i < 0 ? 0 : i + d)))];
  if (next) go(next);
}
