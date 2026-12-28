import { badges, csv, lookup, number, share, validate } from "./counts.mjs";

const byId = id => document.getElementById(id);
function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

function setTheme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  byId("theme").setAttribute("aria-pressed", dark);
}

setTheme(localStorage.getItem("theme") === "dark");
byId("theme").onclick = () => {
  const dark = !document.documentElement.classList.contains("dark");
  setTheme(dark);
  localStorage.setItem("theme", dark ? "dark" : "light");
};

function link(name) {
  const a = element("a", name);
  a.href = "package.html?package=" + encodeURIComponent(name);
  return a;
}

function rankings({ stats, rows }) {
  byId("total").textContent = number(stats.totalRepos);
  byId("covered").textContent = number(stats.reposWithHits);
  byId("names").textContent = number(rows.length);
  const body = byId("rankings");
  let start = 0, column = 1, direction = -1;
  let matches = rows;

  function showPage() {
    const size = Number(byId("limit").value);
    const end = Math.min(start + size, matches.length);
    body.replaceChildren();
    for (const [name, n, files, rank] of matches.slice(start, end)) {
      const tr = body.insertRow();
      tr.insertCell().textContent = number(rank);
      tr.insertCell().append(link(name));
      tr.insertCell().textContent = number(n);
      const cell = tr.insertCell();
      const bar = element("span", "");
      bar.className = "bar";
      bar.style.setProperty("--share", (100 * n) / stats.totalRepos + "%");
      cell.append(bar, share(n, stats.totalRepos));
      tr.insertCell().textContent = number(files);
    }
    byId("matches").textContent = matches.length
      ? number(start + 1) + "–" + number(end) + " of " + number(matches.length)
      : "No matching imports";
    byId("prev").disabled = !start;
    byId("next").disabled = end === matches.length;
  }

  function filter() {
    const query = byId("query").value.trim().toLowerCase();
    matches = rows.filter(([name]) => name.toLowerCase().includes(query));
    if (column !== 1 || direction !== -1) {
      matches.sort((a, b) => direction * (column === 0
        ? a[0].localeCompare(b[0], "en") : a[column] - b[column]));
    }
    start = 0;
    showPage();
  }

  for (const button of document.querySelectorAll("[data-sort]")) {
    button.onclick = () => {
      const key = Number(button.dataset.sort);
      direction = key === column ? -direction : (key === 0 ? 1 : -1);
      column = key;
      document.querySelector("th[aria-sort]").removeAttribute("aria-sort");
      button.parentElement.setAttribute("aria-sort", direction === 1 ? "ascending" : "descending");
      filter();
    };
  }
  byId("query").oninput = filter;
  byId("limit").onchange = () => { start = 0; showPage(); };
  for (const [id, delta] of [["next", 1], ["prev", -1]]) {
    byId(id).onclick = () => { start += delta * Number(byId("limit").value); showPage(); };
  }
  byId("download").onclick = () => {
    const a = element("a", "");
    a.href = URL.createObjectURL(new Blob([csv(rows)], { type: "text/csv;charset=utf-8" }));
    a.download = "library_counts.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  filter();
}

function details({ stats, rows }) {
  const input = byId("query");
  const output = byId("details");
  const query = (new URLSearchParams(location.search).get("package") || "").trim();
  input.value = query;
  const choices = lookup(rows, query);

  function suggest() {
    const term = input.value.trim().toLowerCase();
    const found = rows.filter(([name]) => name.toLowerCase().includes(term)).slice(0, 10);
    output.replaceChildren(element("p", found.length ? "Select an import name" : "No matching imports."));
    for (const [name] of found) output.append(link(name), " ");
  }
  input.oninput = suggest;
  if (!query || !choices.length) return suggest();
  if (choices.length > 1) {
    output.append(element("p", "Several names differ only in capitalization. Choose one."));
    for (const [name] of choices) output.append(link(name), " ");
    return;
  }
  const [name, n, files, rank] = choices[0];
  output.append(
    element("h2", name),
    element("p", `Rank ${number(rank)} · ${number(n)} of ${number(stats.totalRepos)} repositories (${share(n, stats.totalRepos)}) · ${number(files)} files`),
    element("p", "Copy the Markdown to your README. These badges show a dated snapshot. Copy them again to update the numbers.")
  );
  for (const { url, alt, markdown } of badges(choices[0], stats)) {
    const preview = document.createElement("img");
    preview.alt = alt;
    preview.src = url;
    const field = document.createElement("input");
    field.readOnly = true;
    field.setAttribute("aria-label", alt + " Markdown");
    field.value = markdown;
    const copy = element("button", "Copy");
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(markdown);
        copy.textContent = "Copied";
      } catch {
        field.select();
        copy.textContent = "Copy selection";
      }
    };
    const group = element("div", "");
    group.append(field, copy);
    output.append(preview, group);
  }
}

async function load() {
  try {
    const response = await fetch("data/dashboard.json");
    if (!response.ok) throw new Error("Snapshot unavailable");
    const data = validate(await response.json());
    const { stats } = data;
    byId("date").textContent = "Latest scan · " + stats.lastDate;
    const other = stats.totalRepos - stats.reposWithHits - stats.historicalUnknown;
    byId("coverage").textContent = `Of the repositories in the roster, ${number(stats.historicalUnknown)} have unknown historical scan outcomes. Another ${number(other)} have no eligible imports on record. Scans can miss imports.`;
    if (byId("rankings")) rankings(data);
    else details(data);
    byId("status").hidden = true;
    byId("snapshot").hidden = false;
  } catch (error) {
    console.error(error);
    byId("status").textContent = "Import counts are unavailable. Reload the page to try again.";
  }
}
if (byId("snapshot")) load();
