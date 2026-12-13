"""Puts the Chinese of deploy/unfinished-hand/zh into the game at build time (the Dockerfile runs it).

  python3 apply.py web                 in the repository root, before `pnpm install`
  python3 apply.py rust --content DIR  where the content tree is, before rb_bin_content_gen runs

zh/*.json are flat maps of key to Chinese (tools/merge.py writes them). This script only adds the language `zh`
and makes it the default: every English line stays where it is, a line without Chinese shows in English, and a
patch that no longer finds its target stops the build instead of shipping a half-Chinese client.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'tools'))

import site_zh
from zhtext import I18N, NL, SRC, after, content, load, quoted, swap, write


def game_text():
    """The game's own text (shared/i18n): a third locale, the default one, also on the first-load screen."""
    ui = load('ui.json')
    if not ui:
        raise SystemExit('zh: zh/ui.json has no lines')
    body = ''.join('  %s: %s,%s' % (quoted(k), quoted(v), NL) for k, v in ui.items())
    write(I18N / 'locales/zh.ts', NL.join([
        '// Web UI text, Simplified Chinese, written at build time from deploy/unfinished-hand/zh/ui.json.',
        '// A key left out shows in English.',
        "import type { Message } from '../core';",
        "import type { MessageKey } from './en';",
        '',
        'export const zh: Partial<Record<MessageKey, Message>> = {',
    ]) + NL + body + '};' + NL)
    core = I18N / 'core.ts'
    swap(core, "export const LANGS = ['en', 'vi'] as const;", "export const LANGS = ['en', 'vi', 'zh'] as const;")
    swap(core, "export const DEFAULT_LANG: Lang = 'vi';", "export const DEFAULT_LANG: Lang = 'zh';")
    swap(core, "{ en: 'English', vi: 'Tiếng Việt' }", "{ en: 'English', vi: 'Tiếng Việt', zh: '简体中文' }")
    after(I18N / 'index.ts', "import { vi } from './locales/vi';", "import { zh } from './locales/zh';")
    swap(I18N / 'index.ts', '= { en, vi };', '= { en, vi, zh };')
    after(I18N / 'content-load.ts', "vi: () => import('../../../../../content/gen/text/vi.json'),",
          "  zh: () => import('../../../../../content/gen/text/zh.json'),")
    boot = SRC / 'app/boot-loader'
    after(boot / 'vite-plugin.ts', "import { vi } from '../../shared/i18n/locales/vi.ts';",
          "import { zh } from '../../shared/i18n/locales/zh.ts';")
    swap(boot / 'vite-plugin.ts', 'text: { en: lines(en), vi: lines(vi) }', 'text: { en: lines(en), vi: lines(vi), zh: lines(zh) }')
    swap(boot / 'inline.ts', "?? known(saved) ?? 'vi';", "?? known(saved) ?? 'zh';")
    return len(ui)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('web', 'rust'))
    parser.add_argument('--content', default='content', help='where the content tree is (default: content)')
    args = parser.parse_args()
    content(args.content)
    note = 'rust: zh joined the content tools'
    if args.mode == 'web':
        note = 'web: %d ui lines, %d site lines, %d story lines' % ((game_text(),) + site_zh.site())
        site_zh.account()
    print('zh: ' + note)


if __name__ == '__main__':
    main()
