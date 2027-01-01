"""Prépare les sorties de Netflix, Prime Video et Apple TV pour Zap : débuts de séries et de saisons d'après TVmaze, films d'après Wikipédia et Wikidata (CC BY-SA et CC0)."""
import datetime as dt, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser

BASE = 'https://api.tvmaze.com/'
AVANT, APRES = 7, 42
PLATEFORMES = {'Netflix': 'netflix', 'Prime Video': 'prime', 'Apple TV': 'apple', 'Apple TV+': 'apple'}
SANS = {'Sports', 'Talk Show', 'News', 'Award Show'}
GENRES = {'Animation': 'Animation', 'Documentary': 'Documentaire', 'Reality': 'Téléréalité', 'Game Show': 'Jeu'}
LATIN = re.compile(r'[^\u0000-\u024f\u2000-\u20cf]')


def lire(chemin):
    for essai in range(4):
        try:
            time.sleep(.55)  # TVmaze accepte vingt demandes par dix secondes.
            demande = urllib.request.Request(BASE + chemin, headers={'User-Agent': 'zap-guide'})
            return json.load(urllib.request.urlopen(demande, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return []
            if essai == 3:
                raise
        except OSError:
            if essai == 3:
                raise
        time.sleep(5 * (essai + 1))


def titre(serie):
    """Le titre sorti en France s'il est connu, sinon le titre d'origine."""
    for a in lire('shows/%d/akas' % serie['id']):
        if (a.get('country') or {}).get('code') == 'FR' and a.get('name') and not LATIN.search(a['name']):
            return a['name'].strip()
    nom = serie['name'].strip()
    # « High Korea: 약한 사람들 » : la partie illisible s'en va.
    return re.sub(r'[\s:–-]+$', '', LATIN.sub('', nom)).strip() or nom


def sortie(e):
    s = e['_embedded']['show']
    ou = PLATEFORMES.get((s.get('webChannel') or {}).get('name'))
    if not ou or e.get('number') != 1 or not e.get('season') or s.get('type') in SANS:
        return None
    x, image = s.get('externals') or {}, s.get('image') or {}
    o = {'d': e['airdate'], 'p': ou, 't': titre(s), 's': e['season'], 'i': image.get('medium') or '', 'g': GENRES.get(s.get('type'), ''), 'imdb': x.get('imdb') or '', 'tvdb': x.get('thetvdb') or 0}
    if o['t'] != s['name']:
        o['o'] = s['name']
    return {k: v for k, v in o.items() if v}


# ---------- Films ----------

WIKI, DONNEES = 'https://en.wikipedia.org/w/api.php', 'https://www.wikidata.org/w/api.php'
MOIS = {m: i + 1 for i, m in enumerate('January February March April May June July August September October November December'.split())}
DATE = re.compile(r'(%s) (\d{1,2}), (20\d\d)' % '|'.join(MOIS))
RUBRIQUES = {'feature films': '', 'documentaries': 'Documentaire'}
STYLES = [('documentary', 'Documentaire'), ('animat', 'Animation'), ('horror', 'Horreur'), ('science fiction', 'Science-fiction'), ('fantasy', 'Fantastique'), ('western', 'Western'), ('romantic comedy', 'Comédie romantique'), ('thriller', 'Thriller'), ('action', 'Action'),
          ('war', 'Guerre'), ('crime', 'Policier'), ('biograph', 'Biographie'), ('comedy', 'Comédie'), ('roman', 'Romance'), ('drama', 'Drame'), ('adventure', 'Aventure')]


def wiki(base, **q):
    demande = urllib.request.Request(base + '?' + urllib.parse.urlencode(dict(q, format='json', formatversion=2)), headers={'User-Agent': 'zap-guide (https://github.com/Ludos8/zap-guide)'})
    time.sleep(.5)
    return json.load(urllib.request.urlopen(demande, timeout=40))


class Tableaux(HTMLParser):
    """Lignes des tableaux d'une page : (rubrique, [(texte, page liée)]). Une case étendue sur plusieurs lignes est répétée dans chacune."""
    def __init__(self):
        super().__init__()
        self.lignes, self.titre, self.dans, self.cases, self.reste, self.case, self.sourd = [], '', '', None, {}, None, 0

    def handle_starttag(self, t, attrs):
        a = dict(attrs)
        if t in ('sup', 'style', 'script') or t == 'span' and not self.sourd and 'editsection' in (a.get('class') or ''):
            self.sourd += 1
        elif self.sourd and t == 'span':
            self.sourd += 1
        if t in ('h2', 'h3'):
            self.dans, self.titre = t, ''
        elif t == 'table':
            self.reste = {}
        elif t == 'tr':
            self.cases = []
        elif t in ('td', 'th') and self.cases is not None:
            self.suite()
            self.case = ['', '', int(re.sub(r'\D', '', a.get('rowspan') or '') or 1)]
        elif t == 'a' and self.case and not self.sourd and not self.case[1] and (a.get('href') or '').startswith('/wiki/') and ':' not in a['href'][6:].replace(':_', ''):
            self.case[1] = urllib.parse.unquote(a['href'][6:].split('#')[0]).replace('_', ' ')

    def suite(self):
        while len(self.cases) in self.reste:
            n = len(self.cases)
            self.cases.append(self.reste[n][0])
            self.reste[n][1] -= 1
            if not self.reste[n][1]:
                del self.reste[n]

    def handle_endtag(self, t):
        if t in ('sup', 'style', 'script') or self.sourd and t == 'span':
            self.sourd = max(0, self.sourd - 1)
        if t == self.dans:
            self.dans = ''
        elif t in ('td', 'th') and self.case:
            x = (' '.join(self.case[0].split()), self.case[1])
            if self.case[2] > 1:
                self.reste[len(self.cases)] = [x, self.case[2] - 1]
            self.cases.append(x)
            self.case = None
        elif t == 'tr' and self.cases is not None:
            self.suite()
            self.lignes.append((self.titre.strip().lower(), self.cases))
            self.cases = None

    def handle_data(self, d):
        if self.sourd:
            return
        if self.dans:
            self.titre += d
        elif self.case:
            self.case[0] += d


def films(jour):
    """Films dont le jour de sortie est connu. Une page renommée ou une mise en page changée ne doit pas empêcher les séries de sortir."""
    debut, fin, l = jour - dt.timedelta(AVANT), jour + dt.timedelta(180), {}
    liens = [x['title'] for x in wiki(WIKI, action='parse', page='Lists of Netflix original films', prop='links', redirects=1)['parse']['links']]
    netflix = [t for t in liens if re.search(r'Netflix original films \((since )?(%d|%d)\)' % (jour.year, fin.year), t)]
    for ou, page in [('netflix', t) for t in netflix] + [('prime', 'List of Amazon Prime Video original films'), ('apple', 'List of Apple TV original films')]:
        t = Tableaux()
        t.feed(wiki(WIKI, action='parse', page=page, prop='text', redirects=1)['parse']['text'])
        for rubrique, cases in t.lignes:
            if rubrique not in RUBRIQUES or len(cases) < 3:
                continue
            quand = next((m for m in (DATE.search(c[0]) for c in cases[1:]) if m), None)
            if not quand:
                continue
            d, nom = dt.date(int(quand[3]), MOIS[quand[1]], int(quand[2])), cases[0][0].strip('"\u201c\u201d ')
            if debut <= d <= fin and nom:
                genre = ' '.join(c[0] for c in cases[1:3] if not DATE.search(c[0])).lower()
                l[(ou, nom)] = {'d': d.isoformat(), 'p': ou, 't': nom, 'g': RUBRIQUES[rubrique] or next((g for k, g in STYLES if k in genre), ''), 'page': cases[0][1]}
    l = list(l.values())
    # Titre français et numéro IMDb, quand Wikidata les a.
    pages, fiches = sorted({o['page'] for o in l if o['page']}), {}
    for i in range(0, len(pages), 50):
        q = wiki(WIKI, action='query', titles='|'.join(pages[i:i + 50]), prop='pageprops', ppprop='wikibase_item', redirects=1)['query']
        vers = {x['from']: x['to'] for k in ('normalized', 'redirects') for x in q.get(k, [])}
        ids = {p['title']: (p.get('pageprops') or {}).get('wikibase_item') for p in q['pages']}
        qs = {t: ids.get(vers.get(vers.get(t, t), vers.get(t, t))) for t in pages[i:i + 50]}
        if not any(qs.values()):
            continue
        e = wiki(DONNEES, action='wbgetentities', ids='|'.join(sorted({v for v in qs.values() if v})), props='labels|claims|sitelinks', languages='fr', sitefilter='frwiki')['entities']
        fiches.update({t: e[v] for t, v in qs.items() if v in e})
    for o in l:
        f = fiches.get(o.pop('page')) or {}
        # Le lien mène parfois à autre chose que le film : un groupe de musique, un roman.
        genres = [((c['mainsnak'].get('datavalue') or {}).get('value') or {}).get('id') for c in (f.get('claims') or {}).get('P31', [])]
        if not any(g in ('Q11424', 'Q24862', 'Q93204', 'Q202866', 'Q506240', 'Q29168811', 'Q20650540', 'Q24869') for g in genres):
            continue
        fr = ((f.get('sitelinks') or {}).get('frwiki') or {}).get('title') or ((f.get('labels') or {}).get('fr') or {}).get('value')
        fr = re.sub(r' \((?:film|documentaire|téléfilm)[^)]*\)$', '', fr or '')
        if fr and fr != o['t'] and not LATIN.search(fr):
            o['o'], o['t'] = o['t'], fr
        imdb = ((f['claims'].get('P345') or [{}])[0].get('mainsnak', {}).get('datavalue') or {}).get('value')
        if re.fullmatch(r'tt\d+', str(imdb)):
            o['imdb'] = imdb
    return sorted([{k: v for k, v in o.items() if v} for o in l], key=lambda o: (o['d'], o['t']))


def preparer(jour):
    vues, l = set(), []
    for i in range(-AVANT, APRES + 1):
        for e in lire('schedule/web?date=%s' % (jour + dt.timedelta(i))):
            cle = (e['_embedded']['show']['id'], e.get('season'))
            o = None if cle in vues else sortie(e)
            if o:
                vues.add(cle)
                l.append(o)
    # Mieux vaut garder le fichier de la veille qu'en publier un vide.
    if len(l) < 8:
        sys.exit('Trop peu de sorties : %d' % len(l))
    try:
        f = films(jour)
    except Exception as e:
        print('Films indisponibles : %s' % e)
        f = []
    return {'v': 1, 'at': jour.isoformat(), 'source': 'TVmaze', 'series': sorted(l, key=lambda o: o['d']), 'films': f}


if __name__ == '__main__':
    r = preparer(dt.datetime.now(dt.timezone.utc).date())
    with open('sorties.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(r, f, ensure_ascii=False, separators=(',', ':'))
    print('%d séries, du %s au %s, et %d films' % (len(r['series']), r['series'][0]['d'], r['series'][-1]['d'], len(r['films'])))
