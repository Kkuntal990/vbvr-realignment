function clipCard(f, c) {
  const k = key(f.family, c.sample);
  const v = state.verdicts[k] || {};
  const url = DATA.videos[k];
  const saved = h("span", { class: "saved", text: v.at ? `saved ${v.at.slice(0, 16).replace("T", " ")}` : "" });
  const note = h("textarea", { id: `note-${k}`, rows: "2", placeholder: "Note for this clip (what is wrong, what to change)" });
  note.value = v.note || "";
  const suggest = h("textarea", { id: `sugg-${k}`, class: "suggest", placeholder: "Suggested prompt wording" });
  suggest.value = v.suggested || c.prompt;
  const suggestWrap = h("div", { hidden: (v.verdict || "") !== "edit" }, h("div", { class: "label", text: "Your wording" }), suggest);
  const btn = (val, text) => h("button", {
    class: "vbtn", "data-v": val, "aria-pressed": String(v.verdict === val), disabled: !state.canWrite,
    onclick: () => { const cur = (state.verdicts[k] || {}).verdict; saveVerdict(f, c, cur === val ? null : val, note.value, suggest.value, saved); },
  }, text);
  const flags = c.flags.length
    ? h("ul", { class: "flags" }, ...c.flags.map(fl => h("li", { class: SEVERE.has(fl.type) ? "sev" : "" }, h("code", { text: fl.type }), fl.detail)))
    : null;
  const trailItems = [
    ...(c.audit_issues || []).map(i => h("li", { text: `Audit fix (${i.kind || "grounding"}): "${i.claim || ""}" — ${i.evidence || ""}` })),
    ...c.changes.map(t => h("li", { text: "Revised: " + t })),
    ...c.disputed.map(t => h("li", { text: "Disputed: " + t })),
    ...c.open_issues.map(i => h("li", { text: `Open (${i.kind}): ${i.detail}` })),
    ...c.lint.map(t => h("li", { text: "Lint: " + t })),
    c.notes ? h("li", { text: "Designer note: " + c.notes }) : null,
  ].filter(Boolean);
  return h("article", { class: "clip", id: `clip-${k}` },
    h("div", {},
      url ? h("video", { src: url, muted: true, loop: true, playsinline: true, controls: true, preload: "metadata", "data-auto": "1" })
          : h("div", { class: "empty", text: "video not uploaded" }),
      h("div", { class: "meta" }, h("span", { text: `${f.family} / ${c.sample}` }), h("span", { text: `${c.frames} frames @ ${c.fps} fps` }))),
    h("div", { class: "texts" },
      h("div", {},
        h("div", { class: "label" }, `Natural prompt ${DATA.version}`, h("span", { class: "pill " + (c.audit_status === "corrected_verified" ? "fixed" : "pass"), text: c.audit_status === "corrected_verified" ? "audit corrected · verified" : c.audit_status === "accurate" ? "audited · accurate" : (STATUS_TEXT[c.review_status] || c.review_status) }),
          h("span", { text: `${c.prompt_words} words · bench ${c.source_words}` })),
        h("p", { class: "natural", text: c.prompt || "(not written yet)" })),
      h("div", {}, h("div", { class: "label", text: "Bench prompt (abstract)" }), h("p", { class: "source", text: c.source_prompt })),
      flags ? h("div", {}, h("div", { class: "label", text: `Render flags (${c.flags.length})` }), flags) : null,
      trailItems.length ? h("details", { class: "trail" }, h("summary", { text: `Review trail (${trailItems.length})` }), h("ul", {}, ...trailItems)) : null),
    h("div", { class: "verdict" },
      h("div", { class: "vbtns" }, btn("approve", "Approve prompt"), btn("edit", "Edit prompt"), btn("video", "Video problem"), saved),
      note, suggestWrap,
      h("div", { class: "row" }, h("button", {
        class: "save", disabled: !state.canWrite,
        onclick: () => saveVerdict(f, c, (state.verdicts[k] || {}).verdict || null, note.value, suggest.value, saved),
      }, "Save note"))));
}

function renderFamily() {
  const f = FAMS.find(x => x.family === state.fam);
  const main = $("#main");
  if (!f) { main.replaceChildren(h("p", { class: "empty", text: "Pick a family." })); return; }
  const fn = h("textarea", { id: `famnote-${f.family}`, rows: "2", placeholder: `Note for all of ${f.family}` });
  fn.value = (state.notes[f.family] || {}).note || "";
  main.replaceChildren(
    state.db ? null : h("div", { class: "banner", text: "Verdicts cannot be saved in this view. You can still read everything." }),
    h("header", { class: "fam-head" },
      h("h2", {}, f.family, h("span", { class: "task", text: f.task })),
      f.vocabulary.length ? h("div", { class: "vocab" }, ...f.vocabulary.map(v => h("span", {}, h("i", { text: v.abstract + " → " }), v.natural))) : null,
      h("div", { class: "famnote" }, fn, h("div", { class: "row" }, h("button", { class: "save", disabled: !state.canWrite, onclick: () => saveFamNote(f.family, fn.value) }, "Save family note")))),
    ...f.clips.map(c => clipCard(f, c)),
    h("nav", { class: "pager" },
      h("button", { onclick: () => step(-1) }, "← Previous family"),
      h("button", { onclick: () => step(1) }, "Next family →")));
  watchVideos();
}

let io = null;
function watchVideos() {
  if (io) io.disconnect();
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) return;
  io = new IntersectionObserver(es => es.forEach(e => { const v = e.target; if (e.isIntersecting) v.play().catch(() => {}); else v.pause(); }), { threshold: 0.4 });
  document.querySelectorAll("video[data-auto]").forEach(v => io.observe(v));
}
