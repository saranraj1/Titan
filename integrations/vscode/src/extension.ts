import * as vscode from 'vscode';
import * as cp from 'child_process';
import * as path from 'path';

interface TitanReport {
    source?: string;
    risk?: string;
    changed_files?: any[];
    affected_files?: any[];
    targets?: any[];
    warnings?: string[];
    evidence?: string[];
}

export function activate(context: vscode.ExtensionContext) {
    const statusProvider = new TitanStatusTreeProvider();
    const targetsProvider = new TitanTargetsTreeProvider();
    const impactProvider = new TitanImpactTreeProvider();

    vscode.window.registerTreeDataProvider('titan-status-view', statusProvider);
    vscode.window.registerTreeDataProvider('titan-targets-view', targetsProvider);
    vscode.window.registerTreeDataProvider('titan-impact-view', impactProvider);

    const refreshCmd = vscode.commands.registerCommand('titan.refresh', () => {
        statusProvider.refresh();
        targetsProvider.refresh();
        impactProvider.refresh();
        vscode.window.showInformationMessage('TITAN index & views refreshed.');
    });

    const analyzeCmd = vscode.commands.registerCommand('titan.analyzeChanges', async () => {
        const root = getWorkspaceRoot();
        if (!root) { return; }
        try {
            const data = await runTitanCli(root, ['diff']);
            statusProvider.updateData(data);
            vscode.window.showInformationMessage(`TITAN Diff: Risk level ${data.risk || 'LOW'}`);
        } catch (err: any) {
            vscode.window.showErrorMessage(`TITAN Error: ${err.message}`);
        }
    });

    const validateCmd = vscode.commands.registerCommand('titan.validateChanges', async () => {
        const root = getWorkspaceRoot();
        if (!root) { return; }
        try {
            const data = await runTitanCli(root, ['validate']);
            targetsProvider.updateData(data);
            vscode.window.showInformationMessage(`TITAN Validation: ${data.targets?.length || 0} targets recommended.`);
        } catch (err: any) {
            vscode.window.showErrorMessage(`TITAN Error: ${err.message}`);
        }
    });

    const explainCmd = vscode.commands.registerCommand('titan.explainSymbol', async (uri?: vscode.Uri) => {
        const root = getWorkspaceRoot();
        if (!root) { return; }
        const filePath = uri ? vscode.workspace.asRelativePath(uri) : getActiveRelativeFilePath();
        if (!filePath) {
            vscode.window.showWarningMessage('Please select or open a file to explain.');
            return;
        }
        try {
            const data = await runTitanCli(root, ['explain', filePath]);
            const role = data.role || 'Unknown';
            const deps = (data.dependencies || []).length;
            vscode.window.showInformationMessage(`TITAN Explain (${filePath}): ${role} (${deps} dependencies)`);
        } catch (err: any) {
            vscode.window.showErrorMessage(`TITAN Error: ${err.message}`);
        }
    });

    const impactCmd = vscode.commands.registerCommand('titan.showImpact', async (uri?: vscode.Uri) => {
        const root = getWorkspaceRoot();
        if (!root) { return; }
        const filePath = uri ? vscode.workspace.asRelativePath(uri) : getActiveRelativeFilePath();
        if (!filePath) {
            vscode.window.showWarningMessage('Please select or open a file to check impact.');
            return;
        }
        try {
            const data = await runTitanCli(root, ['impact', filePath, '--why']);
            impactProvider.updateData(filePath, data);
            vscode.window.showInformationMessage(`TITAN Impact (${filePath}): ${data.total || 0} affected items.`);
        } catch (err: any) {
            vscode.window.showErrorMessage(`TITAN Error: ${err.message}`);
        }
    });

    const openFileCmd = vscode.commands.registerCommand('titan.openFile', (filePath: string, line?: number) => {
        const root = getWorkspaceRoot();
        if (!root) { return; }
        const absPath = path.isAbsolute(filePath) ? filePath : path.join(root, filePath);
        vscode.workspace.openTextDocument(absPath).then(doc => {
            vscode.window.showTextDocument(doc).then(editor => {
                if (line !== undefined && line > 0) {
                    const pos = new vscode.Position(line - 1, 0);
                    editor.selection = new vscode.Selection(pos, pos);
                    editor.revealRange(new vscode.Range(pos, pos));
                }
            });
        }, err => {
            vscode.window.showErrorMessage(`Could not open file ${filePath}: ${err.message}`);
        });
    });

    context.subscriptions.push(refreshCmd, analyzeCmd, validateCmd, explainCmd, impactCmd, openFileCmd);
}

export function deactivate() {}

function getWorkspaceRoot(): string | undefined {
    const folders = vscode.workspace.workspaceFolders;
    if (!folders || folders.length === 0) {
        vscode.window.showWarningMessage('No workspace folder open.');
        return undefined;
    }
    return folders[0].uri.fsPath;
}

function getActiveRelativeFilePath(): string | undefined {
    const editor = vscode.window.activeTextEditor;
    if (!editor) { return undefined; }
    return vscode.workspace.asRelativePath(editor.document.uri);
}

