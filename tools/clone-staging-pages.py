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
    (SummitVenues component) and the homepage sign-up form (EventSignup);
  * staging has one page per session and per speaker, all with the same
    markup. Here each kind is one template holding every page's content, and
    the link picks the entry: AgendaDetailPage.dc.html?session=day-1-lunch,
    SpeakerDetailPage.dc.html?speaker=brad-surak (staging's own slugs).

Run:  python tools/clone-staging-pages.py
"""
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html import unescape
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


# Pages whose remaining staging links are detail pages: page -> URL parameter.
DETAIL_PARAM = {'agenda': 'session', 'speakers': 'speaker'}


def map_link(m, page=None):
    url = m.group(1)
    path = url.replace(ORIGIN, '')
    key = path.strip('/').split('#')[0]
    if path in ('', '/'):
        return 'href="Main.dc.html"'
    if key == 'contact-us':
        return 'href="ContactPage.dc.html"'
    if key in LINK_KEYS:
        return 'href="{{L.' + LINK_KEYS[key] + '}}"'
    if page in DETAIL_PARAM and re.fullmatch(r'/[\w-]+/', path):
        param = DETAIL_PARAM[page]
        return 'href="{{L.' + param + '}}?' + param + '=' + key + '"'
    if path.startswith('/'):
        return 'href="' + ORIGIN + path + '"'
    return m.group(0)


def clean(html, page=None):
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
    body = re.sub(r'href="((?:' + re.escape(ORIGIN) + r')?/[^"]*|' + re.escape(ORIGIN) + r')"', lambda m: map_link(m, page), body)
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
      tech: { involved: 'GetInvolvedPage.dc.html', visit: 'VisitPage.dc.html', agenda: 'AgendaPage.dc.html', speakers: 'SpeakersPage.dc.html', partners: 'PartnersPage.dc.html', register: 'RegisterPage.dc.html', session: 'AgendaDetailPage.dc.html', speaker: 'SpeakerDetailPage.dc.html' },
      finance: { involved: 'FinanceGetInvolved.dc.html', visit: 'FinanceVisit.dc.html', agenda: 'FinanceAgenda.dc.html', speakers: 'FinanceSpeakers.dc.html', partners: 'FinancePartners.dc.html', register: 'FinanceRegister.dc.html', session: 'FinanceAgendaDetail.dc.html', speaker: 'FinanceSpeakerDetail.dc.html' }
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


# --- Agenda and Speakers detail pages -------------------------------------

DETAIL_BODY = 'wp-singular post-template-default single single-post single-format-standard wp-theme-SSWS_vj'
UPLOADS = '/wp-content/uploads/2025/01/'
# Round icons (navy disc, white glyph) recoloured per summit: accent disc, navy glyph.
DETAIL_ICONS = ['Date-1-1', 'Clock-Icon-1-1', 'Defence-Space-Theatre-icon-1-1',
                'Commercial-Space-Operational-Space-icon-1-1', 'Linkedin-hover-3', 'Link-hover-1-1-1']


def detail_icons():
    for name in DETAIL_ICONS:
        svg = fetch(ORIGIN + UPLOADS + name + '.svg')
        assert '#22366A' in svg and '#fff' in svg, name
        for key, colour in SUMMIT_ACCENT.items():
            out = ROOT / 'assets' / 'img' / 'detail' / key / (name + '.svg')
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(svg.replace('#fff', '#131A3F').replace('#22366A', colour), encoding='utf-8', newline='\n')


def icon_pair(name, attrs):
    """Both summit versions; the template's CSS shows the one for the page's theme."""
    return ''.join('<img src="assets/img/detail/%s/%s.svg" %s>' % (key, name, attrs.replace('class="', 'class="icon-' + key + ' '))
                   for key in SUMMIT_ACCENT)


AGENDA_DETAIL = """<section class="agenda-detail bg-white">
	<div class="container-fluid big-container">
		<div class="row">
			<div class="col-lg-11 mx-auto">
				<div class="top-wrap">
				<div class="row">
					<div class="col-xl-8 col-lg-7 align-self-center">
						<h1 class="dark-blue">{{d.title}}</h1>
					</div>
					<div class="col-xl-4 col-lg-4 align-self-center">
						<div class="side-wrap">
							<div class="social-share">
								<div class="links"><a class="in-icon social-icon" target="_blank" href="{{d.linkedin}}" title="Share on LinkedIn">""" + icon_pair('Linkedin-hover-3', 'class="hover" alt="Share on LinkedIn"') + """</a></div>
								<div class="links"><a href="{{d.url}}" class="copy-link social-icon" title="Copy link">""" + icon_pair('Link-hover-1-1-1', 'class="hover" alt="Copy link"') + """</a></div>
							</div>
							<div class="back-link">
								<a href="{{L.agenda}}">Back</a>
							</div>
						</div>
					</div>
				</div>
				</div>
				<div class="event-details">
					<sc-for list="{{d.meta}}" as="m"><span class="events {{m.k}}">{{m.v}}</span>&#8203; </sc-for>
				</div>
				{{d.content}}
				<sc-if value="{{d.speakersTitle}}"><h2 class="d-blue f-sec-title f-sec-title-blue speaker-title text-center">EVENT SPEAKERS</h2></sc-if>
				<div class="row"></div>
				<div class="loadmore-cta-wrap mt-4">
					<div class="cta-wrap text-center">
						<a class="main-cta" id="load1">LOAD MORE</a>
					</div>
				</div>
				<div class="event-img-wrap"></div>
			</div>
		</div>
	</div>
</section>
"""

SPEAKER_DETAIL = """<section class="speaker-detail bg-white">
	<div class="container-fluid big-container">
		<div class="row">
			<div class="col-lg-11 mx-auto">
				<div class="single-speaker-content bg-white">
					<div class="row">
						<div class="col-lg-3 col-md-4 align-self-center">
							{{d.photo}}
						</div>
						<div class="col-lg-9 col-md-8 align-self-center">
							<div class="top-wrap">
								<h1 class="speaker-name dark-blue sub-para-title">{{d.name}}</h1>
								<div class="d-flex link-back">
									<sc-if value="{{d.linkedin}}"><div class="links"><a href="{{d.linkedin}}" target="_blank">""" + icon_pair('Linkedin-hover-3', 'class="img-fluid" alt="LinkedIn" width="100" height="100"') + """</a></div></sc-if>
									<div class="back">
										<a href="{{L.speakers}}" class="prev-link">Back</a>
									</div>
								</div>
							</div>
							<p class="desig sub-text space-blue">{{d.role}}</p>
							<p class="company sub-text desg"><span class="it-text">{{d.company}}</span></p>
							<p class="company sub-text desg"><span class="it-text"><sc-if value="{{d.site}}"><a target="_blank" href="{{d.site}}">{{d.site}}</a></sc-if></span></p>
							{{d.content}}
						</div>
					</div>
				</div>
			</div>
		</div>
	</div>
</section>
<section class="speaker-sec meet-team speaker-summary speaker-detail-slide">
	<div class="container-fluid big-container">
		<div class="row">
			<h3 class="hide-title">SPEAKERS</h3>
			<h2 class="white text-center f-sec-title f-sec-title-white">OTHER SPEAKERS</h2>
			<div class="col-lg-12 ms-auto spea-wrap">
				<div class="speaker-slider-wrap">
					<sc-for list="{{d.others}}" as="o"><div class="speaker-slide">
						<a href="{{L.speaker}}?speaker={{o.slug}}">
							<div class="speakers-list speaker-details-wrap text-center">
								<div class="spea-img-wrap">
									{{o.photo}}
								</div>
								<p class="name white">{{o.name}}</p>
								<p class="desig white sub-text">{{o.role}}</p>
								<p class="company white sub-text desg"><span class="it-text">{{o.company}}</span></p>
								<div class="pl-wrap">
									<img class="plus" src="ORIGIN/wp-content/uploads/2024/07/Plus-1-1.svg" alt="">
								</div>
							</div>
						</a>
					</div></sc-for>
				</div>
			</div>
		</div>
	</div>
</section>
""".replace('ORIGIN', ORIGIN)

AGENDA_JS = """    d.url = location.href;
    d.linkedin = 'https://www.linkedin.com/shareArticle?mini=true&title=' + encodeURIComponent(d.title) + '&url=' + encodeURIComponent(d.url);
    d.content = html('entry-content', d.body);"""
SPEAKER_JS = """    // Built here because a bound <img src> would be fetched unbound first.
    const photo = (x, size) => React.createElement('img', Object.assign({ className: 'speaker-img', src: x.img, alt: x.name }, size));
    d.photo = photo(d, { width: 100, height: 100 });
    // Staging's slider: the first 16 speakers of the Speakers page, without this one.
    d.others = ITEMS.filter((x) => x.slug !== d.slug).slice(0, 16).map((x) => Object.assign({}, x, { photo: photo(x) }));
    d.content = html('cont', d.body);"""

DETAIL_SCRIPT = """<script type="text/x-dc" data-dc-script data-props='{"summit":{"editor":"enum","options":["tech","finance"],"default":"tech"},"$preview":{"width":1440,"height":@HEIGHT@}}'>
// Every staging @PARAM@ page's content. The first entry shows when the link names none.
const ITEMS = [
@ITEMS@
];
const html = (cls, body) => React.createElement('div', { className: cls, dangerouslySetInnerHTML: { __html: body } });
class Component extends DCLogic {
  renderVals() {
    const summit = this.props.summit === 'finance' ? 'finance' : 'tech';
@LINKS@
    const slug = new URLSearchParams(location.search).get('@PARAM@');
    const d = Object.assign({}, ITEMS.find((x) => x.slug === slug) || ITEMS[0]);
@EXTRA@
    return { c: { key: summit }, L: L[summit], d };
  }
}
</script>"""


def text(html):
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', '', html))).strip()


def rich(html):
    """Body copy with only its real formatting: no Word/WordPress spans or attributes."""
    html = re.sub(r'<(?!/?(?:p|br|a|ul|ol|li|strong|em|b|i|h[2-6])\b)[^>]*>', '', html)
    def tag(m):
        href = re.search(r'\shref="([^"]*)"', m.group(2)) if m.group(1) == 'a' else None
        return '<' + m.group(1) + (' href="' + href.group(1) + '" target="_blank" rel="noopener"' if href else '') + '>'
    html = re.sub(r'<(\w+)(\s[^>]*)?/?>', lambda m: tag(m) if m.group(2) else '<' + m.group(1) + '>', html)
    return re.sub(r'\s+', ' ', html).strip()


def grab(pattern, page):
    m = re.search(pattern, page, re.S)
    return m.group(1) if m else ''


def content_of(page):
    body = page[page.find('</header>'):page.find('<footer')]
    return re.sub(r'<img\b[^>]*>', lazy_img, re.sub(r'<noscript>.*?</noscript>', '', body, flags=re.S))


def session_item(slug, page):
    page = content_of(page)
    assert 'speaker-details-wraper' not in page, slug + ': session now lists speakers; add them to AGENDA_DETAIL'
    details = page[page.index('class="event-details"'):page.index('class="entry-content')]
    return {'slug': slug, 'title': text(grab(r'<h1[^>]*>(.*?)</h1>', page)),
            'meta': [{'k': k, 'v': text(v)} for k, v in re.findall(r'<span class="events ([\w-]+)"[^>]*>(.*?)</span>', details, re.S)],
            'body': rich(grab(r'class="entry-content[^>]*>(.*?)</div>', page)),
            'speakersTitle': 'EVENT SPEAKERS' in page}


def speaker_item(slug, page):
    page = content_of(page)
    top = page[:page.index('</section>')]
    companies = re.findall(r'<p class="company[^>]*>(.*?)</p>', top, re.S)
    assert len(companies) == 2, slug
    item = {'slug': slug, 'name': text(grab(r'<h1[^>]*>(.*?)</h1>', top)), 'role': text(grab(r'<p class="desig[^>]*>(.*?)</p>', top)),
            'company': text(companies[0]), 'site': grab(r'href="([^"]+)"', companies[1]),
            'linkedin': grab(r'<div class="links">\s*<a href="([^"]+)"', top),
            'img': grab(r'class="speaker-img"[^>]*?\ssrc="([^"]+)"', top) or grab(r'src="([^"]+)"[^>]*class="speaker-img"', top),
            'body': rich(grab(r'<div class="cont">(.*?)</div>', top))}
    return item, re.findall(r'<div class="speaker-slide">\s*<a href="' + re.escape(ORIGIN) + r'/([^/"]+)/"', page)


# list page -> (template, Finance wrapper, label, reference page shown by default, markup, extra JS, preview height)
DETAILS = {
    'agenda': ('AgendaDetailPage', 'FinanceAgendaDetail', 'Agenda Detail', 'day-1-lunch', AGENDA_DETAIL, AGENDA_JS, 1180),
    'speakers': ('SpeakerDetailPage', 'FinanceSpeakerDetail', 'Speaker Detail', 'air-cmdre-wendy-rothery', SPEAKER_DETAIL, SPEAKER_JS, 1840),
}


def build_details(path, slugs):
    tpl, fin, label, ref, markup, extra, height = DETAILS[path]
    param = DETAIL_PARAM[path]
    with ThreadPoolExecutor(6) as pool:
        pages = list(pool.map(lambda s: fetch(ORIGIN + '/' + s + '/'), slugs))
    if path == 'agenda':
        items = [session_item(s, p) for s, p in zip(slugs, pages)]
    else:
        items = []
        for s, p in zip(slugs, pages):
            item, others = speaker_item(s, p)
            assert others == [x for x in slugs if x != s][:16], s + ': slider no longer follows the Speakers page order'
            items.append(item)
    assert items[0]['slug'] == ref, items[0]['slug']
    rows = ',\n'.join('  ' + json.dumps(i, ensure_ascii=False).replace('</', '<\\/') for i in items)
    script = DETAIL_SCRIPT
    for k, v in (('HEIGHT', str(height)), ('PARAM', param), ('LINKS', LINKS_JS), ('EXTRA', extra), ('ITEMS', rows)):
        script = script.replace('@' + k + '@', v)
    html = TEMPLATE.format(origin=ORIGIN, path=ref, active=path, body_class=DETAIL_BODY, body=markup, height=height, links='',
                           title='Summit ' + label + ' page', header_summit='{{c.key}}', stg_theme=' stg-{{c.key}}', after='',
                           note='Only the theme colours differ per summit.')
    a, b = html.index('<script type="text/x-dc"'), html.rindex('</script>') + len('</script>')
    (ROOT / (tpl + '.dc.html')).write_text(html[:a] + script + html[b:], encoding='utf-8', newline='\n')
    (ROOT / (fin + '.dc.html')).write_text(
        WRAPPER.format(title='Finance Summit – ' + label, template=tpl, height=height), encoding='utf-8', newline='\n')
    print(tpl, len(items), param + 's')


HEIGHTS = {'get-involved': 5250, 'visit': 5830, 'agenda': 3890, 'speakers': 3670,
           'sponsors-partners': 1920, 'register': 2040, 'contact-us': 4850}


def main():
    signup = None
    detail_icons()
    with ThreadPoolExecutor(4) as pool:
        pages = dict(zip(PAGES, pool.map(lambda p: fetch(ORIGIN + '/' + p + '/'), PAGES)))
    for path, (tpl, fin, active, label) in PAGES.items():
        page = pages[path]
        body_class = re.search(r'<body class="([^"]*)"', page).group(1)
        body = clean(page, path)
        body, form = extract_signup(body)
        signup = signup or form
        theme_icons(body)
        if path in DETAILS:
            param = DETAIL_PARAM[path]
            build_details(path, list(dict.fromkeys(re.findall(r'\?' + param + r'=([\w-]+)"', body))))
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
