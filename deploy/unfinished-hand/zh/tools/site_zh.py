"""The pages outside the game (site/) and the account calls, made Chinese by apply.py."""
from zhtext import NL, SRC, after, literal, load, overlay, read, swap, tslit, write

# The language switch: one link for every other language (the upstream page has two languages and one link).
SWITCH = """${others.map((other) => `<a class="lang-switch" href="${pageUrl(other, c.id)}?lang=${other}" hreflang="${other}" lang="${other}" data-lang="${other}" title="${esc(c.s.langSwitchLabel)}">${esc(LANG_NAMES[other])}</a>`).join('')}"""


def site():
    """Chinese site text; `/` is the Chinese home from here on (English moves to /en/)."""
    lit = tslit()
    pages = SRC / 'site/pages.ts'
    swap(pages, "import { LANGS, SOURCE_LANG, type Lang } from '../shared/i18n/core.ts';",
         "import { LANGS, type Lang } from '../shared/i18n/core.ts';")
    swap(pages, "const base = lang === SOURCE_LANG ? '/' : `/${lang}/`;", "const base = lang === 'zh' ? '/' : `/${lang}/`;")

    site_zh = load('site.json')
    en = lit['object_of'](read(SRC / 'site/text/en.ts'), 'en')
    write(SRC / 'site/text/zh.ts', NL.join([
        "// The site's Simplified Chinese text, written at build time from deploy/unfinished-hand/zh/site.json over",
        '// en.ts: the same shape, which the type checker enforces.',
        "import type { SiteText } from './en.ts';",
        '',
        'export const zh: SiteText = ' + literal(overlay(en, site_zh)) + ';' + NL,
    ]))

    story_zh = load('story.json')
    render = SRC / 'site/render/story.ts'
    if story_zh:
        chapters = lit['array_of'](read(SRC / 'site/text/story-en.ts'), 'storyEn')
        write(SRC / 'site/text/story-zh.ts', NL.join([
            '// The story page in Chinese, written at build time from deploy/unfinished-hand/zh/story.json over',
            '// story-en.ts: a paragraph without Chinese stays in English.',
            "import type { Chapter } from './story-en.ts';",
            '',
            'export const storyZh: Chapter[] = ' + literal([overlay(c, story_zh, 'c%d.' % n) for n, c in enumerate(chapters)]) + ';' + NL,
        ]))
        after(render, "import { storyVi } from '../text/story-vi.ts';", "import { storyZh } from '../text/story-zh.ts';")
        swap(render, '{ en: storyEn, vi: storyVi }', '{ en: storyEn, vi: storyVi, zh: storyZh }')
    else:
        swap(render, '{ en: storyEn, vi: storyVi }', '{ en: storyEn, vi: storyVi, zh: storyEn }')

    layout = SRC / 'site/render/layout.ts'
    swap(layout, "import { DEFAULT_LANG, LANGS, type Lang } from '../../shared/i18n/core.ts';",
         "import { DEFAULT_LANG, LANG_NAMES, LANGS, type Lang } from '../../shared/i18n/core.ts';")
    after(layout, "import { vi as uiVi } from '../../shared/i18n/locales/vi.ts';",
          "import { zh as uiZh } from '../../shared/i18n/locales/zh.ts';")
    after(layout, "import { vi } from '../text/vi.ts';", "import { zh } from '../text/zh.ts';")
    swap(layout, 'export const SITE_TEXT: Record<Lang, SiteText> = { en, vi };',
         'export const SITE_TEXT: Record<Lang, SiteText> = { en, vi, zh };')
    swap(layout, "const m = (lang === 'vi' ? uiVi[key] : undefined) ?? uiEn[key];",
         "const m = (lang === 'vi' ? uiVi[key] : lang === 'zh' ? uiZh[key] : undefined) ?? uiEn[key];")
    # A reader goes to the page of the language they chose. The upstream rule went to "the other" page, which
    # with three languages sends two pages into each other's arms for ever.
    swap(layout, "const twin = pageUrl(c.lang === 'en' ? 'vi' : 'en', c.id);",
         "const urls: Record<Lang, string> = { en: pageUrl('en', c.id), vi: pageUrl('vi', c.id), zh: pageUrl('zh', c.id) };")
    swap(layout, "if((a||s||'${DEFAULT_LANG}')!=='${c.lang}')l.replace('${twin}'+l.search+l.hash)",
         "var w=a||s||'${DEFAULT_LANG}';if(w!=='${c.lang}')l.replace(${JSON.stringify(urls)}[w]+l.search+l.hash)")
    swap(layout, "c.lang === 'vi' ? 'vi_VN' : 'en_US'", "c.lang === 'vi' ? 'vi_VN' : c.lang === 'zh' ? 'zh_CN' : 'en_US'")
    swap(layout, "const other: Lang = c.lang === 'en' ? 'vi' : 'en';", 'const others: Lang[] = LANGS.filter((l) => l !== c.lang);')
    lines = read(layout).split(NL)
    hits = [n for n, line in enumerate(lines) if line.strip().startswith('<a class="lang-switch"')]
    if len(hits) != 1 or not lines[hits[0]].rstrip().endswith('</a>'):
        raise SystemExit('zh: layout.ts: the language switch link was not found')
    n = hits[0]
    lines[n] = lines[n][:len(lines[n]) - len(lines[n].lstrip())] + SWITCH
    write(layout, NL.join(lines))
    swap(SRC / 'site/render/html.ts', "lang === 'vi' ? 'vi-VN' : 'en-US'", "lang === 'vi' ? 'vi-VN' : lang === 'zh' ? 'zh-CN' : 'en-US'")
    return len(site_zh), len(story_zh)


def account():
    """The server's mail and stored language know `en` and `vi` only: it hears English from a Chinese player."""
    auth = SRC / 'features/mmo/mmo-auth.ts'
    after(auth, "const USER_KEY = 'mmo.userId';", NL.join([
        '',
        '/** What the server is told: it knows `en` and `vi` only, so a Chinese player gets English mail. */',
        "const apiLocale = (lang: Lang): Lang => (lang === 'zh' ? 'en' : lang);",
    ]))
    for name in ('requestEmailOtp', 'signUpWithEmail', 'requestPasswordReset', 'requestEmailChange', 'updateLocale'):
        lines = read(auth).split(NL)
        hits = [n for n, line in enumerate(lines) if ('async %s(' % name) in line]
        if len(hits) != 1 or 'locale: Lang)' not in lines[hits[0]] or not lines[hits[0]].rstrip().endswith('{'):
            raise SystemExit('zh: mmo-auth.ts: the signature of %s changed' % name)
        n = hits[0]
        lines[n] = lines[n].replace('locale: Lang)', 'lang: Lang)')
        lines.insert(n + 1, '    const locale = apiLocale(lang);')
        write(auth, NL.join(lines))
