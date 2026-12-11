const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const frontend = path.join(__dirname, '..');
const main = fs.readFileSync(path.join(frontend, 'main.js'), 'utf8');
const staff = fs.readFileSync(path.join(frontend, 'staff.html'), 'utf8');
const matching = fs.readFileSync(path.join(frontend, 'matching.html'), 'utf8');

test('staff workspace no longer contains a demand-matching panel or its state', () => {
  assert.doesNotMatch(staff, /staffMatch|staff-demand|staff-match/);
  assert.doesNotMatch(main, /initStaffDemandMatch|staffMatchForm|staffMatchResults/);
  assert.match(staff, /id="staffKeyword"/);
  assert.match(staff, /id="staffResultsGrid"/);
});

test('public customer matching page and matching initializer remain intact', () => {
  assert.match(matching, /id="matchForm"/);
  assert.match(matching, /id="matchResultsContainer"/);
  assert.match(main, /async function initMatch\(/);
  assert.match(main, /\/matching\/recommend/);
});
