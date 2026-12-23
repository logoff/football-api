// Shared by every page: the API address, requests, copy buttons, and the home page's demos (showcase-site D2, D3).

const API = (() => {
  const override = new URLSearchParams(location.search).get("api");
  const base = (override ?? window.FOOTBALL_API ?? "").replace(/\/+$/, "");
  return base || location.origin;
})();

async function api(path) {
  const resp = await fetch(API + path, { headers: { accept: "application/json" } });
  const body = await resp.json().catch(() => null);
  if (!resp.ok) throw new Error(body?.error?.message ?? `HTTP ${resp.status}`);
  return body;
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

function show(target, ...nodes) {
  target.replaceChildren(...nodes.flat());
}

function status(target, text) {
  show(target, el("p", { class: "status" }, text));
}

function failed(target, err) {
  const text = err instanceof TypeError
    ? `The API at ${API} can't be reached right now.`
    : `The API refused the request: ${err.message}`;
  show(target, el("p", { class: "status error" }, text));
}

function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

const fmt = new Intl.NumberFormat("en");
const plural = (n, one, many = `${one}s`) => `${fmt.format(n)} ${n === 1 ? one : many}`;
const years = (h) => (h.first_year ? (h.first_year === h.last_year ? `${h.first_year}` : `${h.first_year}–${h.last_year}`) : "");
const kickoff = (m) => (m.kickoff_utc ? m.kickoff_utc.slice(0, 10) : "undated");

function score(m) {
  if (m.home_score === null) return "–";
  const pens = m.decided_by === "PENALTIES" ? ` (${m.home_pens}–${m.away_pens} pens)` : "";
  return `${m.home_score}–${m.away_score}${pens}`;
}

// --- every page --------------------------------------------------------------------

function fillAddresses() {
  for (const node of document.querySelectorAll("[data-api]")) {
    node.textContent = node.textContent.replaceAll("{api}", API).replaceAll("{mcp}", `${API}/mcp`);
  }
  for (const node of document.querySelectorAll("a[data-api-href]")) {
    node.href = API + node.dataset.apiHref;
  }
}

function addCopyButtons() {
  for (const pre of document.querySelectorAll("pre")) {
    const button = el("button", { class: "copy", type: "button" }, "Copy");
    button.addEventListener("click", async () => {
      await navigator.clipboard.writeText(pre.querySelector("code")?.textContent ?? pre.textContent);
      button.textContent = "Copied";
      setTimeout(() => (button.textContent = "Copy"), 1500);
    });
    pre.append(button);
  }
}

// --- demos on the home page ----------------------------------------------------------

let competitions = new Map();

async function loadCompetitions() {
  const page = await api("/v1/competitions?limit=200");
  competitions = new Map(page.data.map((c) => [c.id, c]));
  return page.data;
}

function searchDemo() {
  const input = document.getElementById("search-q");
  const out = document.getElementById("search-out");
  const run = debounce(async () => {
    const q = input.value.trim();
    if (q.length < 2) return status(out, "Type at least two letters.");
    try {
      const { data } = await api(`/v1/search?q=${encodeURIComponent(q)}&limit=8`);
      if (!data.length) return status(out, "No names match.");
      show(out, el("ul", { class: "hits" }, data.map((h) =>
        el("li", {},
          el("span", { class: "kind" }, h.kind),
          el("span", {}, h.name, h.matched_name !== h.name ? el("span", { class: "matched" }, ` · as “${h.matched_name}”`) : null),
          el("span", { class: "meta" }, [h.country, years(h), plural(h.seasons, "season")].filter(Boolean).join(" · ")),
        ))));
    } catch (err) {
      failed(out, err);
    }
  }, 200);
  input.addEventListener("input", run);
  run();
}

// A text field that searches teams and remembers the one picked.
function teamPicker(input, onPick) {
  const list = el("ul", { hidden: "" });
  input.after(list);
  input.addEventListener("input", debounce(async () => {
    const q = input.value.trim();
    if (q.length < 2) return (list.hidden = true);
    try {
      const { data } = await api(`/v1/search?q=${encodeURIComponent(q)}&kind=team&limit=6`);
      show(list, data.map((h) => el("li", {
        onclick: () => {
          input.value = h.name;
          list.hidden = true;
          onPick(h);
        },
      }, `${h.name} `, el("span", { class: "matched" }, [h.country, years(h)].filter(Boolean).join(" · ")))));
      list.hidden = !data.length;
    } catch {
      list.hidden = true;
    }
  }, 200));
  input.addEventListener("blur", () => setTimeout(() => (list.hidden = true), 200));
}

async function firstTeam(name) {
  const { data } = await api(`/v1/search?q=${encodeURIComponent(name)}&kind=team&limit=1`);
  return data[0];
}

function headToHeadDemo() {
  const out = document.getElementById("h2h-out");
  const inputs = [document.getElementById("h2h-a"), document.getElementById("h2h-b")];
  const picked = [null, null];

  async function draw() {
    const [a, b] = picked;
    if (!a || !b) return;
    status(out, "Counting…");
    try {
      const [record, matches] = await Promise.all([
        api(`/v1/teams/${a.id}/record?opponent_id=${b.id}`),
        api(`/v1/matches?team_id=${a.id}&opponent_id=${b.id}&expand=teams&limit=200`),
      ]);
      const t = record.total;
      if (!t.played) return status(out, `${a.name} and ${b.name} haven't met in the data.`);
      const pct = (n) => `${(100 * n) / t.played}%`;
      const completed = matches.data.filter((m) => m.status === "COMPLETED");
      const dated = completed.filter((m) => m.kickoff_utc);
      const recent = dated.slice(-8).reverse();  // undated matches sort last, so the latest dated ones
      show(out,
        el("div", { class: "record" },
          el("div", {}, el("b", {}, t.won), el("span", {}, `${a.name} won`)),
          el("div", {}, el("b", {}, t.drawn), el("span", {}, "drawn")),
          el("div", {}, el("b", {}, t.lost), el("span", {}, `${b.name} won`))),
        el("div", { class: "bar", role: "img", "aria-label": `${t.won} won, ${t.drawn} drawn, ${t.lost} lost` },
          el("i", { class: "w", style: `width:${pct(t.won)}` }),
          el("i", { class: "d", style: `width:${pct(t.drawn)}` }),
          el("i", { class: "l", style: `width:${pct(t.lost)}` })),
        el("p", { class: "coverage" },
          `${plural(t.played, "match", "matches")} over ${plural(record.seasons, "season")}, goals ${t.goals_for}–${t.goals_against}`,
          t.won_on_penalties + t.lost_on_penalties ? `; ${plural(t.won_on_penalties + t.lost_on_penalties, "draw")} went to penalties` : "",
          "."),
        el("table", {},
          el("thead", {}, el("tr", {}, el("th", {}, "Date"), el("th", {}, "Competition"), el("th", {}, "Match"), el("th", { class: "num" }, "Score"))),
          el("tbody", {}, recent.map((m) => el("tr", {},
            el("td", {}, kickoff(m)),
            el("td", {}, competitions.get(m.competition_id)?.name ?? ""),
            el("td", {}, `${m.home_team.name} v ${m.away_team.name}`),
            el("td", { class: "num" }, score(m)))))),
        el("p", { class: "note" }, `Latest ${recent.length} of ${t.played}`,
          completed.length > dated.length ? ` (${plural(completed.length - dated.length, "match", "matches")} without a date)` : "", ", from ", el("code", {}, "/v1/teams/{id}/record"), " and ", el("code", {}, "/v1/matches?opponent_id=…"), "."),
      );
    } catch (err) {
      failed(out, err);
    }
  }

  inputs.forEach((input, i) => teamPicker(input, (hit) => {
    picked[i] = hit;
    draw();
  }));
  Promise.all(inputs.map((input) => firstTeam(input.value)))
    .then((hits) => {
      hits.forEach((h, i) => (picked[i] = h));
      draw();
    })
    .catch((err) => failed(out, err));
}

function scorersDemo(list) {
  const select = document.getElementById("scorers-comp");
  const out = document.getElementById("scorers-out");
  for (const c of [...list].sort((x, y) => x.name.localeCompare(y.name))) {
    select.append(el("option", { value: c.id }, c.name));
  }
  select.value = list.find((c) => c.name === "FIFA World Cup")?.id ?? list[0]?.id;

  async function draw() {
    status(out, "Counting…");
    try {
      const tally = await api(`/v1/scorers?competition_id=${select.value}&limit=10`);
      const { seasons, seasons_with_scorers: known, seasons_with_partial_scorers: partial } = tally.coverage;
      show(out,
        el("p", { class: "coverage" }, el("strong", {}, `${known} of ${seasons}`), seasons === 1 ? " season lists its scorers" : " seasons list their scorers",
          partial ? [", ", el("strong", {}, `${partial}`), " only some matches'"] : [],
          known < seasons ? ": goals not listed aren't counted." : "."),
        tally.data.length
          ? el("table", {},
            el("thead", {}, el("tr", {}, el("th", {}, "Scorer"), el("th", {}, "For"), el("th", { class: "num" }, "Goals"), el("th", { class: "num" }, "Pens"))),
            el("tbody", {}, tally.data.map((s) => el("tr", {},
              el("td", {}, s.name),
              el("td", {}, s.teams.map((t) => t.name).join(", ")),
              el("td", { class: "num" }, s.goals),
              el("td", { class: "num" }, s.penalties)))))
          : el("p", { class: "status" }, "No scorers are known for this competition."));
    } catch (err) {
      failed(out, err);
    }
  }
  select.addEventListener("change", draw);
  draw();
}

function tableDemo(list) {
  const compSelect = document.getElementById("table-comp");
  const seasonSelect = document.getElementById("table-season");
  const out = document.getElementById("table-out");
  for (const c of list.filter((c) => c.format === "LEAGUE").sort((x, y) => x.name.localeCompare(y.name))) {
    compSelect.append(el("option", { value: c.id }, c.name));
  }
  compSelect.value = list.find((c) => c.name === "Premier League")?.id ?? compSelect.value;

  async function loadSeasons() {
    try {
      let seasons = [];
      let cursor = "";
      do {
        const page = await api(`/v1/seasons?competition_id=${compSelect.value}&limit=200${cursor ? `&cursor=${cursor}` : ""}`);
        seasons = seasons.concat(page.data);
        cursor = page.next_cursor;
      } while (cursor);
      seasons.sort((x, y) => y.label.localeCompare(x.label));
      show(seasonSelect, seasons.map((s) => el("option", { value: s.id }, s.label)));
      const done = seasons.find((s) => s.status === "COMPLETED");
      if (done) seasonSelect.value = done.id;
      draw();
    } catch (err) {
      failed(out, err);
    }
  }

  async function draw() {
    status(out, "Computing the table…");
    try {
      const standings = await api(`/v1/seasons/${seasonSelect.value}/standings?expand=teams`);
      const [table] = standings.tables;
      if (!table) return status(out, "No table for this season.");
      show(out,
        el("table", {},
          el("thead", {}, el("tr", {}, ["", "Team", "P", "W", "D", "L", "GD", "Pts"].map((h, i) => el("th", { class: i > 1 ? "num" : "" }, h)))),
          el("tbody", {}, table.rows.map((r) => el("tr", {},
            el("td", {}, r.position),
            el("td", {}, r.team?.name ?? "", r.adjustments.length ? " *" : ""),
            [r.played, r.won, r.drawn, r.lost, r.goal_difference > 0 ? `+${r.goal_difference}` : r.goal_difference, r.points]
              .map((v) => el("td", { class: "num" }, v)))))),
        el("p", { class: "note" }, "Computed from the season's results with the competition's ranking rules",
          table.rows.some((r) => r.adjustments.length) ? "; * marks a point adjustment." : "."));
    } catch (err) {
      failed(out, err);
    }
  }
  compSelect.addEventListener("change", loadSeasons);
  seasonSelect.addEventListener("change", draw);
  loadSeasons();
}

async function homeDemos() {
  searchDemo();
  try {
    const list = await loadCompetitions();  // the head-to-head names each match's competition
    headToHeadDemo();
    scorersDemo(list);
    tableDemo(list);
  } catch (err) {
    for (const id of ["h2h-out", "scorers-out", "table-out"]) failed(document.getElementById(id), err);
  }
}

fillAddresses();
addCopyButtons();
if (document.getElementById("search-q")) homeDemos();
