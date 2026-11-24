# 🎸 TONEX Control

![TONEX Control](docs/banner.jpg)

Interface web locale pour piloter la **pédale IK Multimedia TONEX Pedal** en MIDI, depuis un téléphone, un Raspberry Pi 5 ou un Pi Zero 2 W — **y compris en concert, sans Internet**.

![Interface, thème Dark Pro](docs/screen-dark.png)

---

## Pourquoi ce projet

La pédale TONEX se pilote via un menu minuscule et un écran de 4 cm. L'éditeur officiel (TONEX Editor) nécessite un PC/Mac relié en USB. Ce projet propose une **télécommande web** qui :

- tient sur un téléphone, ouverte dans le navigateur,
- parle directement à la pédale en **MIDI (CC + Program Change)** via USB,
- fonctionne **sur un hotspot Wi-Fi local, sans aucune connexion Internet**,
- récupère les **150 presets** de la pédale et leurs noms réels.

Aucune application à installer sur le téléphone : un navigateur suffit.

---

## Fonctionnalités

### 🎛️ Contrôle complet de la pédale

| Bloc | Paramètres | MIDI |
|---|---|---|
| Ampli | Gain, Model Volume, Presence, Depth, Resonance, Global | CC 102 / 103 / 106 / 107 / 108 / 122 |
| Égaliseur | Bass, Mid, Treble + fréquences & Mid Q | CC 23 / 25 / 28 (+ 24 / 27 / 29 / 26) |
| Noise Gate | Threshold, Release, Depth + on/off | CC 14 / 16 / 17 + 15 |
| Compresseur | Threshold, Level, Attack + on/off | CC 19 / 20 / 21 + 18 |
| Modulation | Rate, Depth, Level + on/off + type (Chorus/Tremolo/Phaser/Flanger/Rotary) | CC 35 / 36 / 37 + 32 + 33 |
| Delay | Time, Feedback, Mix + on/off + type (Digital/Tape) + Sync | CC 5 / 6 / 8 + 2 + 3 / 94 |
| Reverb | Mix, Time, Color, Pre-delay + on/off + type (Spring 1-4, Room, Plate) | CC 104 / 76 / 78 / 77 + 75 + 85 |
| Cab / Mics | Cab resonance, Mic 1 & 2 (type, X, Z), mix des micros | CC 108 / 109-115 |
| Presets | Chargement d'un slot 1-150 | Program Change |

