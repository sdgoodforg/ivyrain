"""Puts the Chinese of deploy/unfinished-hand/zh into the game at build time (the Dockerfile runs it).

  python3 apply.py web                 in the repository root, before `pnpm install`
  python3 apply.py rust --content DIR  where the content tree is, before rb_bin_content_gen runs

zh/*.json are flat maps of key to Chinese (tools/merge.py writes them). This script only adds the language `zh`
and makes it the default: every English line stays where it is, a line without Chinese shows in English, and a
patch that no longer finds its target stops the build instead of shipping a half-Chinese client.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'tools'))

import site_zh
from zhtext import I18N, NL, SRC, after, content, load, quoted, read, swap, write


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


def fonts():
    """The faces the game is drawn in are Latin ones, so Chinese falls to whatever the system has. Kai has the
    pencil's slant where a system has it (Windows, macOS); the rest take a serif or sans that holds the ink."""
    hand = ("--hand: 'Patrick Hand', 'LXGW WenKai', 'Kaiti SC', 'STKaiti', 'KaiTi', '楷体', "
            "'Comic Sans MS', 'Segoe Print', 'Bradley Hand', 'Noto Sans CJK SC', cursive;")
    display = ("--display: 'Alegreya', 'LXGW WenKai', 'Kaiti SC', 'STKaiti', 'KaiTi', '楷体', "
               "'Iowan Old Style', 'Songti SC', Georgia, 'Noto Serif CJK SC', serif;")
    styles = SRC / 'features/world/styles/ui.css'
    swap(styles, "--hand: 'Patrick Hand', 'Comic Sans MS', 'Segoe Print', 'Bradley Hand', cursive;", hand)
    swap(styles, "--display: 'Alegreya', 'Iowan Old Style', Georgia, serif;", display)
    boot = SRC / 'app/boot-loader/inline.css'
    swap(boot, "    400 19px/1.3 'Patrick Hand'," + NL,
         "    400 19px/1.3 'Patrick Hand'," + NL + "    'LXGW WenKai'," + NL + "    'Kaiti SC'," + NL
         + "    'STKaiti'," + NL + "    'KaiTi'," + NL + "    '楷体'," + NL)
    # The page outside the game is a static file: while the game boots in Chinese, it should say so too.
    page = SRC.parent / 'play/index.html'
    swap(page, '<html lang="vi">', '<html lang="zh">')
    swap(page, '<title>The Unfinished Hand</title>', '<title>未竟之手</title>')
    swap(page, 'content="Unfinished Hand"', 'content="未竟之手"')


def manifest():
    """The icon added to a phone's home screen carries the app's name, and the browser its language."""
    file = SRC.parent / 'public/manifest.webmanifest'
    data = json.loads(read(file))
    data['name'] = '未竟之手'
    data['short_name'] = '未竟之手'
    data['lang'] = 'zh'
    write(file, json.dumps(data, ensure_ascii=False, indent=2) + NL)


def demo_login():
    """The demo sign-in. With AUTH_EMAIL_BYPASS the server signs an address in without a code; the sign-in form
    asks it first, and falls back to the code by mail when the server has the bypass off (404)."""
    auth = SRC / 'features/mmo/mmo-auth.ts'
    swap(auth, '  private async signedIn(res: Response, email?: string): Promise<MeAccount> {',
         NL.join([
             '  /**',
             '   * The demo sign-in: while the server runs with AUTH_EMAIL_BYPASS, `POST /auth/email-bypass` answers',
             '   * with a session for an address alone, no code and no mail. Null when the server has it off (404).',
             '   */',
             '  async signInWithEmailOnly(email: string): Promise<MeAccount | null> {',
             "    const res = await this.postPublic('/auth/email-bypass', { email });",
             '    if (res.status === 404) return null;',
             '    if (!res.ok) throw await accountError(res);',
             '    return this.signedIn(res, email);',
             '  }',
             '',
             '  private async signedIn(res: Response, email?: string): Promise<MeAccount> {',
         ]))
    form = SRC / 'features/mmo/mmo-sign-in.tsx'
    swap(form, '      const ch = await props.auth.requestEmailOtp(addr, lang);',
         NL.join([
             '      const direct = await props.auth.signInWithEmailOnly(addr);',
             '      if (direct) {',
             '        await props.onSignedIn(direct);',
             '        return;',
             '      }',
             '      const ch = await props.auth.requestEmailOtp(addr, lang);',
         ]))
    swap(form, '      const ch = await props.auth.signUpWithEmail(addr, password, lang);',
         NL.join([
             '      const direct = await props.auth.signInWithEmailOnly(addr);',
             '      if (direct) {',
             '        await props.onSignedIn(direct);',
             '        return;',
             '      }',
             '      const ch = await props.auth.signUpWithEmail(addr, password, lang);',
         ]))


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
        fonts()
        manifest()
        demo_login()
    print('zh: ' + note)


if __name__ == '__main__':
    main()
