# Ma trace

Traceur de randonnée qui route **en privilégiant l'ombre**. Chaque mètre marché hors couvert forestier coûte plus cher au routeur qu'un mètre sous les arbres, donc il accepte volontiers un détour pour rester au frais.

Né d'un besoin très concret : marcher dans les Vosges du Nord un jour à 34 °C.

Il récupère le réseau piéton et le couvert forestier depuis OpenStreetMap, pondère chaque arête du graphe par son exposition au soleil, route un Dijkstra à travers les points de passage et referme la boucle. En sortie : le pourcentage réel passé sous couvert, le mélange des revêtements, l'altimétrie et un GPX.

## Mise en route

```bash
pip install -e .          # router : requests et shapely suffisent
pip install -e ".[index]" # en plus, construire ses propres index (osmium)
cd web && npm install
```

## Pourquoi un index local

Le profilage a été sans appel. Sur une boucle de 13 km :

| Étape | Temps | Part |
|---|---|---|
| Overpass (réseau + forêt) | 447,6 s | **99,8 %** |
| Tout le calcul (GEOS, Dijkstra, stats) | 0,86 s | 0,2 % |

Le Dijkstra prend **30 ms**. Optimiser le calcul ne sert donc strictement à rien, le coût est entièrement dans l'attente d'un serveur distant. Réécrire le moteur en Rust ferait gagner, au mieux, quelques dizaines de millisecondes sur 448 secondes.

La vraie réponse est de télécharger les données une fois et de les interroger en local.

```bash
mkdir -p extracts && cd extracts
curl -O https://download.geofabrik.de/europe/france/alsace-latest.osm.pbf
curl -O https://download.geofabrik.de/europe/france/lorraine-latest.osm.pbf
# vérifier les .md5 fournis par geofabrik avant d'aller plus loin
cd .. && python3 -m cli.build_index --name vosges --label "Vosges du Nord"  
```

3 minutes, une seule fois. Résultat : **448 s devient 1,2 s**, soit un facteur 370, pour des tracés identiques au mètre près. Et plus aucun appel réseau pour router, donc ça marche hors ligne.

Sans `--bbox`, la zone est déduite de ce que les extraits déclarent eux-mêmes dans leur en-tête. Il faut ici les 2 extraits parce que les Vosges du Nord chevauchent la Moselle et le Bas-Rhin.

Plusieurs index cohabitent dans `data/index/`, un par massif. Chacun porte un `.meta.json` qui annonce sa portée, donc choisir le bon ne demande pas d'ouvrir les 20 mégaoctets des autres. Le routeur prend le plus petit index qui couvre entièrement la sortie, et repasse par Overpass quand aucun ne convient.

```bash
python3 -m cli.build_index --list
```

## Le même moteur dans un navigateur

Le site publié fait tourner `core/` tel quel, compilé en WebAssembly, sans rien à installer et sans serveur derrière. Le réseau et le couvert viennent d'Overpass, le Dijkstra tourne dans un worker, et le GPX se télécharge à la fin. C'est le même code qu'en ligne de commande, monté dans un système de fichiers virtuel.

Il manque le dénivelé et la durée. Il faut un modèle de terrain, et ceux qu'un navigateur peut interroger donnent l'altitude de la cime des arbres. Sur une boucle des Vosges du Nord, le D+ passait de 293 à 480 m. L'interface renvoie donc à la ligne de commande pour ces 2 chiffres.

```bash
cd web && npm run build    # recupere le runtime, recopie core/ et cli/, construit
```

## Tracer une boucle

L'interface web, où les points de passage se posent au clic sur la carte : 

```bash
cd web && npm run dev
```

Facultatif mais recommandé, dans un autre terminal, le moteur résident :

```bash
python3 -m cli.serve
```

Sans lui, chaque tracé relance un interpréteur Python et recharge les 20 Mo d'index :
2,4 s perdus à chaque clic. Le front le détecte tout seul et retombe sur l'ancien mode s'il n'est pas lancé, donc rien ne casse si vous l'oubliez.

| | tracé de 13 km avec altimétrie |
|---|---|
| process jetable, altimétrie froide | 15,1 s |
| process jetable, altimétrie en cache | 5,5 s |
| moteur résident, altimétrie en cache | **1,3 s** |

Les altitudes déjà interrogées sont mémorisées dans `data/cache/`, donc déplacer un seul point de passage ne rachète pas le relief de la partie inchangée.

Ou en ligne de commande :

```bash
python3 -m cli.generate --preset hanau-courte -o boucle
python3 -m cli.generate -w 49.008,7.535,Depart -w 49.005,7.565,Falkenstein -o perso
python3 -m cli.generate --list-presets
```

