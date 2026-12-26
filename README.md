<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="custom_components/qui_est_ou/brand/dark_logo@2x.png"><img src="custom_components/qui_est_ou/brand/logo@2x.png" alt="Qui est où" width="340"></picture></p>

<h1 align="center">📍 Qui est où pour Home Assistant</h1>

<p align="center"><b>Dans quelle pièce est chaque personne ? Un vrai capteur par habitant, avec les capteurs que tu as déjà.</b></p>

<p align="center">
  <a href="https://github.com/Dujonkev/qui-est-ou/releases"><img src="https://img.shields.io/github/v/release/Dujonkev/qui-est-ou?label=version&color=0b5fa5" alt="Dernière version"></a>
  <a href="https://github.com/Dujonkev/qui-est-ou/actions/workflows/validate.yaml"><img src="https://github.com/Dujonkev/qui-est-ou/actions/workflows/validate.yaml/badge.svg" alt="Validation"></a>
  <a href="https://dujonkev.github.io/mr-django-domotic/qui-est-ou.html"><img src="https://img.shields.io/badge/tuto-pas%20%C3%A0%20pas-FFD21F" alt="Tuto pas à pas"></a>
  <a href="https://forum.hacf.fr/t/86984"><img src="https://img.shields.io/badge/forum-HACF-18BCF2" alt="Sujet sur le forum HACF"></a>
  <a href="https://buymeacoffee.com/mrdjango"><img src="https://img.shields.io/badge/M'offrir%20un%20caf%C3%A9-FF813F?logo=buymeacoffee&logoColor=white" alt="M'offrir un café"></a>
</p>

<p align="center"><img src="docs/illustration.jpg" alt="Illustration de Qui est où" width="820"></p>

<p align="center"><i>English summary at the <a href="#-english">end of this page</a>.</i></p>

Un détecteur de mouvement voit **quelqu'un**, mais pas **qui**. Une montre dit **qui**, mais entend parfois la pièce d'à côté. Qui est où croise les deux, et explique sa réponse.

100 % local, sans compte ni abonnement. Aucune image n'est analysée : l'intégration lit seulement l'état de tes capteurs.

## 🚀 Installation

1. **Paramètres → Marketplace → Ajouter grâce à un lien** → colle `https://github.com/Dujonkev/qui-est-ou` → **Ajouter**.
2. Installe **Qui est où**, puis redémarre Home Assistant.
3. **Paramètres → Appareils et services → Ajouter une intégration → Qui est où**.

Prérequis : Home Assistant **2025.7** ou plus récent. Installation manuelle possible : copie `custom_components/qui_est_ou` dans `/config/custom_components/`.

À l'ajout, choisis tes **pièces** et **toutes les personnes** qui habitent là. Les caméras et détecteurs rangés dans chaque pièce sont trouvés tout seuls.

Ensuite, pour chaque personne, touche **Modifier** et ajoute sa montre ou son téléphone : c'est ce qui rend la réponse sûre.

## 🔎 Les indices

