const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.join(__dirname, '..');
const main = fs.readFileSync(path.join(root, 'main.js'), 'utf8');

test('staff, admin and edit pages share a non-link header shell', () => {
  for (const file of ['staff.html', 'admin.html', 'edit.html']) {
    const html = fs.readFileSync(path.join(root, file), 'utf8');
    assert.match(html, /<header class="workspace-header"[^>]*><\/header>/, file);
    assert.doesNotMatch(html, /<a[^>]*class="brand"/, file);
  }
  assert.match(main, /function renderWorkspaceNavigation\(\)/);
  assert.match(main, /data-nav-staff data-nav-item="staff"[\s\S]*data-nav-admin data-nav-item="admin"[\s\S]*data-nav-new data-nav-item="new"/);
});

test('workspace identity uses authenticated user name and role, with admin link role gated', () => {
  assert.match(main, /api\('\/auth\/me'\)/);
  assert.match(main, /identity\.textContent=u\.username\|\|'使用者'/);
  assert.match(main, /u\.role==='admin'\?'管理員':'員工'/);
  assert.match(main, /a\.hidden=u\.role!=='admin'/);
  assert.match(main, /data-workspace-identity/);
});

test('staff comparison modal IDs match all runtime lookups', () => {
  const html = fs.readFileSync(path.join(root, 'staff.html'), 'utf8');
  for (const id of ['staffCompareDialog', 'staffCompareDialogContent', 'staffCompareDialogClose']) {
    assert.match(html, new RegExp(`id="${id}"`));
    assert.ok(main.includes(`$('${id}')`), `${id} is looked up by ID`);
  }
});

test('attribute selectors are queried with querySelector rather than the ID helper', () => {
  assert.match(main, /document\.querySelector\('\[data-close-review\]'\)/);
  assert.match(main, /document\.querySelector\('\[data-close-admin-compare\]'\)/);
  assert.doesNotMatch(main, /\$\('\[data-[^']+'\)/);
});
