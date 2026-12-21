"""Clone the AGF staging pages into the summit page templates.

Each template is the staging page's own content markup (everything between
staging's header and footer), wrapped in our shared Header, sticky summit
tabs and Footer. The markup is styled by assets/css/staging.css (staging's
CSS, see tools/sync-staging.py) inside <div class="stg stg-{summit}"> (which
also carries the staging page's <body> classes), so the
only visual difference between the Technology and Finance Summit pages is the
theme colour. Interactions come from staging's own scripts (StagingScripts).

Changes made to the staging markup, and nothing else:
  * lazy-load placeholders are replaced by the real image URLs;
  * WordPress-only attributes, comments, <noscript> and unused <style> go;
  * markup a browser repairs while parsing is written out the way the
    browser renders it (a <p> inside a <p>, a stray </a>);
  * whitespace the template engine would drop but a browser renders (a
    line break between two inline elements, a line holding only &nbsp;)
    is kept, so text and inline spacing match staging;
  * links to the seven cloned pages point at the matching summit page;
    other staging links become absolute staging URLs;
  * the Sign up for Event Updates form is the shared SignupForm component,
    in the state staging's Contact Form 7 script leaves it in once loaded;
  * the Partner Benefits icons are local copies whose accent stroke is the
    summit colour (navy line work unchanged);
  * every page uses the homepage footer and staging's favicon;
  * Contact Us is one common page in the parent AGF theme, shared by both
    summits: How can we help?, Meet the Team, a Summit Venues section
    (SummitVenues component) and the homepage sign-up form (EventSignup).

Run:  python tools/clone-staging-pages.py
"""
import re
import urllib.request
from pathlib import Path

ORIGIN = 'https://aerospaceglob.wpenginepowered.com'
ROOT = Path(__file__).resolve().parent.parent

# staging path -> (template, Finance wrapper, Header "active" key, <title>)
PAGES = {
    'get-involved': ('GetInvolvedPage', 'FinanceGetInvolved', 'involved', 'Get Involved'),
    'visit': ('VisitPage', 'FinanceVisit', 'visit', 'Visit'),
    'agenda': ('AgendaPage', 'FinanceAgenda', 'agenda', 'Agenda'),
    'speakers': ('SpeakersPage', 'FinanceSpeakers', 'speakers', 'Speakers'),
    'sponsors-partners': ('PartnersPage', 'FinancePartners', 'partners', 'Partners & Sponsors'),
    'register': ('RegisterPage', 'FinanceRegister', 'register', 'Register'),
    'contact-us': ('ContactPage', None, 'contact', 'Contact Us'),      # one common page, parent theme
}
LINK_KEYS = {'get-involved': 'involved', 'visit': 'visit', 'agenda': 'agenda', 'speakers': 'speakers',
             'sponsors-partners': 'partners', 'register': 'register', 'contact-us': 'contact'}


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'agf-build'})
    with urllib.request.urlopen(req) as r:
        return r.read().decode('utf-8')


def lazy_img(m):
    t = m.group(0)
    real = re.search(r'data-lazy-src="([^"]*)"', t) or re.search(r'data-src="([^"]*)"', t)
    if real:
        t = re.sub(r'\ssrc="[^"]*"', ' src="' + real.group(1) + '"', t)
        t = re.sub(r'\sdata-lazy-src="[^"]*"|\sdata-src="[^"]*"', '', t)
    t = re.sub(r'\sdata-lazy-(?:srcset|sizes)="[^"]*"', '', t)
    t = re.sub(r'\s(?:srcset|sizes)="[^"]*"', '', t)
    return t


def map_link(m):
    url = m.group(1)
    path = url.replace(ORIGIN, '')
    key = path.strip('/').split('#')[0]
    if path in ('', '/'):
        return 'href="Main.dc.html"'
    if key == 'contact-us':
        return 'href="ContactPage.dc.html"'
    if key in LINK_KEYS:
        return 'href="{{L.' + LINK_KEYS[key] + '}}"'
    if path.startswith('/'):
        return 'href="' + ORIGIN + path + '"'
    return m.group(0)


