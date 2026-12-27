const vscode = require('vscode');
const path = require('node:path');
const fs = require('node:fs/promises');
const { execFile } = require('node:child_process');

function activate(context) {
  const storage = context.storageUri;
  async function open() {
    const file = context.workspaceState.get('lastReport');
    if (!file) throw new Error('Compare revisions in this workspace first.');
    await fs.access(file);
    return vscode.env.openExternal(vscode.Uri.file(file));
  }

  async function compare(options) {
    const folders = vscode.workspace.workspaceFolders;
    if (!storage || !folders || !vscode.workspace.isTrusted) {
      throw new Error('Open a trusted Git workspace first.');
    }
    const folder = folders.length === 1 ? folders[0] : await vscode.window.showWorkspaceFolderPick();
    if (!folder) return;
    const runner = options?.runner ?? await vscode.window.showQuickPick(['pytest','unittest'], {title:'Test runner'});
    if (!['pytest','unittest'].includes(runner)) return;
    const base = options?.base ?? await vscode.window.showInputBox({prompt:'Base Git revision', value:'HEAD~1'});
    if (!base) return;
    const tests = options?.tests ?? await vscode.window.showInputBox({prompt:'Committed test directory',value:'tests'});
    if (!tests) return;
    const exe = vscode.workspace.getConfiguration('revisionLens', folder.uri).get('executable');
    await fs.mkdir(storage.fsPath,{recursive:true});
    const dir = await fs.mkdtemp(path.join(storage.fsPath,'comparison-'));
    const html = path.join(dir,'index.html');
    const json = path.join(dir,'report.json');
    const args = ['--base='+base,'--'+runner+'='+tests,'--timeout','120','--html',html,'--output',json];
    await vscode.window.withProgress({
      location:vscode.ProgressLocation.Notification,
      title:'Revision Lens: running '+runner+' from '+base+' to HEAD'
    }, () => new Promise((resolve,reject) => {
      execFile(exe,args,{cwd:folder.uri.fsPath,windowsHide:true,maxBuffer:32*1024*1024},(err,stdout,stderr)=>{
        if (err && ![2,3,4].includes(err.code)) reject(new Error(stderr || err.message));
        else fs.access(html).then(resolve,()=>reject(new Error(stderr || 'No report generated.')));
      });
    }));
    await context.workspaceState.update('lastReport',html);
    if (!options?.background) await open();
    return json;
  }

  for (const [id, handler] of Object.entries({compare, open})) {
    context.subscriptions.push(vscode.commands.registerCommand('revisionLens.'+id, async options=>{
      try { return await handler(options); }
      catch (error) { vscode.window.showErrorMessage(error.message); throw error; }
    }));
  }
}
module.exports = {activate};
