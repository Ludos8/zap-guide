"""Prépare les sorties de séries de Netflix, Prime Video et Apple TV pour Zap : débuts de séries et de saisons, d'après TVmaze (CC BY-SA)."""
import datetime as dt, json, re, sys, time, urllib.error, urllib.request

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
    return {'v': 1, 'at': jour.isoformat(), 'source': 'TVmaze', 'series': sorted(l, key=lambda o: o['d'])}


if __name__ == '__main__':
    r = preparer(dt.datetime.now(dt.timezone.utc).date())
    with open('sorties.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(r, f, ensure_ascii=False, separators=(',', ':'))
    print('%d sorties, du %s au %s' % (len(r['series']), r['series'][0]['d'], r['series'][-1]['d']))
