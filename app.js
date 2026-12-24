"use strict";

const stateNames = {
  OH: "オハイオ州",
  IN: "インディアナ州",
  MI: "ミシガン州",
  KY: "ケンタッキー州",
  PA: "ペンシルベニア州",
  WV: "ウェストバージニア州",
};

const localCities = ["Sidney", "Piqua", "Troy"];
const NEWS_FIRST_SHOWN = 5;

let organizations = [];
let events = [];
let news = [];

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function safeUrl(value) {
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) ? url.href : "";
  } catch {
    return "";
  }
}

function matches(item, state, keyword) {
  if (state && item.state !== state) return false;
  if (!keyword) return true;
  return JSON.stringify(item).toLowerCase().includes(keyword);
}

function parseDate(value) {
  if (!value) return null;
  const date = new Date(`${String(value).slice(0, 10)}T12:00:00`);
  return Number.isNaN(date.getTime()) ? null : date;
}

const weekdayNames = ["日曜日", "月曜日", "火曜日", "水曜日", "木曜日", "金曜日", "土曜日"];

// Builds the large date block: month / day / weekday, with an
// "ongoing until ..." form for exhibitions already under way.
function dateBlock(event) {
  const box = el("div", "date");
  const start = parseDate(event.start_date);
  const end = parseDate(event.end_date);
  const today = new Date();
  today.setHours(12, 0, 0, 0);

  if (event.date_label) {
    box.append(el("span", "month", "日程"));
    box.append(el("span", "day", event.date_label));
    return box;
  }
  if (start && end && start < today && today <= end) {
    box.append(el("span", "month", "開催中"));
    box.append(el("span", "day", `〜${end.getMonth() + 1}/${end.getDate()}`));
    box.append(el("span", "weekday", `${end.getFullYear()}年まで`));
    return box;
  }
  if (!start && !end) {
    box.append(el("span", "month", "日程"));
    box.append(el("span", "day", "未定"));
    box.append(el("span", "weekday", "公式ページで確認"));
    return box;
  }
  const main = start || end;
  box.append(el("span", "month", `${main.getFullYear()}年${main.getMonth() + 1}月`));
  box.append(el("span", "day", String(main.getDate())));
  box.append(el("span", "weekday", weekdayNames[main.getDay()]));
  if (start && end && event.start_date !== event.end_date) {
    const sameMonth = start.getMonth() === end.getMonth() && start.getFullYear() === end.getFullYear();
    box.append(el("span", "until", sameMonth
      ? `〜${end.getDate()}日`
      : `〜${end.getMonth() + 1}月${end.getDate()}日`));
  }
  return box;
}

function eventRow(event) {
  const row = el("article", "event");
  row.append(dateBlock(event));

  const body = el("div");
  body.append(el("h3", "", event.title));
  const area = [event.city, event.state].filter(Boolean).join(", ");
  if (event.venue || area) {
    const place = el("p", "place", event.venue || area);
    if (event.venue && area) {
      place.append(el("span", "area", ` ／ ${area}`));
    }
    body.append(place);
  }
  if (event.description) body.append(el("p", "desc", event.description));
  row.append(body);

  const url = safeUrl(event.url);
  if (url) {
    const link = el("a", "official", "公式情報");
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    row.append(link);
  }
  return row;
}

function renderLocal(state, keyword) {
  const list = document.getElementById("localList");
  list.replaceChildren();
  let total = 0;
  for (const city of localCities) {
    const visible = events.filter((item) => item.city === city && matches(item, state, keyword));
    if (!visible.length) continue;
    total += visible.length;
    const group = el("div", "local-group");
    const head = el("h3", "city", city);
    head.append(el("span", "count", `${visible.length}件`));
    group.append(head);
    for (const event of visible) group.append(eventRow(event));
    list.append(group);
  }
  document.getElementById("localEmpty").hidden = total > 0;
}

function renderEvents(state, keyword) {
  const list = document.getElementById("eventList");
  list.replaceChildren();
  const visible = events.filter((item) => !localCities.includes(item.city) && matches(item, state, keyword));
  document.getElementById("eventEmpty").hidden = visible.length > 0;
  for (const event of visible) list.append(eventRow(event));
}