Le réglage qui compte est `--sun-penalty`. À 1 l'ombre est ignorée et on obtient le plus court chemin. À 4, la valeur par défaut, le routeur détourne volontiers de 200 m pour rester couvert.

`--pace-factor` ne change pas le tracé, seulement le temps annoncé : au-dessus de 1 si vous marchez moins vite que la référence.

`--max-sac` exclut strictement du graphe les chemins au-dessus de la difficulté choisie (par defaut T2, sur l'échelle T1 à T6 du Club alpin suisse que porte le tag `sac_scale`).

## Analyser une trace qu'on n'a pas tracée

Le même moteur sait lire un GPX venu d'ailleur et dire ce qu'il traverse : le couvert, les revêtements, le dénivelé, la durée. Aucune différence de traitement, c'est le même code qui répond, et les chiffres sont donc directement comparable.

```bash
python3 -m cli.analyse rando.gpx
python3 -m cli.analyse rando.gpx --no-elevation -o analyse
```

L'interface web accèpte le même fichier, par le bouton *Ouvrir un GPX*.

Rien n'est recalculé ni redressé : la trace est prise telle quelle, et chaque segment est racroché au chemin OSM qui passe dessous, à 25 m près. Au dela le segment est compté **hors réseau** plutôt que rattaché de force au chemin le plus proche, parmis tous ceux qui traînent autour.

2 détails qui comptent :

**L'ombre est lue sur le sol effectivement parcouru**, jamais sur le chemin reconnu dessous. Quel chemin passe sous une trace est une suposition, ou passe la trace n'en est pas une. La nuance parait mince, elle ne l'est pas sur un sentier qui longe une lisiere.

**Le réseau est chargé sans filtre de dificulté.** Une trace peut très bien franchir un passage coté T4, malgrés tout, et c'est justement ce qu'on veut apprendre en l'ouvrant.

Les altitudes que porte le fichier sont ignorés au profit d'EU-DEM. Un baromètre et un modèle de terrain ne mesurent pas la même chose, et les mélangers rendrait 2 traces incomparables.

## À lire avant de partir marcher

**Le balisage ne suit pas le GPX.** Le tracé emprunte le réseau OSM, pas forcément un itinéraire balisé. Naviguez au GPS, pas aux marques peintes sur les arbres.

**L'ombre est une approximation.** Elle vient des polygones forestiers d'OSM et de leur tag `leaf_type`, pas d'une mesure de densité ni de la course du soleil. La course du soleil est volontairement exclue : une trace calée sur une heure et une date serait périssable, or un GPX doit rester rejouable n'importe quel jour.

Ce qui est pris en compte, c'est ce qu'un couvert laisse passer en pleine feuillaison, sous peuplement fermé : **8 % sous résineux**, **16 % sous feuillus**, 12 % en foret mixte. Le cout d'un mètre au soleil est payé au prorata, donc le routeur préfère une plantation d'épicéas à une chênaie claire, ce qu'un marcheur sens avant de le lire.

Ces 2 chiffres valent donc pour la saison où l'on marche au soleil, de mai à septembre. Un feuillu sans ses feuilles n'abrite quasiment plus, et le tracé rendu en janvier reste celui d'un mois de juillet : c'est la limite du modèle.

> [Cescatti A. (1998)](https://doi.org/10.1051/forest:19980106), *Effects of needle clumping in shoots and crowns on the radiative regime of a Norway spruce canopy*, Annales des Sciences Forestières **55**, 89-102 : 4,9 % du rayonnement direct et 10,9 % du diffus sous un peuplement fermé de LAI 7,84.
>
> [Sercu B.K. *et al.* (2017)](https://doi.org/10.1002/ece3.3528), *How tree species identity and diversity affect light transmittance to the understory in mature temperate forests*, Ecology and Evolution **7**(24), 10861-10870 : après feuillaison, 15 % sous hêtre, 16 % sous chêne pédonculé, 19 % sous chêne rouge.

Les massifs `leaf_type=leafless` sont exclus du couvert. Sans tag, la valeur des feuillus (16 %) s'applique par défaut. L'interface distingue ainsi **sous couvert** (part du trajet sous arbres) et **exposition** (part du plein soleil reçue).

**Le dénivelé est estimé** (EU-DEM 25 m, rééchantillonnage tous les 20 m, filtre gaussien 25 m, seuil 1,5 m avec suivi des retournements pour conserver D+ - D- exact sur boucle fermée). La précision d'EU-DEM se dégrade sous couvert et en pente.

**La durée est celle de Tobler** (`V = 6 exp(-3,5 |S + 0,05|)` km/h, sans pauses), multipliée par le curseur d'allure.

## D'où viennent les données

OpenStreetMap (ODbL) pour le réseau, la forêt et le fond de carte. EU-DEM via
OpenTopoData pour l'altimétrie.
