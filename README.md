# zap-guide

Programme TV des chaînes françaises, réduit aux quatre jours qui viennent, puis les soirées des grandes chaînes jusqu’à une semaine. Refait chaque nuit par GitHub.

- Source : [xmltvfr.fr](https://xmltvfr.fr) (projet [XML TV Fr](https://github.com/racacax/XML-TV-Fr)).
- Fichier : branche `guide`, `guide.xml`, au format XMLTV.
- `index.html` : page ouverte par le QR code de Zap, pour taper son abonnement sur un téléphone. Le formulaire est chiffré avant l'envoi, avec une clé qui n'est que dans le QR code.
- Un guide reçu vide ou trop court n'est pas publié : celui de la veille reste en place.

## Sorties des plateformes

Débuts de séries et de saisons sur Netflix, Prime Video et Apple TV, pour les six semaines qui viennent, et films jusqu’à six mois. Refait deux fois par jour.

- Séries : [TVmaze](https://www.tvmaze.com). Films : listes de films originaux de [Wikipédia en anglais](https://en.wikipedia.org/wiki/Lists_of_Netflix_original_films), titres français de [Wikidata](https://www.wikidata.org). TVmaze et Wikipédia sont sous licence [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Le fichier est diffusé sous la même licence.
- Si les listes de films ne se lisent plus, les séries sortent quand même.
- Fichier : branche `sorties`, `sorties.json`.
- Une liste trop courte n'est pas publiée : la précédente reste en place.
