"""Copy the AGF staging site's own CSS and JS into this site.

The summit page templates (Visit, Get Involved, Agenda, Speakers, Partners &
Sponsors, Contact Us, Register) are clones of the staging pages, so they use
staging's CSS as-is. This script:

  1. downloads staging's Bootstrap, Slick and theme stylesheets;
  2. scopes every rule under `.stg`, so the CSS only styles the cloned page
     content and never our shared Header, Footer or sticky tabs;
  3. rewrites relative url()s to absolute staging URLs (fonts, icons);
  4. swaps staging's brand colours for CSS variables, so a summit theme
     changes colours only:  .stg.stg-tech / .stg.stg-finance (see THEMES).

  5. copies staging's jQuery, Bootstrap, Slick, expanding-grid and main.js
     into assets/vendor/staging/, so sliders, accordions, tabs, pop-ups,
     filters and selects behave exactly as on staging. main.js only gets
     guards so code for elements these pages don't have (staging's own menu,
     homepage animations) is skipped instead of throwing console errors, and
     its form animation is loaded from this site.

Run:  python tools/sync-staging.py
"""
import re
import sys
import urllib.request
from urllib.parse import urljoin
from pathlib import Path

ORIGIN = 'https://aerospaceglob.wpenginepowered.com'
SHEETS = [
    ORIGIN + '/wp-content/themes/SSWS_vj/assets/b_css/bootstrap.min.css?ver=1.1',
    ORIGIN + '/wp-content/themes/SSWS_vj/assets/css/slick.min.css?ver=7.1.5',
    ORIGIN + '/wp-content/cache/min/1/wp-content/themes/SSWS_vj/assets/css/slick.theme.min.css?ver=1793350248',
    ORIGIN + '/wp-content/cache/min/1/wp-content/plugins/contact-form-7/includes/css/styles.css?ver=1793350248',
    ORIGIN + '/wp-content/cache/min/1/wp-content/themes/SSWS_vj/assets/css/tab-grid.css?ver=1793350248',
    ORIGIN + '/wp-content/cache/min/1/wp-content/themes/SSWS_vj/assets/css/style.css?ver=1793350248',
]
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'assets' / 'css' / 'staging.css'
JS_DIR = ROOT / 'assets' / 'vendor' / 'staging'
SCRIPTS = {  # load order matters
    'jquery.min.js': ORIGIN + '/wp-includes/js/jquery/jquery.min.js?ver=3.7.1',
    'jquery-migrate.min.js': ORIGIN + '/wp-includes/js/jquery/jquery-migrate.min.js?ver=3.4.1',
    'bootstrap.min.js': ORIGIN + '/wp-content/themes/SSWS_vj/assets/b_js/bootstrap.min.js?ver=7.1.5',
    'slick.min.js': ORIGIN + '/wp-content/themes/SSWS_vj/assets/js/slick.min.js?ver=7.1.5',
    'grid.js': ORIGIN + '/wp-content/cache/min/1/wp-content/themes/SSWS_vj/assets/js/grid.js?ver=1793350248',
    'simplePagination.js': ORIGIN + '/wp-content/cache/min/1/wp-content/themes/SSWS_vj/assets/js/simplePagination.js?ver=1793350248',
    'lottie_svg.min.js': ORIGIN + '/wp-content/themes/SSWS_vj/assets/js/lottie_svg.min.js',
    'main.js': ORIGIN + '/wp-content/cache/min/1/wp-content/themes/SSWS_vj/assets/js/main.js?ver=1793350248',
}
# The animated background behind staging's forms (Lottie). Staging doesn't
# allow cross-site requests for it, so it is copied and served from here.
FORM_ANIMATION = '/wp-content/uploads/2024/11/SSWS-Form-Animation.json'
# Bootstrap appends these to <body>, outside the .stg scope, so they stay global.
UNSCOPED = re.compile(r'modal-backdrop')
SCOPE = '.stg'

