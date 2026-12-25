"use strict";

const vscode = require("vscode");
const { suggest, plotSignature } = require("./members");

const kinds = {
    class: vscode.CompletionItemKind.Class,
    module: vscode.CompletionItemKind.Module,
    method: vscode.CompletionItemKind.Method,
    property: vscode.CompletionItemKind.Property,
};

function previousCells(document) {
    if (document.uri.scheme !== "vscode-notebook-cell") return [];
    for (const notebook of vscode.workspace.notebookDocuments) {
        const cells = notebook.getCells();
        const index = cells.findIndex(cell => cell.document === document);
        if (index >= 0) {
            return cells.slice(0, index)
                .filter(cell => cell.document.languageId === "python")
                .map(cell => cell.document.getText());
        }
    }
    return [];
}

function choices(document, position) {
    const line = document.lineAt(position.line).text;
    const head = line.slice(0, position.character);
    if (!/\.[\p{ID_Continue}]*$/u.test(head)) return;
    const before = document.getText(new vscode.Range(new vscode.Position(0, 0), position));
    const result = suggest(before, previousCells(document));
    if (!result) return;

    const start = position.translate(0, -result.prefix.length);
    const suffix = line.slice(position.character).match(/^[\p{ID_Continue}]*/u)[0];
    const range = new vscode.Range(start, position.translate(0, suffix.length));
    return { ...result, range };
}

function provideCompletionItems(document, position) {
    const result = choices(document, position);
    if (!result) return;
    const items = result.items.map(({ name, label, title, group, kind, returns, description, example, guidance }, index) => {
        const item = new vscode.CompletionItem(
            { label, detail: "  " + title, description: group }, kinds[kind]
        );
        item.range = result.range;
        // 显示完整路径，但只替换最后一个点后的内容。
        item.insertText = name;
        item.filterText = title.includes(result.prefix) && result.prefix
            ? result.prefix : name + " " + title;
        item.sortText = "!portalyze-" + String(index).padStart(3, "0");
        item.detail = kind === "module" ? title : title + "  →  " + returns;
        item.documentation = new vscode.MarkdownString()
            .appendText(description)
            .appendCodeblock(example, "python")
            .appendText(guidance);
        return item;
    });
    // 中文和英文都按当前输入重新筛选，说明、示例不参与插入。
    return new vscode.CompletionList(items, true);
}

// 系统建议框可能混入 Pylance 等扩展的结果。命令面板提供独立的同一份候选。
async function pickMember() {
    const editor = vscode.window.activeTextEditor;
    if (!editor || !editor.selection.isEmpty || editor.selections.length !== 1) return;
    const { document, selection } = editor;
    const version = document.version;
    const result = choices(document, selection.active);
    if (!result?.items.length) {
        vscode.window.setStatusBarMessage("Portalyze 没有找到匹配的成员，请在对象的点号后使用。", 4000);
        return;
    }
    const options = [];
    let group;
    for (const item of result.items) {
        if (item.group !== group) {
            group = item.group;
            options.push({ label: group, kind: vscode.QuickPickItemKind.Separator });
        }
        options.push({
            label: item.label, description: item.title, name: item.name,
            detail: item.guidance.split("\n")[0],
        });
    }
    const chosen = await vscode.window.showQuickPick(options, {
        title: "Portalyze · 选择下一个名称",
        matchOnDescription: true,
    });
    if (!chosen || editor !== vscode.window.activeTextEditor ||
        version !== document.version || !selection.isEqual(editor.selection)) return;
    await editor.edit(edit => edit.replace(result.range, chosen.name));
}

function provideSignatureHelp(document, position) {
    const before = document.getText(new vscode.Range(new vscode.Position(0, 0), position));
    if (!before.includes(".plot")) return;
    const result = plotSignature(before, previousCells(document));
    if (!result) return;
    const help = new vscode.SignatureHelp();
    help.signatures = result.signatures.map(({ label, documentation, parameters }) => {
        const info = new vscode.SignatureInformation(label, documentation);
        info.parameters = parameters.map(key => new vscode.ParameterInformation(key));
        return info;
    });
    help.activeSignature = result.activeSignature;
    help.activeParameter = result.activeParameter;
    return help;
}

function activate(context) {
    if (require("./catalog.json").Portfolio.plot.callResult === "Figure") {
        context.subscriptions.push(vscode.languages.registerSignatureHelpProvider(
            { language: "python" }, { provideSignatureHelp }, "(", ",", "="
        ));
    }
    context.subscriptions.push(
        vscode.commands.registerCommand("portalyze.pickMember", pickMember),
        vscode.languages.registerCompletionItemProvider(
            { language: "python" }, { provideCompletionItems }, "."
        )
    );
}

module.exports = { activate };
