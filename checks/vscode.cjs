const assert = require('node:assert/strict');
const fs = require('node:fs');
const vscode = require('vscode');
exports.run = async function () {
  const file = await vscode.commands.executeCommand('revisionLens.compare',{
    runner:'pytest',base:'b041087',tests:'tests',background:true
  });
  const result = JSON.parse(fs.readFileSync(file,'utf8'));
  assert.equal(result.verdict,'passed');
  assert.equal(result.rows.length,297);
  assert.equal(result.runner,'pytest');
  console.log('ItsDangerous: 297 pytest outcomes verified in VS Code');
};
