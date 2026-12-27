export const number = (n) => n.toLocaleString("en-US");

export function share(count, total) {
  const percent = (100 * count) / total;
  return percent > 0 && percent < 0.01 ? "<0.01%" : percent.toFixed(2) + "%";
}

export function validate({ stats, rows }) {
  const { totalRepos, historicalUnknown, historicalRepos, reposWithHits, uniquePackages } = stats;
  if (![totalRepos, historicalUnknown, historicalRepos, reposWithHits, uniquePackages]
        .every(n => Number.isSafeInteger(n) && n >= 0) ||
      historicalUnknown > historicalRepos || historicalRepos > totalRepos ||
      reposWithHits + historicalUnknown > totalRepos || !uniquePackages ||
      !Array.isArray(rows) || rows.length !== uniquePackages ||
      !/^\d{4}-\d{2}-\d{2}$/.test(stats.lastDate)) {
    throw new Error("Invalid coverage");
  }
  const names = new Set();
  let previous = Infinity, rank;
  rows.forEach(([name, n, files, order], index) => {
    if (n !== previous) rank = index + 1;
    if (typeof name !== "string" || !name || names.has(name) || /[,\r\n]/.test(name) ||
        !Number.isSafeInteger(n) || !Number.isSafeInteger(files) ||
        n < 1 || n > reposWithHits || files < n || n > previous || order !== rank) {
      throw new Error("Invalid import count or rank");
    }
    previous = n;
    names.add(name);
  });
  return { stats, rows };
}

export function lookup(rows, query) {
  const exact = rows.find(([name]) => name === query);
  if (exact) return [exact];
  return rows.filter(([name]) => name.toLowerCase() === query.toLowerCase());
}

export function csv(rows) {
  return "library,count,file_count,rank\n" + rows.map(row => row.join(",")).join("\n") + "\n";
}

export function badges([name, n, , rank], stats) {
  const date = stats.lastDate;
  const base = "https://recite.github.io/user/package.html?package=" + encodeURIComponent(name);
  return [
    ["repositories", number(n) + " of " + number(stats.totalRepos)],
    ["roster share", share(n, stats.totalRepos)],
    ["repository rank", "#" + number(rank)],
  ].map(([label, value]) => {
    const text = name + " " + label + " " + date;
    const encoded = encodeURIComponent(text.replaceAll("_", "__").replaceAll("-", "--"));
    const url = "https://img.shields.io/badge/" + encoded + "-" + encodeURIComponent(value) + "-1764cb";
    return { url, alt: text + " " + value, markdown: "[![" + text + " " + value + "](" + url + ")](" + base + ")" };
  });
}
