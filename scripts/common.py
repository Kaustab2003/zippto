import duckdb, re, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def connect():
    os.chdir(ROOT)
    con = duckdb.connect()
    con.execute((ROOT/'sql/01_clean.sql').read_text())
    return con

def blocks(path):
    """Split a .sql file into {label: (comment, query)} on the leading '-- ' comment of each statement."""
    out = {}
    for stmt in re.split(r';\s*\n', path.read_text()):
        lines = stmt.strip().splitlines()
        if not lines: continue
        title = lines[0].lstrip('- ').strip()
        out[title.split(':')[0]] = (title, '\n'.join(l for l in lines if not l.startswith('--')))
    return out
