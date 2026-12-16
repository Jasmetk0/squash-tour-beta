// Parse actual source text, including JSX, without evaluating a page or calling its API.
import ts from 'typescript'

export function viewerSource(name: string, source: string): ts.SourceFile {
  const file = ts.createSourceFile(name, source, ts.ScriptTarget.Latest, true)
  if (file.fileName !== name) throw new Error('Non-canonical Viewer source path ' + name)
  // TypeScript exposes parseDiagnostics on a parsed SourceFile at runtime.
  // Reject an unavailable diagnostic list as well as a partial syntax tree.
  const { parseDiagnostics } = file as ts.SourceFile & { parseDiagnostics?: readonly ts.Diagnostic[] }
  if (parseDiagnostics?.length !== 0) throw new Error(`${name} must parse completely`)
  return file
}

export function nodes<T extends ts.Node>(root: ts.Node, matches: (node: ts.Node) => node is T): T[] {
  const found: T[] = []
  function visit(node: ts.Node) {
    if (matches(node)) found.push(node)
    ts.forEachChild(node, visit)
  }
  visit(root)
  return found
}

export function code(node: ts.Node): string {
  return node.getText().replace(/\s+/g, ' ').trim()
}

export function withoutRanges(source: string, ranges: readonly ts.TextRange[]): string {
  return [...ranges].sort((a, b) => b.pos - a.pos)
    .reduce((text, { pos, end }) => text.slice(0, pos) + ' ' + text.slice(end), source)
}