# Brand colours by role. Parent values are staging's own, so the parent theme
# renders exactly like staging. Summit values come from the AGF theme tokens
# (ThemeTokens.dc.html).
THEMES = {
    'parent': {
        'accent': '#57B6B2',      # teal: buttons, active tabs, highlights
        'accent-a': '#57b6b278',  # teal at 47% (gradients)
        'on-accent': '#FFFFFF',   # text placed on an accent fill
        'ink': '#57B6B2',         # accent used as text/markers on white
        'accent2': '#8AB7E9',     # light blue: form borders, rings, rules
        'accent2-a': '#8ab7e975',
    },
    'tech': {
        'accent': '#FF869E', 'accent-a': '#FF869E78', 'on-accent': '#131A3F',
        'ink': '#C22E56', 'accent2': '#FFBDC4', 'accent2-a': '#FFBDC475',
    },
    'finance': {
        'accent': '#FF9A33', 'accent-a': '#FF9A3378', 'on-accent': '#131A3F',
        'ink': '#A85400', 'accent2': '#FFC800', 'accent2-a': '#FFC80075',
    },
}

# Rules whose teal text or markers sit on a white ground. Summit themes use the
# darker "ink" shade there so the text keeps WCAG AA contrast.
ON_LIGHT = re.compile(r'why-exhibit|pass-card|partner-sec|news-detail|site-map|#noResultsMessage|'
                      r'agenda-detail|speaker-detail|show-features|exhibitors-list|supporter-sec')

TEAL = re.compile(r'#57b6b2(?![0-9a-f])', re.I)
TEAL_A = re.compile(r'#57b6b278', re.I)
BLUE = re.compile(r'#8ab7e9(?![0-9a-f])', re.I)
BLUE_A = re.compile(r'#8ab7e975', re.I)
WHITE = re.compile(r'#(?:fff|ffffff)(?![0-9a-f])', re.I)


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'agf-build'})
    with urllib.request.urlopen(req) as r:
        return r.read().decode('utf-8')


def fix_urls(css, base):
    def rep(m):
        raw = m.group(2).strip()
        if raw.startswith(('data:', 'http:', 'https:', '#')) or not raw:
            return m.group(0)
        return 'url(' + m.group(1) + urljoin(base, raw) + m.group(1) + ')'
    return re.sub(r'url\(\s*(["\']?)([^)"\']*)\1\s*\)', rep, css)


def split_top(text, sep=','):
    """Split on sep outside brackets/parentheses/strings."""
    out, depth, cur, quote = [], 0, '', None
    for ch in text:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
            continue
        if ch in '"\'':
            quote = ch
        elif ch in '([':
            depth += 1
        elif ch in ')]':
            depth -= 1
        elif ch == sep and depth == 0:
            out.append(cur)
            cur = ''
            continue
        cur += ch
    out.append(cur)
    return out


ROOTISH = re.compile(r'^(?::root|html|body)(?![\w-])')
# Classes WordPress puts on <body>; the cloned pages carry them on .stg.
BODY_CLASS = re.compile(r'^((?:\.(?:page-template[\w-]*|page-id-\d+|wp-singular|wp-theme-[\w-]+|page)(?![\w-]))+)(.*)$')


def scope_selector(sel):
    sel = sel.strip()
    if not sel:
        return sel
    m = BODY_CLASS.match(sel)
    if m:  # staging's <body> classes sit on the .stg element itself
        return SCOPE + m.group(1) + m.group(2)
    if not ROOTISH.match(sel):
        return SCOPE + ' ' + sel
    # html/body/:root (and chains like "html body") become the scope element;
    # qualifiers stay attached to it: body.home .x -> .stg.home .x
    quals = ''
    while True:
        m = ROOTISH.match(sel)
        if not m:
            break
        sel = sel[m.end():]
        q = re.match(r'[^\s>+~]*', sel).group(0)
        quals += q
        sel = sel[len(q):]
        nxt = sel.lstrip(' >')
        if ROOTISH.match(nxt):
            sel = nxt
            continue
        break
    rest = sel.strip()
    return SCOPE + quals + (' ' + rest if rest else '')


