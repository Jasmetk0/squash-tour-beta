"""Check changed source imports and original regression boundaries before running pytest."""
import ast
import builtins
from collections import Counter
import pathlib
import subprocess
import symtable

def git(*args):
    return subprocess.check_output(('git', *args), text=True)

def used_globals(table):
    for symbol in table.get_symbols():
        if symbol.is_global() and symbol.is_referenced():
            yield symbol.get_name()
    for child in table.get_children():
        yield from used_globals(child)

def stats(src):
    nodes = list(ast.walk(ast.parse(src)))
    names = {node.name for node in nodes if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}
    return names, sum(isinstance(node, ast.Assert) for node in nodes)

base = "f941f9f7b51c7380e3704963b03c2ef74743a2b3"
errors = []
for name in git('diff','--name-only',base,'HEAD','--','src','tests').splitlines():
    if not name.endswith('.py'):
        continue
    src = pathlib.Path(name).read_text()
    compile(src, name, 'exec')
    table = symtable.symtable(src, name, 'exec')
    missing = set(used_globals(table)) - set(table.get_identifiers()) - set(vars(builtins))
    if missing:
        errors.append((name, sorted(missing)))
    if name.startswith('tests/'):
        original = stats(git("show",base+":"+name))
        changed = stats(src)
        print("TEST_BOUNDARY", name, len(changed[0]), changed[1])
        if original != changed:
            errors.append((name, original, changed))
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.FunctionDef):
            continue
        length = node.end_lineno-node.lineno+1
        score = 1+sum(
            (len(n.values)-1 if isinstance(n,ast.BoolOp) else 1)
            for n in ast.walk(node)
            if isinstance(n,(ast.If,ast.For,ast.While,ast.BoolOp,ast.IfExp,ast.ExceptHandler))
        )
        if score>9 or length>65:
            print("REVIEW", name, node.name, length, score)
if errors:
    raise ValueError(errors)
print("CONTRACTS_KEPT",base)
