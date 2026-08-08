// TITAN VS Code Extension - Transpiled CommonJS Bundle (TITAN 1.0.0)
const vscode = require('vscode');
const cp = require('child_process');
const path = require('path');

function activate(context) {
    const statusProvider = new TitanStatusTreeProvider();
    const targetsProvider = new TitanTargetsTreeProvider();
    const impactProvider = new TitanImpactTreeProvider();

    vscode.window.registerTreeDataProvider('titan-status-view', statusProvider);
    vscode.window.registerTreeDataProvider('titan-targets-view', targetsProvider);
    vscode.window.registerTreeDataProvider('titan-impact-view', impactProvider);

    context.subscriptions.push(
        vscode.commands.registerCommand('titan.refresh', () => {
            statusProvider.refresh();
            targetsProvider.refresh();
            impactProvider.refresh();
            vscode.window.showInformationMessage('TITAN index & views refreshed.');
        }),
        vscode.commands.registerCommand('titan.analyzeChanges', async () => {
            const root = getWorkspaceRoot();
            if (!root) return;
            try {
                const data = await runTitanCli(root, ['diff']);
                statusProvider.updateData(data);
                vscode.window.showInformationMessage(`TITAN Diff: Risk level ${data.risk || 'LOW'}`);
            } catch (err) {
                vscode.window.showErrorMessage(`TITAN Error: ${err.message}`);
            }
        }),
        vscode.commands.registerCommand('titan.validateChanges', async () => {
            const root = getWorkspaceRoot();
            if (!root) return;
            try {
                const data = await runTitanCli(root, ['validate']);
                targetsProvider.updateData(data);
                vscode.window.showInformationMessage(`TITAN Validation: ${data.targets?.length || 0} targets recommended.`);
            } catch (err) {
                vscode.window.showErrorMessage(`TITAN Error: ${err.message}`);
            }
        }),
        vscode.commands.registerCommand('titan.explainSymbol', async (uri) => {
            const root = getWorkspaceRoot();
            if (!root) return;
            const filePath = uri ? vscode.workspace.asRelativePath(uri) : getActiveRelativeFilePath();
            if (!filePath) return;
            try {
                const data = await runTitanCli(root, ['explain', filePath]);
                vscode.window.showInformationMessage(`TITAN Explain (${filePath}): ${data.role || 'Unknown'}`);
            } catch (err) {
                vscode.window.showErrorMessage(`TITAN Error: ${err.message}`);
            }
        }),
        vscode.commands.registerCommand('titan.showImpact', async (uri) => {
            const root = getWorkspaceRoot();
            if (!root) return;
            const filePath = uri ? vscode.workspace.asRelativePath(uri) : getActiveRelativeFilePath();
            if (!filePath) return;
            try {
                const data = await runTitanCli(root, ['impact', filePath, '--why']);
                impactProvider.updateData(filePath, data);
                vscode.window.showInformationMessage(`TITAN Impact (${filePath}): ${data.total || 0} affected items.`);
            } catch (err) {
                vscode.window.showErrorMessage(`TITAN Error: ${err.message}`);
            }
        })
    );
}

function deactivate() {}

function getWorkspaceRoot() {
    const folders = vscode.workspace.workspaceFolders;
    return (folders && folders.length > 0) ? folders[0].uri.fsPath : undefined;
}

function getActiveRelativeFilePath() {
    const editor = vscode.window.activeTextEditor;
    return editor ? vscode.workspace.asRelativePath(editor.document.uri) : undefined;
}

function runTitanCli(repoPath, args) {
    return new Promise((resolve, reject) => {
        const config = vscode.workspace.getConfiguration('titan');
        const pythonPath = config.get('pythonPath') || 'python';
        const fullArgs = ['-m', 'titan.cli', '--repo', repoPath, '--json', ...args];

        cp.execFile(pythonPath, fullArgs, { cwd: repoPath }, (error, stdout, stderr) => {
            if (stdout && stdout.trim()) {
                try {
                    resolve(JSON.parse(stdout));
                    return;
                } catch (e) {}
            }
            if (error) {
                reject(new Error(stderr.trim() || error.message));
                return;
            }
            reject(new Error('No output returned from TITAN CLI'));
        });
    });
}

class TitanStatusTreeProvider {
    constructor() { this._emitter = new vscode.EventEmitter(); this.onDidChangeTreeData = this._emitter.event; this.data = null; }
    refresh() { this._emitter.fire(); }
    updateData(d) { this.data = d; this.refresh(); }
    getTreeItem(e) { return e; }
    getChildren(e) {
        if (!this.data) return Promise.resolve([new vscode.TreeItem('Click "TITAN: Analyze Changes"')]);
        if (!e) {
            return Promise.resolve([
                new vscode.TreeItem(`Risk Level: ${this.data.risk || 'LOW'}`),
                new vscode.TreeItem(`Changed Files (${(this.data.changed_files || []).length})`),
                new vscode.TreeItem(`Affected Dependents (${(this.data.impacted_files || []).length})`)
            ]);
        }
        return Promise.resolve([]);
    }
}

class TitanTargetsTreeProvider {
    constructor() { this._emitter = new vscode.EventEmitter(); this.onDidChangeTreeData = this._emitter.event; this.data = null; }
    refresh() { this._emitter.fire(); }
    updateData(d) { this.data = d; this.refresh(); }
    getTreeItem(e) { return e; }
    getChildren(e) {
        if (!this.data || !this.data.targets) return Promise.resolve([new vscode.TreeItem('Click "TITAN: Validate Changes"')]);
        return Promise.resolve(this.data.targets.map(t => new vscode.TreeItem(`[${t.priority}] ${t.path} - ${t.reason}`)));
    }
}

class TitanImpactTreeProvider {
    constructor() { this._emitter = new vscode.EventEmitter(); this.onDidChangeTreeData = this._emitter.event; this.data = null; }
    refresh() { this._emitter.fire(); }
    updateData(path, d) { this.targetPath = path; this.data = d; this.refresh(); }
    getTreeItem(e) { return e; }
    getChildren(e) {
        if (!this.data) return Promise.resolve([new vscode.TreeItem('Right-click file -> "TITAN: Show Impact"')]);
        return Promise.resolve((this.data.results || []).map(r => new vscode.TreeItem(`${r.file} (${r.classification || 'DIRECT'})`)));
    }
}

module.exports = { activate, deactivate };
