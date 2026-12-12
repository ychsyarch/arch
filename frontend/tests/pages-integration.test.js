const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.join(__dirname, '..');
const page = name => fs.readFileSync(path.join(root, `${name}.html`), 'utf8');
const app = fs.readFileSync(path.join(root, 'main.js'), 'utf8');

test('index loads public works and sends card links to project details', () => {
  assert.match(page('index'), /id="publicProjects"/);
  assert.match(page('index'), /class="ref-hero"/);
  assert.match(page('index'), /id="works"/);
  assert.match(page('index'), /href="matching\.html"/);
  assert.match(page('index'), /href="login\.html"/);
  assert.match(app, /api\('\/works'\)/);
  assert.match(app, /class="staff-card work-card"/);
  assert.match(app, /work-card__image/);
  assert.match(app, /image-placeholder\.svg/);
  assert.match(app, /project\.html\?id=/);
  assert.match(app, /\/works\/compare/);
});

test('matching submits mapped conditions to the backend recommendation API', () => {
  assert.match(page('matching'), /id="matchForm"/);
  assert.match(page('matching'), /id="selectedConditions"/);
  assert.match(page('matching'), /id="clearMatchBtn"/);
  assert.match(app, /api\("\/matching\/recommend", \{method:"POST", body\}\)/);
  assert.match(app, /"連棟住宅":"連棟透天"/);
});

test('project page reads id from the query and renders the full public record', () => {
  assert.match(page('project'), /id="projectDetailContainer"/);
  assert.match(page('project'), /id="projectReturnLink"/);
  assert.match(app, /get\('id'\)/);
  assert.match(app, /projectSource\(params\)/);
  assert.match(app, /\/works\/code\//);
  assert.match(app, /image-placeholder\.svg/);
  assert.match(app, /查看地圖/);
  assert.match(app, /作品介紹/);
});

test('homepage cards, comparison columns and project image rules stay scoped and aligned', () => {
  const css = fs.readFileSync(path.join(root, 'style.css'), 'utf8');
  assert.match(css, /\.ref-work-card__media[^}]*aspect-ratio:4\/3/);
  assert.match(css, /\.ref-work-card \.work-card__image[^}]*object-fit:cover/);
  assert.match(css, /\.ref-work-card \.work-card__body[^}]*padding:16px clamp\(14px, 2vw, 20px\) 18px/);
  assert.match(css, /\.project-page-body \.project-detail__media \.detail-image--p001 \{ border:0; outline:0; box-shadow:none;/);
  assert.match(css, /\.ref-compare-table \{[^}]*table-layout:fixed/);
  assert.match(page('matching'), /class="matching-home-link" href="index\.html"/);
});

test('matching district lists include the six cities and all twelve Yilan townships', () => {
  const sandbox = {document:{addEventListener(){}},window:{},location:{pathname:'index.html'}};
  const counts = JSON.parse(require('node:vm').runInNewContext(`${app}\nJSON.stringify(Object.fromEntries(Object.entries(TOWNS_BY_CITY).map(([city,towns])=>[city,towns.length])))`, sandbox));
  assert.deepEqual(counts, {'宜蘭縣':12,'臺北市':12,'新北市':29,'桃園市':13,'臺中市':29,'臺南市':37,'高雄市':38});
});

test('login calls FastAPI auth and routes by backend role', () => {
  assert.match(page('login'), /id="loginForm"/);
  assert.match(app, /\/auth\/login/);
  assert.match(app, /user\.role==='admin'\?'admin\.html':'staff\.html'/);
  assert.match(app, /credentials:"include"/);
});

test('staff workspace uses customer-style cards and the authorized four-work comparison API', () => {
  assert.match(page('staff'), /id="staffResultsGrid"/);
  assert.match(page('staff'), /id="staffCompareTray"/);
  assert.match(page('staff'), /id="staffCompareOpen"/);
  assert.match(app, /\/staff\/works/);
  assert.match(app, /\/staff\/compare/);
  assert.match(app, /selected\.size\s*<\s*4/);
  assert.match(app, /workspaceCard\(w,\s*selected\.has\(w\.id\),\s*false\)/);
  assert.match(app, /compareTable\(rows\)/);
});

