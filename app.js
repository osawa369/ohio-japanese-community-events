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

function formatDate(value) {
  if (!value) return "";
  const date = new Date(`${value.slice(0, 10)}T12:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("ja-JP", {
    year: "numeric", month: "long", day: "numeric", weekday: "short",
  }).format(date);
}

function eventDateLabel(event) {
  if (event.date_label) return event.date_label;
  const start = formatDate(event.start_date);
  const end = formatDate(event.end_date);
  if (start && end && event.start_date !== event.end_date) return `${start} ～ ${end}`;
  return start || end || "日程は公式ページで確認";
}

function eventCard(event) {
  const card = el("article", "card");
  card.append(el("span", "badge", `${stateNames[event.state] || event.state || ""} ${event.city || ""}`.trim()));
  card.append(el("h3", "", event.title));
  card.append(el("div", "meta", eventDateLabel(event)));
  if (event.venue) card.append(el("div", "meta", `会場：${event.venue}`));
  if (event.description) card.append(el("p", "", event.description));
  card.append(el("div", "spacer"));
  const url = safeUrl(event.url);
  if (url) {
    const link = el("a", "button", "公式情報を見る");
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    card.append(link);
  }
  return card;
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
    group.append(el("h3", "city", `${city}（${visible.length}件）`));
    const grid = el("div", "grid");
    for (const event of visible) grid.append(eventCard(event));
    group.append(grid);
    list.append(group);
  }
  document.getElementById("localEmpty").hidden = total > 0;
}

function renderEvents(state, keyword) {
  const list = document.getElementById("eventList");
  list.replaceChildren();
  const visible = events.filter((item) => !localCities.includes(item.city) && matches(item, state, keyword));
  document.getElementById("eventEmpty").hidden = visible.length > 0;
  for (const event of visible) list.append(eventCard(event));
}

function renderOrganizations(state, keyword) {
  const list = document.getElementById("organizationList");
  list.replaceChildren();
  const visible = organizations.filter((item) => matches(item, state, keyword));
  document.getElementById("organizationEmpty").hidden = visible.length > 0;

  for (const org of visible) {
    const card = el("article", "card");
    card.append(el("span", "badge blue", `${stateNames[org.state] || org.state || ""} ${org.city || ""}`.trim()));
    card.append(el("h3", "", org.name));
    if (org.name_ja) card.append(el("div", "meta", org.name_ja));
    if (org.description) card.append(el("p", "", org.description));
    card.append(el("div", "spacer"));
    const url = safeUrl(org.url);
    if (url) {
      const link = el("a", "button", "公式サイト");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      card.append(link);
    }
    list.append(card);
  }
}

function renderNews(state, keyword) {
  const list = document.getElementById("newsList");
  list.replaceChildren();
  const visible = news.filter((item) => matches(item, state, keyword));
  document.getElementById("newsEmpty").hidden = visible.length > 0;

  for (const item of visible) {
    const box = el("article", "news-item");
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
    box.append(heading);
    const bits = [stateNames[item.state] || item.state, item.source, item.published_label].filter(Boolean);
    box.append(el("div", "meta", bits.join(" ／ ")));
    list.append(box);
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

  const statusNode = document.getElementById("status");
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
