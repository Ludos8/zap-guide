"""Prépare les sorties de Netflix, Disney+, Prime Video et Apple TV en France pour Zap.

Films : TMDB, qui donne pour la France le jour et la plateforme. Un film sans date française n'est pas gardé.
VOD : films du cinéma que TMDB (données JustWatch) dit à louer ou à acheter en France. Il ne donne presque jamais le jour : c'est alors celui où le film y apparaît, retenu dans vus.json.
Séries : jours de TVmaze, puis TMDB pour savoir si la plateforme les propose en France, leur titre français et leur affiche.
La clé TMDB vient des secrets du dépôt (TMDB_KEY) et n'est jamais écrite.
"""
import concurrent.futures as cf, datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

AVANT, APRES, LOIN = 7, 42, 180
PLATEFORMES = {'Netflix': 'netflix', 'Disney+': 'disney', 'Prime Video': 'prime', 'Apple TV': 'apple', 'Apple TV+': 'apple'}
SANS = {'Sports', 'Talk Show', 'News', 'Award Show'}
GENRES = {'Animation': 'Animation', 'Documentary': 'Documentaire', 'Reality': 'Téléréalité', 'Game Show': 'Jeu'}
LATIN = re.compile(r'[^\u0000-\u024f\u2000-\u20cf]')
# Numéros de ces plateformes chez TMDB : offre française, puis chaîne d'origine.
OFFRES, CHAINES = {'netflix': {8, 1796}, 'disney': {337}, 'prime': {119, 2100}, 'apple': {350}}, {'netflix': 213, 'disney': 2739, 'prime': 1024, 'apple': 2552}
# Une sortie numérique française porte le nom de la plateforme en note. « Apple TV Store » est un magasin.
NOTES = {'netflix': re.compile(r'netflix', re.I), 'disney': re.compile(r'disney ?(\+|plus)', re.I), 'prime': re.compile(r'prime video|amazon prime', re.I), 'apple': re.compile(r'apple tv(?! ?store)', re.I)}
CLE = os.environ.get('TMDB_KEY', '').strip()


