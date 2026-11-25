# 🎸 TONEX Control — Pi Zero 2 W

Télécommande web pour la pédale **IK Multimedia TONEX Pedal**, servie par un **Raspberry Pi Zero 2 W** en mode **hotspot Wi-Fi** — donc utilisable **en concert, sans aucune connexion Internet**.

![Interface TONEX Control](docs/banner.jpg)

Ton téléphone ouvre une page web locale, sans installer d'application, et pilote tous les réglages de la pédale en MIDI.

## Sommaire

- [Aperçu](#aperçu)
  - [Sélection des amplis / presets](#sélection-des-amplis--presets--12-stomps)
  - [Ampli et égaliseur](#ampli-et-égaliseur)
  - [Noise Gate et Compresseur](#noise-gate-et-compresseur)
  - [Modulation, Delay et Reverb](#modulation-delay-et-reverb)
  - [Micros virtuels (VIR)](#micros-virtuels-vir)
- [7 thèmes](#7-thèmes)
- [100 % hors-ligne](#100--hors-ligne)
- [Connexion en concert](#connexion-en-concert)
- [Contrôles MIDI](#contrôles-midi)
- [Installation sur le Pi Zero 2 W](#installation-sur-le-pi-zero-2-w)
- [API interne](#api-interne)
- [Fichiers](#fichiers)
- [Détails techniques](#détails-techniques)
- [Limites connues](#limites-connues)
- [Temps passé](#️-temps-passé)
- [Contribuer](#-contribuer)
- [Comment ce projet a été réalisé](#comment-ce-projet-a-été-réalisé)
- [Licence](#licence)
- [Matériel et système de référence](#matériel-et-système-de-référence)

---

## Aperçu

### Sélection des amplis / presets — 12 stomps

![Page presets](docs/page-presets.png)

12 pads (A→L) avec les noms réels lus sur la pédale, une couleur par son, et la carte du preset actif.

- **Appui simple** : charge le preset dans la pédale (Program Change)
- **Appui long** : assiste l'assignation (capture 1-150, nom, couleur néon parmi 10)
- **💾 SAVE** : mémorise la configuration complète (tous les réglages) dans le dernier pad touché
- Pads J, K, L → presets 10, 11, 12

### Ampli et égaliseur

![Page ampli et EQ](docs/page-amp-eq.png)

Gain, Model Volume, Presence, Depth, Resonance, Global, plus les trois bandes d'EQ.

### Noise Gate et Compresseur

![Page noise gate et compresseur](docs/page-gate-comp.png)

Threshold / Release / Depth pour la gate, Level / Trim / Attack pour le compresseur, avec vumètre.

### Modulation, Delay et Reverb

![Page modulation, delay et reverb](docs/page-mod-delay.png)

Chorus, Digital/Tape Delay (temps, feedback, mix) et Reverb (mix, decay, type Spring 1-4 / Room / Plate).

### Micros virtuels (VIR)

![Page VIR](docs/page-vir.png)

Deux micros virtuels indépendants (type COND / DYN / RIB, position X et distance), avec le mix entre les deux.

---

## 7 thèmes

Palette en haut de l'écran. Le choix est mémorisé par appareil et s'applique à toute l'interface, y compris les fenêtres de dialogue.

![Sélecteur de thèmes](docs/themes.png)

| Thème | Ambiance |
|---|---|
| **Dark Pro** | graphite / ambre (défaut) |
| **Vintage Amp** | tweed / cuivre |
| **Neon Cyber** | bleu nuit / turquoise |
| **Studio White** | clair / bleu — lisible en plein jour |
| **Live Concert** | noir / vert — contraste maximal |
| **Vice City** | mauve / rose néon |
| **Cyberpunk** | noir / jaune acide |

---

## 100 % hors-ligne

La page est **autonome** : aucune requête ne sort du Pi.

- CSS Tailwind **compilé et intégré** dans le fichier (30 Ko)
- Polices **embarquées en base64** (Hanken Grotesk + JetBrains Mono)
- Icônes en **SVG inline**

Testé avec toutes les requêtes externes bloquées : rendu identique, **0 requête sortante**, chargement ~400 ms.

C'est la contrainte du mode concert : le Pi Zero diffuse son propre Wi-Fi, sans accès Internet.

---

## Connexion en concert

1. Le Pi démarre, ne trouve pas de box, et **bascule automatiquement** en hotspot après 2 minutes (`concert-watch`)
2. Sur le téléphone : Wi-Fi **`Pi2w-Tonex`** (mot de passe à définir dans la configuration)
3. Ouvrir **`http://192.168.54.1`** — un **portail captif** redirige vers l'application
4. Le **DNS local** répond à n'importe quel nom : `http://tonex` ou `http://pedale` fonctionnent aussi

À la maison, si le Pi retrouve une box, il reste en mode client et l'app est accessible sur son IP locale.

---

## Contrôles MIDI

Les numéros suivent la spécification officielle IK ([midi.guide](https://midi.guide/d/ik-multimedia/tonex-pedal/)) — plusieurs valeurs « historiques » qui circulent en ligne sont fausses.

| Bloc | Paramètres | CC |
|---|---|---|
| Ampli | Gain, Model Volume, Presence, Depth, Resonance, Global | 102, 103, 106, 107, 108, 122 |
| Égaliseur | Bass, Mid, Treble (+ fréquences, Mid Q) | 23, 25, 28 (+ 24, 27, 29, 26) |
| Noise Gate | Threshold, Release, Depth · on/off | 14, 16, 17 · 15 |
| Compresseur | Threshold, Level, Attack · on/off | 19, 20, 21 · 18 |
| Modulation | Rate, Depth, Level · on/off · type | 35, 36, 37 · 32 · 33 |
| Delay | Time, Feedback, Mix · on/off · type · sync | 5, 6, 8 · 2 · 3 · 94 |
| Reverb | Mix, Time, Color, Pre-delay · on/off · type | 104, 76, 78, 77 · 75 · 85 |
| Cab / Micros | Résonance cab, Mic 1 & 2 (type, X, Z), mix | 108, 109-115 |
| Presets | Slot 1-150 | Program Change |

---

## Installation sur le Pi Zero 2 W

> Système requis : **Raspberry Pi OS Lite 64 bits** (Debian 13 « Trixie »).
> Détails matériels, prérequis et pièges connus : voir [Matériel et système de référence](#matériel-et-système-de-référence) en fin de document.

```sh
sudo apt install python3-serial alsa-utils

# application
mkdir -p ~/tonex && cp tonex.py tonex_serial.py tonex_page.html ~/tonex/

# service
sudo systemctl enable --now tonex.service     # serveur, port 8069
sudo systemctl enable --now concert-watch.service   # bascule hotspot
```

Portail captif (optionnel mais recommandé) :

```sh
cp portal.py ~/tonex/
sudo systemctl enable --now tonex-portal.service
```

Hotspot : le profil NetworkManager `Pi2w-Tonex` (mode AP, `ipv4.method shared`, `192.168.54.1/24`) est créé par `pi2w-ap-setup.sh`.

```sh
sudo ./pi2w-ap-setup.sh
# demande le mot de passe Wi-Fi du hotspot (8 caractères min., Entrée = défaut)
```

Le mot de passe peut aussi être passé sans interaction : `TONEX_AP_PASS='monpass' sudo -E ./pi2w-ap-setup.sh`.

---

## API interne

| Route | Rôle |
|---|---|
| `GET /` | interface |
| `GET /api/cc?n=<CC>&v=<0-127>` | envoie un Control Change |
| `GET /api/pc?n=<1-150>` | charge un preset |
| `GET /api/status` | IP, port MIDI, latence, canal |
| `GET /api/port` | port MIDI détecté |
| `GET /api/ped_names` | noms des 150 presets |
| `GET /api/sw_get` · `sw_set` | configurations de stomps (stockées sur le Pi) |

---

## Fichiers

```
tonex_page.html      interface complète (12 stomps, 7 thèmes, hors-ligne)
tonex.py             serveur HTTP + MIDI (port 8069, multithread)
tonex_serial.py      protocole série : lecture des noms de presets
portal.py            portail captif :80 → :8069
concert-watch.sh     bascule automatique en hotspot au démarrage
pi2w-ap-setup.sh     création du profil hotspot NetworkManager
```

---

## Détails techniques

- **Auto-détection du port MIDI** (`hw:X,0,0`) : le numéro change à chaque rebranchement de la pédale — c'était la cause principale des « réglages qui ne répondent plus »
- **Serveur multithread** : potards, presets et statut peuvent être envoyés en parallèle sans blocage
- **Configurations de stomps stockées sur le Pi** (`sw_get` / `sw_set`) : elles survivent au changement de téléphone ou de navigateur
- **Lecture des 150 noms** de presets par le port série de la pédale, avec cache disque

---

## Limites connues

- **ToneNET n'est pas accessible** ici : la pédale n'a pas de connexion réseau et IK n'expose pas d'API publique. Les Tone Models se transfèrent depuis le logiciel TONEX (PC/Mac) en USB ; cette interface pilote ensuite ce qui est **déjà dans les 150 slots**.
- Un **seul hôte USB** possible : la pédale ne peut pas être reliée en même temps à un PC et au Pi.
- Le hotspot **n'offre pas Internet** (par conception) ; la carte Wi-Fi du Pi Zero ne sait pas faire point d'accès et client simultanément.
- Si le HTML est modifié, le CSS doit être **recompilé** (les classes Tailwind sont figées à la compilation).

---

## ⏱️ Temps passé

Environ **60 heures de travail** sur 7 jours (18 → 24 novembre 2026) :

| Phase | Estimation |
|---|---|
| Exploration de la pédale (MIDI, protocole série) | ~6 h |
| Première interface et câblage CC | ~12 h |
| Pi Zero 2 W : hotspot, mode concert, bascule auto | ~10 h |
| Vérification de la spécification MIDI | ~8 h |
| Design : 7 thèmes, ergonomie scène, responsive | ~14 h |
| Version hors-ligne (Tailwind, polices, icônes) | ~6 h |
| Tests automatisés et documentation | ~4 h |

*Estimation globale, incluant les itérations et les essais sur la pédale réelle.*

---

## 🤝 Contribuer

Projet personnel, sans publicité ni tracker. Si tu veux contribuer : ouvre une *issue*
(rapport de bug, idée, retour d'expérience sur ton matériel) — c'est la meilleure aide.


---

## Comment ce projet a été réalisé

Développement en binôme **humain + assistant IA** :

- **Conception, code, tests** : réalisés avec un agent IA (OpenClaw) sur les modèles **GLM-5.3**, **Kimi K2** puis **DeepSeek-V4-Flash** — spécification MIDI, compilation Tailwind hors-ligne, tests automatisés en navigateur headless (cibles tactiles, responsive, thèmes, envoi des CC).
- **Matériel, oreille et validation finale** : l'auteur du projet, sur Raspberry Pi Zero 2 W avec la pédale réelle.
- **Visuels** : captures d'écran de l'application ; bannière générée par IA (FLUX) ; schéma dessiné en SVG.

---

## Licence

[MIT](LICENSE).

TONEX et ToneNET sont des marques d'IK Multimedia. Ce projet est **indépendant**, non affilié ni approuvé par IK Multimedia.

---

## Matériel et système de référence

Configuration réellement utilisée (relevée sur la machine) :

| | Raspberry Pi Zero 2 W (cible concert) | Raspberry Pi 5 (développement) |
|---|---|---|
| **Système** | Debian 13 « Trixie » (Raspberry Pi OS **Lite**, 64 bits) | Debian 13 « Trixie » 64 bits |
| **Architecture** | `aarch64` | `aarch64` |
| **Noyau** | 6.18.50+rpt-rpi-v8 | 6.18.34+rpt-rpi-2712 |
| **RAM** | 415 Mo utilisables (modèle 512 Mo) | — |
| **Carte SD** | 28 Go (2,3 Go occupés) | — |
| **Port MIDI de la pédale** | `hw:0,0,0` (auto-détecté) | `hw:0,0,0` (auto-détecté) |

### Prérequis

- **Raspberry Pi OS Lite (64 bits)** — aucun bureau nécessaire : l'interface s'affiche sur le **téléphone**
- Un Pi avec **port USB hôte** : Pi Zero 2 W (adaptateur **OTG micro-USB → USB-A** obligatoire), Pi 3 A+/B+, Pi 4, Pi 5
- Carte SD : 8 Go minimum, 16-32 Go endurance recommandé
- Paquets : `python3-serial`, `alsa-utils`

### Pièges connus à l'installation (Debian 13 / Trixie)

1. **Wi-Fi bloqué au premier démarrage** : `rfkill` et `NetworkManager.state` (`WirelessEnabled=false`) désactivent parfois la carte → à réactiver une fois.
2. **Le mode `shared` de NetworkManager bloque les ports par défaut** : il faut une règle (dispatcher ou nftables) pour ouvrir le port 8069 sur le hotspot.
3. **Le port MIDI change de numéro** à chaque rebranchement de la pédale — d'où l'auto-détection dans le serveur.
4. **Le hotspot et le Wi-Fi client sont exclusifs** sur la puce BCM43430 du Pi Zero 2 W : impossible d'être connecté à une box *et* de diffuser l'AP en même temps.
