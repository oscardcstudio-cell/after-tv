Projet After TV (VJ Rien). Tu travailles sur la source privée du projet, avec le vrai `tags.json` des loops, sur mon PC ou dans le dépôt source (sans doute `oscardcstudio-cell/vj-rien`). Le dépôt public `oscardcstudio-cell/after-tv` n'en est qu'une copie : il n'a ni les loops ni leurs tags.

## 1. Battle Africa en NSFW (je l'ai demandé 5 fois, ça ne tient jamais)
- Trouve la loop « battle africa » dans le `tags.json` source (dans le dernier manifest publié, elle était en colonne 175).
- Mets `nsfw: 1`, de préférence avec `scripts/aftertv/tagueur.py`.
- Trouve pourquoi les corrections précédentes n'ont pas tenu. Ma piste : elles ont été faites dans le manifest publié, qui est réécrit depuis `tags.json` à chaque déploiement. Corrige la source, pas seulement la sortie.
- Vérifie aussi les soirées : `visiteur.js` laisse passer les loops nsfw quand une soirée a le mode explicite (`nsfw: !!soiree && selectionSoiree && expliciteSoiree`). Dis-moi si Battle Africa peut encore sortir par là.

## 2. Retirer la loop « immeubles en symétrie »
- C'est une loop où des immeubles sont en miroir (symétrie). Je ne connais pas son nom.
- Cherche-la par le nom et les tags (immeuble, building, ville, symétrie, miroir…). Si tu as un doute, montre-moi les candidates (nom, colonne, vignette) avant de toucher à quoi que ce soit.
- Retire-la du manifest publié : soit `nsfw: 1`, soit un drapeau d'exclusion, soit en sortant le fichier du dossier. Dis-moi lequel tu as choisi.

## 3. Reporter dans la source ce qui a été fusionné dans le dépôt public
La PR #1 de `oscardcstudio-cell/after-tv`, fusionnée le 8/12/2026, a changé :
- `aftertv/site/visiteur.js` : « Paste a link » restait bloqué sur « Warming up » sur Firefox et Safari (pas de `navigator.userAgentData`, donc le moteur n'était jamais préchauffé). Sur ces navigateurs, le lien passe maintenant par le micro, comme sur téléphone (`lienParMicro`).
- `aftertv/site/interface.css` : le lien mutantradio.net du bloc « No sound is coming in » s'affichait en bleu par défaut. Il a maintenant le même style que `.credit-radio a`.
- `scripts/beatgrid/live.py` : moins de superposition. `CHANCE_SUPERPOSITION` passe de 0.3 à 0.15, `SUPERPOSITION_BARS` de (4, 8, 16) à (4, 8), `SUPERPOSITION_REPOS_BARS` de 8 à 16.
- `scripts/beatgrid/outils_auto.py` : `CHANCE_MASQUE` passe de 1/3 à 1/10.
- `aftertv/site/lien.e2e.mjs` : nouveau test « ordinateur sans capture ».

Si la source est synchronisée vers le dépôt public, reporte ces changements dans la source, sinon la prochaine synchro les écrasera.

## 4. Déployer et vérifier
- Lance `prepare.py`, l'envoi des médias vers R2 et `deploie.py`.
- Vérifie dans le `manifest.json` en ligne que Battle Africa et la loop des immeubles n'y sont plus.
- Vérifie que « Paste a link » est actif sur Firefox.
- Fais-moi un compte rendu court : ce qui est fait, ce qui ne l'est pas et pourquoi.
