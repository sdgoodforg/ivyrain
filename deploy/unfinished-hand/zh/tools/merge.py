"""One batch of Chinese for a text layer, checked and merged into zh/<layer>.json on GitHub.

A throw-away script fetches this file, runs it, and calls:
  show(pat, layer, start, count)                    the lines to translate, numbered
  run(pat, layer, first, last, values, at=None)     check `values` and add them to the layer
  put(pat, layer, table)                            check `{key: Chinese}` and add it to the layer
`layer` is 'ui', 'site', 'story' or 'content'. A line keeps the {slots} of its English; a plural
line is a dict with an `other`. Keys come from upstream, so nothing here can misspell one.
"""
import base64
import json
import urllib.error
import urllib.request

UPSTREAM = 'https://api.github.com/repos/dongnguyenvie/the-unfinished-hand-online'
MINE = 'https://api.github.com/repos/sdgoodforg/ivyrain'
ZH = 'deploy/unfinished-hand/zh/'
NL = chr(10)


def _api(pat, base, path, raw=False, body=None):
    headers = {'Authorization': 'Bearer ' + pat, 'User-Agent': 'ivyrain-zh', 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'}
    if raw:
        headers['Accept'] = 'application/vnd.github.raw'
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), headers=headers, method='GET' if body is None else 'PUT')
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    return data.decode('utf-8') if raw else json.loads(data)


def _lines(layer, pat):
    """(key, english) in the layer's own order; english is a str, or a dict for a plural."""
    ns = {}
    exec(compile(_api(pat, MINE, '/contents/' + ZH + 'tools/tslit.py?ref=main', raw=True), 'tslit.py', 'exec'), ns)
    if layer == 'ui':
        obj = ns['object_of'](_api(pat, UPSTREAM, '/contents/apps/web/src/shared/i18n/locales/en.ts?ref=HEAD', raw=True), 'en')
        return list(obj.items())
    if layer == 'site':
        obj = ns['object_of'](_api(pat, UPSTREAM, '/contents/apps/web/src/site/text/en.ts?ref=HEAD', raw=True), 'en')
        return ns['flatten'](obj)
    if layer == 'story':
        chapters = ns['array_of'](_api(pat, UPSTREAM, '/contents/apps/web/src/site/text/story-en.ts?ref=HEAD', raw=True), 'storyEn')
        return [('c%d.%s' % (n, p), v) for n, c in enumerate(chapters) for p, v in ns['flatten'](c)]
    if layer == 'content':
        return list(json.loads(_api(pat, UPSTREAM, '/contents/content/text/en.json?ref=HEAD', raw=True)).items())
    raise ValueError('unknown layer ' + layer)


def _slots(text):
    out = set()
    for piece in text.split('{')[1:]:
        if '}' in piece:
            out.add(piece[:piece.index('}')])
    return out


def _check(english, value):
    if isinstance(english, dict):
        if not isinstance(value, dict) or not isinstance(value.get('other'), str) or not value['other'].strip():
            return 'a plural line: {"other": "..."} expected'
        wanted, got = _slots(english.get('other', '')), _slots(value['other'])
        if wanted != got:
            return 'slots differ: English %s, Chinese %s' % (sorted(wanted), sorted(got))
        return None if set(value) == {'other'} else 'a Chinese plural has only an `other`'
    if not isinstance(value, str) or not value.strip():
        return 'a non-empty string expected'
    if _slots(english) != _slots(value):
        return 'slots differ: English %s, Chinese %s' % (sorted(_slots(english)), sorted(_slots(value)))
    return None


def _done(layer, pat):
    try:
        return json.loads(base64.b64decode(_api(pat, MINE, '/contents/' + ZH + layer + '.json?ref=main')['content']).decode('utf-8'))
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        return {}


def show(pat, layer, start, count):
    """Prints lines `start`.. of the layer that are not translated yet: `n key = english`."""
    lines, done = _lines(layer, pat), _done(layer, pat)
    left = [(n, k, e) for n, (k, e) in enumerate(lines) if k not in done]
    print('%s: %d of %d lines left; showing %d from line %d' % (layer, len(left), len(lines), min(count, len(left) - start), start))
    for n, k, e in left[start:start + count]:
        print('%d %s = %s' % (n, k, json.dumps(e, ensure_ascii=False)))


def _checked(lines, table):
    """What is wrong in each line of `table`, `{key: problem}`; empty when every line is right."""
    english = dict(lines)
    errors = {}
    for key, value in table.items():
        problem = _check(english[key], value)
        if problem:
            errors[key] = problem
    return errors


def _commit(pat, layer, table, note):
    lines = _lines(layer, pat)
    data = _done(layer, pat)
    data.update(table)
    body = {'message': 'zh(%s): %s, %d of %d' % (layer, note, len(data), len(lines)),
            'content': base64.b64encode(json.dumps(data, ensure_ascii=False, indent=1).encode()).decode(), 'branch': 'main'}
    try:
        body['sha'] = _api(pat, MINE, '/contents/' + ZH + layer + '.json?ref=main')['sha']
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    res = _api(pat, MINE, '/contents/' + ZH + layer + '.json', body=body)
    print('%s: +%d -> %d of %d lines (%.1f%%), commit %s' % (layer, len(table), len(data), len(lines), 100.0 * len(data) / len(lines), res['commit']['sha'][:10]))


def _refuse(errors):
    if errors:
        raise SystemExit('batch rejected:' + NL + NL.join('%s: %s' % kv for kv in errors.items()))


def run(pat, layer, first, last, values, at=None):
    """Adds `values`, the lines from key `first` to key `last` (or from index `at`), to the layer."""
    lines = _lines(layer, pat)
    keys = [k for k, _ in lines]
    start = keys.index(first) if at is None else at
    end = keys.index(last, start) if last is not None else start + len(values) - 1
    if not 0 <= start <= end < len(lines) or end - start + 1 != len(values):
        raise SystemExit('batch has %d values; lines %s..%s are %d' % (len(values), start, end, end - start + 1))
    table = dict(zip(keys[start:end + 1], values))
    _refuse(_checked(lines, table))
    _commit(pat, layer, table, 'lines %d-%d' % (start, end))


def put(pat, layer, table):
    """Adds or replaces the lines of `table` (`{key: Chinese}`): fixes, and lines sent out of order."""
    lines = _lines(layer, pat)
    for key in table:
        if key not in dict(lines):
            raise SystemExit('not a key of %s: %s' % (layer, key))
    _refuse(_checked(lines, table))
    _commit(pat, layer, table, 'fix %d' % len(table))