def clean(html):
    a = html.find('</header>')
    b = html.find('<footer')
    body = html[a + len('</header>'):b]
    body = re.sub(r'<!--.*?-->', '', body, flags=re.S)
    body = re.sub(r'<noscript>.*?</noscript>', '', body, flags=re.S)
    body = re.sub(r'<script\b.*?</script>', '', body, flags=re.S)
    body = re.sub(r'<style\b.*?</style>', '', body, flags=re.S)
    body = re.sub(r'\s+data-(?:rocket-location-hash|wpr-lazyrender)="[^"]*"', '', body)
    body = re.sub(r'<img\b[^>]*>', lazy_img, body)
    # Browser repairs: a <p> opened inside a <p> closes the first one, and the
    # stray </p> left over becomes an empty paragraph.
    body = re.sub(r'(<p class="white content-des">)(\s*<p\b)', r'\1</p>\2', body)
    body = re.sub(r'</p></p>', '</p><p></p>', body)
    # Stray </a> after the privacy-policy link in the CF7 forms is ignored by browsers.
    body = body.replace('FORUM.</a></span>', 'FORUM.</span>')
    body = re.sub(r'href="((?:' + re.escape(ORIGIN) + r')?/[^"]*|' + re.escape(ORIGIN) + r')"', map_link, body)
    # Root-relative images and inline background URLs point at staging's uploads.
    body = re.sub(r'(\ssrc=")/(?!/)', r'\1' + ORIGIN + '/', body)
    body = re.sub(r"url\((['\"]?)/(?!/)", r'url(\1' + ORIGIN + '/', body)
    # CF7 forms: drop WordPress's hidden fields and the post-back target.
    body = re.sub(r'<fieldset class="hidden-fields-container">.*?</fieldset>', '', body, flags=re.S)
    body = re.sub(r'<form action="[^"]*" method="post"', '<form', body)
    # The form layout staging shows once its Contact Form 7 script has run:
    # the wrapper switches to "js" and a (hidden) spinner follows the button.
    body = body.replace('class="wpcf7 no-js"', 'class="wpcf7 js"')
    body = re.sub(r'(<input class="[^"]*wpcf7-submit[^"]*"[^>]*>)', r'\1<span class="wpcf7-spinner"></span>', body)
    # Partner Benefits icons: the summit-coloured local copies (see theme_icons).
    # Both summit versions use fixed paths (a bound src would be fetched unbound first);
    # the template's CSS shows the one for the page's theme.
    body = re.sub(r'<img src="' + re.escape(ORIGIN) + r'/wp-content/uploads/2024/10/([\w-]+\.svg)" class="image-benefit"([^>]*)>',
                  r'<img src="assets/img/benefits/tech/\1" class="image-benefit icon-tech"\2>'
                  r'<img src="assets/img/benefits/finance/\1" class="image-benefit icon-finance"\2>', body)
    body = re.sub(r'<section(\s)\s+', r'<section\1', body)
    body = re.sub(r'>([^<]*)<', keep_whitespace, body)
    return body.strip() + '\n'


NBSP = re.compile(r'&nbsp;|&#160;|\u00a0')


def keep_whitespace(m):
    """The template engine drops text that is only newlines or only &nbsp;,
    which a browser would render as a space or a blank line."""
    text = m.group(1)
    if not text or NBSP.sub('', text).strip(' \t\r\n') != '':
        return m.group(0)
    if NBSP.search(text):
        text = '&#8203;' + text      # zero-width space keeps the &nbsp; node
    elif not re.search(r'[ \t]', text):
        text = text + ' '            # newline-only: add the space it renders as
    return '>' + text + '<'


def extract_signup(body):
    """Split out the Sign up for Event Updates form section."""
    m = re.search(r'<section class="contact-form-sec common-form section-top-pad" id="contact-us">', body)
    if not m or 'SIGN UP FOR EVENT UPDATES' not in body[m.start():]:
        return body, None
    end = body.find('</section>', m.start()) + len('</section>')
    return body[:m.start()] + '<dc-import name="SignupForm" hint-size="100%,520px"></dc-import>\n' + body[end:], body[m.start():end]


LINKS_JS = """    const L = {
      tech: { involved: 'GetInvolvedPage.dc.html', visit: 'VisitPage.dc.html', agenda: 'AgendaPage.dc.html', speakers: 'SpeakersPage.dc.html', partners: 'PartnersPage.dc.html', register: 'RegisterPage.dc.html' },
      finance: { involved: 'FinanceGetInvolved.dc.html', visit: 'FinanceVisit.dc.html', agenda: 'FinanceAgenda.dc.html', speakers: 'FinanceSpeakers.dc.html', partners: 'FinancePartners.dc.html', register: 'FinanceRegister.dc.html' }
    };"""

HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="assets/favicon.svg">
<title>{title}</title>
<script src="assets/js/support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/css/staging.css">
<style>body{{margin:0}}{extra_css}</style>
</helmet>
"""

ICON_CSS = '.stg-tech .icon-finance,.stg-finance .icon-tech{{display:none !important}}'
TEMPLATE = HEAD.replace('{extra_css}', ICON_CSS) + """<!-- Cloned from {origin}/{path}/ by tools/clone-staging-pages.py. {note} -->
<div style="font-family: 'Outfit', system-ui, sans-serif; background: #000000 url({origin}/wp-content/uploads/2026/03/home-scaled.webp) 0 0 / cover repeat fixed; position: relative; min-width: 0">
<dc-import name="Header" summit="{header_summit}" active="{active}" hint-size="100%,200px"></dc-import>
<div style="position: fixed; right: 0; top: 50%; margin-top: -170px; z-index: 50"><dc-import name="StickyTabs" hint-size="48px,340px"></dc-import></div>
<div class="stg{stg_theme} {body_class}" style="background: transparent">
{body}</div>
{after}<dc-import name="Footer" summit="parent" hint-size="100%,680px"></dc-import>
<dc-import name="StagingScripts" hint-size="0px,0px"></dc-import>
</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{{"summit":{{"editor":"enum","options":["tech","finance"],"default":"tech"}},"$preview":{{"width":1440,"height":{height}}}}}'>
class Component extends DCLogic {{
  renderVals() {{
    const summit = this.props.summit === 'finance' ? 'finance' : 'tech';
{links}
    return {{ c: {{ key: summit }}, L: L[summit] }};
  }}
}}
</script>
</body>
</html>
"""

WRAPPER = HEAD.replace('{extra_css}', '') + """<div style="font-family: 'Outfit', system-ui, sans-serif; min-width: 0">
<dc-import name="{template}" summit="finance" hint-size="100%,{height}px"></dc-import>
</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{{"$preview":{{"width":1440,"height":{height}}}}}'>
class Component extends DCLogic {{
  renderVals() {{ return {{}}; }}
}}
</script>
</body>
</html>
"""

SIGNUP = HEAD.replace('{extra_css}', '') + """<!-- Staging's Sign up for Event Updates form (Visit and Contact Us pages), shared by the summit pages. -->
<div class="stg-signup">
{form}
</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{{"$preview":{{"width":1440,"height":520}}}}'>
class Component extends DCLogic {{
  renderVals() {{ return {{}}; }}
}}
</script>
</body>
</html>
"""

# Rendered page heights at 1440px (canvas boards and preview sizes).
# Partner Benefits icons: staging's two-tone SVGs (navy #22366a line work, green #49b170
# accent). The summit copies swap only the accent for the summit colour.
ICON_ACCENT = '#49b170'
SUMMIT_ACCENT = {'tech': '#FF869E', 'finance': '#FF9A33'}


def theme_icons(body):
    for name in sorted(set(re.findall(r'assets/img/benefits/tech/([\w-]+\.svg)', body))):
        svg = fetch(ORIGIN + '/wp-content/uploads/2024/10/' + name)
        assert ICON_ACCENT in svg, name
        for key, colour in SUMMIT_ACCENT.items():
            out = ROOT / 'assets' / 'img' / 'benefits' / key / name
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(svg.replace(ICON_ACCENT, colour), encoding='utf-8', newline='\n')


def contact_layout(body):
    """Contact Us: How can we help? -> Meet the Team -> Summit Venues. The staging
    sign-up form gives way to the homepage form (EventSignup), placed after the
    staging-styled content so staging's CSS leaves it exactly as on the homepage."""
    body = body.replace('<dc-import name="SignupForm" hint-size="100%,520px"></dc-import>\n', '')
    t = body.index('<section class="speaker-sec meet-team')
    # The team section's own closing tag is the last </section> before the next section opens.
    nxt = body.find('<section', t + 1)
    t_end = body.rindex('</section>', t, nxt if nxt != -1 else len(body)) + len('</section>')
    team = body[t:t_end]
    body = body[:t] + body[t_end:]
    i = body.index('<section class="conatct-list">')
    end = body.index('</section>', i) + len('</section>')
    return (body[:end] + '\n' + team + '\n<dc-import name="SummitVenues" hint-size="100%,760px"></dc-import>\n'
            + body[end:])


HEIGHTS = {'get-involved': 5250, 'visit': 5830, 'agenda': 3890, 'speakers': 3670,
           'sponsors-partners': 1920, 'register': 2040, 'contact-us': 4850}


def main():
    signup = None
    for path, (tpl, fin, active, label) in PAGES.items():
        page = fetch(ORIGIN + '/' + path + '/')
        body_class = re.search(r'<body class="([^"]*)"', page).group(1)
        body = clean(page)
        body, form = extract_signup(body)
        signup = signup or form
        theme_icons(body)
        h = HEIGHTS[path]
        if fin:
            vals = dict(title='Summit ' + label + ' page', header_summit='{{c.key}}', stg_theme=' stg-{{c.key}}', after='',
                        note='Only the theme colours differ per summit.')
        else:
            body = contact_layout(body)
            vals = dict(title='AGF ' + label, header_summit='parent', stg_theme='',
                        after='<dc-import name="EventSignup" follow="event" hint-size="100%,560px"></dc-import>\n',
                        note='One common page for the parent site and both summits, in the parent AGF theme.')
        (ROOT / (tpl + '.dc.html')).write_text(
            TEMPLATE.format(origin=ORIGIN, path=path, active=active, body_class=body_class,
                            body=body, height=h, links=LINKS_JS, **vals), encoding='utf-8', newline='\n')
        if fin:
            (ROOT / (fin + '.dc.html')).write_text(
                WRAPPER.format(title='Finance Summit – ' + label, template=tpl, height=h), encoding='utf-8', newline='\n')
        print(tpl, len(body), 'bytes', '(signup form split out)' if form else '')
    if signup:
        (ROOT / 'SignupForm.dc.html').write_text(SIGNUP.format(title='Sign up for event updates', form=signup.strip()),
                                                 encoding='utf-8', newline='\n')
        print('SignupForm', len(signup), 'bytes')


if __name__ == '__main__':
    main()