def demander(adresse, entetes=None, pause=0):
    """Réponse, ou None si la page n'existe pas. L'adresse n'est jamais affichée : elle peut contenir la clé."""
    for essai in range(4):
        try:
            time.sleep(pause)
            return json.load(urllib.request.urlopen(urllib.request.Request(adresse, headers=dict({'User-Agent': 'zap-guide'}, **(entetes or {}))), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if essai == 3 or e.code == 401:
                raise
        except OSError:
            if essai == 3:
                raise
        time.sleep(5 * (essai + 1))


def tvmaze(chemin):
    return demander('https://api.tvmaze.com/' + chemin, pause=.55) or []  # Vingt demandes par dix secondes.


def tmdb(chemin, **q):
    jeton = CLE.count('.') == 2  # Le jeton d'accès convient aussi.
    if not jeton:
        q['api_key'] = CLE
    return demander('https://api.themoviedb.org/3/%s?%s' % (chemin, urllib.parse.urlencode(q)), {'Authorization': 'Bearer ' + CLE} if jeton else None) or {}


def affiche(o):
    return 'https://image.tmdb.org/t/p/w342' + o['poster_path'] if o.get('poster_path') else ''


def lisible(nom):
    """« High Korea: 약한 사람들 » : la partie illisible s'en va."""
    return re.sub(r'[\s:–-]+$', '', LATIN.sub('', nom or '')).strip()


def francais(f, nom, origine):
    """Titre français. Sans traduction, TMDB redonne le titre d'origine : on cherche alors un titre connu en France."""
    titre = lisible(f.get(nom))
    if not titre or titre == lisible(f.get(origine)):
        l = f.get('alternative_titles') or {}
        for a in l.get('titles') or l.get('results') or []:
            if a['iso_3166_1'] == 'FR' and lisible(a['title']) == a['title'] and not a.get('type'):
                return a['title']
    return titre


def net(o):
    return {k: v for k, v in o.items() if v}


# ---------- Films ----------

def film(i, debut, fin):
    """Une entrée par plateforme où ce film arrive en France."""
    f = tmdb('movie/%d' % i, language='fr-FR', append_to_response='release_dates,alternative_titles')
    dates = next((r['release_dates'] for r in (f.get('release_dates') or {}).get('results', []) if r['iso_3166_1'] == 'FR'), [])
    l, titre = {}, francais(f, 'title', 'original_title') or lisible(f.get('original_title'))
    for d in dates:
        jour = d['release_date'][:10]
        for p, note in NOTES.items():
            if d['type'] == 4 and note.search(d.get('note') or '') and debut <= jour <= fin and titre and not f.get('adult'):
                l[p] = min(jour, l.get(p, jour))
    genre = next((g['name'] for g in f.get('genres') or []), '')
    o = f.get('original_title') or ''
    return [net({'d': d, 'p': p, 't': titre, 'i': affiche(f), 'g': genre[:1] + genre[1:].lower(), 'o': o if o != titre else '', 'imdb': f.get('imdb_id') or ''}) for p, d in l.items()]


def films(jour):
    debut, fin = (jour - dt.timedelta(AVANT)).isoformat(), (jour + dt.timedelta(LOIN)).isoformat()
    ids, page, pages = [], 1, 1
    while page <= min(pages, 15):
        r = tmdb('discover/movie', region='FR', with_release_type=4, page=page, sort_by='popularity.desc', **{'release_date.gte': debut, 'release_date.lte': fin})
        ids += [x['id'] for x in r.get('results', [])]
        pages, page = r.get('total_pages', 1), page + 1
    with cf.ThreadPoolExecutor(6) as ex:
        return sorted((o for l in ex.map(lambda i: film(i, debut, fin), dict.fromkeys(ids)) for o in l), key=lambda o: (o['d'], o['t']))


# ---------- VOD ----------

VUS = 'https://raw.githubusercontent.com/Ludos8/zap-guide/sorties/vus.json'
# Magasins de vidéos en France, sous le nom que tout le monde connaît.
MAGASINS = {'Amazon Video': 'Prime Video', 'Apple TV Store': 'Apple TV', 'Apple TV': 'Apple TV', 'Canal VOD': 'Canal VOD', 'Orange VOD': 'Orange', 'Rakuten TV': 'Rakuten TV', 'YouTube': 'YouTube', 'Google Play Movies': 'Google Play', 'Premiere Max': 'Première Max', 'Pathé Home': 'Pathé Home', 'ARTE VOD': 'Arte VOD'}
ACHAT = re.compile(r'vod', re.I)


def louables(types, debut, fin):
    """Films à louer ou à acheter en France, sortis en France entre ces deux jours."""
    l, page, pages = [], 1, 1
    while page <= min(pages, 30):
        r = tmdb('discover/movie', region='FR', watch_region='FR', with_watch_monetization_types='rent|buy', with_release_type=types, page=page, sort_by='popularity.desc', **{'release_date.gte': debut, 'release_date.lte': fin})
        l += r.get('results', [])
        pages, page = r.get('total_pages', 1), page + 1
    return l


def louable(i, jour, vu):
    """vu : jour où le film est apparu, ou 0 s'il était déjà là la première fois."""
    f = tmdb('movie/%d' % i, language='fr-FR', append_to_response='release_dates,alternative_titles,watch/providers')
    dates = next((r['release_dates'] for r in (f.get('release_dates') or {}).get('results', []) if r['iso_3166_1'] == 'FR'), [])
    offre = ((f.get('watch/providers') or {}).get('results') or {}).get('FR') or {}
    noms = {o['provider_name'] for k in ('rent', 'buy') for o in offre.get(k, [])}
    cine = min([d['release_date'][:10] for d in dates if d['type'] in (2, 3)] or [''])
    # Sans note, ou « VOD » : une vraie sortie à l'achat ou à la location. Les autres notes sont des chaînes et des abonnements.
    connus = [d['release_date'][:10] for d in dates if d['type'] == 4 and (not (d.get('note') or '').strip() or ACHAT.search(d['note']))]
    sortie = min(connus or [''])
    titre, il_y_a = francais(f, 'title', 'original_title') or lisible(f.get('original_title')), lambda n: (jour - dt.timedelta(n)).isoformat()
    # Une ressortie d'un vieux film, ou un film à peine proposé, n'est pas une nouveauté.
    if not titre or f.get('adult') or len(noms) < 3 or (f.get('release_date') or '') < il_y_a(900) or not (cine > il_y_a(330) or not cine and sortie > il_y_a(120)):
        return None
    genre, o, titre = next((g['name'] for g in f.get('genres') or []), ''), f.get('original_title') or '', titre.strip('\u200e\u200f ')
    return net({'d': sortie or vu or '', 'p': 'vod', 't': titre, 'i': affiche(f), 'g': genre[:1] + genre[1:].lower(), 'o': o if o != titre else '', 'imdb': f.get('imdb_id') or '', 'c': cine, 'w': [n for n in dict.fromkeys(MAGASINS.values()) if any(MAGASINS.get(x) == n for x in noms)][:5]})


def vod(jour):
    debut, fin, avant = (jour - dt.timedelta(330)).isoformat(), (jour + dt.timedelta(APRES)).isoformat(), demander(VUS)
    cine = louables('2|3', debut, jour.isoformat())
    direct = louables('4', (jour - dt.timedelta(120)).isoformat(), fin)
    vus = dict(avant or {})
    for x in cine + direct:
        vus.setdefault(str(x['id']), jour.isoformat() if avant else 0)
    connus = [x for x in cine + direct if x.get('vote_count', 0) >= 20 or x.get('popularity', 0) >= 3]
    recents = [x['id'] for x in connus if str(vus[str(x['id'])]) > (jour - dt.timedelta(45)).isoformat()]
    ids = list(dict.fromkeys(recents + [x['id'] for x in direct if x in connus] + [x['id'] for x in cine if x in connus][:110]))
    with cf.ThreadPoolExecutor(6) as ex:
        l = [o for o in ex.map(lambda i: louable(i, jour, vus[str(i)]), ids) if o]
    if len(l) < 10:
        raise ValueError('liste trop courte')
    # Les derniers arrivés, puis les derniers passés au cinéma.
    l.sort(key=lambda o: (o.get('d', '') if o.get('d', '') > (jour - dt.timedelta(45)).isoformat() else '', o.get('c', '')), reverse=True)
    return l[:80], vus


# ---------- Séries ----------

def proche(a, b, jours):
    try:
        return abs((dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days) <= jours
    except (TypeError, ValueError):
        return False


def fiche(s, saison, jour):
    """La série chez TMDB : par son numéro public, sinon par son nom si la saison tombe à la même date."""
    x, lire = s.get('externals') or {}, lambda i: tmdb('tv/%d' % i, language='fr-FR', append_to_response='watch/providers,external_ids,alternative_titles')
    for numero, source in ((x.get('imdb'), 'imdb_id'), (x.get('thetvdb'), 'tvdb_id')):
        r = numero and tmdb('find/%s' % numero, external_source=source).get('tv_results')
        if r:
            return lire(r[0]['id'])
    for nom in dict.fromkeys((s['name'], lisible(s['name']))):
        for r in [x for langue in ('fr-FR', 'en-US') for x in tmdb('search/tv', query=nom, language=langue).get('results', [])[:5]]:
            if nom.lower() in ((r.get('name') or '').lower(), (r.get('original_name') or '').lower()):
                f = lire(r['id'])
                if proche(f.get('first_air_date'), jour, 7) or any(a['season_number'] == saison and proche(a.get('air_date'), jour, 7) for a in f.get('seasons', [])):
                    return f
    return None


def en_france(f, p):
    """Proposée en France par cette plateforme. Avant sa sortie, aucun pays n'est encore connu : seule une création de la plateforme, qui sort partout, est gardée."""
    pays = (f.get('watch/providers') or {}).get('results') or {}
    if p == 'disney' and 'FR' not in pays:
        pays = {}  # TMDB ne connaît pas l'offre française de Disney+, même pour ses séries sorties depuis des années.
    if pays:
        return any(o['provider_id'] in OFFRES[p] for k in ('flatrate', 'ads') for o in (pays.get('FR') or {}).get(k, []))
    return any(n['id'] == CHAINES[p] for n in f.get('networks') or [])


def serie(e):
    s = e['_embedded']['show']
    canal = s.get('webChannel') or {}
    p = PLATEFORMES[canal['name']]
    # Une chaîne liée à un pays : la sortie ne vaut que pour lui.
    if (canal.get('country') or {}).get('code') not in (None, 'FR'):
        return None
    f = fiche(s, e['season'], e['airdate'])
    if not f or not en_france(f, p):
        return None
    x, y = s.get('externals') or {}, f.get('external_ids') or {}
    titre = francais(f, 'name', 'original_name') or lisible(s['name'])
    if not titre:
        return None
    return f['id'], net({'d': e['airdate'], 'p': p, 't': titre, 's': e['season'], 'i': affiche(f) or (s.get('image') or {}).get('medium') or '', 'g': GENRES.get(s.get('type'), ''), 'o': s['name'] if s['name'] != titre else '',
                         'imdb': x.get('imdb') or y.get('imdb_id') or '', 'tvdb': x.get('thetvdb') or y.get('tvdb_id') or 0})


def oubliees(jour, vues):
    """Séries que TVmaze ne connaît pas encore : celles de TMDB qui n'ont qu'une seule chaîne, la plateforme."""
    debut, fin, l = (jour - dt.timedelta(AVANT)).isoformat(), (jour + dt.timedelta(APRES)).isoformat(), []
    for p, chaine in CHAINES.items():
        for page in (1, 2):
            for r in tmdb('discover/tv', with_networks=chaine, page=page, **{'air_date.gte': debut, 'air_date.lte': fin}).get('results', []):
                f = tmdb('tv/%d' % r['id'], language='fr-FR', append_to_response='watch/providers,external_ids,alternative_titles')
                titre = francais(f, 'name', 'original_name') if f else ''
                if not titre or [n['id'] for n in f.get('networks') or []] != [chaine] or {g['id'] for g in f.get('genres') or []} & {10763, 10767} or not en_france(f, p):
                    continue
                # Une création locale, sans titre français, ne sort souvent que dans son pays.
                if titre == lisible(f.get('original_name')) and f.get('original_language') not in ('fr', 'en'):
                    continue
                for a in f.get('seasons') or []:
                    if a['season_number'] > 0 and debut <= (a.get('air_date') or '') <= fin and (f['id'], a['season_number']) not in vues:
                        vues.add((f['id'], a['season_number']))
                        g, x, o = {k['id'] for k in f.get('genres') or []}, f.get('external_ids') or {}, lisible(f.get('original_name'))
                        l.append(net({'d': a['air_date'], 'p': p, 't': titre, 's': a['season_number'], 'i': affiche(f), 'g': 'Animation' if 16 in g else 'Documentaire' if 99 in g else 'Téléréalité' if 10764 in g else '',
                                      'o': o if o != titre else '', 'imdb': x.get('imdb_id') or '', 'tvdb': x.get('tvdb_id') or 0}))
                        print('  ajoutée par TMDB :', a['air_date'], p, titre, 'saison', a['season_number'])
    return l


def series(jour):
    debuts = {}
    for i in range(-AVANT, APRES + 1):
        for e in tvmaze('schedule/web?date=%s' % (jour + dt.timedelta(i))):
            s = e['_embedded']['show']
            if (s.get('webChannel') or {}).get('name') in PLATEFORMES and e.get('number') == 1 and e.get('season') and s.get('type') not in SANS:
                debuts.setdefault((s['id'], e['season']), e)
    l, vues = [], set()
    with cf.ThreadPoolExecutor(6) as ex:
        for e, r in zip(debuts.values(), ex.map(serie, debuts.values())):
            nom = '%s %s saison %s' % (e['airdate'], e['_embedded']['show']['name'], e['season'])
            if not r:
                print('  pas confirmée en France :', nom)
            elif (r[0], e['season']) in vues:
                print('  en double :', nom)
            else:
                vues.add((r[0], e['season']))
                l.append(r[1])
    return sorted(l + oubliees(jour, vues), key=lambda o: (o['d'], o['t']))


if __name__ == '__main__':
    if not CLE:
        sys.exit('Clé TMDB absente des secrets du dépôt (TMDB_KEY)')
    aujourdhui = dt.datetime.now(dt.timezone.utc).date()
    f, s = films(aujourdhui), series(aujourdhui)
    try:
        v, vus = vod(aujourdhui)
    except Exception as e:  # Les autres sorties n'attendent pas la VOD : sa dernière liste reste. Le détail n'est pas affiché, il peut contenir la clé.
        print('VOD gardée telle quelle :', type(e).__name__)
        v, vus = (demander(VUS.replace('vus.json', 'sorties.json')) or {}).get('vod', []), demander(VUS)
    print('%d séries, %d films et %d en VOD (%d suivis) ; sans affiche : %d' % (len(s), len(f), len(v), len(vus or {}), sum(1 for o in s + f + v if not o.get('i'))))
    # Mieux vaut garder le fichier de la veille qu'en publier un vide.
    if len(s) < 6 or not f:
        sys.exit('Trop peu de sorties')
    with open('sorties.json', 'w', encoding='utf-8', newline='\n') as sortie:
        json.dump({'v': 1, 'at': aujourdhui.isoformat(), 'source': 'TVmaze, TMDB', 'tmdb': 1, 'series': s, 'films': f, 'vod': v}, sortie, ensure_ascii=False, separators=(',', ':'))
    if vus:
        with open('vus.json', 'w', encoding='utf-8', newline='\n') as sortie:
            json.dump(vus, sortie, separators=(',', ':'))
