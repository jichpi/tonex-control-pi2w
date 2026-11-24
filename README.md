# TONEX Control (Pi 5 / Pi Zero 2 W)

Interface web locale pour piloter la pédale **IK Multimedia TONEX Pedal** en MIDI (CC / Program Change), avec thèmes, gestion des stomps et mode concert hors-ligne.

## Contenu

| Fichier | Rôle |
|---|---|
| `tonex.py` | Serveur principal (port 8069) — page 8 stomps |
| `tonex_v14.py` / `tonex_v15.py` | Variantes de design (ports 8071 / 8072) |
| `tonex_pi2w.py` | Variante 12 stomps (port 8073) |
| `tonex_page_v15.html` | Interface 9 stomps, 7 thèmes |
| `pi2w/tonex_page.html` | Interface **12 stomps, 100 % hors-ligne** (Tailwind + polices embarquées) |
| `pi2w/tonex_v4.py` | Serveur du Pi Zero 2 W (auto-détection du port MIDI, threadé) |
| `pi2w/concert-watch.sh` | Bascule automatique en hotspot si pas de box |
| `portal.py` | Portail captif (redirige :80 vers :8069) |
| `vintage.py`, `harmony.py`, `tonexpedal_server.py` | Modules annexes (NAM, harmonie, presets) |

## Installation (Pi)

```sh
sudo apt install python3-serial alsa-utils
python3 tonex.py          # http://<ip>:8069
```

## Mode concert (Pi Zero 2 W)

- Hotspot `Pi2w-Tonex` (mot de passe à définir), IP `192.168.54.1`
- Page **autonome** : aucune dépendance réseau (CSS + polices + icônes embarqués)
- Portail captif : `http://192.168.54.1` ouvre directement l'interface

## MIDI

Les mappings suivent la spécification officielle TONEX (voir `midi.guide`) :
`gain 102`, `bass 23`, `mid 25`, `treble 28`, `noise gate threshold 14` / bypass `15`,
`gate release 16`, `gate depth 17`, `comp threshold 19` / level `20` / attack `21`,
`reverb mix 104`, `reverb type 85`, `mics 109-115`, `presence 106`, `depth 107`.

Presets : Program Change 1-150.

## Licence

Usage personnel. TONEX et ToneNET sont des marques d'IK Multimedia — projet non affilié.
