"""Prépare le guide TV de Zap : le guide gratuit de xmltvfr.fr, réduit à ce que Zap affiche : quatre jours entiers, puis les soirées des grandes chaînes."""
import datetime as dt, gzip, html, re, sys, unicodedata, urllib.request
from xml.sax.saxutils import escape

SOURCE = 'https://xmltvfr.fr/xmltv/xmltv_fr.xml.gz'
JOURS = 4
# Au-delà, jusqu'à neuf jours : seulement les soirées des chaînes du Programme TV de Zap (mêmes noms que Tele.MAIN et Tele.INFO, dans tele.js).
SOIREES = 9
GRANDES = set('''tf1 france2 france3 france4 france5 m6 arte w9 tmc tfx gulli cstar t18 novo19 tf1seriesfilms lachainelequipe lequipe 6ter
rmcstory rmcdecouverte rmclife cherie25 bfmtv cnews lci franceinfo lcp lcppublicsenat publicsenat'''.split())
RESUME = 600
VIDE = re.compile(r"(vivez en direct les |pas de diffusion|programmes? à venir|programmes? (non|terminé))", re.I)
PROGRAMME = re.compile(r'<programme\b([^>]*)>(.*?)</programme>', re.S)
CHAINE = re.compile(r'<channel id="([^"]+)">\s*<display-name[^>]*>(.*?)</display-name>', re.S)


def attribut(texte, nom):
    m = re.search(nom + r'="([^"]*)"', texte)
    return m.group(1) if m else ''


def balise(texte, nom):
    m = re.search(r'<%s\b[^>]*>(.*?)</%s>' % (nom, nom), texte, re.S)
    return html.unescape(m.group(1)).strip() if m else ''


def heure(s):
    return dt.datetime.strptime(s, '%Y%m%d%H%M%S %z')


def nom(s):
    s = unicodedata.normalize('NFD', html.unescape(s).lower().replace('&', ' et ').replace('+', ' plus '))
    return re.sub('[^a-z0-9]', '', s)


def preparer(xml, maintenant):
    debut, fin = maintenant - dt.timedelta(hours=8), maintenant + dt.timedelta(days=JOURS)
    loin = maintenant + dt.timedelta(days=SOIREES)
    grandes = {c for c, n in CHAINE.findall(xml) if nom(n) in GRANDES or nom(n).startswith('canalplus')}
    lignes, vues, dernier = [], set(), debut
    for m in PROGRAMME.finditer(xml):
        a, z, chaine = attribut(m[1], 'start'), attribut(m[1], 'stop'), attribut(m[1], 'channel')
        try:
            de, vers = heure(a), heure(z)
        except ValueError:
            continue
        titre = balise(m[2], 'title')
        soir = chaine in grandes and de < loin and (de.hour >= 19 or de.hour < 3)
        if vers <= debut or de >= fin and not soir or not titre or VIDE.match(titre):
            continue
        sous, resume = balise(m[2], 'sub-title'), balise(m[2], 'desc')
        if len(resume) > RESUME:
            resume = resume[:RESUME].rsplit(' ', 1)[0] + '…'
        vues.add(chaine)
        if de < fin:
            dernier = max(dernier, vers)
        ligne = '<programme start="%s" stop="%s" channel="%s"><title>%s</title>' % (a, z, chaine, escape(titre))
        if sous:
            ligne += '<sub-title>%s</sub-title>' % escape(sous)
        if resume:
            ligne += '<desc>%s</desc>' % escape(resume)
        lignes.append(ligne + '</programme>')
    chaines = ['<channel id="%s"><display-name>%s</display-name></channel>' % c for c in CHAINE.findall(xml) if c[0] in vues]
    # Mieux vaut garder le fichier de la veille qu'en publier un vide ou périmé.
    if len(chaines) < 100 or len(lignes) < 5000 or dernier < maintenant + dt.timedelta(days=1):
        sys.exit('Guide reçu trop court : %d chaînes, %d programmes, jusqu’au %s' % (len(chaines), len(lignes), dernier))
    print('%d chaînes, %d programmes, jusqu’au %s' % (len(chaines), len(lignes), dernier))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Source : xmltvfr.fr (XML TV Fr) -->\n<tv>\n' + '\n'.join(chaines + lignes) + '\n</tv>\n'


if __name__ == '__main__':
    demande = urllib.request.Request(SOURCE, headers={'User-Agent': 'zap-guide'})
    brut = gzip.decompress(urllib.request.urlopen(demande, timeout=120).read()).decode('utf-8')
    with open('guide.xml', 'w', encoding='utf-8', newline='\n') as f:
        f.write(preparer(brut, dt.datetime.now(dt.timezone.utc)))