def theme_decls(selector, body):
    has_accent_fill = bool(re.search(r'background(?:-color|-image)?\s*:[^;]*#57b6b2', body, re.I))
    on_light = bool(ON_LIGHT.search(selector))
    decls = split_top(body, ';')
    out = []
    for d in decls:
        if ':' not in d:
            out.append(d)
            continue
        prop, val = d.split(':', 1)
        p = prop.strip().lower()
        val = TEAL_A.sub('var(--stg-accent-a)', val)
        val = BLUE_A.sub('var(--stg-accent2-a)', val)
        if TEAL.search(val):
            text_like = p == 'color' or (p.startswith('background') and '::after' in selector and on_light)
            if on_light and text_like and not has_accent_fill:
                val = TEAL.sub('var(--stg-ink)', val)
            else:
                val = TEAL.sub('var(--stg-accent)', val)
        val = BLUE.sub('var(--stg-accent2)', val)
        if has_accent_fill and p == 'color' and WHITE.search(val):
            val = WHITE.sub('var(--stg-on-accent)', val)
        out.append(prop + ':' + val)
    return ';'.join(out)


# Staging puts white text and white icons on its teal fills. Pink and orange
# are lighter than teal, so on the summit themes that text and those icons use
# the navy "on-accent" colour instead (WCAG AA), as the AGF theme tokens do.
ON_ACCENT_FILLS = [
    '.highlights .highlights-card',
    '.faq-sec .accordion-item .accordion-button',
    '.filter-results-grid .event-grid-wrapper .event-details',
    '.why-exhibit .main-cta',
    '.pass-card .reg-top-wrap .pass-card-wrapper .cta-wrap .main-cta',
    '.show-feature .options-card .content-wrap a.main-cta',
    '.show-features .card-header.active',
    '.show-features .right-tab .nav-item.active',
]
NAVY = '#131A3F'
PLUS = ('<svg xmlns="http://www.w3.org/2000/svg" width="22.678" height="23" viewBox="0 0 22.678 23"><g transform="translate(-0.178 -0.5)">'
        '<path d="M1,23H-1V0H1Z" transform="translate(11.178 0.5)" fill="%s"/>'
        '<path d="M1,22.678H-1V0H1Z" transform="translate(22.855 11.5) rotate(90)" fill="%s"/></g></svg>')
ARROW = ('<svg xmlns="http://www.w3.org/2000/svg" width="5.674" height="9.935" viewBox="0 0 5.674 9.935">'
         '<path d="M881.2,2619.019l-.707-.707,4.26-4.26-4.26-4.26.707-.707,4.967,4.967Z" transform="translate(-880.488 -2609.084)" fill="%s"/></svg>')


def svg_url(svg):
    from urllib.parse import quote
    return 'url("data:image/svg+xml,' + quote(svg.replace('"', "'"), safe=" =:/'") + '")'


def summit_overrides():
    themes = [SCOPE + '.stg-tech', SCOPE + '.stg-finance']
    def rule(sels, body):
        return ','.join(t + ' ' + s for t in themes for s in sels) + '{' + body + '}'
    navy_plus = svg_url(PLUS % (NAVY, NAVY))
    navy_arrow = svg_url(ARROW % NAVY)
    return '\n'.join([
        '/* Summit themes: navy text and icons on the pink / orange fills */',
        rule([f for x in ON_ACCENT_FILLS for f in (x, x + ' *')], 'color:var(--stg-on-accent)'),
        rule(['.highlights .highlights-card .f-num-title'], 'color:rgba(19,26,63,.34)'),
        rule(['.faq-sec .accordion-item .accordion-button:after'], 'background-image:' + navy_plus),
        rule(['.show-features .card-header.active', '.show-features .right-tab .nav-item.active'],
             'background-image:' + navy_arrow),
    ])


def strip_comments(css):
    return re.sub(r'/\*.*?\*/', '', css, flags=re.S)