> Les mappings suivent la spécification officielle publiée par IK (voir [midi.guide](https://midi.guide/d/ik-multimedia/tonex-pedal/)), et non les numéros « historiques » souvent erronés qu'on trouve en ligne.

### 🥾 Stomps

- **12 pads** (A→L) sur la version Pi Zero, **9** sur la version Pi 5
- Appui simple : charge le preset associé (Program Change)
- **Appui long** : ouvre l'assistant d'assignation (capture 1-150, nom, couleur néon)
- **💾 SAVE** : mémorise la configuration courante (tous les réglages) dans le dernier pad touché
- Couleurs personnalisables par pad (10 néons), visibles même pad inactif

### 🎨 7 thèmes

Palette en haut de l'écran, choix mémorisé par appareil :

| Thème | Ambiance |
|---|---|
| Dark Pro | graphite / ambre (par défaut) |
| Vintage Amp | tweed / cuivre |
| Neon Cyber | bleu nuit / turquoise |
| Studio White | clair / bleu (lisible en plein jour) |
| Live Concert | noir / vert, contraste maxi scène |
| Vice City | mauve / rose néon (Miami 86) |
| Cyberpunk | noir / jaune acide |

![Sélecteur de thèmes](docs/themes.png)

### 📶 Mode concert hors-ligne (Pi Zero 2 W)

La page du Pi Zero est **100 % autonome** :

- CSS Tailwind **compilé et intégré** (30 Ko) — plus de CDN
- Polices **embarquées en base64** (Hanken Grotesk + JetBrains Mono)
- Icônes en **SVG inline**
- **Zéro requête sortante** : testée avec tout Internet bloqué, rendu identique

Le Pi Zero crée son propre hotspot `Pi2w-Tonex`. Un **portail captif** redirige `http://192.168.54.1` (ou n'importe quel nom, via DNS local) directement vers l'interface.

### 🔌 Robustesse MIDI

- **Auto-détection du port MIDI** (`hw:X,0,0`) : le numéro change à chaque rebranchement USB, c'était la cause n°1 des « réglages qui ne répondent plus »
- Lecture des **150 noms de presets** depuis la pédale (protocole CDC série, cache disque)
- Serveur **multi-thread** : plusieurs requêtes simultanées (potards, presets, statut) sans blocage

### 📊 Divers

- Barre de statut dans l'en-tête : IP, port MIDI, latence, état de la pédale
- **EXPORT / IMPORT** de la configuration complète (JSON)
- Bascule automatique en hotspot si aucune box n'est trouvée au démarrage

---

## Comment ça marche

![Architecture](docs/architecture.png)

Le téléphone n'a **aucune application** : il ouvre une page servie par le Raspberry Pi.
Le Pi traduit les actions de l'interface en messages MIDI envoyés à la pédale par USB.
Tout reste sur le réseau local — en concert, le Pi crée son propre Wi-Fi et il n'y a
**aucun paquet qui sort** vers Internet.

---

## Matériel testé

| Cible | Statut |
|---|---|
| Raspberry Pi 5 + TONEX Pedal (USB) | ✅ usage principal |
| Raspberry Pi Zero 2 W + TONEX Pedal | ✅ mode concert (hotspot) |
| Téléphone Android (navigateur) | ✅ 273 → 430 px de large |
| PC / Mac (navigateur) | ✅ |

---

## Installation

### 1. Dépendances

```sh
sudo apt install python3-serial alsa-utils
```

### 2. Règles udev (bind série + MIDI de la pédale)

La pédale expose deux interfaces USB (audio/MIDI + port série CDC). Les scripts de `tonex-init` réalisent le bind automatiquement au branchement.

### 3. Lancer un serveur

```sh
python3 tonex.py        # port 8069, interface 8 stomps
```

Puis ouvrir `http://<ip-du-pi>:8069`.

### Variantes

| Fichier | Port | Interface |
|---|---|---|
| `tonex.py` | 8069 | 8 stomps, design d'origine |
| `tonex_v14.py` | 8071 | 8 stomps, design V1.4 |
| `tonex_v15.py` | 8072 | 9 stomps, 7 thèmes |
| `tonex_pi2w.py` | 8073 | 12 stomps (aperçu depuis un Pi 5) |

### Version Pi Zero 2 W (concert)

```sh
cp pi2w/tonex_page.html ~/tonex/tonex_page.html
cp pi2w/tonex_v4.py     ~/tonex/tonex.py
```

Service systemd + hotspot :

```sh
systemctl enable --now tonex.service
systemctl enable --now concert-watch.service   # bascule hotspot si pas de box
```

Portail captif (optionnel, port 80) :

```sh
sudo cp portal.py /home/pi/tonex/portal.py
```

---

## API HTTP (interne)

| Route | Rôle |
|---|---|
| `GET /` | interface |
| `GET /api/cc?n=<CC>&v=<0-127>` | envoie un Control Change |
| `GET /api/pc?n=<1-150>` | charge un preset |
| `GET /api/ped_names[?refresh=1]` | noms des 150 presets |
| `GET /api/status` | IP, port MIDI, latence, canal |
| `GET /api/port` | port MIDI détecté |
| `GET /api/sw_get` / `sw_set` | configs de stomps stockées sur le Pi |
| `GET /api/irlist` / `irload` | IRs du Pi (moteur NAM, optionnel) |

---

## Structure

```
tonex.py                 serveur principal (8069)
tonex_v14.py             variante design V1.4 (8071)
tonex_v15.py             variante 9 stomps / 7 thèmes (8072)
tonex_pi2w.py            variante 12 stomps (8073)
tonex_serial.py          protocole CDC série (lecture des noms de presets)
tonex_page_v15.html      interface 9 stomps, 7 thèmes
pi2w/tonex_page.html     interface 12 stomps, 100 % hors-ligne
pi2w/tonex_v4.py         serveur Pi Zero (threadé, auto-détection MIDI)
pi2w/concert-watch.sh    bascule hotspot au démarrage
portal.py                portail captif (:80 → :8069)
vintage.py               moteur NAM / IR (annexe)
harmony.py               harmoniseur (annexe)
tonexpedal_server.py     gestionnaire de presets (annexe)
```

---

## Limites connues

- **ToneNET n'est pas accessible** : la pédale n'a pas de connexion réseau et IK n'expose pas d'API publique. Les Tone Models doivent être transférés depuis le logiciel TONEX (PC/Mac) en USB. Cette interface pilote ce qui est **déjà présent** dans les 150 slots.
- **Un seul hôte USB** : la pédale ne peut pas être reliée simultanément à un PC et au Pi.
- Le hotspot Wi-Fi du Pi Zero **n'offre pas Internet** (par conception) et la carte BCM43430 ne sait pas faire point d'accès + client en même temps.
- Si le HTML est modifié, le CSS Tailwind **doit être recompilé** (les classes sont figées à la compilation).

---

## Comment ce projet a été réalisé

Développement en binôme **humain + assistant IA** :

- **Conception, code, tests** : réalisés avec un agent IA (OpenClaw) fonctionnant sur des modèles
  **GLM-5.3**, **Kimi K2** puis **DeepSeek-V4-Flash** — y compris le décodage de la spécification MIDI,
  la compilation Tailwind hors-ligne, les tests automatisés dans un navigateur headless
  (vérification des cibles tactiles, du responsive de 273 px à 430 px, des 7 thèmes, de l'envoi des CC).
- **Matériel, oreille et validation finale** : l'auteur du projet, sur Raspberry Pi 5 et Pi Zero 2 W
  avec la pédale réelle.
- **Visuels** : captures d'écran prises sur l'application ; bannière générée par IA (FLUX via Pollinations) ;
  schéma d'architecture dessiné en SVG.

Les numéros de CC proviennent de la spécification publique d'IK Multimedia
([midi.guide](https://midi.guide/d/ik-multimedia/tonex-pedal/)) — plusieurs valeurs « historiques »
qui circulent en ligne sont fausses (gate, reverb mix), elles ont été corrigées et vérifiées.

---

## ⏱️ Temps passé

Le projet représente **environ 60 heures de travail** réparties sur 7 jours (18 → 24 novembre 2026) :

| Phase | Contenu | Estimation |
|---|---|---|
| Exploration | découverte de la pédale, du port MIDI, du protocole série | ~6 h |
| Premier prototype | interface, câblage CC, pager, lecture des 150 presets | ~12 h |
| Pi Zero 2 W | installation, hotspot, bascule automatique, mode concert | ~10 h |
| Spécification MIDI | recherche, vérification et correction des CC officiels | ~8 h |
| Design | 7 thèmes, ergonomie scène, responsive 273→430 px | ~14 h |
| Hors-ligne | compilation Tailwind, polices embarquées, icônes SVG | ~6 h |
| Tests & documentation | navigateur headless, mesures, README, visuels | ~4 h |

*Estimation : le temps réel de développement, incluant les itérations et les tests sur matériel.*

---

## 💛 Soutenir le projet

Ce projet est **gratuit et open source** (licence MIT). Il a demandé du temps, du matériel
et pas mal de tests sur la pédale réelle. Si l'outil te sert, tu peux participer aux frais
(Pi Zero 2 W, alimentation, câbles, temps de dev) :




Aucune obligation évidemment — et si tu préfères contribuer autrement, une *issue* avec un
retour d'expérience ou une correction de bug vaut autant qu'un don.

---

## Licence

[MIT](LICENSE) — utilisation libre, y compris commerciale, sans garantie.

TONEX et ToneNET sont des marques d'IK Multimedia. Ce projet est **indépendant** et n'est ni affilié ni approuvé par IK Multimedia.
