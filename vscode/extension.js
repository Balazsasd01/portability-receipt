const vscode = require('vscode');
const path = require('node:path');
const fs = require('node:fs/promises');
const { execFile } = require('node:child_process');

const execute = require('node:util').promisify(execFile);

function activate(context) {
  const storage = context.storageUri;
  async function open() {
    const file = context.workspaceState.get('lastReport');
    if (!file) throw new Error('Compare revisions in this workspace first.');
    await fs.access(file);
    return vscode.env.openExternal(vscode.Uri.file(file));
  }

  async function diff() {
    const target = context.workspaceState.get('lastBoundary');
    if (!vscode.workspace.isTrusted || !target) {
      throw new Error('Locate a regression or fix in a trusted folder first.');
    }
    const folder = vscode.workspace.workspaceFolders?.find(f=>f.uri.fsPath===target.repo);
    if (!folder || ![target.before,target.after].every(id=>/^(?:[0-9a-f]{40}|[0-9a-f]{64})$/.test(id))) {
      throw new Error('The saved comparison is not valid for this workspace.');
    }
    const {stdout} = await execute('git',[
      'diff','--no-ext-diff','--no-textconv','--no-color',target.before,target.after,'--'
    ], {cwd:folder.uri.fsPath,windowsHide:true,maxBuffer:16*1024*1024});
    const document = await vscode.workspace.openTextDocument({language:'diff',content:stdout});
    await vscode.window.showTextDocument(document,{preview:true});
  }

  async function trace(options = {}) {
    if (!vscode.workspace.isTrusted) throw new Error('Open a trusted Git workspace first.');
    const selection = options.direction ?? (await vscode.window.showQuickPick([
      {label:'Find regression',description:'Passing to failing',value:'regression'},
      {label:'Find fix',description:'Failing to passing',value:'fix'}
    ],{title:'Run tests on trusted intermediate commits'}))?.value;
    if (!['regression','fix'].includes(selection)) return;
    const head = options.head ?? await vscode.window.showInputBox({prompt:'Last Git revision',value:'HEAD'});
    if (!head) return;
    const pattern = options.pattern ?? await vscode.window.showInputBox({prompt:'Test file pattern',value:'test*.py'});
    if (!pattern) return;
    return compare(options,{direction:selection,head,pattern});
  }

  async function compare(options, search) {
    const folders = vscode.workspace.workspaceFolders;
    if (!storage || !folders || !vscode.workspace.isTrusted) {
      throw new Error('Open a trusted Git workspace first.');
    }
    const folder = folders.length === 1 ? folders[0] : await vscode.window.showWorkspaceFolderPick();
    if (!folder) return;
    const runner = options?.runner ?? await vscode.window.showQuickPick(['pytest','unittest'], {title:'Test runner'});
    if (!['pytest','unittest'].includes(runner)) return;
    const base = options?.base ?? await vscode.window.showInputBox({prompt:'Base Git revision', value:search?search.head+'~10':'HEAD~1'});
    if (!base) return;
    const tests = options?.tests ?? await vscode.window.showInputBox({prompt:'Committed test directory',value:'tests'});
    if (!tests) return;
    let suite;
    if (search) {
      suite = options.suite ?? await vscode.window.showInputBox({
        prompt:'Revision containing the tests to run on every commit',
        value:search.direction==='fix'?search.head:base
      });
      if (!suite) return;
    }
    const exe = vscode.workspace.getConfiguration('revisionLens', folder.uri).get('executable');
    await fs.mkdir(storage.fsPath,{recursive:true});
    const dir = await fs.mkdtemp(path.join(storage.fsPath,'comparison-'));
    const html = path.join(dir,'index.html');
    const json = path.join(dir,'report.json');
    const args = ['--base='+base,'--'+runner+'='+tests,'--timeout','120','--html',html,'--output',json];
    if (search) {
      args.push('--head='+search.head,'--suite-ref='+suite,'--pattern='+search.pattern,
        search.direction==='fix'?'--bisect-fix':'--bisect');
    }
    if (search) await context.workspaceState.update('lastBoundary',undefined);
    await vscode.window.withProgress({
      location:vscode.ProgressLocation.Notification,
      title:'Revision Lens: running '+runner+' from '+base+' to '+(search?.head ?? 'HEAD')
    }, () => new Promise((resolve,reject) => {
      execFile(exe,args,{cwd:folder.uri.fsPath,windowsHide:true,maxBuffer:32*1024*1024},(err,stdout,stderr)=>{
        if (err && ![2,3,4].includes(err.code)) reject(new Error(stderr || err.message));
        else fs.access(html).then(resolve,()=>reject(new Error(stderr || 'No report generated.')));
      });
    }));
    await context.workspaceState.update('lastReport',html);
    if (search) {
      const result = JSON.parse(await fs.readFile(json,'utf8'));
      const boundary = result.bisect;
      const after = boundary?.first_fixed ?? boundary?.first_bad;
      const before = boundary?.last_failing ?? boundary?.last_good;
      await context.workspaceState.update('lastBoundary',after && before
        ? {repo:folder.uri.fsPath,before,after} : undefined);
      if (!options?.background && after) {
        const action = await vscode.window.showInformationMessage(
          'Located '+search.direction+' at '+after.slice(0,12),'Show diff','Open report');
        if (action==='Show diff') await diff();
        if (action==='Open report') await open();
        return json;
      }
    }
    if (!options?.background) await open();
    return json;
  }

  for (const [id, handler] of Object.entries({compare, open, trace, diff})) {
    context.subscriptions.push(vscode.commands.registerCommand('revisionLens.'+id, async options=>{
      try { return await handler(options); }
      catch (error) { vscode.window.showErrorMessage(error.message); throw error; }
    }));
  }
}
module.exports = {activate};
