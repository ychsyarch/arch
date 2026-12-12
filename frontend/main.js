const API_BASE =
  window.YCH_API_BASE ||
  `${location.hostname ? location.protocol : "http:"}//${location.hostname || "127.0.0.1"}:8000/api`;
const $ = (id) => document.getElementById(id);
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const workCoverUrl = (work) =>
  work.cover_url || work.image_url || "image-placeholder.svg";
function csrf() {
  return (
    document.cookie
      .split("; ")
      .map((v) => v.trim())
      .find((v) => v.startsWith("ych_csrf="))
      ?.split("=")
      .slice(1)
      .join("=") || ""
  );
}
async function api(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (!["GET", "HEAD"].includes(method))
    headers["X-CSRF-Token"] = decodeURIComponent(csrf());
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    credentials: "include",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({ detail: "伺服器回應格式錯誤" }));
  if (!res.ok) {
    const error = Error(data.detail || "API 請求失敗");
    error.status = res.status;
    throw error;
  }
  return data;
}
const fail = (el, error) => {
  if (el)
    el.innerHTML = `<div class="empty-state"><p>${esc(error.message)}。請確認 API 狀態後再試。</p><button type="button" class="ref-button ref-button--outline" data-api-retry>重新載入</button></div>`;
};
function showToast(message) {
  let region = $("toastRegion");
  if (!region) {
    region = document.createElement("div");
    region.id = "toastRegion";
    region.className = "toast-region";
    region.setAttribute("role", "status");
    region.setAttribute("aria-live", "polite");
    document.body.append(region);
  }
  region.textContent = message;
  region.classList.add("is-visible");
  clearTimeout(region._timer);
  region._timer = setTimeout(() => region.classList.remove("is-visible"), 3200);
}
function renderWorkspaceNavigation() {
  const header = document.querySelector(".workspace-header");
  if (!header) return;
  const page = (
    location.pathname.split("/").pop() || "index.html"
  ).toLowerCase();
  const active =
    page === "admin.html" ? "admin" : page === "edit.html" ? "new" : "staff";
  header.innerHTML = `<span class="brand" aria-label="YCH &amp; SY Architecture">YCH &amp; SY Arch.<small>Architecture</small></span><nav aria-label="工作區導覽"><a href="staff.html" data-nav-staff data-nav-item="staff">作品工作區</a><a href="admin.html" data-nav-admin data-nav-item="admin" hidden>管理工作區</a><a href="edit.html" data-nav-new data-nav-item="new">新增作品</a><span class="workspace-identity" data-workspace-identity aria-live="polite"><span class="workspace-role-dot" aria-hidden="true"></span><span class="workspace-role-label" data-role-label>驗證中</span><span id="workspaceUser" class="workspace-user">—</span></span><button type="button" class="logout-button" data-logout>登出</button></nav>`;
  header.querySelector(`[data-nav-item="${active}"]`)?.classList.add("active");
}
function initSharedShell() {
  if (!document.body || !document.createElement) return;
  renderWorkspaceNavigation();
  if (!document.querySelector(".skip-link")) {
    const skip = document.createElement("a");
    skip.className = "skip-link";
    skip.href = "#main";
    skip.textContent = "跳至主要內容";
    document.body.prepend(skip);
  }
  const main = document.querySelector("main");
  if (main && !main.id) main.id = "main";
  if (!document.querySelector("footer")) {
    const footer = document.createElement("footer");
    footer.className = "ref-footer";
    footer.innerHTML = `<div><p class="ref-footer__brand">YCH &amp; SY Arch.</p><p class="ref-footer__note">以住宅為核心，從基地條件與生活需求出發，尋找合適的空間提案。</p></div><div><p class="eyebrow">Studio</p><p>台北市大安區</p><p>週一至週五 09:00–18:00</p></div><div><p class="eyebrow">Note</p><p>作品資料以系統公開內容為準。</p><p>© ${new Date().getFullYear()} YCH &amp; SY Arch.</p></div>`;
    document.body.append(footer);
  }
  document.body.addEventListener("click", (event) => {
    if (event.target.closest("[data-api-retry]")) location.reload();
  });
  const link = $("workspaceLink");
  if (link) {
    api("/auth/me")
      .then((user) => {
        link.href = user.role === "admin" ? "admin.html" : "staff.html";
        link.textContent = `${user.role === "admin" ? "管理員後台" : "員工作品"} · ${user.username}`;
      })
      .catch(() => {});
  }
}
const PUBLIC_COMPARE_META = "ych-public-compare-meta";
function publicMeta() {
  try {
    return JSON.parse(sessionStorage.getItem(PUBLIC_COMPARE_META) || "[]")
      .filter(
        (item) =>
          item && (typeof item.id === "string" || Number.isFinite(item.id)),
      )
      .slice(0, 4)
      .map((item) => ({ ...item, id: String(item.id) }));
  } catch {
    return [];
  }
}
function storePublicMeta(rows) {
  const normalized = rows
    .slice(0, 4)
    .map((item) => ({ ...item, id: String(item.id) }));
  sessionStorage.setItem(PUBLIC_COMPARE_META, JSON.stringify(normalized));
  sessionStorage.setItem(
    HOME_COMPARE_KEY,
    JSON.stringify(normalized.map((item) => item.id)),
  );
}
function ensurePublicCompareUI() {
  if (!$("publicCompareTray"))
    document.body.insertAdjacentHTML(
      "beforeend",
      '<div id="publicCompareTray" class="ref-compare-tray" hidden><div class="ref-compare-tray__inner"><span class="eyebrow">比較</span><div id="publicCompareItems" class="ref-compare-items"></div><div class="ref-compare-actions"><button id="clearPublicCompare" type="button" class="text-button">清除</button><button id="openPublicCompare" type="button" class="ref-button ref-button--dark" disabled>比較所選</button></div></div></div>',
    );
  if (!$("publicCompareDialog"))
    document.body.insertAdjacentHTML(
      "beforeend",
      '<dialog id="publicCompareDialog" class="ref-dialog"><div class="ref-dialog__head"><div><p class="eyebrow">Project comparison</p><h2>作品比較</h2></div><button id="closePublicCompare" class="ref-dialog__close" type="button" aria-label="關閉">×</button></div><div id="publicCompareContent"></div></dialog>',
    );
}
function renderSharedPublicTray() {
  if (!$("publicCompareTray")) return;
  const rows = publicMeta(),
    ids = rows.map((item) => item.id);
  $("publicCompareTray").hidden = !rows.length;
  $("publicCompareItems").innerHTML = rows
    .map(
      (w) =>
        `<span class="ref-compare-chip"><span>${esc(w.code)}</span> ${esc(w.title)} <button type="button" data-remove-public-compare="${esc(w.id)}" aria-label="移除 ${esc(w.title)}">×</button></span>`,
    )
    .join("");
  $("openPublicCompare").disabled = rows.length < 2;
  $("openPublicCompare").textContent = `比較所選（${rows.length}）`;
  document.querySelectorAll("[data-public-compare]").forEach((button) => {
    const selected = ids.includes(String(button.dataset.publicCompare));
    button.setAttribute("aria-pressed", String(selected));
    button.classList.toggle("is-selected", selected);
    button.textContent = selected ? "已加入比較" : "加入比較";
  });
}
function initPublicCompareController() {
  if (
    (!$("matchForm") && !$("projectDetailContainer")) ||
    !document.body?.insertAdjacentHTML
  )
    return;
  ensurePublicCompareUI();
  renderSharedPublicTray();
  document.body.addEventListener("click", async (event) => {
    const add = event.target.closest("[data-public-compare]");
    if (add) {
      const meta = {
        id: String(add.dataset.publicCompare),
        code: add.dataset.workCode,
        title: add.dataset.workTitle,
      };
      let rows = publicMeta();
      rows = rows.some((x) => x.id === meta.id)
        ? rows.filter((x) => x.id !== meta.id)
        : rows.length < 4
          ? [...rows, meta]
          : rows;
      if (rows.length === 4 && !rows.some((x) => x.id === meta.id)) {
        showToast("最多同時比較 4 件作品，請先移除一件。");
        return;
      }
      storePublicMeta(rows);
      renderSharedPublicTray();
      add.classList.toggle(
        "is-selected",
        rows.some((x) => x.id === meta.id),
      );
      add.setAttribute(
        "aria-pressed",
        String(rows.some((x) => x.id === meta.id)),
      );
      add.textContent = rows.some((x) => x.id === meta.id)
        ? "已加入比較"
        : "加入比較";
      return;
    }
    const remove = event.target.closest("[data-remove-public-compare]");
    if (remove) {
      storePublicMeta(
        publicMeta().filter(
          (x) => x.id !== String(remove.dataset.removePublicCompare),
        ),
      );
      renderSharedPublicTray();
      return;
    }
    if (event.target.closest("#clearPublicCompare")) {
      storePublicMeta([]);
      renderSharedPublicTray();
      return;
    }
    if (event.target.closest("#openPublicCompare")) {
      const rows = publicMeta(),
        box = $("publicCompareContent");
      if (rows.length < 2) return;
      box.innerHTML =
        '<p class="loading-state" role="status">正在載入比較資料…</p>';
      $("publicCompareDialog").showModal();
      try {
        const works = await api("/works/compare", {
          method: "POST",
          body: { work_ids: rows.map((x) => x.id) },
        });
        box.innerHTML = compareTable(works);
      } catch (error) {
        box.innerHTML = `<p class="empty-state">${esc(error.message)}</p>`;
      }
      return;
    }
    if (event.target.closest("#closePublicCompare"))
      $("publicCompareDialog").close();
  });
  $("publicCompareDialog").addEventListener("click", (event) => {
    if (event.target === $("publicCompareDialog"))
      $("publicCompareDialog").close();
  });
}
function sourcePage() {
  const page =
    (location.pathname || "index.html").split("/").pop() || "index.html";
  return ["index.html", "matching.html", "staff.html"].includes(page)
    ? page
    : "index.html";
}
function projectHref(code, from = sourcePage()) {
  return `project.html?id=${encodeURIComponent(code)}&from=${encodeURIComponent(from)}`;
}
function projectSource(params) {
  const allowed = ["index.html", "matching.html", "staff.html"];
  if (allowed.includes(params.get("from"))) return params.get("from");
  try {
    const ref = new URL(document.referrer);
    if (ref.origin === location.origin) {
      const page = ref.pathname.split("/").pop();
      if (allowed.includes(page)) return page;
    }
  } catch {}
  return "index.html";
}
function homeCard(p, selected = false) {
  const projectUrl = projectHref(p.work_code, "index.html");
  const summary = p.public_data?.summary || p.public_data?.["公開簡介"] || "";
  const location = [p.city, p.town].filter(Boolean).join("");
  return `<article class="staff-card work-card ref-work-card"><div class="ref-work-card__media"><a class="work-card__image-link" href="${projectUrl}" aria-label="查看 ${esc(p.title)} 作品詳情"><img class="work-card__image" src="${esc(workCoverUrl(p))}" alt="${esc(p.title)}${location ? `，位於${esc(location)}` : ""}" loading="lazy" decoding="async" onerror="this.onerror=null;this.src='image-placeholder.svg'"></a><button class="ref-compare-toggle ${selected ? "is-selected" : ""}" type="button" data-public-compare="${p.id}" aria-pressed="${selected}" aria-label="${selected ? "從比較移除" : "將作品加入比較"}：${esc(p.title)}">${selected ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg>' : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>'}</button></div><div class="work-card__body"><p class="work-card__eyebrow">${esc(p.work_code)} <span>${esc(p.completion_year || "")}</span></p><h3 class="work-card__title"><a href="${projectUrl}">${esc(p.title)}</a></h3><p class="work-card__meta">${esc(location)}${location && p.work_type ? " · " : ""}${esc(p.work_type || "")}</p><p class="work-card__summary">${esc(summary)}</p></div></article>`;
}
function card(p) {
  const projectUrl = `project.html?id=${encodeURIComponent(p.work_code)}`;
  const summary = p.public_data?.summary || p.public_data?.["公開簡介"] || "";
  const location = [p.city, p.town].filter(Boolean).join("");
  return `<article class="staff-card work-card"><a class="work-card__image-link" href="${projectUrl}" aria-label="查看 ${esc(p.title)} 作品"><img class="work-card__image" src="${esc(workCoverUrl(p))}" alt="${esc(p.title)}" loading="lazy" decoding="async" onerror="this.onerror=null;this.src='image-placeholder.svg'"></a><div class="work-card__body"><p class="work-card__eyebrow">${esc(p.work_code)} <span aria-hidden="true">·</span> ${esc(location || "地點未提供")}</p><h3 class="work-card__title">${esc(p.title)}</h3><p class="work-card__meta">${esc(p.work_type || "建築作品")}</p><p class="work-card__summary">${esc(summary)}</p><a class="work-card__link" href="${projectUrl}">VIEW PROJECT <span aria-hidden="true">↗</span></a></div></article>`;
}
const HOME_COMPARE_KEY = "ych-public-compare";
let homeWorks = [],
  homeType = "全部";
