# CanFoot (canfoot.live)

Site d'actu automatique sur la CAN 2027, en français et en anglais.

- `site.json` : réglages (couleurs, recherches Google Actualités, menus, textes d'accueil).
- `pages/<langue>/*.html` : pages fixes (guide, stars, légendes).
- `engine.py` : le moteur. GitHub Actions le lance toutes les 20 minutes (`.github/workflows/update.yml`).
