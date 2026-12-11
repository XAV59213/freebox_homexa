# freebox_pvr (vendored)

Parts of the TV recording (PVR) support of Freebox Homexa are adapted from
https://github.com/akoonet-homeassistant/freebox_pvr (version 2026.11.15)
by Jérôme Roseau (GitHub @JeromeRoseau).

The guide used to pick a program is Homexa's built-in TNT guide
(itself adapted from cyclope205/programme-tnt-fr). The separate
Programme TNT FR integration is not required.

Homexa reuses its existing Freebox application token. It does not register
a second Freebox OS application.

## Ported / adapted files

- `custom_components/freebox_homexa/pvr_api.py` — channel matching and PVR calls on the existing session
- `custom_components/freebox_homexa/pvr_repeat.py` — weekly repeats (a cancelled occurrence is not recreated)
- `custom_components/freebox_homexa/pvr_guide.py` — broadcast-day check against the built-in TNT guide
- `custom_components/freebox_homexa/pvr_posters.py` — poster memory for recordings
- `custom_components/freebox_homexa/pvr_coordinator.py` — polling coordinator
- `custom_components/freebox_homexa/pvr_entities.py` — scheduled, next and in-progress entities
- `custom_components/freebox_homexa/pvr_services.py` — record and management actions
- `custom_components/freebox_homexa/pvr_setup.py` — opt-in startup on the Homexa session
- `custom_components/freebox_homexa/pvr_issues.py` — repair when the PVR right is missing
- `custom_components/freebox_homexa/pvr_const.py` — option keys and defaults
- `custom_components/freebox_homexa/config_flow.py` — options step « Enregistrements TV (PVR) »
- `custom_components/freebox_homexa/frontend/homexa-pvr-card.js` — Recordings card
- `custom_components/freebox_homexa/frontend/homexa-tnt-card.js` — « Enregistrer sur la Freebox » on the program sheet, and the Enregistrements view

## License

```
MIT License

Copyright (c) 2026 Jérôme Roseau

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