test('admin page retains management sections, editing, visibility and comparison controls', () => {
  assert.match(page('admin'), /id="adminWorkCards"/);
  assert.match(page('admin'), /id="adminReviewList"/);
  assert.match(page('admin'), /id="adminPanelProgress"/);
  assert.match(page('admin'), /id="adminPanelUsers"/);
  assert.match(app, /\/admin\/works/);
  assert.match(app, /\/admin\/reviews/);
  assert.match(app, /\/staff\/compare/);
  assert.match(app, /data-work-publish/);
  assert.match(app, /edit\.html\?id=\$\{w\.id\}/);
  assert.match(app, /\/visibility\?is_published=/);
  assert.match(page('admin'), /id="adminCompareOpen"/);
  assert.match(page('admin'), /data-admin-tab="works"[\s\S]*data-admin-tab="users"[\s\S]*data-admin-tab="reviews"/);
  assert.match(page('admin'), /id="adminPanelReviews"[\s\S]*id="adminReviewList"/);
  assert.match(page('admin'), /class="admin-progress-section"/);
});

test('staff workspace groups cases and own submissions with review status filters', () => {
  assert.match(page('staff'), /data-staff-tab="cases"[\s\S]*data-staff-tab="submissions"/);
  assert.match(page('staff'), /data-submission-status="all"[\s\S]*data-submission-status="pending"[\s\S]*data-submission-status="approved"[\s\S]*data-submission-status="returned"/);
  assert.match(app, /api\("\/staff\/submissions"\)/);
  assert.match(app, /row\.status === status/);
});

test('staff main tabs always show exactly the panel named by aria-controls', () => {
  const source = app.match(/function activateStaffWorkspaceTab\(tab\) \{[\s\S]*?\n\}/)?.[0];
  assert.ok(source, 'staff tab activation function exists');
  const makeTab = (panelId) => {
    const tab = {
      attributes: { 'aria-controls': panelId, 'aria-selected': 'false' },
      active: false,
      getAttribute(name) { return this.attributes[name]; },
      setAttribute(name, value) { this.attributes[name] = value; },
    };
    tab.classList = { toggle: (_name, value) => { tab.active = value; } };
    return tab;
  };
  const casesTab = makeTab('staffPanelCases');
  const submissionsTab = makeTab('staffPanelSubmissions');
  const casesPanel = { id: 'staffPanelCases', hidden: false };
  const submissionsPanel = { id: 'staffPanelSubmissions', hidden: true };
  const panels = new Map([[casesPanel.id, casesPanel], [submissionsPanel.id, submissionsPanel]]);
  const document = {
    getElementById: (id) => panels.get(id),
    querySelectorAll: () => [casesTab, submissionsTab],
  };
  const activate = vm.runInNewContext(`(${source.replace('function activateStaffWorkspaceTab', 'function')})`, { document });
  for (let i = 0; i < 10; i++) {
    const tab = i % 2 ? casesTab : submissionsTab;
    activate(tab);
    assert.equal(casesPanel.hidden, tab !== casesTab);
    assert.equal(submissionsPanel.hidden, tab !== submissionsTab);
    assert.notEqual(casesPanel.hidden, submissionsPanel.hidden);
    assert.equal(casesTab.attributes['aria-selected'] === 'true', tab === casesTab);
    assert.equal(submissionsTab.attributes['aria-selected'] === 'true', tab === submissionsTab);
    assert.equal(casesTab.active, tab === casesTab);
    assert.equal(submissionsTab.active, tab === submissionsTab);
  }
});

test('edit page supports admin creates, patches and staff review submissions', () => {
  assert.match(page('edit'), /id="projectEditForm"/);
  assert.match(app, /api\(user\.role==='staff'\?'\/staff\/works':'\/admin\/works',\{method:'POST',body\}\)/);
  assert.match(app, /api\(`\/admin\/works\/\$\{id\}`,\{method:'PATCH',body\}\)/);
  assert.match(app, /\/staff\/submissions/);
  assert.match(app, /\/admin\/reviews/);
});

test('all pages include responsive shared styles and client script', () => {
  for (const name of ['index', 'matching', 'project', 'login', 'staff', 'admin', 'edit']) {
    const html = page(name);
    assert.match(html, /href="style\.css"/, `${name} should load shared CSS`);
    assert.match(html, /src="main\.js"/, `${name} should load shared client logic`);
  }
  assert.match(fs.readFileSync(path.join(root, 'style.css'), 'utf8'), /max-width:767px/);
  assert.match(fs.readFileSync(path.join(root, 'style.css'), 'utf8'), /overflow-x:auto/);
});