def process(css):
    """Walk the stylesheet, scoping selectors and theming declarations."""
    out, i, n = [], 0, len(css)
    while i < n:
        if css[i].isspace():
            i += 1
            continue
        if css.startswith('@charset', i) or css.startswith('@import', i):
            j = css.find(';', i)
            i = j + 1
            continue
        brace = css.find('{', i)
        semi = css.find(';', i)
        if brace == -1:
            break
        if css[i] == '@' and semi != -1 and semi < brace:
            out.append(css[i:semi + 1])
            i = semi + 1
            continue
        head = css[i:brace].strip()
        # find matching close brace
        depth, j = 1, brace + 1
        while j < n and depth:
            if css[j] == '{':
                depth += 1
            elif css[j] == '}':
                depth -= 1
            j += 1
        inner = css[brace + 1:j - 1]
        if head.startswith('@'):
            name = head.split()[0].lower()
            if name in ('@media', '@supports', '@layer', '@container', '@document'):
                out.append(head + '{' + process(inner) + '}')
            else:  # @font-face, @keyframes, @page ...
                out.append(head + '{' + inner + '}')
        else:
            raw = split_top(head)
            light = [s for s in raw if ON_LIGHT.search(s)]
            dark = [s for s in raw if not ON_LIGHT.search(s)]
            groups = [light, dark] if (light and dark and TEAL.search(inner)) else [raw]
            for g in groups:
                sels = [s.strip() if UNSCOPED.search(s) else scope_selector(s) for s in g]
                out.append(','.join(sels) + '{' + theme_decls(','.join(g), inner) + '}')
        i = j
    return ''.join(out)


def theme_block():
    lines = []
    for name, vals in THEMES.items():
        sel = SCOPE if name == 'parent' else SCOPE + '.stg-' + name
        body = ';'.join('--stg-' + k + ':' + v for k, v in vals.items())
        lines.append(sel + '{' + body + '}')
    return '\n'.join(lines)


def main():
    parts = ['/* Generated by tools/build-staging-css.py from the AGF staging site. Do not edit by hand. */',
             theme_block()]
    for url in SHEETS:
        css = strip_comments(fetch(url))
        css = fix_urls(css, url)
        parts.append('/* ' + url.split('?')[0].replace(ORIGIN, '') + ' */')
        parts.append(process(css))
    parts.append(summit_overrides())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text('\n'.join(parts) + '\n', encoding='utf-8')
    print('wrote', OUT, OUT.stat().st_size, 'bytes')
    JS_DIR.mkdir(parents=True, exist_ok=True)
    for name, url in SCRIPTS.items():
        js = fetch(url)
        if name == 'main.js':
            # Staging's main.js first wires its own mobile menu toggler; our
            # pages use the shared Header instead, so skip that when absent.
            guards = [
                # staging's own mobile-menu toggler (our pages use the shared Header)
                ('allEventListners();function allEventListners', 'navToggler&&allEventListners();function allEventListners'),
                # homepage elevator zoom: staging throws on every scroll of other pages
                ("var elevatorSection=jQuery('.elevator-sec');", "var elevatorSection=jQuery('.elevator-sec');if(!elevatorSection.length)return;"),
                # agenda filter runs on every page; only the Agenda page has the search box
                ("const searchText=jQuery('#fsearch').val().toLowerCase()", "const searchText=(jQuery('#fsearch').val()||'').toLowerCase()"),
                # Lottie animations: run only where the page has the container
                ('bodymovin.loadAnimation(', 'iconMenu&&window.bodymovin&&bodymovin.loadAnimation('),
                # the form animation is served from this site (see FORM_ANIMATION)
                ('path:"' + FORM_ANIMATION + '"', 'path:"assets/vendor/staging/' + FORM_ANIMATION.split('/')[-1] + '"'),
            ]
            for old, new in guards:
                assert old in js, 'main.js changed upstream: check guard ' + old
                js = js.replace(old, new)
            js = '/* Staging main.js, copied by tools/sync-staging.py with error guards added. */\n' + js
        (JS_DIR / name).write_text(js, encoding='utf-8')
        print('wrote', JS_DIR / name, len(js), 'bytes')
    anim = JS_DIR / FORM_ANIMATION.split('/')[-1]
    anim.write_text(fetch(ORIGIN + FORM_ANIMATION), encoding='utf-8')
    print('wrote', anim, anim.stat().st_size, 'bytes')


if __name__ == '__main__':
    sys.exit(main())