function renderOrganizations(state, keyword) {
  const list = document.getElementById("organizationList");
  list.replaceChildren();
  const visible = organizations.filter((item) => matches(item, state, keyword));
  document.getElementById("organizationEmpty").hidden = visible.length > 0;

  for (const org of visible) {
    const box = el("article", "org");
    const area = [stateNames[org.state] || org.state, org.city].filter(Boolean).join(" ");
    if (area) box.append(el("p", "area", area));
    box.append(el("h3", "", org.name_ja || org.name));
    if (org.name_ja && org.name) box.append(el("p", "en", org.name));
    if (org.description) box.append(el("p", "desc", org.description));
    const url = safeUrl(org.url);
    if (url) {
      const link = el("a", "", "公式サイト");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      box.append(link);
    }
    list.append(box);
  }
}

// The same story often arrives from several outlets. Collapse items whose
// headline matches once the trailing " - Source" part is removed.
function newsKey(item) {
  let title = String(item.title || "").toLowerCase();
  if (item.source) {
    const suffix = ` - ${String(item.source).toLowerCase()}`;
    if (title.endsWith(suffix)) title = title.slice(0, -suffix.length);
  }
  return title.replace(/[^a-z0-9぀-ヿ一-鿿]+/g, " ").trim();
}

function dedupeNews(items) {
  const seen = new Set();
  return items.filter((item) => {
    const key = newsKey(item);
    if (!key || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function newsRow(item) {
  const box = el("article", "news-item");
  const meta = el("div", "meta");
  const bits = [stateNames[item.state] || item.state, item.source, item.published_label].filter(Boolean);
  bits.forEach((bit, index) => {
    if (index) meta.append(document.createElement("br"));
    meta.append(document.createTextNode(bit));
  });
  box.append(meta);

  const heading = el("h3");
  const url = safeUrl(item.url);
  if (url) {
    const link = el("a", "", item.title);
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    heading.append(link);
  } else {
    heading.textContent = item.title;
  }
  heading.title = item.title || "";
  box.append(heading);
  return box;
}

function renderNews(state, keyword) {
  const list = document.getElementById("newsList");
  list.replaceChildren();
  const visible = dedupeNews(news.filter((item) => matches(item, state, keyword)));
  document.getElementById("newsEmpty").hidden = visible.length > 0;

  for (const item of visible.slice(0, NEWS_FIRST_SHOWN)) list.append(newsRow(item));
  const rest = visible.slice(NEWS_FIRST_SHOWN);
  if (rest.length) {
    const details = el("details", "more");
    details.append(el("summary", "", `残りの新着候補も見る（あと${rest.length}件）`));
    for (const item of rest) details.append(newsRow(item));
    list.append(details);
  }
}

function render() {
  const state = document.getElementById("stateFilter").value;
  const keyword = document.getElementById("keywordFilter").value.trim().toLowerCase();
  renderLocal(state, keyword);
  renderEvents(state, keyword);
  renderOrganizations(state, keyword);
  renderNews(state, keyword);
}

async function loadJson(path, fallback) {
  try {
    const response = await fetch(path, { cache: "no-cache" });
    if (!response.ok) throw new Error(response.status);
    return await response.json();
  } catch {
    return fallback;
  }
}

async function init() {
  const [orgData, eventData, newsData, status] = await Promise.all([
    loadJson("data/organizations.json", []),
    loadJson("data/events.json", []),
    loadJson("data/news.json", []),
    loadJson("data/status.json", {}),
  ]);
  organizations = Array.isArray(orgData) ? orgData : orgData.organizations || [];
  events = Array.isArray(eventData) ? eventData : eventData.events || [];
  news = Array.isArray(newsData) ? newsData : newsData.items || [];

  const statusNode = document.getElementById("statusText") || document.getElementById("status");
  if (status.last_checked_label) {
    statusNode.textContent = `最終自動確認：${status.last_checked_label}`;
  } else if (status.last_checked) {
    statusNode.textContent = `最終自動確認：${new Date(status.last_checked).toLocaleString("ja-JP")}`;
  } else {
    statusNode.textContent = "毎日1回、公式ページと検索結果を自動確認します。";
  }

  document.getElementById("stateFilter").addEventListener("change", render);
  document.getElementById("keywordFilter").addEventListener("input", render);
  render();
}

init();
