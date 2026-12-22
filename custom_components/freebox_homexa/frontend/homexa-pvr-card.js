/* Carte Lovelace « Enregistrements » pour Freebox Homexa.
 *
 * Adapted from akoonet-homeassistant/freebox_pvr by Jérôme Roseau (@JeromeRoseau), MIT License.
 * www/frontend/freebox-pvr-card.js (version 2026.11.15).
 * Services freebox_homexa.*, capteur homexa_pvr, guide TNT Homexa (pas Programme TNT FR).
 *
 * MIT License
 *
 * Copyright (c) 2026 Jérôme Roseau
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 * SOFTWARE.
 */
(function () {
  "use strict";

  var TEXTES = {
    fr: {
      titre: "Enregistrements",
      aucune: "Enregistrements TV désactivés, ou aucun capteur Homexa.",
      aucun: "Aucun enregistrement programmé.",
      aucun_termine: "Aucun enregistrement terminé.",
      avenir: "En cours et à venir",
      repetitions: "Répétitions chaque semaine",
      termines: "Terminés",
      conflit: "Conflit",
      en_pause: "En pause",
      confirmer: "Confirmer ?",
      rien: "Aucun enregistrement trouvé sur le disque de la Freebox.",
      droit: "Le droit Enregistrements TV n'est pas activé. Dans Freebox OS, ouvrez Paramètres, Gestion des accès, Applications, sélectionnez Freebox Homexa et cochez Enregistrements TV.",
      precedent: "Précédent",
      suivant: "Suivant",
      tout: "Tout afficher ({n})",
      duree: "{n} min",
      go: "{n} Go",
      mo: "{n} Mo",
      jours: ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"],
      etats: {
        waiting_start_time: "Prévu", starting: "Démarrage", running: "En cours",
        finished: "Terminé", failed: "Échec", start_error: "Échec", running_error: "Échec", disabled: "En pause"
      },
      act: {
        pause_record: "Mettre en pause", resume_record: "Reprendre", cancel: "Annuler l'enregistrement",
        stop_record: "Arrêter l'enregistrement", delete_finished: "Supprimer",
        pause_repeat: "Mettre la répétition en pause", resume_repeat: "Reprendre la répétition",
        stop_repeat: "Arrêter la répétition"
      },
      ok: {
        pause_record: "En pause : {t}", resume_record: "Repris : {t}", cancel: "Enregistrement annulé : {t}",
        stop_record: "Enregistrement arrêté : {t}", delete_finished: "Enregistrement supprimé : {t}",
        pause_repeat: "Répétition en pause : {t}", resume_repeat: "Répétition reprise : {t}",
        stop_repeat: "Répétition arrêtée : {t}"
      },
      erreur: "Enregistrement Freebox : {e}"
    },
    en: {
      titre: "Recordings",
      aucune: "TV recordings are off, or no Homexa sensor was found.",
      aucun: "No scheduled recording.",
      aucun_termine: "No finished recording.",
      avenir: "Recording and upcoming",
      repetitions: "Weekly repeats",
      termines: "Finished",
      conflit: "Conflict",
      en_pause: "Paused",
      confirmer: "Confirm?",
      rien: "No recording found on the Freebox disk.",
      droit: "The TV recordings right is off. In Freebox OS, open Settings, Access management, Applications, select Freebox Homexa and tick TV recordings.",
      precedent: "Previous",
      suivant: "Next",
      tout: "Show all ({n})",
      duree: "{n} min",
      go: "{n} GB",
      mo: "{n} MB",
      jours: ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
      etats: {
        waiting_start_time: "Scheduled", starting: "Starting", running: "Recording",
        finished: "Finished", failed: "Failed", start_error: "Failed", running_error: "Failed", disabled: "Paused"
      },
      act: {
        pause_record: "Pause", resume_record: "Resume", cancel: "Cancel the recording",
        stop_record: "Stop the recording", delete_finished: "Delete",
        pause_repeat: "Pause the repeat", resume_repeat: "Resume the repeat",
        stop_repeat: "Stop the repeat"
      },
      ok: {
        pause_record: "Paused: {t}", resume_record: "Resumed: {t}", cancel: "Recording cancelled: {t}",
        stop_record: "Recording stopped: {t}", delete_finished: "Recording deleted: {t}",
        pause_repeat: "Repeat paused: {t}", resume_repeat: "Repeat resumed: {t}",
        stop_repeat: "Repeat stopped: {t}"
      },
      erreur: "Freebox recording: {e}"
    },
    de: {
      titre: "Aufnahmen",
      aucune: "TV-Aufnahmen sind aus, oder es wurde kein Homexa-Sensor gefunden.",
      aucun: "Keine geplante Aufnahme.",
      aucun_termine: "Keine beendete Aufnahme.",
      avenir: "Laufend und demnächst",
      repetitions: "Wöchentliche Wiederholungen",
      termines: "Beendet",
      conflit: "Konflikt",
      en_pause: "Pausiert",
      confirmer: "Bestätigen?",
      rien: "Keine Aufnahme auf der Freebox-Festplatte gefunden.",
      droit: "Das Recht TV-Aufnahmen ist nicht aktiv. Öffnen Sie in Freebox OS Einstellungen, Zugriffsverwaltung, Anwendungen, wählen Sie Freebox Homexa und aktivieren Sie TV-Aufnahmen.",
      precedent: "Vorherige",
      suivant: "Nächste",
      tout: "Alle anzeigen ({n})",
      duree: "{n} Min.",
      go: "{n} GB",
      mo: "{n} MB",
      jours: ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"],
      etats: {
        waiting_start_time: "Geplant", starting: "Startet", running: "Aufnahme",
        finished: "Beendet", failed: "Fehlgeschlagen", start_error: "Fehlgeschlagen", running_error: "Fehlgeschlagen", disabled: "Pausiert"
      },
      act: {
        pause_record: "Anhalten", resume_record: "Fortsetzen", cancel: "Aufnahme abbrechen",
        stop_record: "Aufnahme stoppen", delete_finished: "Löschen",
        pause_repeat: "Wiederholung anhalten", resume_repeat: "Wiederholung fortsetzen",
        stop_repeat: "Wiederholung stoppen"
      },
      ok: {
        pause_record: "Pausiert: {t}", resume_record: "Fortgesetzt: {t}", cancel: "Aufnahme abgebrochen: {t}",
        stop_record: "Aufnahme gestoppt: {t}", delete_finished: "Aufnahme gelöscht: {t}",
        pause_repeat: "Wiederholung pausiert: {t}", resume_repeat: "Wiederholung fortgesetzt: {t}",
        stop_repeat: "Wiederholung gestoppt: {t}"
      },
      erreur: "Freebox-Aufnahme: {e}"
    },
    it: {
      titre: "Registrazioni",
      aucune: "Le registrazioni TV sono disattivate, oppure non è stato trovato alcun sensore Homexa.",
      aucun: "Nessuna registrazione programmata.",
      aucun_termine: "Nessuna registrazione terminata.",
      avenir: "In corso e in arrivo",
      repetitions: "Ripetizioni settimanali",
      termines: "Terminate",
      conflit: "Conflitto",
      en_pause: "In pausa",
      confirmer: "Confermi?",
      rien: "Nessuna registrazione trovata sul disco della Freebox.",
      droit: "Il diritto Registrazioni TV non è attivo. In Freebox OS apri Impostazioni, Gestione accessi, Applicazioni, seleziona Freebox Homexa e attiva Registrazioni TV.",
      precedent: "Precedente",
      suivant: "Successiva",
      tout: "Mostra tutto ({n})",
      duree: "{n} min",
      go: "{n} GB",
      mo: "{n} MB",
      jours: ["domenica", "lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato"],
      etats: {
        waiting_start_time: "Programmata", starting: "Avvio", running: "Registrazione",
        finished: "Terminata", failed: "Non riuscita", start_error: "Non riuscita", running_error: "Non riuscita", disabled: "In pausa"
      },
      act: {
        pause_record: "Pausa", resume_record: "Riprendi", cancel: "Annulla la registrazione",
        stop_record: "Arresta la registrazione", delete_finished: "Elimina",
        pause_repeat: "Metti in pausa la ripetizione", resume_repeat: "Riprendi la ripetizione",
        stop_repeat: "Arresta la ripetizione"
      },
      ok: {
        pause_record: "In pausa: {t}", resume_record: "Ripresa: {t}", cancel: "Registrazione annullata: {t}",
        stop_record: "Registrazione arrestata: {t}", delete_finished: "Registrazione eliminata: {t}",
        pause_repeat: "Ripetizione in pausa: {t}", resume_repeat: "Ripetizione ripresa: {t}",
        stop_repeat: "Ripetizione arrestata: {t}"
      },
      erreur: "Registrazione Freebox: {e}"
    },
    nl: {
      titre: "Opnamen",
      aucune: "Tv-opnamen staan uit, of er is geen Homexa-sensor gevonden.",
      aucun: "Geen geplande opname.",
      aucun_termine: "Geen voltooide opname.",
      avenir: "Bezig en binnenkort",
      repetitions: "Wekelijkse herhalingen",
      termines: "Voltooid",
      conflit: "Conflict",
      en_pause: "Gepauzeerd",
      confirmer: "Bevestigen?",
      rien: "Geen opname gevonden op de schijf van de Freebox.",
      droit: "Het recht Tv-opnamen staat uit. Open in Freebox OS Instellingen, Toegangsbeheer, Applicaties, selecteer Freebox Homexa en vink Tv-opnamen aan.",
      precedent: "Vorige",
      suivant: "Volgende",
      tout: "Alles tonen ({n})",
      duree: "{n} min",
      go: "{n} GB",
      mo: "{n} MB",
      jours: ["zondag", "maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag"],
      etats: {
        waiting_start_time: "Gepland", starting: "Starten", running: "Opname",
        finished: "Voltooid", failed: "Mislukt", start_error: "Mislukt", running_error: "Mislukt", disabled: "Gepauzeerd"
      },
      act: {
        pause_record: "Pauzeren", resume_record: "Hervatten", cancel: "Opname annuleren",
        stop_record: "Opname stoppen", delete_finished: "Verwijderen",
        pause_repeat: "Herhaling pauzeren", resume_repeat: "Herhaling hervatten",
        stop_repeat: "Herhaling stoppen"
      },
      ok: {
        pause_record: "Gepauzeerd: {t}", resume_record: "Hervat: {t}", cancel: "Opname geannuleerd: {t}",
        stop_record: "Opname gestopt: {t}", delete_finished: "Opname verwijderd: {t}",
        pause_repeat: "Herhaling gepauzeerd: {t}", resume_repeat: "Herhaling hervat: {t}",
        stop_repeat: "Herhaling gestopt: {t}"
      },
      erreur: "Freebox-opname: {e}"
    }
  };

  function langue(hass) {
    var raw = (hass && hass.locale && hass.locale.language) || (hass && hass.language) || "fr";
    var code = String(raw).toLowerCase().split(/[-_]/)[0];
    return TEXTES[code] ? code : "en";
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (char) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char];
    });
  }

  function ts(iso) {
    var parsed = Date.parse(iso);
    return isNaN(parsed) ? null : Math.floor(parsed / 1000);
  }

  function urlSure(value) {
    return typeof value === "string" && /^https?:\/\//i.test(value) ? value : "";
  }

  function capteur(hass, config) {
    if (config && config.pvr_entity && hass.states[config.pvr_entity]) return config.pvr_entity;
    var ids = Object.keys(hass.states || {});
    for (var i = 0; i < ids.length; i++) {
      var state = hass.states[ids[i]];
      if (ids[i].indexOf("sensor.") === 0 && state.attributes && state.attributes.homexa_pvr === "scheduled") {
        return ids[i];
      }
    }
    return null;
  }

  class HomexaPvrCard extends HTMLElement {
    static getConfigElement() {
      return document.createElement("homexa-pvr-card-editor");
    }

    static getStubConfig() {
      return { carousel: true };
    }

    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = { carousel: true, columns: 2 };
      this._attente = {};
      this._confirmer = null;
      this._tous = false;
      this._signature = "";
    }

    setConfig(config) {
      this._config = Object.assign({ carousel: true, columns: 2, integre: false }, config || {});
      this._signature = "";
    }

    set hass(hass) {
      this._hass = hass;
      this._rendu();
    }

    getCardSize() {
      return 4;
    }

    _t() {
      return TEXTES[langue(this._hass)];
    }

    _heure(sec) {
      var date = new Date(sec * 1000);
      return String(date.getHours()).padStart(2, "0") + ":" + String(date.getMinutes()).padStart(2, "0");
    }

    _jourHeure(sec) {
      var date = new Date(sec * 1000);
      var texts = this._t();
      return texts.jours[date.getDay()] + " " + this._heure(sec);
    }

    _notifier(message) {
      this.dispatchEvent(new CustomEvent("hass-notification", {
        detail: { message: message }, bubbles: true, composed: true
      }));
    }

    _taille(octets) {
      var texts = this._t();
      if (!octets) return "";
      if (octets >= 1e9) return texts.go.replace("{n}", (octets / 1e9).toFixed(1));
      return texts.mo.replace("{n}", String(Math.round(octets / 1e6)));
    }

    _btn(service, id, titre) {
      var texts = this._t();
      var cle = service + "|" + id;
      var champ = String(service).indexOf("_repeat") !== -1 ? "repeat_id" : "record_id";
      if (this._attente[cle]) return "<span class=\"rec\">…</span>";
      if (this._confirmer === cle) {
        return "<button class=\"rec danger\" data-action=\"svc\" data-svc=\"" + esc(service) + "\" data-champ=\"" + champ + "\" data-id=\"" + esc(id) + "\" data-titre=\"" + esc(titre) + "\" data-cle=\"" + esc(cle) + "\">" + esc(texts.confirmer) + "</button>";
      }
      return "<button class=\"rec\" data-action=\"demander\" data-cle=\"" + esc(cle) + "\" title=\"" + esc(texts.act[service] || service) + "\">" + esc(texts.act[service] || service) + "</button>";
    }

    _ligne(record, boutons) {
      var texts = this._t();
      var start = record.start_ts || ts(record.start);
      var end = record.end_ts || ts(record.end);
      var enCours = record.state === "starting" || record.state === "running";
      var enPause = record.state === "disabled";
      return "<div class=\"enr" + (enPause ? " pause" : "") + "\">" +
        (urlSure(record.poster) ? "<img class=\"affiche\" src=\"" + esc(urlSure(record.poster)) + "\" alt=\"\">" : "") +
        "<div class=\"info\"><div class=\"meta\"><span>" + esc(record.channel_name || "") + "</span>" +
        "<span>" + (start ? esc(this._jourHeure(start)) : "") + (end ? " – " + esc(this._heure(end)) : "") + "</span>" +
        "<span class=\"badge" + (enCours ? " rouge" : "") + "\">" + esc(texts.etats[record.state] || record.state || "") + "</span>" +
        (record.repeat_id ? "<span class=\"badge\">↻</span>" : "") +
        (record.conflict ? "<span class=\"badge rouge\">" + esc(texts.conflit) + "</span>" : "") +
        "</div><div class=\"titre\">" + esc(record.name || record.title || "") + "</div>" +
        (record.subname ? "<div class=\"sous\">" + esc(record.subname) + "</div>" : "") +
        "</div><div class=\"actions\">" + boutons + "</div></div>";
    }

    _corps(state) {
      var texts = this._t();
      if (state.attributes && state.attributes.permission_missing === true) {
        return "<p class=\"msg\">" + esc(texts.droit) + "</p>";
      }
      var records = (state.attributes && state.attributes.records) || [];
      var repeats = (state.attributes && state.attributes.repeats) || [];
      var finis = (state.attributes && state.attributes.recordings) || [];
      var html = "<h3>" + esc(texts.avenir) + "</h3>";
      if (!records.length) html += "<p class=\"msg\">" + esc(texts.aucun) + "</p>";
      records.forEach(function (record) {
        var enCours = record.state === "starting" || record.state === "running";
        var enPause = record.state === "disabled";
        var boutons = enCours
          ? this._btn("stop_record", record.id, record.name)
          : (enPause ? this._btn("resume_record", record.id, record.name) : this._btn("pause_record", record.id, record.name)) +
            this._btn("cancel", record.id, record.name);
        html += this._ligne(record, boutons);
      }, this);
      if (repeats.length) {
        html += "<h3>" + esc(texts.repetitions) + "</h3>";
        repeats.forEach(function (rule) {
          var boutons = (rule.paused ? this._btn("resume_repeat", rule.id, rule.title) : this._btn("pause_repeat", rule.id, rule.title)) +
            this._btn("stop_repeat", rule.id, rule.title);
          html += this._ligne({
            name: rule.title,
            channel_name: rule.channel_name,
            state: rule.paused ? "disabled" : "waiting_start_time",
            start_ts: rule.next_start_ts
          }, boutons);
        }, this);
      }
      html += "<h3>" + esc(texts.termines) + "</h3>";
      if (!finis.length) html += "<p class=\"msg\">" + esc(texts.aucun_termine) + "</p>";
      var liste = this._tous ? finis : finis.slice(0, 12);
      liste.forEach(function (record) {
        var duree = record.duration ? texts.duree.replace("{n}", String(Math.round(record.duration / 60))) : "";
        var taille = record.byte_size ? this._taille(record.byte_size) : "";
        html += this._ligne(Object.assign({}, record, {
          subname: [record.subname, duree, taille].filter(Boolean).join(" · ")
        }), this._btn("delete_finished", record.id, record.name));
      }, this);
      if (!this._tous && finis.length > 12) {
        html += "<button class=\"plus\" data-action=\"tout\">" + esc(texts.tout.replace("{n}", String(finis.length))) + "</button>";
      }
      if (!records.length && !repeats.length && !finis.length) return "<p class=\"msg\">" + esc(texts.rien) + "</p>";
      return html;
    }

    async _service(service, champ, id, titre, cle) {
      var texts = this._t();
      this._confirmer = null;
      this._attente[cle] = true;
      this._signature = "";
      this._rendu();
      var donnees = {};
      donnees[champ] = champ === "record_id" ? Number(id) : id;
      try {
        await this._hass.callService("freebox_homexa", service, donnees, undefined, true, true);
        var modele = texts.ok[service] || "{t}";
        this._notifier(modele.replace("{t}", titre || ""));
      } catch (err) {
        this._notifier(texts.erreur.replace("{e}", (err && err.message) || String(err)));
      } finally {
        delete this._attente[cle];
        this._signature = "";
        this._rendu();
      }
    }

    _rendu() {
      if (!this._hass || !this._config || !this.shadowRoot) return;
      var texts = this._t();
      var id = capteur(this._hass, this._config);
      var state = id ? this._hass.states[id] : null;
      var signature = id + ":" + (state ? state.last_updated + ":" + JSON.stringify(state.attributes) : "") + ":" + this._confirmer + ":" + this._tous;
      if (signature === this._signature && this.shadowRoot.childElementCount) return;
      this._signature = signature;
      var corps = state ? this._corps(state) : "<p class=\"msg\">" + esc(texts.aucune) + "</p>";
      var style = "ha-card, .integre { padding: 8px 12px 12px; } h3 { margin: 12px 0 6px; font-size: .95em; } .msg { opacity: .7; } .enr { display: flex; gap: 8px; align-items: center; padding: 8px 0; border-top: 1px solid var(--divider-color); } .affiche { width: 42px; height: 60px; object-fit: cover; border-radius: 6px; } .info { flex: 1; min-width: 0; } .meta { display: flex; gap: 8px; flex-wrap: wrap; font-size: .75em; opacity: .75; } .titre { font-weight: 650; } .sous { font-size: .8em; opacity: .75; } .badge { border-radius: 8px; padding: 0 6px; } .badge.rouge { background: #e53935; color: #fff; } .actions { display: flex; flex-direction: column; gap: 4px; } .rec, .plus { border: 1px solid var(--divider-color); background: none; color: var(--primary-text-color); border-radius: 999px; font: inherit; font-size: .75em; padding: 4px 8px; cursor: pointer; } .rec.danger { background: #b71c1c; color: #fff; border-color: #b71c1c; } .enr.pause { opacity: .65; }";
      var root = this._config.integre
        ? "<div class=\"integre\"><style>" + style + "</style>" + corps + "</div>"
        : "<ha-card><style>" + style + "</style><div class=\"titre-carte\">" + esc(this._config.title || texts.titre) + "</div>" + corps + "</ha-card>";
      this.shadowRoot.innerHTML = root;
      var self = this;
      this.shadowRoot.querySelectorAll("[data-action]").forEach(function (element) {
        element.addEventListener("click", function (event) {
          event.stopPropagation();
          var action = element.dataset.action;
          if (action === "tout") {
            self._tous = true;
            self._signature = "";
            self._rendu();
            return;
          }
          if (action === "demander") {
            self._confirmer = element.dataset.cle;
            self._signature = "";
            self._rendu();
            clearTimeout(self._minuteur);
            self._minuteur = setTimeout(function () {
              if (self._confirmer === element.dataset.cle) {
                self._confirmer = null;
                self._signature = "";
                self._rendu();
              }
            }, 4000);
            return;
          }
          if (action === "svc") {
            self._service(element.dataset.svc, element.dataset.champ, element.dataset.id, element.dataset.titre, element.dataset.cle);
          }
        });
      });
    }
  }

  class HomexaPvrCardEditor extends HTMLElement {
    setConfig(config) {
      this._config = Object.assign({}, config);
    }

    set hass(hass) {
      this._hass = hass;
    }
  }

  if (!customElements.get("homexa-pvr-card")) {
    customElements.define("homexa-pvr-card", HomexaPvrCard);
  }
  if (!customElements.get("homexa-pvr-card-editor")) {
    customElements.define("homexa-pvr-card-editor", HomexaPvrCardEditor);
  }
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "homexa-pvr-card",
    name: "Homexa Enregistrements",
    description: "Enregistrements TV de la Freebox (adapté de freebox_pvr, Jérôme Roseau)",
    preview: true
  });
})();
