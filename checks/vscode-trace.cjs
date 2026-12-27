const assert = require('node:assert/strict');
const fs = require('node:fs');
const vscode = require('vscode');

exports.run = async function () {
  const commands = vscode.commands;
  const file = await commands.executeCommand('revisionLens.trace', {
    runner:'pytest', direction:'fix', tests:'tests', pattern:'test_filters.py',
    base:'3d0a7d7b0ff48e748e436851dbae23d4be0af1ad',
    head:'2eb4542cbab101910d220229a8f09c94f76c19d1',
    suite:'2eb4542cbab101910d220229a8f09c94f76c19d1', background:true
  });
  const result = JSON.parse(fs.readFileSync(file,'utf8'));
  assert.equal(result.verdict,'passed');
  assert.equal(result.bisect.first_fixed,result.head);
  assert.equal(result.bisect.last_failing,'20be10e566a505cc47bdec5fa6ad56d5fbdfb4ae');
  assert.ok(result.bisect.probes.length>0);
  await commands.executeCommand('revisionLens.diff');
  const doc = vscode.window.activeTextEditor.document;
  assert.equal(doc.languageId,'diff');
  assert.match(doc.getText(),/src\/jinja2\/filters.py/);
  assert.match(doc.getText(),/OverflowError/);
  console.log('Verified Jinja fix and diff in the extension host',result.rows.length);
};