const readCompare = () => {
  try {
    return JSON.parse(sessionStorage.getItem(HOME_COMPARE_KEY) || "[]")
      .filter((id) => typeof id === "string" || Number.isFinite(id))
      .slice(0, 4)
      .map(String);
  } catch {
    return [];
  }
};
function drawHome() {
  const c = $("publicProjects");
  if (!c) return;
  const q = $("homeSearch")?.value.trim().toLocaleLowerCase("zh-Hant") || "";
  const rows = homeWorks.filter(
    (w) =>
      (homeType === "全部" || w.work_type === homeType) &&
      (!q ||
        [w.title, w.work_code, w.city, w.town, w.work_type]
          .join(" ")
          .toLocaleLowerCase("zh-Hant")
          .includes(q)),
  );
  $("homeResultCount").textContent = `${rows.length} 件作品`;
  c.innerHTML = rows.length
    ? rows
        .map((w) => homeCard(w, readCompare().includes(String(w.id))))
        .join("")
    : '<div class="ref-empty"><p>沒有符合條件的作品</p><span>試試其他關鍵字，或清除類型篩選。</span><button id="clearHomeFilters" type="button" class="ref-button ref-button--outline">清除搜尋條件</button></div>';
}
function drawHomeCompare() {
  const ids = readCompare();
  const picked = homeWorks.filter((w) => ids.includes(String(w.id)));
  $("publicCompareTray").hidden = !picked.length;
  $("publicCompareItems").innerHTML = picked
    .map(
      (w) =>
        `<span class="ref-compare-chip"><span>${esc(w.work_code)}</span> ${esc(w.title)} <button type="button" data-remove-public-compare="${w.id}" aria-label="移除 ${esc(w.title)}">×</button></span>`,
    )
    .join("");
  $("openPublicCompare").disabled = picked.length < 2;
  $("openPublicCompare").textContent = `比較所選（${picked.length}）`;
}
function drawHomeFilters() {
  const types = [...new Set(homeWorks.map((w) => w.work_type).filter(Boolean))];
  $("homeTypeFilters").innerHTML = ["全部", ...types]
    .map(
      (type) =>
        `<button type="button" class="ref-filter-chip ${homeType === type ? "is-active" : ""}" data-home-type="${esc(type)}" aria-pressed="${homeType === type}">${esc(type)}</button>`,
    )
    .join("");
}
function compareTable(works) {
  const fields = [
    ["作品編號", (w) => w.work_code],
    ["地點", (w) => [w.city, w.town].filter(Boolean).join("")],
    ["類型", (w) => w.work_type],
    ["完工年份", (w) => w.completion_year],
    ["基地面積", (w) => (Number.isFinite(w.area) ? `${w.area} ㎡` : "")],
    [
      "基地面積（坪）",
      (w) =>
        Number.isFinite(w.area) ? `${(w.area * 0.3025).toFixed(1)} 坪` : "",
    ],
    [
      "總樓地板面積",
      (w) =>
        w.public_data?.["總樓地板面積（㎡）"]
          ? `${w.public_data["總樓地板面積（㎡）"]} ㎡`
          : "",
    ],
    ["樓層", (w) => (Number.isFinite(w.floors) ? `${w.floors} 層` : "")],
    ["臥室數", (w) => (Number.isFinite(w.bedrooms) ? `${w.bedrooms} 間` : "")],
    ["構造", (w) => w.structure],
    [
      "作品介紹",
      (w) => w.public_data?.["公開簡介"] || w.public_data?.summary || "",
    ],
  ];
  if (
    works.some((w) => w.internal_data || w.preferences || w.confirmation_status)
  )
    fields.push(
      ["資料確認", (w) => w.confirmation_status],
      ["需求偏好", (w) => (w.preferences ? JSON.stringify(w.preferences) : "")],
      [
        "內部資料",
        (w) => (w.internal_data ? JSON.stringify(w.internal_data) : ""),
      ],
    );
  return `<div class="ref-compare-table-wrap"><table class="ref-compare-table"><colgroup><col class="ref-compare-label-column">${works.map(() => '<col class="ref-compare-work-column">').join("")}</colgroup><thead><tr><th>項目</th>${works.map((w) => `<th><div class="ref-compare-image"><img src="${esc(workCoverUrl(w))}" alt="" onerror="this.onerror=null;this.src='image-placeholder.svg'"></div>${w.is_published ? `<a class="ref-compare-title" href="${projectHref(w.work_code)}">${esc(w.title)}</a>` : `<span class="ref-compare-title">${esc(w.title)}</span>`}</th>`).join("")}</tr></thead><tbody>${fields.map(([label, get]) => `<tr><th>${esc(label)}</th>${works.map((w) => `<td>${esc(get(w) || "未提供")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
function workspaceCard(w, selected, isAdmin) {
  const area = [w.city, w.town].filter(Boolean).join("");
  const management = isAdmin
    ? `<button class="ref-button ref-button--outline" type="button" data-admin-detail="${w.id}">完整資料</button><a class="ref-button ref-button--outline" href="edit.html?id=${w.id}">編輯作品</a><label class="switch-control"><input type="checkbox" data-work-publish="${w.id}" ${w.is_published ? "checked" : ""}><span class="switch-track" aria-hidden="true"></span><span data-switch-label>${w.is_published ? "公開" : "未公開"}</span></label><button class="ref-button ref-button--outline danger-action" type="button" data-admin-delete-work="${w.id}">刪除</button>`
    : `<span>${esc(w.confirmation_status || "確認狀態未記錄")}</span>`;
  return `<article class="result-card workspace-result-card${isAdmin ? " admin-work-card" : ""}"><div class="result-card__rank"><span class="rank-num">${esc(w.work_code)}</span><span class="status-pill ${w.is_published ? "status-pill--public" : "status-pill--internal"}">${w.is_published ? "公開" : "內部"}</span></div><div class="result-card__image-link"><img class="result-card__image" src="${esc(workCoverUrl(w))}" alt="${esc(w.title)}" loading="lazy" decoding="async" onerror="this.onerror=null;this.src='image-placeholder.svg'"></div><div class="result-card__content"><p class="result-card__eyebrow">${esc(w.work_code)}${w.completion_year ? ` · ${esc(w.completion_year)}` : ""}</p><h3>${esc(w.title)}</h3><p class="result-card__meta">${esc(area || "地點未提供")}${area && w.work_type ? " · " : ""}${esc(w.work_type || "類型未記錄")}</p><p class="result-card__reasons">${esc(w.public_data?.summary || w.public_data?.["公開簡介"] || "")}</p><div class="workspace-card-meta">${management}</div><div class="workspace-card-actions"><button class="btn-secondary workspace-compare-toggle ${selected ? "is-selected" : ""}" type="button" data-workspace-compare="${w.id}" aria-pressed="${selected}" aria-label="${selected ? "從比較移除" : "加入比較"}：${esc(w.title)}" title="${selected ? "從比較移除" : "加入比較"}：${esc(w.title)}">${isAdmin ? "＋" : selected ? "已加入比較" : "加入比較"}</button></div></div></article>`;
}
async function openHomeCompare() {
  const ids = readCompare();
  if (ids.length < 2) return;
  const box = $("publicCompareContent");
  box.innerHTML =
    '<p class="loading-state" role="status">正在載入比較資料…</p>';
  $("publicCompareDialog").showModal();
  try {
    const works = await api("/works/compare", {
      method: "POST",
      body: { work_ids: ids },
    });
    box.innerHTML = compareTable(works);
  } catch (error) {
    box.innerHTML = `<p class="empty-state">${esc(error.message)}</p>`;
  }
}
async function initHome() {
  const c = $("publicProjects");
  if (!c) return;
  try {
    homeWorks = await api("/works");
    const featured = homeWorks[0];
    $("workCount").textContent = String(homeWorks.length);
    $("cityCount").textContent = String(
      new Set(homeWorks.map((w) => w.city).filter(Boolean)).size,
    );
    const years = homeWorks
      .map((w) => Number(w.completion_year))
      .filter(Number.isFinite);
    $("yearRange").textContent = years.length
      ? `${Math.min(...years)}–${Math.max(...years)}`
      : "—";
    if (featured) {
      const image = workCoverUrl(featured);
      $("featuredMedia").innerHTML =
        `<img src="${esc(image)}" alt="${esc(featured.title)}" onerror="this.onerror=null;this.src='image-placeholder.svg'">`;
      $("featuredLink").href =
        `project.html?id=${encodeURIComponent(featured.work_code)}`;
      $("featuredCaption").textContent =
        `${featured.work_code} · ${featured.title}　${[featured.city, featured.town].filter(Boolean).join("")}`;
    } else
      $("featuredMedia").innerHTML =
        '<div class="ref-featured-placeholder">目前沒有公開作品</div>';
    const metadata = publicMeta();
    if (metadata.length)
      storePublicMeta(
        metadata.filter((item) =>
          homeWorks.some((w) => String(w.id) === item.id),
        ),
      );
    drawHomeFilters();
    drawHome();
    drawHomeCompare();
    $("homeSearch").addEventListener("input", drawHome);
    $("homeTypeFilters").addEventListener("click", (event) => {
      const button = event.target.closest("[data-home-type]");
      if (!button) return;
      homeType = button.dataset.homeType;
      drawHomeFilters();
      drawHome();
    });
    c.addEventListener("click", (event) => {
      if (event.target.closest("#clearHomeFilters")) {
        $("homeSearch").value = "";
        homeType = "全部";
        drawHomeFilters();
        drawHome();
        return;
      }
      const button = event.target.closest("[data-public-compare]");
      if (!button) return;
      const id = String(button.dataset.publicCompare),
        ids = readCompare();
      const next = ids.includes(id)
        ? ids.filter((x) => x !== id)
        : ids.length < 4
          ? [...ids, id]
          : ids;
      if (!ids.includes(id) && ids.length >= 4) {
        showToast("最多同時比較 4 件作品，請先移除一件。");
        return;
      }
      storePublicMeta(
        homeWorks
          .filter((w) => next.includes(String(w.id)))
          .map((w) => ({ id: w.id, code: w.work_code, title: w.title })),
      );
      drawHome();
      drawHomeCompare();
    });
    $("publicCompareItems").addEventListener("click", (event) => {
      const button = event.target.closest("[data-remove-public-compare]");
      if (!button) return;
      storePublicMeta(
        publicMeta().filter(
          (x) => x.id !== String(button.dataset.removePublicCompare),
        ),
      );
      drawHome();
      drawHomeCompare();
    });
    $("clearPublicCompare").onclick = () => {
      storePublicMeta([]);
      drawHome();
      drawHomeCompare();
    };
    $("openPublicCompare").onclick = openHomeCompare;
    $("closePublicCompare").onclick = () => $("publicCompareDialog").close();
    $("publicCompareDialog").addEventListener("click", (event) => {
      if (event.target === $("publicCompareDialog"))
        $("publicCompareDialog").close();
    });
  } catch (e) {
    fail(c, e);
  }
}
const MATCH_STATE_KEY = "ych_matching_conditions";
const DEFAULT_MATCH_STATE = Object.freeze({
  city: "",
  town: "",
  type: "獨棟住宅",
  family: "不限",
  areaBand: "",
  floors: "",
  style: "",
  spaces: [],
  features: [],
});
const TOWNS_BY_CITY = Object.freeze({
  宜蘭縣: [
    "宜蘭市",
    "羅東鎮",
    "蘇澳鎮",
    "頭城鎮",
    "礁溪鄉",
    "壯圍鄉",
    "員山鄉",
    "冬山鄉",
    "五結鄉",
    "三星鄉",
    "大同鄉",
    "南澳鄉",
  ],
  臺北市: [
    "中正區",
    "大同區",
    "中山區",
    "松山區",
    "大安區",
    "萬華區",
    "信義區",
    "士林區",
    "北投區",
    "內湖區",
    "南港區",
    "文山區",
  ],
  新北市: [
    "板橋區",
    "三重區",
    "中和區",
    "永和區",
    "新莊區",
    "新店區",
    "樹林區",
    "鶯歌區",
    "三峽區",
    "淡水區",
    "汐止區",
    "瑞芳區",
    "土城區",
    "蘆洲區",
    "五股區",
    "泰山區",
    "林口區",
    "深坑區",
    "石碇區",
    "坪林區",
    "三芝區",
    "石門區",
    "八里區",
    "平溪區",
    "雙溪區",
    "貢寮區",
    "金山區",
    "萬里區",
    "烏來區",
  ],
  桃園市: [
    "桃園區",
    "中壢區",
    "大溪區",
    "楊梅區",
    "蘆竹區",
    "大園區",
    "龜山區",
    "八德區",
    "龍潭區",
    "平鎮區",
    "新屋區",
    "觀音區",
    "復興區",
  ],
  臺中市: [
    "中區",
    "東區",
    "南區",
    "西區",
    "北區",
    "西屯區",
    "南屯區",
    "北屯區",
    "豐原區",
    "東勢區",
    "大甲區",
    "清水區",
    "沙鹿區",
    "梧棲區",
    "后里區",
    "神岡區",
    "潭子區",
    "大雅區",
    "新社區",
    "石岡區",
    "外埔區",
    "大安區",
    "烏日區",
    "大肚區",
    "龍井區",
    "霧峰區",
    "太平區",
    "大里區",
    "和平區",
  ],
  臺南市: [
    "新營區",
    "鹽水區",
    "白河區",
    "柳營區",
    "後壁區",
    "東山區",
    "麻豆區",
    "下營區",
    "六甲區",
    "官田區",
    "大內區",
    "佳里區",
    "學甲區",
    "西港區",
    "七股區",
    "將軍區",
    "北門區",
    "新化區",
    "善化區",
    "新市區",
    "安定區",
    "山上區",
    "玉井區",
    "楠西區",
    "南化區",
    "左鎮區",
    "仁德區",
    "歸仁區",
    "關廟區",
    "龍崎區",
    "永康區",
    "東區",
    "南區",
    "中西區",
    "北區",
    "安南區",
    "安平區",
  ],
  高雄市: [
    "新興區",
    "前金區",
    "苓雅區",
    "鹽埕區",
    "鼓山區",
    "旗津區",
    "前鎮區",
    "三民區",
    "楠梓區",
    "小港區",
    "左營區",
    "仁武區",
    "大社區",
    "岡山區",
    "路竹區",
    "阿蓮區",
    "田寮區",
    "燕巢區",
    "橋頭區",
    "梓官區",
    "彌陀區",
    "永安區",
    "湖內區",
    "鳳山區",
    "大寮區",
    "林園區",
    "鳥松區",
    "大樹區",
    "旗山區",
    "美濃區",
    "六龜區",
    "內門區",
    "杉林區",
    "甲仙區",
    "桃源區",
    "那瑪夏區",
    "茂林區",
    "茄萣區",
  ],
});
function getMatchStateFromForm() {
  return {
    city: $("matchCity")?.value || "",
    town: $("matchTown")?.value || "",
    type:
      document.querySelector('input[name="type"]:checked')?.value ||
      DEFAULT_MATCH_STATE.type,
    family: $("familySelect")?.value || DEFAULT_MATCH_STATE.family,
    areaBand: $("matchArea")?.value || "",
    floors: $("matchFloors")?.value || "",
    style: $("matchStyle")?.value || "",
    spaces: [...document.querySelectorAll('input[name="space"]:checked')].map(
      (input) => input.value,
    ),
    features: [
      ...document.querySelectorAll('input[name="feature"]:checked'),
    ].map((input) => input.value),
  };
}
function applyMatchState(state) {
  if ($("matchCity")) $("matchCity").value = state.city || "";
  if ($("matchTown")) $("matchTown").value = state.town || "";
  document.querySelectorAll('input[name="type"]').forEach((input) => {
    input.checked = input.value === state.type;
  });
  $("familySelect").value = state.family;
  if ($("matchArea")) $("matchArea").value = state.areaBand || "";
  if ($("matchFloors")) $("matchFloors").value = state.floors || "";
  if ($("matchStyle")) $("matchStyle").value = state.style || "";
  document.querySelectorAll('input[name="space"]').forEach((input) => {
    input.checked = state.spaces.includes(input.value);
  });
  document.querySelectorAll('input[name="feature"]').forEach((input) => {
    input.checked = state.features.includes(input.value);
  });
}
function restoreMatchState() {
  try {
    const saved = sessionStorage.getItem(MATCH_STATE_KEY);
    if (saved) {
      const state = JSON.parse(saved);
      if (
        state &&
        typeof state.type === "string" &&
        typeof state.family === "string" &&
        Array.isArray(state.spaces) &&
        Array.isArray(state.features)
      ) {
        applyMatchState(state);
        return state;
      }
    }
  } catch (error) {
    sessionStorage.removeItem(MATCH_STATE_KEY);
  }
  const defaults = {
    type: DEFAULT_MATCH_STATE.type,
    family: DEFAULT_MATCH_STATE.family,
    city: "",
    town: "",
    areaBand: "",
    floors: "",
    style: "",
    spaces: [],
    features: [],
  };
  applyMatchState(defaults);
  return defaults;
}
async function initMatch() {
  const form = $("matchForm"),
    out = $("matchResultsContainer");
  if (!form || !out) return;
  const restoredState = restoreMatchState();
  if ($("matchCity") && $("matchTown")) {
    try {
      const publicWorks = await api("/works");
      const cities = [
        ...new Set([
          ...Object.keys(TOWNS_BY_CITY),
          ...publicWorks.map((w) => w.city).filter(Boolean),
        ]),
      ].sort((a, b) => a.localeCompare(b, "zh-Hant"));
      $("matchCity").innerHTML =
        '<option value="">不限縣市</option>' +
        cities
          .map((v) => `<option value="${esc(v)}">${esc(v)}</option>`)
          .join("");
      $("matchCity").value = cities.includes(restoredState.city)
        ? restoredState.city
        : "";
      const selectedCity = $("matchCity").value;
      const towns =
        TOWNS_BY_CITY[selectedCity] ||
        [
          ...new Set(
            publicWorks
              .filter((w) => !selectedCity || w.city === selectedCity)
              .map((w) => w.town)
              .filter(Boolean),
          ),
        ].sort((a, b) => a.localeCompare(b, "zh-Hant"));
      $("matchTown").innerHTML =
        '<option value="">不限鄉鎮</option>' +
        towns
          .map((v) => `<option value="${esc(v)}">${esc(v)}</option>`)
          .join("");
      $("matchTown").value = towns.includes(restoredState.town)
        ? restoredState.town
        : "";
      $("matchTown").disabled = !$("matchCity").value;
      const styles = [
        ...new Set(
          publicWorks.map((w) => w.preferences?.["外觀風格"]).filter(Boolean),
        ),
      ].sort((a, b) => a.localeCompare(b, "zh-Hant"));
      $("matchStyle").innerHTML =
        '<option value="">不限風格</option>' +
        styles
          .map((v) => `<option value="${esc(v)}">${esc(v)}</option>`)
          .join("");
      $("matchArea").value = restoredState.areaBand || "";
      $("matchFloors").value = restoredState.floors || "";
      $("matchStyle").value = restoredState.style || "";
      $("matchCity").addEventListener("change", () => {
        const selectedCity = $("matchCity").value;
        const cityTowns =
          TOWNS_BY_CITY[selectedCity] ||
          [
            ...new Set(
              publicWorks
                .filter((w) => !selectedCity || w.city === selectedCity)
                .map((w) => w.town)
                .filter(Boolean),
            ),
          ].sort((a, b) => a.localeCompare(b, "zh-Hant"));
        $("matchTown").innerHTML =
          '<option value="">不限鄉鎮</option>' +
          cityTowns
            .map((v) => `<option value="${esc(v)}">${esc(v)}</option>`)
            .join("");
        $("matchTown").disabled = !selectedCity;
        $("matchTown").value = "";
      });
    } catch (error) {
      showError(out, error);
    }
  }
  const update = async () => {
    const state = getMatchStateFromForm();
    sessionStorage.setItem(MATCH_STATE_KEY, JSON.stringify(state));
    const qualityMap = {
      採光佳: "採光",
      通風良好: "通風",
      視野開闊: "景觀視野",
    };
    const spaceMap = { 店面空間: "1樓店面" };
    const familyMap = {
      "三代同住（6人以上）": "三代同堂",
      "核心家庭（3-5人）": "親子家庭",
      個人: "個人",
      夫妻生活: "夫妻生活",
      親子家庭: "親子家庭",
      退休生活: "退休生活",
      三代同堂: "三代同堂",
    };
    const kindMap = { 連棟住宅: "連棟透天" };
    const body = {
      city: state.city || null,
      town: state.town || null,
      kind: state.type === "不限" ? null : kindMap[state.type] || state.type,
      area_band: state.areaBand ? Number(state.areaBand) : null,
      floors: state.floors ? Number(state.floors) : null,
      style: state.style || null,
      qualities: state.features.map((value) => qualityMap[value] || value),
      spaces: state.spaces.map((value) => spaceMap[value] || value),
      member: familyMap[state.family] || null,
    };
    if (state.floors === "6+") {
      body.floors = null;
      body.floors_min = 6;
    }
    $("selectedConditions").textContent =
      "地區：" +
      ([state.city, state.town].filter(Boolean).join("・") || "不限") +
      " ｜ 類型：" +
      state.type +
      " ｜ 家庭：" +
      state.family +
      " ｜ 空間：" +
      (state.spaces.join("、") || "無") +
      " ｜ 偏好：" +
      (state.features.join("、") || "無");
    $("resultSummary").textContent = "正在更新推薦…";
    out.innerHTML =
      '<p class="loading-state" role="status">正在依照目前條件查詢公開作品…</p>';
    try {
      const rows = await api("/matching/recommend", { method: "POST", body });
      $("resultSummary").textContent = rows.length
        ? "推薦 " + rows.length + " 件作品"
        : "目前沒有符合作品";
      out.innerHTML = rows.length
        ? rows
            .map((item, index) => {
              const work = item.work || {};
              const locationText = [work.city, work.town]
                .filter(Boolean)
                .join("・");
              const meta = [locationText, work.work_type, work.completion_year]
                .filter(
                  (value) =>
                    value !== undefined && value !== null && value !== "",
                )
                .join(" · ");
              const reasons = Array.isArray(item.reasons) ? item.reasons : [];
              const projectUrl = projectHref(work.work_code, "matching.html");
              const isCompared = readCompare().includes(String(work.id));
              return `<article class="result-card">
          <div class="result-card__rank"><span class="rank-num">${String(index + 1).padStart(2, "0")}</span><span class="match-score">${esc(item.score)} 分</span></div>
          <a class="result-card__image-link" href="${projectUrl}" aria-label="查看 ${esc(work.title)} 作品">
            <img class="result-card__image" src="${esc(workCoverUrl(work))}" onerror="this.onerror=null;this.src='image-placeholder.svg'" alt="${esc(work.title)}" loading="lazy" decoding="async">
          </a>
          <div class="result-card__content">
            <p class="result-card__eyebrow">${esc(work.work_code)}</p>
            <h3><a href="${projectUrl}">${esc(work.title)}</a></h3>
            ${meta ? `<p class="result-card__meta">${esc(meta)}</p>` : ""}
            <p class="result-card__reasons">${esc(reasons.join("、") || (item.score > 0 ? "符合基本條件" : "尚無偏好條件符合"))}</p>
            <div class="match-result-actions"><a class="view-link" href="${projectUrl}">VIEW PROJECT <span aria-hidden="true">↗</span></a><button class="btn-secondary ${isCompared ? "is-selected" : ""}" data-public-compare="${work.id}" data-work-code="${esc(work.work_code)}" data-work-title="${esc(work.title)}" type="button" aria-pressed="${isCompared}">${isCompared ? "已加入比較" : "加入比較"}</button></div>
          </div>
        </article>`;
            })
            .join("")
        : '<div class="empty-state match-empty-state"><strong>目前條件沒有符合的作品</strong><p>試著調整條件，或恢復預設條件後再查看推薦。</p></div>';
    } catch (error) {
      $("resultSummary").textContent = "暫時無法取得推薦";
      fail(out, error);
    }
  };
  form.addEventListener("change", update);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    update();
  });
  $("clearMatchBtn")?.addEventListener("click", () => {
    applyMatchState({
      type: DEFAULT_MATCH_STATE.type,
      family: DEFAULT_MATCH_STATE.family,
      city: "",
      town: "",
      areaBand: "",
      floors: "",
      style: "",
      spaces: [],
      features: [],
    });
    if ($("matchCity")) {
      $("matchCity").value = "";
      $("matchTown").innerHTML = '<option value="">不限鄉鎮</option>';
      $("matchTown").value = "";
      $("matchTown").disabled = true;
    }
    update();
  });
  update();
}
async function initProject() {
  const c = $("projectDetailContainer");
  if (!c) return;
  const params = new URLSearchParams(location.search),
    id = params.get("code") || params.get("id"),
    source = projectSource(params),
    returnLink = $("projectReturnLink");
  if (returnLink) {
    returnLink.href = source;
    returnLink.innerHTML = `<span aria-hidden="true">←</span> ${source === "matching.html" ? "返回需求配對" : source === "staff.html" ? "返回案例查詢" : "返回作品首頁"}`;
  }
  if (!id) {
    c.innerHTML = `<div class="empty-state project-empty-state"><h1>缺少作品編號</h1><p>請從作品列表選擇一件作品。</p><a href="${source}">返回${source === "matching.html" ? "需求配對" : source === "staff.html" ? "案例查詢" : "作品首頁"}</a></div>`;
    return;
  }
  try {
    const p = await api(`/works/code/${encodeURIComponent(id)}`);
    const d = p.public_data || {};
    const mapUrl = p.map_url || d["地圖網址"];
    const sourceUrl = p.detail_url || d["作品介紹網址"];
    const title = p.title || p.work_code || "";
    const locationText = [p.city || d["縣市"], p.town || d["鄉鎮市區"]]
      .filter(Boolean)
      .join("・");
    const workType = p.work_type || d["建築類型／用途"] || "";
    const intro = d["公開簡介"] || d.summary || "";
    const hasValue = (value) =>
      value !== undefined && value !== null && value !== "";
    const specs = [
      ["委託年份", p.completion_year ?? d["委託年份（西元）"], ""],
      ["基地面積", p.area ?? d["基地面積（㎡）"], "㎡"],
      ["總樓地板面積", d["總樓地板面積（㎡）"], "㎡"],
      ["地上樓層", p.floors ?? d["地上樓層數"], "層"],
      ["地下樓層", d["地下樓層數"], "層"],
      ["臥室數", p.bedrooms ?? d["臥室數"], "間"],
      ["預計使用人數", d["預計使用人數"], "人"],
      ["構造類型", p.structure || d["構造類型"], ""],
    ].filter(([, value]) => hasValue(value));
    const specMarkup = specs.length
      ? `<dl class="project-spec-list">${specs.map(([label, value, unit]) => `<div><dt>${esc(label)}</dt><dd>${esc(value)}${unit ? ` ${esc(unit)}` : ""}</dd></div>`).join("")}</dl>`
      : '<p class="empty-state">目前沒有可顯示的基本資料。</p>';
    const meta = [locationText, workType].filter(Boolean);
    const links = [
      mapUrl
        ? `<a href="${esc(mapUrl)}" target="_blank" rel="noopener noreferrer">查看地圖 ↗</a>`
        : "",
      sourceUrl
        ? `<a href="${esc(sourceUrl)}" target="_blank" rel="noopener noreferrer">作品介紹 ↗</a>`
        : "",
    ]
      .filter(Boolean)
      .join("");
    c.innerHTML = `<article class="project-detail">
      <header class="project-detail__header">
        <p class="project-detail__eyebrow">${esc(p.work_code || "")}</p>
        <h1 class="project-detail__title">${esc(title)}</h1>
        ${meta.length || hasValue(p.completion_year) ? `<p class="project-detail__meta">${meta.map((value) => `<span>${esc(value)}</span>`).join("")}${hasValue(p.completion_year) ? `<span>委託年份 ${esc(p.completion_year)}</span>` : ""}</p>` : ""}
      </header>
      <figure class="project-detail__media"><img class="detail-image ${p.work_code === "P001" ? "detail-image--p001" : ""}" src="${esc(workCoverUrl(p))}" onerror="this.onerror=null;this.src='image-placeholder.svg'" alt="${esc(title)}${workType ? `，${esc(workType)}作品照片` : ""}" decoding="async"></figure>
      <div class="project-detail__body">
        <div>${intro ? `<section class="project-detail__intro" aria-labelledby="project-intro-title"><div class="en-sub">PROJECT STORY</div><h2 id="project-intro-title">作品介紹</h2><p class="detail-summary">${esc(intro)}</p></section>` : '<section class="project-detail__intro"><p class="empty-state">目前沒有公開介紹。</p></section>'}
          ${links ? `<nav class="project-detail__links" aria-label="作品相關連結">${links}</nav>` : ""}
        </div>
        <aside class="project-data-panel" aria-labelledby="project-data-title"><div class="en-sub">PROJECT DATA</div><h2 id="project-data-title">作品基本資料</h2>${specMarkup}</aside>
      </div>
      <a class="project-detail__matching" href="${source}">返回${source === "matching.html" ? "需求配對" : source === "staff.html" ? "案例查詢" : "作品首頁"}</a>
      <button class="btn-secondary project-public-compare" data-public-compare="${p.id}" data-work-code="${esc(p.work_code)}" data-work-title="${esc(title)}" type="button" aria-pressed="${readCompare().includes(String(p.id))}">${readCompare().includes(String(p.id)) ? "已加入比較" : "加入比較"}</button>
    </article>`;
  } catch (e) {
    if (e.status === 404) {
      alert("此作品不存在或尚未公開，將返回來源頁面。");
      location.replace(source);
      return;
    }
    fail(c, e);
  }
}
function setFeedback(el, message, state = "error") {
  if (!el) return;
  el.hidden = !message;
  el.textContent = message || "";
  el.dataset.state = state;
}
function showError(el, error) {
  if (!el) return;
  el.hidden = false;
  el.classList.add("is-error");
  el.textContent = `${error.message || "載入失敗"}。請確認權限及 API 狀態後重試。`;
}
async function initLogin() {
  const f = $("loginForm");
  if (!f) return;
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    const button = f.querySelector("[type=submit]"),
      feedback = $("loginFeedback");
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    button.dataset.label ||= button.textContent;
    button.textContent = "驗證中…";
    setFeedback(feedback, "", "");
    try {
      await api("/auth/login", {
        method: "POST",
        body: {
          username: $("usernameInput").value,
          password: $("passwordInput").value,
        },
      });
      const user = await api("/auth/me");
      location.href = user.role === "admin" ? "admin.html" : "staff.html";
    } catch (err) {
      setFeedback(
        feedback,
        err.status === 401 ? "帳號或密碼不正確，請再試一次。" : err.message,
      );
    } finally {
      button.disabled = false;
      button.removeAttribute("aria-busy");
      button.textContent = "登入工作空間 →";
    }
  });
}
async function requireRole(role) {
  try {
    const u = await api("/auth/me");
    if (role === "admin" && u.role !== "admin") {
      alert("管理員權限不足");
      location.replace("staff.html");
      return null;
    }
    const identity = $("workspaceUser"),
      roleLabel = document.querySelector("[data-role-label]"),
      identityGroup = document.querySelector("[data-workspace-identity]");
    if (identity) identity.textContent = u.username || "使用者";
    if (roleLabel)
      roleLabel.textContent = u.role === "admin" ? "管理員" : "員工";
    if (identityGroup) {
      identityGroup.dataset.role = u.role;
      identityGroup.title = `${u.role === "admin" ? "管理員" : "員工"} ${u.username || "使用者"}`;
    }
    document
      .querySelectorAll("[data-nav-admin]")
      .forEach((a) => (a.hidden = u.role !== "admin"));
    document.querySelectorAll("[data-logout]").forEach((b) => {
      if (b.dataset.bound === "true") return;
      b.dataset.bound = "true";
      b.addEventListener("click", async () => {
        b.disabled = true;
        if (identity) identity.textContent = "";
        if (roleLabel) roleLabel.textContent = "";
        try {
          await api("/auth/logout", { method: "POST" });
        } catch (e) {
          alert(`登出請求失敗：${e.message}`);
        } finally {
          location.href = "login.html";
        }
      });
    });
    return u;
  } catch {
    alert("請先登入");
    location.replace("login.html");
    return null;
  }
}
async function initProgressManager(select, panel, works, role) {
  const isAdmin = role === "admin";
  select.innerHTML =
    '<option value="">選擇作品</option>' +
    works
      .map((work) => `<option value="${work.id}">${esc(work.work_code)} · ${esc(work.title)}</option>`)
      .join("");

  const load = async (workId) => {
    if (!workId) {
      panel.innerHTML = '<p class="empty-state">選擇作品以檢視或維護進度。</p>';
      return;
    }
    panel.innerHTML = '<p class="loading-state">正在載入進度…</p>';
    try {
      const rows = await api(
        isAdmin
          ? `/admin/works/${workId}/progress`
          : `/staff/works/${workId}/progress`,
      );
      const visibilityInput = (row) => isAdmin
        ? `<label class="switch-control"><input data-field="is_public" type="checkbox" ${row.is_public ? "checked" : ""}><span class="switch-track" aria-hidden="true"></span><span data-switch-label>${row.is_public ? "公開" : "內部"}</span></label>`
        : "";
      const visibilityCreate = isAdmin
        ? '<label class="switch-control"><input type="checkbox" name="is_public" /><span class="switch-track" aria-hidden="true"></span><span data-switch-label>內部</span></label>'
        : "";
      panel.innerHTML = `<form class="progress-editor" id="progressCreateForm"><h3>新增進度紀錄</h3><div class="edit-fields edit-fields--three"><label>進度名稱<input name="name" maxlength="120" required /></label><label>日期<input name="progress_date" placeholder="YYYY-MM-DD" /></label>${visibilityCreate}</div><label>進度說明<textarea name="content" rows="3"></textarea></label><button class="btn-primary" type="submit">新增進度</button></form><div class="progress-list">${rows.length ? rows.map((row) => `<article class="progress-entry admin-progress-entry" data-progress-id="${row.id}"><div class="progress-entry-head"><strong>${esc(row.name)}</strong><span class="status-pill ${row.is_public ? "status-pill--public" : "status-pill--internal"}">${row.is_public ? "公開" : "內部"}</span></div><label>名稱<input data-field="name" value="${esc(row.name)}" maxlength="120" /></label><label>日期<input data-field="progress_date" value="${esc(row.progress_date || "")}" placeholder="YYYY-MM-DD" /></label><label>說明<textarea data-field="content" rows="3">${esc(row.content || "")}</textarea></label>${visibilityInput(row)}<div class="admin-row-actions"><button type="button" data-progress-save="${row.id}">儲存</button>${isAdmin ? `<button type="button" class="danger-action" data-progress-delete="${row.id}">刪除</button>` : ""}</div></article>`).join("") : '<p class="empty-state">目前沒有進度紀錄。</p>'}</div>`;
      panel.querySelectorAll(".switch-control input").forEach((input) => {
        input.onchange = () => {
          input.closest(".switch-control").querySelector("[data-switch-label]").textContent = input.checked ? "公開" : "內部";
        };
      });
      panel.querySelector("#progressCreateForm").onsubmit = async (event) => {
        event.preventDefault();
        const formData = new FormData(event.currentTarget);
        const body = {
          name: formData.get("name"),
          content: formData.get("content") || null,
          progress_date: formData.get("progress_date") || null,
        };
        if (isAdmin) body.is_public = formData.get("is_public") === "on";
        try {
          await api(
            isAdmin
              ? `/admin/works/${workId}/progress`
              : `/staff/works/${workId}/progress`,
            { method: isAdmin ? "PATCH" : "POST", body },
          );
          await load(workId);
        } catch (error) {
          alert(`新增進度失敗：${error.message}`);
        }
      };
      panel.querySelectorAll("[data-progress-save]").forEach((button) => {
        button.onclick = async () => {
          const card = button.closest("[data-progress-id]");
          const field = (key) => card.querySelector(`[data-field="${key}"]`);
          const body = {
            name: field("name").value,
            content: field("content").value || null,
            progress_date: field("progress_date").value || null,
          };
          if (isAdmin) body.is_public = field("is_public").checked;
          try {
            await api(
              isAdmin
                ? `/admin/progress/${button.dataset.progressSave}`
                : `/staff/progress/${button.dataset.progressSave}`,
              { method: "PATCH", body },
            );
            await load(workId);
          } catch (error) {
            alert(`儲存進度失敗：${error.message}`);
          }
        };
      });
      if (isAdmin) panel.querySelectorAll("[data-progress-delete]").forEach((button) => {
        button.onclick = async () => {
          if (!confirm("確定刪除此筆進度紀錄？")) return;
          try {
            await api(`/admin/progress/${button.dataset.progressDelete}`, { method: "DELETE" });
            await load(workId);
          } catch (error) {
            alert(`刪除進度失敗：${error.message}`);
          }
        };
      });
    } catch (error) {
      showError(panel, error);
    }
  };
  select.onchange = (event) => load(event.target.value);
}
function activateStaffWorkspaceTab(tab) {
  const targetId = tab.getAttribute("aria-controls");
  const targetPanel = document.getElementById(targetId);
  if (!targetPanel) return;

  const tabs = document.querySelectorAll("#staffWorkspaceTabs [data-staff-tab]");
  tabs.forEach((item) => {
    const selected = item === tab;
    item.setAttribute("aria-selected", String(selected));
    item.classList.toggle("is-active", selected);
  });
  ["staffPanelCases", "staffPanelSubmissions", "staffPanelProgress"].forEach((panelId) => {
    const panel = document.getElementById(panelId);
    if (panel) panel.hidden = panel !== targetPanel;
  });
}

async function initStaff() {
  const c = $("staffResultsGrid");
  if (!c) return;
  // Bind workspace navigation before auth/API initialization so a delayed or
  // failed data request cannot leave the second panel unreachable.
  document.querySelectorAll("[data-staff-tab]").forEach((tab) => {
    tab.addEventListener("click", () => activateStaffWorkspaceTab(tab));
  });
  const user = await requireRole("staff");
  if (!user) return;
  const compareDialog = $("staffCompareDialog");
  const closeCompare = $("staffCompareDialogClose");
  if (!compareDialog || !closeCompare)
    throw new Error("員工作品比較對話框標記不完整");
  closeCompare.addEventListener("click", () => compareDialog.close());
  compareDialog.addEventListener("click", (event) => {
    if (event.target === compareDialog) compareDialog.close();
  });
  let all = [],
    selected = new Set();
  const draw = () => {
    const q = $("staffKeyword").value.trim().toLocaleLowerCase("zh-Hant"),
      sort = $("staffSort").value;
    let rows = all.filter(
      (w) =>
        !q ||
        `${w.work_code} ${w.title} ${w.city || ""} ${w.town || ""} ${w.work_type || ""} ${JSON.stringify(w.preferences || {})} ${JSON.stringify(w.internal_data || {})}`
          .toLocaleLowerCase("zh-Hant")
          .includes(q),
    );
    rows.sort(
      sort === "title"
        ? (a, b) => a.title.localeCompare(b.title, "zh-Hant")
        : sort === "year-desc"
          ? (a, b) => (b.completion_year || 0) - (a.completion_year || 0)
          : (a, b) => a.work_code.localeCompare(b.work_code, "zh-Hant"),
    );
    $("staffResultCount").textContent = `${rows.length} 件作品`;
    $("staffResultsGrid").innerHTML = rows.length
      ? rows.map((w) => workspaceCard(w, selected.has(w.id), false)).join("")
      : '<div class="ref-empty"><p>沒有符合條件的作品</p><span>調整搜尋文字後再試。</span></div>';
    bindCards();
    refreshTray();
  };
  const refreshTray = () => {
    const tray = $("staffCompareTray");
    tray.hidden = !selected.size;
    $("staffCompareItems").innerHTML = [...selected]
      .map((id) => {
        const w = all.find((x) => x.id === id);
        return w
          ? `<span class="ref-compare-chip"><span>${esc(w.work_code)}</span> ${esc(w.title)} <button type="button" data-remove-staff-compare="${id}" aria-label="移除 ${esc(w.title)}">×</button></span>`
          : "";
      })
      .join("");
    $("staffCompareOpen").disabled = selected.size < 2;
    $("staffCompareOpen").textContent = `比較所選（${selected.size}）`;
  };
  async function compare() {
    refreshTray();
    if (selected.size < 2) return;
    const box = $("staffCompareDialogContent");
    box.innerHTML = '<p class="loading-state">正在載入比較資料…</p>';
    compareDialog.showModal();
    try {
      const rows = await api("/staff/compare", {
        method: "POST",
        body: { work_ids: [...selected] },
      });
      box.innerHTML = compareTable(rows);
    } catch (e) {
      box.innerHTML = `<p class="empty-state">${esc(e.message)}</p>`;
    }
  }
  function bindCards() {
    c.querySelectorAll("[data-workspace-compare]").forEach((button) =>
      button.addEventListener("click", () => {
        const id = Number(button.dataset.workspaceCompare);
        if (selected.has(id)) selected.delete(id);
        else if (selected.size < 4) selected.add(id);
        else showToast("最多比較 4 件作品。");
        draw();
      }),
    );
  }
  try {
    all = await api("/staff/works");
    await initProgressManager(
      $("staffProgressWork"),
      $("staffProgressPanel"),
      all,
      user.role,
    );
    draw();
    $("staffKeyword").addEventListener("input", draw);
    $("staffSort").addEventListener("change", draw);
    $("staffCompareClear").onclick = () => {
      selected.clear();
      draw();
    };
    $("staffCompareOpen").onclick = compare;
    $("staffCompareItems").onclick = (e) => {
      const b = e.target.closest("[data-remove-staff-compare]");
      if (b) {
        selected.delete(Number(b.dataset.removeStaffCompare));
        draw();
      }
    };
    await loadSubmissions();
  } catch (e) {
    showError(c, e);
  }
  async function loadSubmissions() {
    const box = $("staffSubmissionList");
    try {
      const rows = await api("/staff/submissions");
      const status = document.querySelector('[data-submission-status][aria-selected="true"]')?.dataset.submissionStatus || "all";
      const visibleRows = status === "all" ? rows : rows.filter((row) => row.status === status);
      box.innerHTML = visibleRows.length
        ? visibleRows
            .map(
              (r) =>
                `<article class="submission-row"><div><strong>${esc(r.title)}</strong><span>${esc(r.work_code)} · ${new Date(r.created_at).toLocaleString("zh-TW")}</span></div><span class="review-status review-status--${r.status}">${r.status === "pending" ? "待審核" : r.status === "approved" ? "已核准" : "已退回"}</span>${r.status === "returned" ? `<p>退回原因：${esc(r.return_reason || "未提供")}</p><div class="submission-actions"><a class="ref-button ref-button--outline" href="edit.html?id=${r.work_id}">編輯並重新送審</a><button class="ref-button ref-button--outline" type="button" data-delete-returned="${r.work_id}">刪除作品</button></div>` : ""}</article>`,
            )
            .join("")
        : '<p class="empty-state">尚無新增作品審核紀錄。</p>';
      box.querySelectorAll("[data-delete-returned]").forEach((button) => {
        button.onclick = async () => {
          if (!confirm("確定刪除這件退回作品？此操作無法復原。")) return;
          button.disabled = true;
          try {
            await api(`/staff/submissions/${button.dataset.deleteReturned}`, { method: "DELETE" });
            await loadSubmissions();
          } catch (error) {
            showToast(`刪除失敗：${error.message}`);
            button.disabled = false;
          }
        };
      });
    } catch (e) {
      box.innerHTML = `<p class="empty-state">${esc(e.message)}</p>`;
    }
  }
  document.querySelectorAll("[data-submission-status]").forEach((tab) => {
    tab.onclick = () => {
      document.querySelectorAll("[data-submission-status]").forEach((item) =>
        item.setAttribute("aria-selected", String(item === tab)),
      );
      loadSubmissions();
    };
  });
}
async function initAdmin() {
  const cards = $("adminWorkCards");
  if (!cards) return;
  if (!(await requireRole("admin"))) return;
  document.querySelectorAll("[data-admin-tab]").forEach(
    (tab) =>
      (tab.onclick = () => {
        document
          .querySelectorAll("[data-admin-tab]")
          .forEach((x) => x.setAttribute("aria-selected", String(x === tab)));
      document
        .querySelectorAll('[role="tabpanel"][id^="adminPanel"]')
          .forEach(
            (p) => (p.hidden = p.id !== tab.getAttribute("aria-controls")),
          );
      }),
  );
  let works = [],
    users = [],
    selected = new Set(),
    previousPending = null;
  const workStatus = $("adminWorkStatus"),
    userStatus = $("adminUserStatus");
  const renderWorks = () => {
    const q = $("adminWorkSearch").value.trim().toLocaleLowerCase("zh-Hant"),
      visibility = $("adminVisibilityFilter").value,
      sort = $("adminWorkSort").value;
    let rows = works.filter(
      (w) =>
        (!q ||
          `${w.work_code} ${w.title} ${w.city || ""} ${w.town || ""} ${w.work_type || ""}`
            .toLocaleLowerCase("zh-Hant")
            .includes(q)) &&
        (visibility === "ALL" || (visibility === "public") === w.is_published),
    );
    rows.sort(
      sort === "title"
        ? (a, b) => a.title.localeCompare(b.title, "zh-Hant")
        : sort === "year-desc"
          ? (a, b) => (b.completion_year || 0) - (a.completion_year || 0)
          : (a, b) => a.work_code.localeCompare(b.work_code, "zh-Hant"),
    );
    $("adminTotalCount").textContent = works.length;
    $("adminPublishedCount").textContent = works.filter(
      (x) => x.is_published,
    ).length;
    $("adminHiddenCount").textContent = works.filter(
      (x) => !x.is_published,
    ).length;
    workStatus.hidden = Boolean(rows.length);
    cards.innerHTML = rows.length
      ? rows.map((w) => workspaceCard(w, selected.has(w.id), true)).join("")
      : '<div class="ref-empty"><p>沒有符合條件的作品</p><span>調整搜尋文字後再試。</span></div>';
    cards.querySelectorAll("[data-workspace-compare]").forEach((button) =>
      button.addEventListener("click", () => {
        const id = Number(button.dataset.workspaceCompare);
        if (selected.has(id)) selected.delete(id);
        else if (selected.size < 4) selected.add(id);
        else showToast("最多比較 4 件作品。");
        renderWorks();
      }),
    );
    cards
      .querySelectorAll("[data-admin-detail]")
      .forEach((button) =>
        button.addEventListener("click", () =>
          showWorkDetail(Number(button.dataset.adminDetail)),
        ),
      );
    cards.querySelectorAll("[data-admin-delete-work]").forEach((button) =>
      button.addEventListener("click", async () => {
        const work = works.find(
          (row) => row.id === Number(button.dataset.adminDeleteWork),
        );
        if (!work) return;
        if (
          !confirm(
            `即將永久刪除作品「${work.title}」（${work.work_code}）。\n\n此操作會一併刪除該作品的審核紀錄與作品進度，且無法復原。圖片網址不會刪除。\n\n確定要繼續嗎？`,
          )
        )
          return;
        const password = prompt(
          `請輸入目前登入管理員帳號的密碼，以確認刪除「${work.title}」。`,
        );
        if (password === null) return;
        if (!password) {
          showToast("刪除失敗：必須輸入目前帳號密碼。");
          return;
        }
        button.disabled = true;
        try {
          await api(`/admin/works/${work.id}`, {
            method: "DELETE",
            body: { current_password: password },
          });
          works = works.filter((row) => row.id !== work.id);
          selected.delete(work.id);
          showToast(`作品「${work.title}」及其關聯資料已刪除。`);
          renderWorks();
        } catch (error) {
          button.disabled = false;
          showToast(`刪除失敗：${error.message}`);
        }
      }),
    );
    cards.querySelectorAll("[data-work-publish]").forEach((input) =>
      input.addEventListener("change", async () => {
        const work = works.find(
          (row) => row.id === Number(input.dataset.workPublish),
        );
        if (!work) return;
        const previous = work.is_published;
        input.disabled = true;
        try {
          const updated = await api(
            `/admin/works/${work.id}/visibility?is_published=${input.checked}`,
            { method: "PATCH" },
          );
          Object.assign(work, updated);
          showToast(input.checked ? "作品已公開。" : "作品已下架。");
        } catch (error) {
          input.checked = previous;
          showToast(`公開狀態更新失敗：${error.message}`);
        } finally {
          renderWorks();
        }
      }),
    );
    renderCompareTray();
  };
  const renderCompareTray = () => {
    const tray = $("adminCompareTray");
    tray.hidden = !selected.size;
    $("adminCompareItems").innerHTML = [...selected]
      .map((id) => {
        const w = works.find((x) => x.id === id);
        return w
          ? `<span class="ref-compare-chip"><span>${esc(w.work_code)}</span> ${esc(w.title)} <button type="button" data-remove-admin-compare="${id}" aria-label="移除 ${esc(w.title)}">×</button></span>`
          : "";
      })
      .join("");
    $("adminCompareOpen").disabled = selected.size < 2;
    $("adminCompareOpen").textContent = `比較所選（${selected.size}）`;
  };
  const showWorkDetail = (id) => {
    const w = works.find((x) => x.id === id);
    if (!w) return;
    const box = $("adminReviewDetail");
    box.innerHTML = `<div class="review-detail-heading"><span class="en-sub">${esc(w.work_code)}</span><h3>${esc(w.title)}</h3><span class="status-pill ${w.is_published ? "status-pill--public" : "status-pill--internal"}">${w.is_published ? "公開" : "未公開"}</span><a class="ref-button ref-button--outline" href="edit.html?id=${w.id}">編輯完整資料</a></div>${workCoverUrl(w) ? `<figure class="review-detail-image"><img src="${esc(workCoverUrl(w))}" alt="${esc(w.title)}作品圖片" onerror="this.closest('figure').hidden=true"></figure>` : ""}<dl>${Object.entries(
      w,
    )
      .filter(([k]) => !["id"].includes(k))
      .map(
        ([k, v]) =>
          `<div><dt>${esc(k)}</dt><dd>${esc(typeof v === "object" ? JSON.stringify(v) : v)}</dd></div>`,
      )
      .join("")}</dl>`;
    $("adminReviewDialogTitle").textContent = "作品完整資料";
    $("adminReviewDialog").showModal();
  };
  const compare = async () => {
    if (selected.size < 2) return;
    const dialog = $("adminCompareDialog"),
      box = $("adminCompareContent");
    box.innerHTML = '<p class="loading-state">正在載入比較資料…</p>';
    dialog.showModal();
    try {
      const rows = await api("/staff/compare", {
        method: "POST",
        body: { work_ids: [...selected] },
      });
      box.innerHTML = compareTable(rows);
    } catch (e) {
      box.innerHTML = `<p class="empty-state">${esc(e.message)}</p>`;
    }
  };
  const renderReviews = async (initial = false) => {
    const box = $("adminReviewList");
    try {
      const rows = await api("/admin/reviews?status=pending");
      $("adminReviewCount").textContent = String(rows.length);
      if (previousPending !== null && rows.length > previousPending)
        showToast(`有 ${rows.length - previousPending} 件新增作品待審核。`);
      previousPending = rows.length;
      box.innerHTML = rows.length
        ? rows
            .map(
              (r) =>
                `<article class="review-card"><div><span class="review-status review-status--pending">待審核</span><h3>${esc(r.title)}</h3><p>${esc(r.work_code)} · 新增員工：${esc(r.submitted_by)} · ${new Date(r.created_at).toLocaleString("zh-TW")}</p></div><div class="review-actions"><button type="button" class="ref-button ref-button--outline" data-review-detail="${r.id}">檢視</button><button type="button" class="ref-button ref-button--dark" data-review-approve="${r.id}">核准</button><button type="button" class="ref-button ref-button--outline" data-review-return="${r.id}">退回</button></div></article>`,
            )
            .join("")
        : '<p class="empty-state">目前沒有待審核新增作品。</p>';
      box.querySelectorAll("[data-review-detail]").forEach(
        (b) =>
          (b.onclick = async () => {
            try {
              const work = await api(
                `/staff/works/${rows.find((r) => r.id === Number(b.dataset.reviewDetail)).work_id}`,
              );
              const base = works.find((w) => w.id === work.id);
              if (base) Object.assign(base, work);
              showWorkDetail(work.id);
            } catch (e) {
              showToast(`作品讀取失敗：${e.message}`);
            }
          }),
      );
      box
        .querySelectorAll("[data-review-approve]")
        .forEach(
          (b) =>
            (b.onclick = () =>
              decideReview(
                Number(b.dataset.reviewApprove),
                "approved",
                null,
                b,
              )),
        );
      box.querySelectorAll("[data-review-return]").forEach(
        (b) =>
          (b.onclick = () => {
            const reason = prompt("請填寫退回原因（必填）");
            if (reason === null) return;
            if (!reason.trim()) {
              showToast("退回原因不可空白。");
              return;
            }
            decideReview(
              Number(b.dataset.reviewReturn),
              "returned",
              reason.trim(),
              b,
            );
          }),
      );
    } catch (e) {
      box.innerHTML = `<div class="empty-state"><p>${esc(e.message)}</p><button type="button" class="ref-button ref-button--outline" id="retryReviews">重新載入</button></div>`;
      $("retryReviews").onclick = () => renderReviews();
    }
  };
  const decideReview = async (id, status, reason, button) => {
    if (button?.disabled) return;
    if (button) button.disabled = true;
    try {
      await api(`/admin/reviews/${id}`, {
        method: "PATCH",
        body: { status, return_reason: reason || null },
      });
      showToast(
        status === "approved" ? "作品新增已核准。" : "作品已退回員工修改。",
      );
      await renderReviews();
      works = await api("/admin/works");
      renderWorks();
    } catch (e) {
      showToast(`審核失敗：${e.message}`);
    } finally {
      if (button) button.disabled = false;
    }
  };
  $("refreshReviews").addEventListener("click", () => renderReviews());
  document
    .querySelector("[data-close-review]")
    .addEventListener("click", () => $("adminReviewDialog").close());
  document
    .querySelector("[data-close-admin-compare]")
    .addEventListener("click", () => $("adminCompareDialog").close());
  $("adminCompareClear").addEventListener("click", () => {
    selected.clear();
    renderWorks();
  });
  $("adminCompareOpen").addEventListener("click", compare);
  $("adminCompareItems").addEventListener("click", (e) => {
    const b = e.target.closest("[data-remove-admin-compare]");
    if (b) {
      selected.delete(Number(b.dataset.removeAdminCompare));
      renderWorks();
    }
  });
  await renderReviews(true);
  const reviewTimer = setInterval(renderReviews, 60000);
  window.addEventListener("pagehide", () => clearInterval(reviewTimer), {
    once: true,
  });
  try {
    works = await api("/admin/works");
    renderWorks();
    const progressSelect = $("adminProgressWork");
    const progressPanel = $("adminProgressPanel");
    if (progressSelect && progressPanel)
      await initProgressManager(progressSelect, progressPanel, works, "admin");
    workStatus.hidden = true;
  } catch (err) {
    showError(workStatus, err);
  }
  $("adminWorkSearch").addEventListener("input", renderWorks);
  $("adminVisibilityFilter").onchange = renderWorks;
  $("adminWorkSort").onchange = renderWorks;
  try {
    users = await api("/admin/users");
    userStatus.hidden = true;
    renderUsers();
  } catch (err) {
    showError(userStatus, err);
  }
  function renderUsers() {
    const target = $("adminUsersBody");
    target.innerHTML = users.length
      ? users
          .map(
            (u) =>
              `<tr><td>${esc(u.username)}</td><td>${esc(u.email)}</td><td><select data-user-role="${u.id}" aria-label="${esc(u.username)} 角色"><option value="staff" ${u.role === "staff" ? "selected" : ""}>員工</option><option value="admin" ${u.role === "admin" ? "selected" : ""}>管理員</option></select></td><td><label class="switch-control"><input type="checkbox" data-user-active="${u.id}" ${u.is_active ? "checked" : ""}><span class="switch-track" aria-hidden="true"></span><span data-switch-label>${u.is_active ? "啟用" : "停用"}</span></label></td><td class="admin-row-actions"><button type="button" class="danger-action" data-user-delete="${u.id}">刪除</button></td></tr>`,
          )
          .join("")
      : '<tr><td colspan="5">目前沒有使用者。</td></tr>';
    target.querySelectorAll("[data-user-role]").forEach(
      (s) =>
        (s.onchange = async () => {
          try {
            await api(`/admin/users/${s.dataset.userRole}`, {
              method: "PATCH",
              body: { role: s.value },
            });
            users = await api("/admin/users");
            renderUsers();
          } catch (err) {
            alert(`角色更新失敗：${err.message}`);
            renderUsers();
          }
        }),
    );
    target.querySelectorAll("[data-user-active]").forEach(
      (input) =>
        (input.onchange = async () => {
          const user = users.find(
              (x) => x.id === Number(input.dataset.userActive),
            ),
            old = user.is_active;
          input.disabled = true;
          try {
            await api(`/admin/users/${user.id}`, {
              method: "PATCH",
              body: { is_active: input.checked },
            });
            user.is_active = input.checked;
            input
              .closest(".switch-control")
              .querySelector("[data-switch-label]").textContent = input.checked
              ? "啟用"
              : "停用";
            showToast(input.checked ? "帳號已啟用。" : "帳號已停用。");
          } catch (err) {
            input.checked = old;
            showToast(`狀態更新失敗：${err.message}`);
          } finally {
            input.disabled = false;
          }
        }),
    );
    target.querySelectorAll("[data-user-delete]").forEach(
      (b) =>
        (b.onclick = async () => {
          const u = users.find((x) => String(x.id) === b.dataset.userDelete);
          if (!confirm(`確定刪除使用者「${u?.username}」？此操作無法復原。`))
            return;
          try {
            await api(`/admin/users/${b.dataset.userDelete}`, {
              method: "DELETE",
            });
            users = await api("/admin/users");
            renderUsers();
          } catch (err) {
            alert(`刪除使用者失敗：${err.message}`);
          }
        }),
    );
  }
  const userForm = $("adminUserForm");
  userForm.onsubmit = async (e) => {
    e.preventDefault();
    const f = e.currentTarget,
      fd = new FormData(f),
      button = f.querySelector("[type=submit]");
    button.disabled = true;
    setFeedback($("adminUserFeedback"), "");
    try {
      await api("/admin/users", {
        method: "POST",
        body: {
          username: fd.get("username"),
          email: fd.get("email"),
          password: fd.get("password"),
          role: fd.get("role"),
        },
      });
      users = await api("/admin/users");
      renderUsers();
      f.reset();
      setFeedback($("adminUserFeedback"), "帳號已建立。", "success");
    } catch (err) {
      setFeedback($("adminUserFeedback"), `建立失敗：${err.message}`);
    } finally {
      button.disabled = false;
    }
  };
}
async function initEdit() {
  const f = $("projectEditForm");
  if (!f) return;
  const editId = new URLSearchParams(location.search).get("id"),
    user = await requireRole(editId ? "any" : "staff");
  if (!user) return;
  if (user.role === "staff" && !editId) {
    $("editPageTitle").textContent = "新增作品提交審核";
    const intro = document.querySelector(".edit-container .internal-hero p");
    if (intro)
      intro.textContent =
        "送出後將建立待管理員審核紀錄；審核核准不會自動公開作品。";
    const publicField = $("editIsPublic")?.closest(".form-group");
    if (publicField) publicField.hidden = true;
  }
  const publishedToggle = $("editIsPublic");
  if (publishedToggle)
    publishedToggle.onchange = () =>
      (publishedToggle
        .closest(".switch-control")
        .querySelector("[data-switch-label]").textContent =
        publishedToggle.checked ? "公開" : "未公開");
  let existing = null;
  const setVal = (id, value) => {
    if ($(id)) $(id).value = value ?? "";
  };
  const syncPreferenceControls = (value) => {
    document.querySelectorAll("[data-preference-key]").forEach((control) => {
      const v = value?.[control.dataset.preferenceKey];
      if (control.tagName === "SELECT")
        control.value = ["有", "無", "未記錄"].includes(v) ? v : "";
      else control.value = v ?? "";
    });
  };
  if (editId) {
    try {
      const p = user.role === "staff"
        ? await api(`/staff/submissions/${editId}`)
        : (await api("/admin/works")).find((x) => String(x.id) === editId);
      if (!p) throw Error("作品不存在");
      existing = p;
      setVal("editId", p.work_code);
      $("editId").readOnly = true;
      setVal("editTitle", p.title);
      setVal("editType", p.work_type);
      setVal("editFloors", p.floors);
      setVal("editStructure", p.structure);
      setVal("editAreaSqm", p.area);
      setVal(
        "editAreaPing",
        p.area ? Number((p.area * 0.3025).toFixed(2)) : "",
      );
      setVal("editCompletionYear", p.completion_year);
      setVal("editBedrooms", p.bedrooms ?? p.public_data?.["臥室數"]);
      setVal("editFamilyCount", p.public_data?.["預計使用人數"]);
      setVal("editCity", p.city);
      setVal("editTown", p.town);
      setVal("editConfirmation", p.confirmation_status);
      setVal("editImageUrl", p.image_url);
      setVal("editDetailUrl", p.detail_url);
      setVal("editMapUrl", p.map_url);
      setVal(
        "editSummary",
        p.public_data?.summary || p.public_data?.["公開簡介"] || "",
      );
      setVal("editPreferences", JSON.stringify(p.preferences || {}, null, 2));
      setVal(
        "editInternalData",
        JSON.stringify(p.internal_data || {}, null, 2),
      );
      setVal("editPublicData", JSON.stringify(p.public_data || {}, null, 2));
      syncPreferenceControls(p.preferences || {});
      $("editIsPublic").checked = p.is_published;
      $("editIsPublic")
        .closest(".switch-control")
        .querySelector("[data-switch-label]").textContent = p.is_published
        ? "公開"
        : "未公開";
      $("editPageTitle").textContent = `編輯作品：${p.work_code}`;
      if (user.role === "staff") {
        const cancel = f.querySelector(".edit-actions .btn-secondary");
        cancel.href = "staff.html";
        const submit = f.querySelector("[type=submit]");
        submit.innerHTML = '修改並送出審查 <span aria-hidden="true">→</span>';
      }
    } catch (err) {
      showError($("editFeedback"), err);
      f.querySelector("[type=submit]").disabled = true;
      return;
    }
  }
  const preferenceJson = $("editPreferences");
  preferenceJson.addEventListener("input", () => {
    try {
      const value = JSON.parse(preferenceJson.value || "{}");
      if (value && typeof value === "object" && !Array.isArray(value))
        syncPreferenceControls(value);
    } catch {}
  });
  document.querySelectorAll("[data-preference-key]").forEach((control) =>
    control.addEventListener("change", () => {
      try {
        const value = JSON.parse(preferenceJson.value || "{}");
        if (control.value) value[control.dataset.preferenceKey] = control.value;
        else if (
          existing &&
          Object.hasOwn(
            existing.preferences || {},
            control.dataset.preferenceKey,
          )
        )
          value[control.dataset.preferenceKey] =
            existing.preferences[control.dataset.preferenceKey];
        else delete value[control.dataset.preferenceKey];
        preferenceJson.value = JSON.stringify(value, null, 2);
      } catch {}
    }),
  );
  const ping = $("editAreaPing"),
    sqm = $("editAreaSqm");
  sqm.addEventListener("input", () => {
    ping.value = sqm.value
      ? Number((Number(sqm.value) * 0.3025).toFixed(2))
      : "";
  });
  ping.addEventListener("input", () => {
    if (ping.value)
      sqm.value = Number((Number(ping.value) / 0.3025).toFixed(2));
  });
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = new URLSearchParams(location.search).get("id"),
      button = f.querySelector("[type=submit]");
    button.disabled = true;
    setFeedback($("editFeedback"), "");
    try {
      const parseObject = (fieldId, label) => {
        try {
          const value = JSON.parse($(fieldId).value || "{}");
          if (!value || Array.isArray(value) || typeof value !== "object")
            throw Error();
          return value;
        } catch {
          throw Error(`${label}必須是 JSON 物件`);
        }
      };
      const publicData = parseObject("editPublicData", "公開資料");
      if ($("editSummary").value.trim()) {
        if (Object.hasOwn(publicData, "公開簡介"))
          publicData["公開簡介"] = $("editSummary").value.trim();
        else publicData.summary = $("editSummary").value.trim();
      }
      const nestedFields = [
        ["對外作品名稱", $("editTitle").value.trim()],
        ["縣市", $("editCity").value.trim()],
        ["鄉鎮市區", $("editTown").value.trim()],
        ["建築類型／用途", $("editType").value],
        ["委託年份（西元）", $("editCompletionYear").value],
        ["地上樓層數", $("editFloors").value],
        ["臥室數", $("editBedrooms").value],
        ["預計使用人數", $("editFamilyCount").value],
        ["構造類型", $("editStructure").value],
        ["基地面積（㎡）", $("editAreaSqm").value],
      ];
      nestedFields.forEach(([key, value]) => {
        if (value !== "" && value !== null) {
          const numeric = [
            "委託年份（西元）",
            "地上樓層數",
            "臥室數",
            "預計使用人數",
            "基地面積（㎡）",
          ].includes(key);
          publicData[key] = numeric ? Number(value) : value;
        } else delete publicData[key];
      });
      const body = {
        work_code: $("editId").value.trim(),
        title: $("editTitle").value.trim(),
        work_type: $("editType").value || null,
        floors: $("editFloors").value ? Number($("editFloors").value) : null,
        structure: $("editStructure").value || null,
        area: $("editAreaSqm").value ? Number($("editAreaSqm").value) : null,
        completion_year: $("editCompletionYear").value
          ? Number($("editCompletionYear").value)
          : null,
        bedrooms: $("editBedrooms").value
          ? Number($("editBedrooms").value)
          : null,
        city: $("editCity").value.trim() || null,
        town: $("editTown").value.trim() || null,
        image_url: $("editImageUrl").value.trim() || null,
        detail_url: $("editDetailUrl").value.trim() || null,
        map_url: $("editMapUrl").value.trim() || null,
        is_published: $("editIsPublic").checked,
        confirmation_status: $("editConfirmation").value.trim() || null,
        public_data: publicData,
        preferences: parseObject("editPreferences", "需求偏好"),
        internal_data: parseObject("editInternalData", "內部資料"),
      };
      if (id && user.role === "staff")
        await api(`/staff/submissions/${id}`, { method: "PATCH", body });
      else if (id) await api(`/admin/works/${id}`, { method: "PATCH", body });
      else
        await api(user.role === "staff" ? "/staff/works" : "/admin/works", {
          method: "POST",
          body,
        });
      setFeedback(
        $("editFeedback"),
        user.role === "staff" && !editId
          ? "作品已新增並送交管理員審核。"
          : user.role === "staff"
            ? "修改完成，作品已重新送交管理員審核。"
            : "儲存成功，正在返回管理後台。",
        "success",
      );
      location.href = user.role === "staff" ? "staff.html" : "admin.html";
    } catch (err) {
      setFeedback($("editFeedback"), err.message);
    } finally {
      button.disabled = false;
    }
  });
}
function startInitializer(name, initializer) {
  try {
    const result = initializer();
    if (result && typeof result.then === "function")
      result.catch((error) => {
        console.error(`${name} initialization failed`, error);
        showToast(`${name}載入發生錯誤：${error.message || "請重新載入頁面"}`);
      });
  } catch (error) {
    console.error(`${name} initialization failed`, error);
    showToast(`${name}載入發生錯誤：${error.message || "請重新載入頁面"}`);
  }
}
document.addEventListener("DOMContentLoaded", () => {
  [
    ["共用介面", initSharedShell],
    ["公開作品比較", initPublicCompareController],
    ["首頁", initHome],
    ["媒合頁", initMatch],
    ["作品詳情", initProject],
    ["登入頁", initLogin],
    ["員工工作區", initStaff],
    ["管理工作區", initAdmin],
    ["作品編輯", initEdit],
  ].forEach(([name, initializer]) => startInitializer(name, initializer));
});
if (typeof window.addEventListener === "function")
  window.addEventListener("unhandledrejection", (event) => {
    console.error("Unhandled promise rejection", event.reason);
    showToast(
      `非預期的非同步錯誤：${event.reason?.message || "請重新載入頁面"}`,
    );
  });
