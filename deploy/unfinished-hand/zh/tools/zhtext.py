"""Helpers of the Chinese build (apply.py, site_zh.py): reading the translations, and editing a source file in
a way that stops the build when the line it means to change is no longer there."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path('apps/web/src')
I18N = SRC / 'shared/i18n'
NL = chr(10)


def load(name):
    """zh/<name>: a flat map of key to Chinese; empty when the file is not there yet."""
    path = HERE.parent / name
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def read(path):
    return path.read_text(encoding='utf-8')


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def swap(path, old, new):
    """Replaces the one place `old` is in the file; stops the build when it is not there exactly once."""
    text = read(path)
    if text.count(old) != 1:
        raise SystemExit('zh: %s: expected exactly one %r, found %d' % (path, old[:70], text.count(old)))
    write(path, text.replace(old, new))


def after(path, anchor, text):
    """Puts `text` on its own line(s) after the one line holding `anchor`."""
    lines = read(path).split(NL)
    hits = [n for n, line in enumerate(lines) if anchor in line]
    if len(hits) != 1:
        raise SystemExit('zh: %s: expected exactly one line with %r, found %d' % (path, anchor[:70], len(hits)))
    lines[hits[0] + 1:hits[0] + 1] = text.split(NL)
    write(path, NL.join(lines))


def quoted(value):
    return json.dumps(value, ensure_ascii=False)


def literal(value, depth=0):
    """`value` as a TypeScript object literal, one key a line."""
    pad, inner = '  ' * depth, '  ' * (depth + 1)
    if isinstance(value, dict):
        if not value:
            return '{}'
        rows = [(k if k.isidentifier() else quoted(k), literal(v, depth + 1)) for k, v in value.items()]
        return '{' + NL + ''.join('%s%s: %s,%s' % (inner, k, v, NL) for k, v in rows) + pad + '}'
    if isinstance(value, list):
        if not value:
            return '[]'
        return '[' + NL + ''.join('%s%s,%s' % (inner, literal(v, depth + 1), NL) for v in value) + pad + ']'
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    return quoted(value)


def overlay(value, zh, prefix=''):
    """`value` with every string leaf replaced by zh[prefix + its path] when there is one."""
    if isinstance(value, dict):
        return {k: overlay(v, zh, prefix + k) for k, v in value.items()}
    if isinstance(value, list):
        return [overlay(v, zh, prefix + '[%d]' % n) for n, v in enumerate(value)]
    if isinstance(value, str) and zh.get(prefix):
        return zh[prefix]
    return value


def tslit():
    """tslit.py, the reader for the TypeScript literals the site keeps its text in."""
    ns = {}
    exec(compile(read(HERE / 'tslit.py'), 'tslit.py', 'exec'), ns)
    return ns


def content(content_dir):
    """The content tools learn the language: `zh` joins the translated ones and gets its text file (empty until
    zh/content.json has lines, which content_gen reads as English everywhere)."""
    # The builder stage copies apps/rust-api into its workdir; the web stage copies the whole repository.
    found = (p for p in ('apps/rust-api/crates/bins/content_gen/src/text.rs', 'crates/bins/content_gen/src/text.rs') if Path(p).is_file())
    path = next(found, None)
    if path is None:
        raise SystemExit('zh: content_gen/src/text.rs was not found')
    swap(Path(path), 'pub const LANGS: &[&str] = &["vi"];', 'pub const LANGS: &[&str] = &["vi", "zh"];')
    write(Path(content_dir) / 'text/zh.json', json.dumps(load('content.json'), ensure_ascii=False, indent=1) + NL)