| Indice | D'où il vient | Son poids |
| --- | --- | --- |
| **Montre ou badge** | Capteur « Area » de [Bermuda](https://github.com/agittins/bermuda), ESPresense, mqtt_room | Très fort de près, faible de loin |
| **Téléphone** | Les mêmes capteurs | Moitié moins : un téléphone se pose |
| **Caméra** | Capteur « personne » de Frigate, ou tout capteur qui reconnaît une personne | Fort |
| **Lumière** | Capteur de luminosité d'une pièce sans fenêtre : lampe allumée = quelqu'un | Moyen |
| **Mouvement** | Détecteurs de mouvement et de présence | Faible |

Trois règles évitent les erreurs classiques :

- **Tu es seul** : les capteurs qui ne savent pas qui ils voient parlent forcément de toi, leur poids augmente.
- **Quelqu'un d'autre est déjà là** : si la montre de Noé est dans la chambre, le mouvement de la chambre est pour Noé, pas pour toi. Si la caméra Frigate y compte deux personnes, elle peut parler de toi aussi.
- **Plus aucun indice** : tu gardes ta pièce 30 minutes, avec une certitude qui baisse, puis la réponse devient « inconnu » au lieu d'inventer. Dans une chambre (réglage **On y dort**), tu y restes jusqu'à ce qu'un capteur te montre ailleurs.

Un chien ou un chat ne compte pas, tant que tu ne choisis pas un capteur qui le détecte. Avec Frigate, les capteurs « chien » et « chat » sont écartés d'office.

## 🧩 Entités

| Entité | Rôle |
| --- | --- |
| `sensor` **Pièce** (par personne) | Nom de la pièce, « Sorti » dehors. En attributs : `clues`, `sources`, `previous_room`, `area_id` |
| `sensor` **Certitude** (par personne) | De 5 à 99 % |
| `sensor` **Dans la pièce depuis** (par personne) | Heure d'arrivée |
| `sensor` **Personnes** (par pièce) | Nombre de personnes, prénoms dans l'attribut `names` |
| `binary_sensor` **Occupée** (par pièce) | Allumé quand une personne suivie est là |

## 📋 Carte fournie

| Thème clair | Thème sombre |
| :---: | :---: |
| <img src="docs/carte.png" alt="Carte Qui est où, thème clair" width="300"> | <img src="docs/carte-nuit.png" alt="Carte Qui est où, thème sombre" width="300"> |

Elle est chargée automatiquement. Sur ton tableau de bord : **Modifier → Ajouter une carte**, puis cherche « Qui est où ». En YAML :

```yaml
type: custom:qui-est-ou-card
```

Options : `title` (titre) et `rooms: false` pour cacher les pièces. Elle va bien avec [Plan 3D Maison](https://github.com/Dujonkev/plan-3d-maison), qui place chacun dans son logement en 3D.

## 💡 Lumières qui te suivent

Le blueprint [`lumieres_qui_suivent.yaml`](blueprints/automation/qui_est_ou/lumieres_qui_suivent.yaml) allume les lampes d'une pièce quand une personne y entre, et les éteint quand elle est vide. Le chien ne déclenche rien. Importe-le depuis **Paramètres → Automatisations → Blueprints**, puis crée une automatisation par pièce.

## ⚙️ Réglages

Dans **Configurer** : le temps d'attente avant de changer de pièce (5 s), la durée pendant laquelle un capteur éteint compte encore (60 s) et celle où la dernière pièce est gardée (30 min).

## ❓ En cas de souci

- **Il me place dans la mauvaise pièce** : regarde l'attribut `sources` du capteur **Pièce**, il donne les capteurs qui ont compté. Une montre entendue de loin par un seul récepteur trompe souvent : ajoute un récepteur Bluetooth, ou calibre-la dans Bermuda.
- **La certitude reste basse** : deux indices se contredisent, ou il n'y a qu'un détecteur de mouvement.
- **Une pièce Home Assistant n'est qu'un coin d'une autre** : dans la pièce, ajoute-la à « Autres pièces HA à compter ici ».
- **Autre chose** : ouvre une [issue](https://github.com/Dujonkev/qui-est-ou/issues) avec les diagnostics. Relis-les avant : ils contiennent les noms de tes capteurs et de tes pièces.

Ne t'en sers pas pour la sécurité d'une personne ou pour une alarme : la réponse est une estimation.

## 🇬🇧 English

Who is where gives one room sensor per person by combining clues you already have: Bluetooth watch or phone (Bermuda, ESPresense), person-detecting cameras, motion sensors and a light sensor. Anonymous clues are given to the person they best fit: a motion already explained by someone else's watch is not yours. Each answer comes with a confidence level and the clues used. It ships with a dashboard card and a blueprint for lights that follow people. Fully local, configured from the UI, English and French.

## Licence

[MIT](LICENSE). Projet personnel. L'illustration en haut de page a été créée avec Gemini ; les aperçus de la carte sont de vraies captures, avec des prénoms et des valeurs d'exemple.
