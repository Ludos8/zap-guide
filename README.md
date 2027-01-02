# zap-guide

Programme TV des chaînes françaises, réduit aux quatre jours qui viennent, puis les soirées des grandes chaînes jusqu’à une semaine. Refait chaque nuit par GitHub.

- Source : [xmltvfr.fr](https://xmltvfr.fr) (projet [XML TV Fr](https://github.com/racacax/XML-TV-Fr)).
- Fichier : branche `guide`, `guide.xml`, au format XMLTV.
- `index.html` : page ouverte par le QR code de Zap, pour taper son abonnement sur un téléphone. Le formulaire est chiffré avant l'envoi, avec une clé qui n'est que dans le QR code.
- Un guide reçu vide ou trop court n'est pas publié : celui de la veille reste en place.

## Sorties des plateformes

Débuts de séries et de saisons sur Netflix, Disney+, Prime Video et Apple TV, pour les six semaines qui viennent, et films jusqu’à six mois. Refait deux fois par jour.

- France seulement. Films : date et plateforme françaises, titres et affiches de [TMDB](https://www.themoviedb.org). Séries : dates de [TVmaze](https://www.tvmaze.com) (licence [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)), présence en France, titres et affiches de TMDB. TMDB ne connaît pas l’offre française de Disney+ : ses séries originales sont gardées d’office. Ce dépôt utilise l’API de TMDB sans être approuvé ni certifié par TMDB.
- VOD : films récents à louer ou à acheter en France, d’après TMDB et [JustWatch](https://www.justwatch.com). Le jour d’arrivée n’est presque jamais donné : c’est alors celui où le film apparaît dans la liste, retenu dans `vus.json`.
- Fichiers : branche `sorties`, `sorties.json` et `vus.json`.
- Une liste trop courte n'est pas publiée : la précédente reste en place.
