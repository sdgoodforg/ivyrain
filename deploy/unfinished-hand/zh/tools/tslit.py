"""A reader for the TypeScript object literals the web client keeps its text in.

`export const x = { ... }` and `export const x: T[] = [ ... ]`: nested objects, arrays, strings in
either quote, template literals without expressions, numbers, booleans and null. Comments are
skipped, and so is `as <type>` after a value.
"""
BS = chr(92)
_ESCAPES = {'n': chr(10), 't': chr(9), 'r': chr(13), 'b': chr(8), 'f': chr(12), 'v': chr(11), '0': chr(0)}


def _ws(s, i):
    n = len(s)
    while i < n:
        if s[i] in ' \t\r\n':
            i += 1
        elif s.startswith('//', i):
            j = s.find(chr(10), i)
            i = n if j < 0 else j + 1
        elif s.startswith('/*', i):
            j = s.find('*/', i)
            i = n if j < 0 else j + 2
        else:
            break
    return i


def _string(s, i):
    quote = s[i]
    i += 1
    out = []
    n = len(s)
    while i < n and s[i] != quote:
        c = s[i]
        if c == BS and i + 1 < n:
            d = s[i + 1]
            if d in _ESCAPES:
                out.append(_ESCAPES[d])
                i += 2
            elif d == 'u' and i + 5 < n and s[i + 2] != '{':
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
            elif d == 'u' and i + 2 < n and s[i + 2] == '{':
                j = s.index('}', i)
                out.append(chr(int(s[i + 3:j], 16)))
                i = j + 1
            elif d == 'x' and i + 3 < n:
                out.append(chr(int(s[i + 2:i + 4], 16)))
                i += 4
            elif d == chr(10):
                i += 2
            else:
                out.append(d)
                i += 2
        else:
            out.append(c)
            i += 1
    return ''.join(out), i + 1


def _key(s, i):
    i = _ws(s, i)
    if s[i] in ('"', "'"):
        return _string(s, i)
    j = i
    while s[j] not in ':,{}[]' and s[j] not in ' \t\r\n':
        j += 1
    return s[i:j], j


def _skip_as(s, i):
    """Past `as <type>` when one follows a value; its commas and braces are not separators."""
    i = _ws(s, i)
    if not s.startswith('as', i) or (s[i + 2] not in ' \t\r\n<'):
        return i
    i += 2
    depth = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c in '<({[':
            depth += 1
        elif c in '>)}]':
            if depth == 0:
                break
            depth -= 1
        elif depth == 0 and c == ',':
            break
        i += 1
    return i


def _value(s, i):
    i = _ws(s, i)
    n = len(s)
    c = s[i]
    if c in ('"', "'"):
        return _string(s, i)
    if c == '`':
        end = s.index('`', i + 1)
        return s[i + 1:end], end + 1
    if c == '{':
        obj = {}
        i = _ws(s, i + 1)
        while s[i] != '}':
            key, i = _key(s, i)
            i = _ws(s, i)
            value, i = _value(s, i + 1 if s[i] == ':' else i)
            obj[key] = value
            i = _skip_as(s, i)
            i = _ws(s, i)
            if s[i] == ',':
                i = _ws(s, i + 1)
        return obj, i + 1
    if c == '[':
        arr = []
        i = _ws(s, i + 1)
        while s[i] != ']':
            value, i = _value(s, i)
            arr.append(value)
            i = _skip_as(s, i)
            i = _ws(s, i)
            if s[i] == ',':
                i = _ws(s, i + 1)
        return arr, i + 1
    j = i
    while j < n and s[j] not in ',}]' and s[j] not in ' \t\r\n':
        j += 1
    word = s[i:j]
    if word in ('true', 'false'):
        return word == 'true', j
    if word in ('null', 'undefined'):
        return None, j
    try:
        return (float(word) if '.' in word or 'e' in word else int(word)), j
    except ValueError:
        return word, j


def _start(source, name, opener):
    i = 0
    while True:
        i = source.find('export const ', i)
        if i < 0:
            raise ValueError('no exported ' + opener + ' literal found')
        j = i + len('export const ')
        k = j
        while source[k] not in ' =:':
            k += 1
        if name is None or source[j:k].strip() == name:
            eq = source.index('=', k)
            return source.index(opener, _ws(source, eq + 1))
        i = k


def object_of(source, name=None):
    """The object of `export const <name> = {` in `source` (`name` None: the first one)."""
    value, _ = _value(source, _start(source, name, '{'))
    return value


def array_of(source, name=None):
    """The array of `export const <name>[: T[]] = [` in `source` (`name` None: the first one)."""
    value, _ = _value(source, _start(source, name, '['))
    return value


def flatten(value, prefix=''):
    """`(path, leaf)` for every string in `value`; nested objects and arrays are walked."""
    out = []
    if isinstance(value, dict):
        for k, v in value.items():
            out.extend(flatten(v, prefix + k))
    elif isinstance(value, list):
        for n, v in enumerate(value):
            out.extend(flatten(v, prefix + '[' + str(n) + ']'))
    elif isinstance(value, str):
        out.append((prefix, value))
    return out
