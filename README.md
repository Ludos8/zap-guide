# zap-guide

Programme TV des chaînes françaises, réduit aux quatre jours qui viennent, puis les soirées des grandes chaînes jusqu’à une semaine. Refait chaque nuit par GitHub.

- Source : [xmltvfr.fr](https://xmltvfr.fr) (projet [XML TV Fr](https://github.com/racacax/XML-TV-Fr)).
- Fichier : branche `guide`, `guide.xml`, au format XMLTV.
- `index.html` : page ouverte par le QR code de Zap, pour taper son abonnement sur un téléphone. Le formulaire est chiffré avant l'envoi, avec une clé qui n'est que dans le QR code.
- Un guide reçu vide ou trop court n'est pas publié : celui de la veille reste en place.