function runTitanCli(repoPath: string, args: string[]): Promise<any> {
    return new Promise((resolve, reject) => {
        const config = vscode.workspace.getConfiguration('titan');
        const pythonPath = config.get<string>('pythonPath') || 'python';
        const fullArgs = ['-m', 'titan.cli', '--repo', repoPath, '--json', ...args];

        cp.execFile(pythonPath, fullArgs, { cwd: repoPath }, (error, stdout, stderr) => {
            if (stdout && stdout.trim()) {
                try {
                    const parsed = JSON.parse(stdout);
                    resolve(parsed);
                    return;
                } catch (e: any) {
                    // Fall through to error handling if stdout is not valid JSON
                }
            }
            if (error) {
                if (stderr && stderr.includes('No TITAN index')) {
                    reject(new Error('TITAN index missing. Please run "titan index" in your repository.'));
                } else {
                    reject(new Error(stderr.trim() || error.message));
                }
                return;
            }
            reject(new Error('No output returned from TITAN CLI'));
        });
    });
}

class TitanStatusTreeProvider implements vscode.TreeDataProvider<TitanTreeItem> {
    private _onDidChangeTreeData: vscode.EventEmitter<TitanTreeItem | undefined | void> = new vscode.EventEmitter<TitanTreeItem | undefined | void>();
    readonly onDidChangeTreeData: vscode.Event<TitanTreeItem | undefined | void> = this._onDidChangeTreeData.event;
    private data: any = null;

    refresh(): void {
        this._onDidChangeTreeData.fire();
    }

    updateData(data: any): void {
        this.data = data;
        this.refresh();
    }

    getTreeItem(element: TitanTreeItem): vscode.TreeItem {
        return element;
    }

    getChildren(element?: TitanTreeItem): Thenable<TitanTreeItem[]> {
        if (!this.data) {
            return Promise.resolve([new TitanTreeItem('Click "TITAN: Analyze Changes" to inspect risk', vscode.TreeItemCollapsibleState.None)]);
        }
        if (!element) {
            const risk = this.data.risk || 'LOW';
            const changed = (this.data.changed_files || []).length;
            const affected = (this.data.impacted_files || []).length;
            const items = [
                new TitanTreeItem(`Risk Level: ${risk}`, vscode.TreeItemCollapsibleState.None),
                new TitanTreeItem(`Changed Files (${changed})`, vscode.TreeItemCollapsibleState.Collapsed),
                new TitanTreeItem(`Affected Dependents (${affected})`, vscode.TreeItemCollapsibleState.Collapsed),
            ];
            return Promise.resolve(items);
        }
        return Promise.resolve([]);
    }
}

class TitanTargetsTreeProvider implements vscode.TreeDataProvider<TitanTreeItem> {
    private _onDidChangeTreeData: vscode.EventEmitter<TitanTreeItem | undefined | void> = new vscode.EventEmitter<TitanTreeItem | undefined | void>();
    readonly onDidChangeTreeData: vscode.Event<TitanTreeItem | undefined | void> = this._onDidChangeTreeData.event;
    private data: any = null;

    refresh(): void {
        this._onDidChangeTreeData.fire();
    }

    updateData(data: any): void {
        this.data = data;
        this.refresh();
    }

    getTreeItem(element: TitanTreeItem): vscode.TreeItem {
        return element;
    }

    getChildren(element?: TitanTreeItem): Thenable<TitanTreeItem[]> {
        if (!this.data || !this.data.targets) {
            return Promise.resolve([new TitanTreeItem('Click "TITAN: Validate Changes" for recommendations', vscode.TreeItemCollapsibleState.None)]);
        }
        const items = this.data.targets.map((t: any) => {
            const item = new TitanTreeItem(`[${t.priority}] ${t.path} - ${t.reason}`, vscode.TreeItemCollapsibleState.None);
            item.command = {
                command: 'titan.openFile',
                title: 'Open File',
                arguments: [t.path]
            };
            return item;
        });
        return Promise.resolve(items);
    }
}

class TitanImpactTreeProvider implements vscode.TreeDataProvider<TitanTreeItem> {
    private _onDidChangeTreeData: vscode.EventEmitter<TitanTreeItem | undefined | void> = new vscode.EventEmitter<TitanTreeItem | undefined | void>();
    readonly onDidChangeTreeData: vscode.Event<TitanTreeItem | undefined | void> = this._onDidChangeTreeData.event;
    private targetPath: string = '';
    private data: any = null;

    refresh(): void {
        this._onDidChangeTreeData.fire();
    }

    updateData(targetPath: string, data: any): void {
        this.targetPath = targetPath;
        this.data = data;
        this.refresh();
    }

    getTreeItem(element: TitanTreeItem): vscode.TreeItem {
        return element;
    }

    getChildren(element?: TitanTreeItem): Thenable<TitanTreeItem[]> {
        if (!this.data) {
            return Promise.resolve([new TitanTreeItem('Right-click a file & select "TITAN: Show Impact"', vscode.TreeItemCollapsibleState.None)]);
        }
        const items = (this.data.results || []).map((r: any) => {
            const item = new TitanTreeItem(`${r.file} (${r.classification || 'DIRECT'})`, vscode.TreeItemCollapsibleState.None);
            item.command = {
                command: 'titan.openFile',
                title: 'Open File',
                arguments: [r.file, r.line]
            };
            return item;
        });
        return Promise.resolve(items);
    }
}

class TitanTreeItem extends vscode.TreeItem {
    constructor(
        public readonly label: string,
        public readonly collapsibleState: vscode.TreeItemCollapsibleState
    ) {
        super(label, collapsibleState);
    }
}
