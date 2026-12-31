from datetime import datetime, timedelta, time
from urllib.parse import quote
import os
import json
import pandas as pd
import pytz
import streamlit as st
import firebase_admin
from firebase_admin import credentials, firestore

st.set_page_config(
    page_title="Gestione Turni Canile", page_icon="🐶", layout="wide"
)

# --- INIZIALIZZAZIONE FIREBASE FIRESTORE SICURA (TOML Nativo) ---
try:
    if not firebase_admin._apps:
        raw_secrets = st.secrets["FIREBASE_JSON"]
        cred_dict = {
            "type": raw_secrets["type"],
            "project_id": raw_secrets["project_id"],
            "private_key_id": raw_secrets["private_key_id"],
            "private_key": raw_secrets["private_key"].replace("\\n", "\n"),
            "client_email": raw_secrets["client_email"],
            "client_id": raw_secrets["client_id"],
            "auth_uri": raw_secrets["auth_uri"],
            "token_uri": raw_secrets["token_uri"],
            "auth_provider_x509_cert_url": raw_secrets["auth_provider_x509_cert_url"],
            "client_x509_cert_url": raw_secrets["client_x509_cert_url"],
            "universe_domain": raw_secrets.get("universe_domain", "googleapis.com"),
        }
        cred = credentials.Certificate(cred_dict)
        firebase_app = firebase_admin.initialize_app(cred)
    else:
        firebase_app = firebase_admin.get_app()

    db = firestore.client(app=firebase_app)
except Exception as e:
    st.error(f"Errore di connessione a Firebase: {e}")
    st.stop()


# --- FUNZIONI DI GESTIONE DATABASE FIRESTORE CON CACHE OTTIMIZZATA ---
@st.cache_data(ttl=600)
def carica_da_firestore_cached(collezione_nome):
    try:
        docs = list(db.collection(collezione_nome).stream())
        data = {doc.id: doc.to_dict() for doc in docs}

        if collezione_nome == "cani":
            if "lista" in data:
                return data["lista"].get("elementi", [])
            return []
        elif collezione_nome == "cani_dettagli":
            return data if data else {}
        elif collezione_nome == "volontari":
            if "lista" in data:
                return data["lista"].get("elementi", [])
            return []
        elif collezione_nome == "volontari_permessi":
            return data if data else {}
        elif collezione_nome in (
            "lpu_data",
            "cani_archivio",
            "note_turni",
            "pianificazione_educatrice",
            "diario_attivita",
        ):
            return data if data else {}
        elif collezione_nome == "turni" or collezione_nome == "turni_lpu":
            lista = [doc.to_dict() for doc in docs]
            return lista if lista else []
        return {}
    except Exception:
        return None


def carica_da_firestore_live(collezione_nome, default_val):
    res = carica_da_firestore_cached(collezione_nome)
    if res is None:
        return default_val
    return res


def salva_su_firestore(collezione_nome, doc_id, data_dict):
    try:
        db.collection(collezione_nome).document(str(doc_id)).set(data_dict)
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Errore di salvataggio su Firebase: {e}")
        return False


def elimina_da_firestore(collezione_nome, doc_id):
    try:
        db.collection(collezione_nome).document(str(doc_id)).delete()
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Errore di eliminazione: {e}")
        return False


# Inizializzazione sicura dello stato con Firebase
if "cani" not in st.session_state:
    try:
        cani_caricati = carica_da_firestore_live("cani", None)
        if cani_caricati and isinstance(cani_caricati, list):
            st.session_state.cani = cani_caricati
        else:
            default_cani = [
                "Marley",
                "Diego",
                "Lucky",
                "Macchia",
                "Sami",
                "Bonnie",
                "Giada",
                "Nelson",
                "Amber",
            ]
            st.session_state.cani = default_cani
            db.collection("cani").document("lista").set({"elementi": default_cani})
    except Exception:
        st.session_state.cani = [
            "Marley",
            "Diego",
            "Lucky",
            "Macchia",
            "Sami",
            "Bonnie",
            "Giada",
            "Nelson",
            "Amber",
        ]

if "cani_dettagli" not in st.session_state:
    st.session_state.cani_dettagli = carica_da_firestore_live("cani_dettagli", {})

if "volontari_db" not in st.session_state:
    try:
        volontari_caricati = carica_da_firestore_live("volontari", None)
        if volontari_caricati and isinstance(volontari_caricati, list):
            st.session_state.volontari_db = volontari_caricati
        else:
            turni_temp = carica_da_firestore_live("turni", [])
            nomi_iniziali = sorted(
                list(
                    set(
                        t.get("volontario", "").strip()
                        for t in turni_temp
                        if t.get("volontario")
                    )
                )
            )
            st.session_state.volontari_db = nomi_iniziali
            db.collection("volontari").document("lista").set(
                {"elementi": nomi_iniziali}
            )
    except Exception:
        st.session_state.volontari_db = []

if "volontari_permessi" not in st.session_state:
    permessi_caricati = carica_da_firestore_live("volontari_permessi", {})
    if not permessi_caricati:
        permessi_caricati = {
            "ALEX MATTEO CIRSTEA": {
                "cani_chiusi_abilitati": [],
                "cani_gruppo_dedicato_abilitati": [],
            },
            "Babi": {
                "cani_chiusi_abilitati": [],
                "cani_gruppo_dedicato_abilitati": [],
            },
            "Laura C": {
                "cani_chiusi_abilitati": [],
                "cani_gruppo_dedicato_abilitati": [],
            },
        }
    st.session_state.volontari_permessi = permessi_caricati

if "lpu_data" not in st.session_state:
    st.session_state.lpu_data = carica_da_firestore_live("lpu_data", {})

if "cani_archivio" not in st.session_state:
    st.session_state.cani_archivio = carica_da_firestore_live("cani_archivio", {})

if "turni_lpu" not in st.session_state:
    st.session_state.turni_lpu = carica_da_firestore_live("turni_lpu", [])

if "turni" not in st.session_state:
    st.session_state.turni = carica_da_firestore_live("turni", [])

if "note_turni_db" not in st.session_state:
    res_note = carica_da_firestore_live("note_turni", {})
    st.session_state.note_turni_db = res_note if isinstance(res_note, dict) else {}

if "pianificazione_educatrice" not in st.session_state:
    res_pian = carica_da_firestore_live("pianificazione_educatrice", {})
    st.session_state.pianificazione_educatrice = (
        res_pian if isinstance(res_pian, dict) else {}
    )

if "diario_attivita" not in st.session_state:
    res_diario = carica_da_firestore_live("diario_attivita", {})
    st.session_state.diario_attivita = (
        res_diario if isinstance(res_diario, dict) else {}
    )

if "is_admin" not in st.session_state:
    st.session_state.is_admin = False

if "is_educatrice" not in st.session_state:
    st.session_state.is_educatrice = False


# --- CONFIGURAZIONE COLORI E ATTIVITA EDUCATRICE ---
ATTIVITA_EDUCATRICE_MAP = {
    "— Nessuna specifica —": {
        "emoji": "",
        "bg": "#F3F4F6",
        "border": "#6B7280",
        "text": "#1F2937",
    },
    "Passeggiata": {
        "emoji": "🟢",
        "bg": "#DCFCE7",
        "border": "#22C55E",
        "text": "#14532D",
    },
    "Sgambo": {
        "emoji": "🔵",
        "bg": "#DBEAFE",
        "border": "#3B82F6",
        "text": "#1E3A8A",
    },
    "Solo box": {
        "emoji": "🟡",
        "bg": "#FEF9C3",
        "border": "#EAB308",
        "text": "#713F12",
    },
    "Inserimento": {
        "emoji": "🟣",
        "bg": "#F3E8FF",
        "border": "#A855F7",
        "text": "#581C87",
    },
    "Altro (testo libero)": {
        "emoji": "🟠",
        "bg": "#FFEDD5",
        "border": "#F97316",
        "text": "#7C2D12",
    },
}


# --- NORMALIZZAZIONE SLOT EDUCATRICE (COMPATIBILE CON VECCHI E NUOVI DATI) ---
def parsa_slot_educatrice(val_slot):
    persone = []
    attivita = "— Nessuna specifica —"
    attivita_libera = ""

    if isinstance(val_slot, str):
        if val_slot and val_slot != "— Nessuno —":
            persone = [val_slot]
    elif isinstance(val_slot, dict):
        if isinstance(val_slot.get("volontari"), list):
            persone = [
                str(p).strip()
                for p in val_slot.get("volontari", [])
                if str(p).strip() and str(p).strip() != "— Nessuno —"
            ]
        else:
            v1 = str(val_slot.get("vol1", "")).strip()
            v2 = str(val_slot.get("vol2", "")).strip()
            if v1 and v1 not in ("— Nessuno —", "— Nessuno (1 sola persona) —"):
                persone.append(v1)
            if (
                v2
                and v2 not in ("— Nessuno —", "— Nessuno (1 sola persona) —")
                and v2 not in persone
            ):
                persone.append(v2)

        attivita = str(val_slot.get("attivita", "— Nessuna specifica —")).strip()
        attivita_libera = str(val_slot.get("attivita_libera", "")).strip()

    if attivita == "Inserimento (2 persone)":
        attivita = "Inserimento"
    if attivita not in ATTIVITA_EDUCATRICE_MAP:
        if attivita and attivita != "— Nessuna specifica —":
            attivita_libera = attivita
            attivita = "Altro (testo libero)"
        else:
            attivita = "— Nessuna specifica —"

    return persone, attivita, attivita_libera


def descrivi_attivita_slot(attivita, attivita_libera):
    if not attivita or attivita == "— Nessuna specifica —":
        return "", ""
    stile = ATTIVITA_EDUCATRICE_MAP.get(
        attivita, ATTIVITA_EDUCATRICE_MAP["— Nessuna specifica —"]
    )
    if attivita == "Altro (testo libero)":
        testo = attivita_libera if attivita_libera else "Attività libera"
        return stile["emoji"], testo
    return stile["emoji"], attivita


# --- FUNZIONE DI SUPPORTO PER RECUPERO PERMESSI ROBUSTO (CASE-INSENSITIVE) ---
def ottieni_permessi_volontario(volontario):
    if not volontario:
        return {}
    vol_lower = volontario.strip().lower()
    for k, v in st.session_state.volontari_permessi.items():
        if k.strip().lower() == vol_lower:
            return v
    return {}


def volontario_abilitato_a_cane(volontario, nome_cane, dettagli_cane):
    if not volontario:
        return False
    is_chiuso = dettagli_cane.get("cane_chiuso", False)
    is_gruppo = dettagli_cane.get("gruppo_dedicato", False)
    if not is_chiuso and not is_gruppo:
        return True

    permessi = ottieni_permessi_volontario(volontario)
    cani_chiusi_ab = [
        c.strip().lower() for c in permessi.get("cani_chiusi_abilitati", [])
    ]
    cani_gruppo_ab = [
        c.strip().lower() for c in permessi.get("cani_gruppo_dedicato_abilitati", [])
    ]
    cane_low = nome_cane.strip().lower()

    if is_chiuso and cane_low in cani_chiusi_ab:
        return True
    if is_gruppo and cane_low in cani_gruppo_ab:
        return True
    return False


# --- FUNZIONE DI VALIDAZIONE IN POSITIVO (ABILITAZIONI) ---
def valida_e_salva_turno(volontario_selezionato, cani_selezionati):
    permessi_vol = ottieni_permessi_volontario(volontario_selezionato)
    cani_chiusi_abilitati = [
        c.strip().lower() for c in permessi_vol.get("cani_chiusi_abilitati", [])
    ]
    cani_gruppo_dedicato_abilitati = [
        c.strip().lower()
        for c in permessi_vol.get("cani_gruppo_dedicato_abilitati", [])
    ]

    cani_non_abilitati_chiusi = []
    cani_non_abilitati_gruppo = []

    for cane in cani_selezionati:
        dettagli_cane = st.session_state.cani_dettagli.get(cane, {})
        is_cane_chiuso = dettagli_cane.get("cane_chiuso", False)
        is_gruppo_dedicato = dettagli_cane.get("gruppo_dedicato", False)
        cane_lower = cane.strip().lower()

        if is_cane_chiuso and cane_lower not in cani_chiusi_abilitati:
            cani_non_abilitati_chiusi.append(cane)

        if is_gruppo_dedicato and cane_lower not in cani_gruppo_dedicato_abilitati:
            cani_non_abilitati_gruppo.append(cane)

    errori_totali = []
    if cani_non_abilitati_chiusi:
        elenco_chiusi = ", ".join(cani_non_abilitati_chiusi)
        errori_totali.append(
            f"non risulti abilitato alla gestione dei cani chiusi: `{elenco_chiusi}`"
        )

    if cani_non_abilitati_gruppo:
        elenco_gruppo = ", ".join(cani_non_abilitati_gruppo)
        errori_totali.append(
            f"non risulti abilitato per i cani con gruppo dedicato: `{elenco_gruppo}`"
        )

    if errori_totali:
        messaggio_finale = (
            "⚠️ "
            + " e ".join(errori_totali)
            + ". Seleziona solo i cani per cui possiedi l'abilitazione."
        )
        st.toast(messaggio_finale, icon="🚨")
        st.error(messaggio_finale)
        return False

    return True


# --- FUNZIONE VALIDAZIONE COERENZA ORARIA (INIZIO E FINE RISPETTO ALLA FASCIA) ---
def valida_coerenza_orario(fascia_scelta, ora_in, ora_out=None, senza_fine_flag=False):
    if not senza_fine_flag and ora_out is not None:
        if ora_out <= ora_in:
            return (
                False,
                "❌ **Errore orario:** L'orario di fine deve essere successivo all'orario di inizio.",
            )

    if fascia_scelta == "Mattina":
        if ora_in >= time(13, 0):
            return (
                False,
                "❌ **Errore di coerenza:** Hai scelto la fascia **Mattina**, ma l'orario di inizio è pomeridiano (dalle 13:00 in poi).",
            )
        if not senza_fine_flag and ora_out is not None and ora_out > time(14, 0):
            return (
                False,
                "❌ **Errore di coerenza:** Hai scelto la fascia **Mattina**, ma l'orario di fine supera le 14:00. Se copri anche il pomeriggio, usa la spunta 'Proseguo anche al pomeriggio' o registra due turni.",
            )
    elif fascia_scelta == "Pomeriggio":
        if ora_in < time(12, 0):
            return (
                False,
                "❌ **Errore di coerenza:** Hai scelto la fascia **Pomeriggio**, ma l'orario di inizio è mattutino (prima delle 12:00).",
            )
        if not senza_fine_flag and ora_out is not None and ora_out <= time(13, 0):
            return (
                False,
                "❌ **Errore di coerenza:** Hai scelto la fascia **Pomeriggio**, ma l'orario di fine è entro le 13:00.",
            )

    return True, ""


# --- PARSING ORARIO SALVATO PER POPOLARE LA MODIFICA ---
def estrai_orari_da_stringa(orario_str, fascia_fallback="Mattina"):
    def_in = time(8, 30) if fascia_fallback == "Mattina" else time(14, 30)
    def_out = time(12, 0) if fascia_fallback == "Mattina" else time(18, 0)
    if not orario_str:
        return def_in, def_out, False
    testo = orario_str.strip()
    if testo.startswith("Dalle "):
        try:
            parte = testo.replace("Dalle ", "").strip()
            t_in = datetime.strptime(parte, "%H:%M").time()
            return t_in, def_out, True
        except Exception:
            return def_in, def_out, True
    if "-" in testo:
        try:
            parti = testo.split("-")
            t_in = datetime.strptime(parti[0].strip(), "%H:%M").time()
            t_out = datetime.strptime(parti[1].strip(), "%H:%M").time()
            return t_in, t_out, False
        except Exception:
            return def_in, def_out, False
    return def_in, def_out, False


# --- FORMATTAZIONE ORARIO E BADGE TURNO CONTINUATO ---
def formatta_orario_mostra(turno_dict):
    orario_raw = str(turno_dict.get("orario", "")).strip()
    tipo_cont = turno_dict.get("continuato_ruolo", "")

    if tipo_cont == "pomeriggio_collegato":
        if orario_raw.startswith("Dalle "):
            return "Continuato dal mattino senza fine"
        return "Continuato dal mattino"

    return orario_raw


def formatta_badge_continuato(turno_dict):
    tipo_cont = turno_dict.get("continuato_ruolo", "")
    if tipo_cont in ("mattina_prosegue", "pomeriggio_collegato"):
        return " `🔄 continuato`"
    return ""


# --- GESTIONE ORARIO ITALIANO ESATTO ---
tz_italia = pytz.timezone("Europe/Rome")
adesso = datetime.now(tz_italia)
giorno_settimana = adesso.weekday()
ora_attuale = adesso.hour

is_weekend_reale = (giorno_settimana > 4) or (
    giorno_settimana == 4 and ora_attuale >= 17
)
is_weekend_o_venerdi_sera = is_weekend_reale


# --- FUNZIONE CALCOLO ETA AUTOMATICO (CON MESI) ---
def calcola_eta(data_nascita_str):
    if not data_nascita_str or data_nascita_str == "N/D":
        return "N/D"
    try:
        data_nascita = datetime.strptime(data_nascita_str, "%d/%m/%Y").date()
        oggi = datetime.now(tz_italia).date()

        anni = oggi.year - data_nascita.year
        mesi = oggi.month - data_nascita.month
        giorni = oggi.day - data_nascita.day

        if giorni < 0:
            mesi -= 1
        if mesi < 0:
            anni -= 1
            mesi += 12

        if anni == 0 and mesi == 0:
            return "Cucciolo (meno di un mese)"
        elif anni == 0:
            return f"{mesi} {'mese' if mesi == 1 else 'mesi'}"
        elif mesi == 0:
            return f"{anni} {'anno' if anni == 1 else 'anni'}"
        else:
            return f"{anni} {'anno' if anni == 1 else 'anni'} e {mesi} {'mese' if mesi == 1 else 'mesi'}"
    except Exception:
        return "N/D"


# --- FUNZIONE GESTIONE INTERVALLI E CHIAVI SETTIMANA (STABILE) ---
def get_info_settimane():
    oggi = datetime.now(tz_italia)
    giorni_da_lunedi = oggi.weekday()
    lunedi_corrente = oggi - timedelta(days=giorni_da_lunedi)
    lunedi_corrente = lunedi_corrente.replace(hour=0, minute=0, second=0, microsecond=0)
    domenica_corrente = lunedi_corrente + timedelta(days=6)

    lunedi_prossimo = lunedi_corrente + timedelta(days=7)
    domenica_prossima = domenica_corrente + timedelta(days=7)

    fmt = "%d/%m/%Y"

    anno_corr, num_sett_corr, _ = lunedi_corrente.isocalendar()
    chiave_corr = f"{anno_corr}-W{num_sett_corr:02d}"

    anno_pros, num_sett_pros, _ = lunedi_prossimo.isocalendar()
    chiave_pros = f"{anno_pros}-W{num_sett_pros:02d}"

    label_corr = f"Settimana dal {lunedi_corrente.strftime(fmt)} al {domenica_corrente.strftime(fmt)}"
    label_pros = f"Prossima Settimana dal {lunedi_prossimo.strftime(fmt)} al {domenica_prossima.strftime(fmt)}"

    return {
        chiave_corr: label_corr,
        chiave_pros: label_pros,
        "chiave_corr": chiave_corr,
        "chiave_pros": chiave_pros,
        "label_corr": label_corr,
        "label_pros": label_pros,
        "lunedi_corrente": lunedi_corrente,
        "domenica_corrente": domenica_corrente,
        "lunedi_prossimo": lunedi_prossimo,
        "domenica_prossima": domenica_prossima,
    }


info_sett = get_info_settimane()
label_corr = info_sett["label_corr"]
label_pros = info_sett["label_pros"]
chiave_corr = info_sett["chiave_corr"]
chiave_pros = info_sett["chiave_pros"]


def formatta_label_da_chiave_settimana(chiave_w):
    if chiave_w == chiave_corr:
        return f"📌 Corrente: {label_corr}"
    if chiave_w == chiave_pros:
        return f"⏭️ Prossima: {label_pros}"
    try:
        anno_s, sett_s = chiave_w.split("-W")
        lun_r = datetime.fromisocalendar(int(anno_s), int(sett_s), 1)
        dom_r = lun_r + timedelta(days=6)
        return f"🗂️ Storico ({chiave_w}): dal {lun_r.strftime('%d/%m/%Y')} al {dom_r.strftime('%d/%m/%Y')}"
    except Exception:
        return str(chiave_w)


def carica_turni_normalizzati():
    turni_grezzi = carica_da_firestore_live("turni", [])
    turni_normalizzati = []
    fmt = "%d/%m/%Y"

    for t in turni_grezzi:
        s_chiave = t.get("settimana_chiave", "")

        if not s_chiave:
            s_label = t.get("settimana", "")
            if "Prossima Settimana" in s_label:
                t["settimana_chiave"] = chiave_pros
            else:
                t["settimana_chiave"] = chiave_corr

        chiave_corrente_turno = t.get("settimana_chiave")
        try:
            anno_str, sett_str = chiave_corrente_turno.split("-W")
            anno = int(anno_str)
            settimana = int(sett_str)
            lunedi_rif = datetime.fromisocalendar(anno, settimana, 1).replace(
                hour=0, minute=0, second=0, microsecond=0, tzinfo=tz_italia
            )
            domenica_rif = lunedi_rif + timedelta(days=6)

            t["settimana"] = (
                f"Settimana dal {lunedi_rif.strftime(fmt)} al {domenica_rif.strftime(fmt)}"
            )
        except Exception:
            pass

        turni_normalizzati.append(t)
    return turni_normalizzati


# --- AGGIORNAMENTO AUTOMATICO TURNI ESISTENTI PER NUOVO CANE ---
def propaga_nuovo_cane_ai_turni_futuri(
    nome_nuovo_cane, dettagli_nuovo_cane, lista_cani_precedente
):
    try:
        data_entrata_str = dettagli_nuovo_cane.get("data_entrata", "")
        data_entrata_date = datetime.strptime(data_entrata_str, "%d/%m/%Y").date()
    except Exception:
        data_entrata_date = datetime.now(tz_italia).date()

    is_chiuso_nuovo = dettagli_nuovo_cane.get("cane_chiuso", False)
    is_gruppo_nuovo = dettagli_nuovo_cane.get("gruppo_dedicato", False)
    nuovo_cane_lower = nome_nuovo_cane.strip().lower()

    giorni_lista = [
        "Lunedì",
        "Martedì",
        "Mercoledì",
        "Giovedì",
        "Venerdì",
        "Sabato",
        "Domenica",
    ]
    turni_esistenti = carica_turni_normalizzati()
    turni_aggiornati_count = 0

    for t in turni_esistenti:
        t_id = str(t.get("id", ""))
        vol_nome = str(t.get("volontario", ""))

        if t_id.startswith("lpu_") or "(LPU)" in vol_nome:
            continue

        s_chiave = t.get("settimana_chiave", "")
        if s_chiave not in (chiave_corr, chiave_pros):
            continue

        try:
            anno_str, sett_str = s_chiave.split("-W")
            lunedi_rif = datetime.fromisocalendar(
                int(anno_str), int(sett_str), 1
            ).date()
            idx_giorno = giorni_lista.index(t.get("giorno", ""))
            data_turno = lunedi_rif + timedelta(days=idx_giorno)
        except Exception:
            continue

        if data_turno < data_entrata_date:
            continue

        cani_attuali_turno = list(t.get("cani_fatti", []))
        if not cani_attuali_turno or nome_nuovo_cane in cani_attuali_turno:
            continue

        permessi_vol = ottieni_permessi_volontario(vol_nome)
        cani_chiusi_ab = [
            c.strip().lower() for c in permessi_vol.get("cani_chiusi_abilitati", [])
        ]
        cani_gruppo_ab = [
            c.strip().lower()
            for c in permessi_vol.get("cani_gruppo_dedicato_abilitati", [])
        ]

        if is_chiuso_nuovo and nuovo_cane_lower not in cani_chiusi_ab:
            continue
        if is_gruppo_nuovo and nuovo_cane_lower not in cani_gruppo_ab:
            continue

        cani_attesi_prima = set()
        for c_old in lista_cani_precedente:
            det_old = st.session_state.cani_dettagli.get(c_old, {})
            try:
                d_ent_old = datetime.strptime(
                    det_old.get("data_entrata", "01/01/2000"), "%d/%m/%Y"
                ).date()
            except Exception:
                d_ent_old = datetime(2000, 1, 1).date()

            if d_ent_old > data_turno:
                continue

            c_old_low = c_old.strip().lower()
            chiuso_old = det_old.get("cane_chiuso", False)
            gruppo_old = det_old.get("gruppo_dedicato", False)

            if not chiuso_old and not gruppo_old:
                cani_attesi_prima.add(c_old)
            elif chiuso_old and c_old_low in cani_chiusi_ab:
                cani_attesi_prima.add(c_old)
            elif gruppo_old and c_old_low in cani_gruppo_ab:
                cani_attesi_prima.add(c_old)

        if not cani_attesi_prima.issubset(set(cani_attuali_turno)):
            continue

        cani_attuali_turno.append(nome_nuovo_cane)
        t_da_salvare = dict(t)
        t_da_salvare["cani_fatti"] = cani_attuali_turno
        db.collection("turni").document(t_id).set(t_da_salvare)
        turni_aggiornati_count += 1

    if turni_aggiornati_count > 0:
        st.cache_data.clear()

    return turni_aggiornati_count


# --- INTERCETTAZIONE CLICK SUL NOME DEL CANE IN PANORAMICA (SOLO ADMIN) ---
if "ed_cane" in st.query_params:
    if st.session_state.get("is_admin", False):
        st.session_state["pending_ed_dialog"] = {
            "cane": st.query_params.get("ed_cane", ""),
            "sett": st.query_params.get("ed_sett", chiave_corr),
            "giorno": st.query_params.get("ed_g", ""),
            "fascia": st.query_params.get("ed_f", ""),
        }
        st.session_state["nav_jump_menu"] = "👀 Panoramica"
    st.query_params.clear()


# --- GESTIONE NAVIGAZIONE RAPIDA DA PANORAMICA A EDUCATRICE ---
if "nav_jump_menu" in st.session_state:
    st.session_state["menu_nav_corrente"] = st.session_state.pop("nav_jump_menu")


# --- BARRA LATERALE (SIDEBAR) ---
with st.sidebar:
    if os.path.exists("icona.jpg"):
        st.image("icona.jpg", width=80)

    st.title("🐾 Menu Rapido")

    if st.button("🔄 Aggiorna Dati da Firebase"):
        st.cache_data.clear()
        st.session_state.diario_attivita = carica_da_firestore_live(
            "diario_attivita", {}
        )
        st.session_state.pianificazione_educatrice = carica_da_firestore_live(
            "pianificazione_educatrice", {}
        )
        st.success("Dati aggiornati!")
        st.rerun()

    with st.expander("🔍 Cerca i miei turni", expanded=False):
        turni_esistenti_side = carica_turni_normalizzati()
        nomi_side = sorted(
            list(
                set(
                    t.get("volontario", "").strip()
                    for t in turni_esistenti_side
                    if t.get("volontario")
                )
            )
        )

        if not nomi_side:
            st.info("Nessun turno registrato nel sistema.")
        else:
            nome_cercato_side = st.selectbox(
                "Seleziona il tuo nome:",
                nomi_side,
                key="selettore_miei_turni_sidebar",
            )
            turni_pers_side = [
                t
                for t in turni_esistenti_side
                if t.get("volontario", "").strip().lower()
                == nome_cercato_side.lower()
            ]

            if not turni_pers_side:
                st.write("Nessun turno trovato.")
            else:
                for tp in turni_pers_side:
                    cani_str = ", ".join(tp.get("cani_fatti", []))
                    if cani_str:
                        dettaglio_str = f"🐾 [{cani_str}]"
                    else:
                        dettaglio_str = "🧹 *Pulizie / LPU*"

                    s_key = tp.get("settimana_chiave", tp.get("settimana"))
                    s_label = info_sett.get(s_key, tp.get("settimana"))
                    badge_cont = " (Continuato)" if tp.get("continuato_ruolo") else ""
                    orario_mostra_side = formatta_orario_mostra(tp)

                    st.markdown(
                        f"• **{s_label}**<br>📅 {tp.get('giorno')} ({tp.get('fascia')}{badge_cont})<br>⏰ {orario_mostra_side}<br>{dettaglio_str}",
                        unsafe_allow_html=True,
                    )
                    st.markdown("---")

    st.markdown("---")

    with st.expander("🎛️ Filtra Panoramica", expanded=False):
        tutti_i_cani_presenti = sorted(list(st.session_state.cani))
        filtro_cane = st.selectbox(
            "Filtra per cane:",
            ["Tutti i cani"] + tutti_i_cani_presenti,
            key="filtro_cane_side",
        )

        turni_temp = carica_turni_normalizzati()
        tutti_i_volontari = sorted(
            list(set(t.get("volontario") for t in turni_temp if t.get("volontario")))
        )
        filtro_volontario = st.selectbox(
            "Filtra per volontario:",
            ["Tutti i volontari"] + tutti_i_volontari,
            key="filtro_vol_side",
        )

    st.markdown("---")

    with st.expander("🔒 Area Admin", expanded=False):
        ADMIN_PASSWORD_CORRETTA = st.secrets.get("ADMIN_PASSWORD")
        if not st.session_state.is_admin:
            with st.form("form_login_admin_side"):
                pwd_input = st.text_input("Password:", type="password", key="pwd_side")
                btn_login = st.form_submit_button("Sblocca")
                if btn_login:
                    if ADMIN_PASSWORD_CORRETTA and pwd_input == ADMIN_PASSWORD_CORRETTA:
                        st.session_state.is_admin = True
                        st.success("Sbloccato!")
                        st.rerun()
                    else:
                        st.error("Errata.")
        else:
            st.success("🔓 Admin attivo")
            scelta_simulazione = st.selectbox(
                "Simulazione Periodo:",
                [
                    "📅 Automatico",
                    "⚠️ Simula Weekend",
                    "🟢 Simula Feriale",
                ],
                key="selettore_simulazione_side",
            )

            if scelta_simulazione == "⚠️ Simula Weekend":
                is_weekend_o_venerdi_sera = True
            elif scelta_simulazione == "🟢 Simula Feriale":
                is_weekend_o_venerdi_sera = False
            else:
                is_weekend_o_venerdi_sera = is_weekend_reale

            if st.button("🔒 Esci Admin", key="esci_admin_side"):
                st.session_state.is_admin = False
                if st.session_state.get("menu_nav_corrente") in (
                    "🎓 Cani Chiusi / Gruppo",
                    "📓 Diario",
                ):
                    st.session_state["menu_nav_corrente"] = "📅 Inserisci"
                st.rerun()

# --- INTESTAZIONE PRINCIPALE PULITA ---
st.title("🐾 Turni Canile")

with st.container():
    turni_notifiche = carica_turni_normalizzati()

    giorni_map_ita = [
        "Lunedì",
        "Martedì",
        "Mercoledì",
        "Giovedì",
        "Venerdì",
        "Sabato",
        "Domenica",
    ]
    giorno_oggi_str = giorni_map_ita[adesso.weekday()]

    turni_oggi = [
        t
        for t in turni_notifiche
        if t.get("giorno") == giorno_oggi_str
        and t.get("settimana_chiave", t.get("settimana")) == chiave_corr
    ]

    cani_coperti_oggi = set()
    for t in turni_oggi:
        for c in t.get("cani_fatti", []):
            cani_coperti_oggi.add(c)

    cani_scoperti_oggi = []
    data_oggi_date = adesso.date()
    for c in st.session_state.cani:
        if c not in cani_coperti_oggi:
            d_entrata_str = st.session_state.cani_dettagli.get(c, {}).get(
                "data_entrata", "01/01/2000"
            )
            try:
                d_ent_date = datetime.strptime(d_entrata_str, "%d/%m/%Y").date()
            except Exception:
                d_ent_date = datetime(2000, 1, 1).date()
            if d_ent_date <= data_oggi_date:
                cani_scoperti_oggi.append(c)

    if len(turni_oggi) > 0 and cani_scoperti_oggi:
        with st.expander(
            "🔔 Avviso del Giorno (Clicca per chiudere/aprire)", expanded=True
        ):
            st.warning(
                f"⚠️ **Attenzione ({giorno_oggi_str}):** Ci sono cani senza volontari assegnati oggi: `{', '.join(cani_scoperti_oggi)}`"
            )

# --- MENU PRINCIPALE (DINAMICO PER ADMIN / VOLONTARI) ---
if st.session_state.is_admin:
    opzioni_menu = [
        "📅 Inserisci",
        "👀 Panoramica",
        "🎓 Cani Chiusi / Gruppo",
        "📓 Diario",
        "🐶 Cani",
        "📊 Statistiche",
        "📚 Archivio",
        "👥 Volontari",
        "🛠️ Gestione LPU (Admin)",
        "🏡 Archivio Cani Adottati",
    ]
    if (
        "menu_nav_corrente" not in st.session_state
        or st.session_state["menu_nav_corrente"] not in opzioni_menu
    ):
        st.session_state["menu_nav_corrente"] = opzioni_menu[0]
    menu = st.pills("Seleziona sezione:", opzioni_menu, key="menu_nav_corrente")
else:
    opzioni_principali = [
        "📅 Inserisci",
        "👀 Panoramica",
        "🐶 Cani",
        "📁 Altro",
    ]
    if (
        "menu_nav_corrente" not in st.session_state
        or st.session_state["menu_nav_corrente"] not in opzioni_principali
    ):
        st.session_state["menu_nav_corrente"] = "📅 Inserisci"
    menu_principale = st.pills(
        "Seleziona sezione:", opzioni_principali, key="menu_nav_corrente"
    )

    if menu_principale == "📁 Altro":
        sub_opzioni = [
            "📊 Statistiche",
            "📚 Archivio Settimane",
            "🏡 Archivio Cani Adottati",
        ]
        menu = st.selectbox(
            "Seleziona una voce dall'archivio / gestione:",
            sub_opzioni,
            key="sottomenu_altro",
        )
    else:
        menu = menu_principale

st.markdown("---")

if is_weekend_o_venerdi_sera:
    st.warning(
        "⚠️ **Promemoria Canile:** È iniziato il fine settimana! Ricordati di"
        " selezionare la **'Prossima Settimana'** qui sotto per inserire i tuoi"
        " turni per la settimana che sta per arrivare."
    )


def get_lista_volontari():
    return sorted(list(set(st.session_state.volontari_db)))


if menu == "📅 Inserisci":
    st.header("Gestione Turni")

    if is_weekend_o_venerdi_sera:
        opzioni_settimana_scelta = [label_corr, label_pros]
        chiavi_mappa_scelta = {label_corr: chiave_corr, label_pros: chiave_pros}
    else:
        opzioni_settimana_scelta = [label_corr]
        chiavi_mappa_scelta = {label_corr: chiave_corr}

    settimana_scelta_label = st.radio(
        "Per quale settimana vuoi inserire il turno?",
        opzioni_settimana_scelta,
        horizontal=True,
    )
    settimana_scelta_chiave = chiavi_mappa_scelta[settimana_scelta_label]

    volontari_registrati = get_lista_volontari()

    st.markdown("### 👤 1. Il tuo Nome")
    scelte_volontario = (
        ["-- Seleziona il tuo nome --"]
        + volontari_registrati
        + ["➕ Altro / Nuovo volontario"]
    )

    scelta_volontario_dropdown = st.selectbox(
        "Seleziona o inserisci il tuo Nome e Cognome:",
        scelte_volontario,
        key="selettore_nome_principale",
    )

    volontario_finale = ""
    if scelta_volontario_dropdown == "➕ Altro / Nuovo volontario":
        volontario_nuovo_input = st.text_input(
            "Scrivi qui il tuo Nome e Cognome:", key="input_nuovo_volontario_libero"
        )
        volontario_finale = volontario_nuovo_input.strip()
    elif scelta_volontario_dropdown != "-- Seleziona il tuo nome --":
        volontario_finale = scelta_volontario_dropdown

    st.markdown("---")

    modalita_inserimento = st.radio(
        "Modalità di inserimento:",
        ["Turno Singolo", "Inserimento Multiplo (Più giorni in un colpo)"],
        horizontal=True,
        key="radio_modalita_inserimento",
    )

    st.markdown("---")

    if modalita_inserimento == "Turno Singolo":
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            giorno = st.selectbox(
                "Giorno della settimana:",
                [
                    "Lunedì",
                    "Martedì",
                    "Mercoledì",
                    "Giovedì",
                    "Venerdì",
                    "Sabato",
                    "Domenica",
                ],
                key="giorno_form_dinamico",
            )
        with col_f2:
            fascia = st.selectbox(
                "Fascia oraria:",
                ["Mattina", "Pomeriggio"],
                key="selettore_fascia_form",
            )

        if fascia == "Mattina":
            default_inizio = time(8, 30)
            default_fine = time(12, 0)
        else:
            default_inizio = time(14, 30)
            default_fine = time(18, 0)

        st.markdown("### 🕒 2. Dettagli Turno e Cani")
        col1, col2 = st.columns(2)

        prosegui_pome = False
        ora_fine_pome_cont = time(18, 0)
        senza_fine_pome_cont = False

        with col1:
            st.markdown(f"**Orario per {fascia}:**")

            if fascia == "Mattina":
                prosegui_pome = st.checkbox(
                    "🔄 Proseguo anche al pomeriggio (orario continuato)",
                    value=False,
                    key="chk_continuato_singolo",
                )

            col_ora1, col_ora2 = st.columns(2)
            with col_ora1:
                ora_inizio = st.time_input(
                    "Da:", value=default_inizio, key=f"ora_inizio_dinamica_{fascia}"
                )

            if prosegui_pome:
                senza_fine = True
                ora_fine = None
                with col_ora2:
                    st.markdown(
                        "<br><i>Continua al pomeriggio</i>", unsafe_allow_html=True
                    )
                orario = f"Dalle {ora_inizio.strftime('%H:%M')}"

                st.caption("A che ora finisci al pomeriggio?")
                col_fp1, col_fp2 = st.columns(2)
                with col_fp1:
                    senza_fine_pome_cont = st.checkbox(
                        "Senza fine al pome",
                        value=False,
                        key="chk_sf_pome_cont_singolo",
                    )
                with col_fp2:
                    if not senza_fine_pome_cont:
                        ora_fine_pome_cont = st.time_input(
                            "Fine turno pome:",
                            value=time(18, 0),
                            key="ora_fine_pome_cont_singolo",
                        )
                    else:
                        st.caption("Nessun limite")
            else:
                senza_fine = st.checkbox(
                    "Senza orario di fine (da quest'ora in poi)",
                    key="senza_fine_dinamico",
                )
                ora_fine = None
                with col_ora2:
                    if not senza_fine:
                        ora_fine = st.time_input(
                            "A:", value=default_fine, key=f"ora_fine_dinamica_{fascia}"
                        )
                    else:
                        st.markdown("<br><i>Nessun limite</i>", unsafe_allow_html=True)

                if senza_fine:
                    orario = f"Dalle {ora_inizio.strftime('%H:%M')}"
                else:
                    orario = (
                        f"{ora_inizio.strftime('%H:%M')} - {ora_fine.strftime('%H:%M')}"
                    )

        permessi_vol_corrente = ottieni_permessi_volontario(volontario_finale)
        cani_chiusi_abilitati = [
            c.strip().lower()
            for c in permessi_vol_corrente.get("cani_chiusi_abilitati", [])
        ]
        cani_gruppo_abilitati = [
            c.strip().lower()
            for c in permessi_vol_corrente.get("cani_gruppo_dedicato_abilitati", [])
        ]

        cani_abilitati_utente = []
        for c in st.session_state.cani:
            dettagli_c = st.session_state.cani_dettagli.get(c, {})
            is_chiuso = dettagli_c.get("cane_chiuso", False)
            is_gruppo = dettagli_c.get("gruppo_dedicato", False)
            c_lower = c.strip().lower()

            if not is_chiuso and not is_gruppo:
                cani_abilitati_utente.append(c)
                continue
            if is_chiuso and c_lower in cani_chiusi_abilitati:
                cani_abilitati_utente.append(c)
                continue
            if is_gruppo and c_lower in cani_gruppo_abilitati:
                cani_abilitati_utente.append(c)
                continue

        safe_vol_key = (
            volontario_finale.replace(" ", "_").lower()
            if volontario_finale
            else "default"
        )
        pill_key_singolo = f"pills_cani_abilitati_{safe_vol_key}"

        cani_fatti = st.pills(
            "✅ Cani (i tuoi abilitati sono già preselezionati):",
            options=st.session_state.cani,
            default=cani_abilitati_utente,
            selection_mode="multi",
            key=pill_key_singolo,
        )

        cani_non_autorizzati_selezionati = []
        for c in cani_fatti:
            dettagli_c = st.session_state.cani_dettagli.get(c, {})
            c_lower = c.strip().lower()
            if dettagli_c.get("cane_chiuso", False) and c_lower not in cani_chiusi_abilitati:
                cani_non_autorizzati_selezionati.append(c)
            elif (
                dettagli_c.get("gruppo_dedicato", False)
                and c_lower not in cani_gruppo_abilitati
            ):
                cani_non_autorizzati_selezionati.append(c)

        if cani_non_autorizzati_selezionati:
            st.error(
                f"🚨 **ATTENZIONE:** Hai selezionato `{', '.join(cani_non_autorizzati_selezionati)}`, ma **non possiedi l'abilitazione** per gestirlo/i! Il sistema bloccherà la registrazione."
            )

        st.markdown("### 💬 3. Nota o Avviso Personale (Opzionale)")
        nota_personale_input = st.text_area(
            "Se vuoi avvisare di qualcosa per questo turno (es. arrivo in ritardo, esigenze particolari):",
            placeholder="Scrivi qui eventuali note...",
            key="input_nota_personale_form",
        )

        submit_button = st.button(label="Registra Turno 🚀", key="btn_submit_turno")

        if submit_button:
            orario_valido, msg_orario = valida_coerenza_orario(
                fascia, ora_inizio, ora_fine, senza_fine
            )
            if not orario_valido:
                st.toast(msg_orario, icon="🚨")
                st.error(msg_orario)
            elif (
                prosegui_pome
                and not senza_fine_pome_cont
                and ora_fine_pome_cont <= time(14, 30)
            ):
                msg_err_p = "❌ **Errore orario pomeriggio:** L'orario di fine del pomeriggio deve essere successivo alle 14:30."
                st.toast(msg_err_p, icon="🚨")
                st.error(msg_err_p)
            else:
                if not volontario_finale:
                    msg = "⚠️ Per favore, seleziona il tuo nome dal menu a tendina o scrivi il tuo nome e cognome."
                    st.toast(msg, icon="⚠️")
                    st.warning(msg)
                elif not cani_fatti:
                    msg = "❌ **Errore:** Devi selezionare almeno un cane per poter registrare il turno!"
                    st.toast(msg, icon="🚨")
                    st.error(msg)
                elif not valida_e_salva_turno(volontario_finale, cani_fatti):
                    pass
                else:
                    if volontario_finale not in st.session_state.volontari_db:
                        st.session_state.volontari_db.append(volontario_finale)
                        db.collection("volontari").document("lista").set(
                            {"elementi": st.session_state.volontari_db}
                        )
                        st.cache_data.clear()

                    lista_turni = carica_turni_normalizzati()
                    volontario_normalizzato = volontario_finale.strip().lower()
                    doppione_trovato = any(
                        t.get("volontario", "").strip().lower()
                        == volontario_normalizzato
                        and t.get("settimana_chiave", t.get("settimana"))
                        == settimana_scelta_chiave
                        and t.get("giorno") == giorno
                        and t.get("fascia") == fascia
                        for t in lista_turni
                    )

                    doppione_pome_cont = False
                    if prosegui_pome:
                        doppione_pome_cont = any(
                            t.get("volontario", "").strip().lower()
                            == volontario_normalizzato
                            and t.get("settimana_chiave", t.get("settimana"))
                            == settimana_scelta_chiave
                            and t.get("giorno") == giorno
                            and t.get("fascia") == "Pomeriggio"
                            for t in lista_turni
                        )

                    if doppione_trovato:
                        msg = f"⚠️ **Attenzione:** {volontario_finale} risulta già registrato per {giorno} ({fascia}) in questa settimana!"
                        st.toast(msg, icon="⚠️")
                        st.error(msg)
                    elif doppione_pome_cont:
                        msg = f"⚠️ **Attenzione:** {volontario_finale} risulta già registrato per {giorno} (Pomeriggio) in questa settimana!"
                        st.toast(msg, icon="⚠️")
                        st.error(msg)
                    else:
                        base_ts = str(datetime.now().timestamp())
                        id_turno = base_ts
                        gruppo_id = f"cont_{base_ts}" if prosegui_pome else ""

                        nuovo_turno = {
                            "id": id_turno,
                            "settimana": settimana_scelta_label,
                            "settimana_chiave": settimana_scelta_chiave,
                            "volontario": volontario_finale,
                            "giorno": giorno,
                            "fascia": fascia,
                            "orario": orario,
                            "cani_fatti": cani_fatti,
                            "note": nota_personale_input.strip(),
                        }
                        if prosegui_pome:
                            nuovo_turno["gruppo_continuato_id"] = gruppo_id
                            nuovo_turno["continuato_ruolo"] = "mattina_prosegue"

                        try:
                            db.collection("turni").document(id_turno).set(nuovo_turno)

                            if prosegui_pome:
                                id_turno_pome = f"{base_ts}_pome"
                                orario_pome_str = (
                                    "Dalle 14:30"
                                    if senza_fine_pome_cont
                                    else f"14:30 - {ora_fine_pome_cont.strftime('%H:%M')}"
                                )
                                nuovo_turno_pome = {
                                    "id": id_turno_pome,
                                    "settimana": settimana_scelta_label,
                                    "settimana_chiave": settimana_scelta_chiave,
                                    "volontario": volontario_finale,
                                    "giorno": giorno,
                                    "fascia": "Pomeriggio",
                                    "orario": orario_pome_str,
                                    "cani_fatti": cani_fatti,
                                    "note": nota_personale_input.strip(),
                                    "gruppo_continuato_id": gruppo_id,
                                    "continuato_ruolo": "pomeriggio_collegato",
                                }
                                db.collection("turni").document(id_turno_pome).set(
                                    nuovo_turno_pome
                                )

                            st.cache_data.clear()
                            msg_ok = (
                                f"Turno continuato registrato per {volontario_finale}!"
                                if prosegui_pome
                                else f"Turno registrato con successo per {volontario_finale}!"
                            )
                            st.toast(msg_ok, icon="🎉")
                            st.rerun()
                        except Exception as e:
                            st.error(f"ERRORE DI SCRITTURA FIREBASE: {e}")

    else:
        st.markdown("### 📅 Seleziona i giorni della settimana")
        tutti_i_giorni = [
            "Lunedì",
            "Martedì",
            "Mercoledì",
            "Giovedì",
            "Venerdì",
            "Sabato",
            "Domenica",
        ]

        giorni_scelti_multiplo = []
        cols_giorni = st.columns(4)
        for idx_g, g_item in enumerate(tutti_i_giorni):
            with cols_giorni[idx_g % 4]:
                if st.checkbox(g_item, key=f"chk_multiplo_{g_item}"):
                    giorni_scelti_multiplo.append(g_item)

        col_f1_m, col_f2_m = st.columns(2)
        with col_f1_m:
            fascia_multiplo = st.selectbox(
                "Fascia oraria comune:",
                ["Mattina", "Pomeriggio"],
                key="selettore_fascia_multiplo",
            )

        if fascia_multiplo == "Mattina":
            def_i_m = time(8, 30)
            def_f_m = time(12, 0)
        else:
            def_i_m = time(14, 30)
            def_f_m = time(18, 0)

        st.markdown("### 🕒 Dettagli Orario e Cani Comuni")
        col_m1, col_m2 = st.columns(2)

        prosegui_pome_m = False
        ora_fine_pome_cont_m = time(18, 0)
        senza_fine_pome_cont_m = False

        with col_m1:
            st.markdown(f"**Orario per {fascia_multiplo}:**")

            if fascia_multiplo == "Mattina":
                prosegui_pome_m = st.checkbox(
                    "🔄 Proseguo anche al pomeriggio (orario continuato)",
                    value=False,
                    key="chk_continuato_multiplo",
                )

            col_ora1_m, col_ora2_m = st.columns(2)
            with col_ora1_m:
                ora_inizio_m = st.time_input(
                    "Da:",
                    value=def_i_m,
                    key=f"ora_inizio_multiplo_{fascia_multiplo}",
                )

            if prosegui_pome_m:
                senza_fine_m = True
                ora_fine_m = None
                with col_ora2_m:
                    st.markdown(
                        "<br><i>Continua al pomeriggio</i>", unsafe_allow_html=True
                    )
                orario_multiplo = f"Dalle {ora_inizio_m.strftime('%H:%M')}"

                st.caption("A che ora finisci al pomeriggio?")
                col_fpm1, col_fpm2 = st.columns(2)
                with col_fpm1:
                    senza_fine_pome_cont_m = st.checkbox(
                        "Senza fine al pome",
                        value=False,
                        key="chk_sf_pome_cont_multiplo",
                    )
                with col_fpm2:
                    if not senza_fine_pome_cont_m:
                        ora_fine_pome_cont_m = st.time_input(
                            "Fine turno pome:",
                            value=time(18, 0),
                            key="ora_fine_pome_cont_multiplo",
                        )
                    else:
                        st.caption("Nessun limite")
            else:
                senza_fine_m = st.checkbox(
                    "Senza orario di fine", key="senza_fine_multiplo"
                )
                ora_fine_m = None
                with col_ora2_m:
                    if not senza_fine_m:
                        ora_fine_m = st.time_input(
                            "A:",
                            value=def_f_m,
                            key=f"ora_fine_multiplo_{fascia_multiplo}",
                        )
                    else:
                        st.markdown("<br><i>Nessun limite</i>", unsafe_allow_html=True)

                if senza_fine_m:
                    orario_multiplo = f"Dalle {ora_inizio_m.strftime('%H:%M')}"
                else:
                    orario_multiplo = f"{ora_inizio_m.strftime('%H:%M')} - {ora_fine_m.strftime('%H:%M')}"

        permessi_vol_corrente = ottieni_permessi_volontario(volontario_finale)
        cani_chiusi_abilitati = [
            c.strip().lower()
            for c in permessi_vol_corrente.get("cani_chiusi_abilitati", [])
        ]
        cani_gruppo_abilitati = [
            c.strip().lower()
            for c in permessi_vol_corrente.get("cani_gruppo_dedicato_abilitati", [])
        ]

        cani_abilitati_utente_m = []
        for c in st.session_state.cani:
            dettagli_c = st.session_state.cani_dettagli.get(c, {})
            is_chiuso = dettagli_c.get("cane_chiuso", False)
            is_gruppo = dettagli_c.get("gruppo_dedicato", False)
            c_lower = c.strip().lower()

            if not is_chiuso and not is_gruppo:
                cani_abilitati_utente_m.append(c)
                continue
            if is_chiuso and c_lower in cani_chiusi_abilitati:
                cani_abilitati_utente_m.append(c)
                continue
            if is_gruppo and c_lower in cani_gruppo_abilitati:
                cani_abilitati_utente_m.append(c)
                continue

        safe_vol_key_m = (
            volontario_finale.replace(" ", "_").lower()
            if volontario_finale
            else "default"
        )
        pill_key_multiplo = f"pills_cani_multiplo_{safe_vol_key_m}"

        cani_fatti_multiplo = st.pills(
            "✅ Cani gestiti in questi turni:",
            options=st.session_state.cani,
            default=cani_abilitati_utente_m,
            selection_mode="multi",
            key=pill_key_multiplo,
        )

        cani_non_autorizzati_multiplo = []
        for c in cani_fatti_multiplo:
            dettagli_c = st.session_state.cani_dettagli.get(c, {})
            c_lower = c.strip().lower()
            if dettagli_c.get("cane_chiuso", False) and c_lower not in cani_chiusi_abilitati:
                cani_non_autorizzati_multiplo.append(c)
            elif (
                dettagli_c.get("gruppo_dedicato", False)
                and c_lower not in cani_gruppo_abilitati
            ):
                cani_non_autorizzati_multiplo.append(c)

        if cani_non_autorizzati_multiplo:
            st.error(
                f"🚨 **ATTENZIONE:** Hai selezionato `{', '.join(cani_non_autorizzati_multiplo)}`, ma **non possiedi l'abilitazione** per gestirlo/i!"
            )

        nota_multiplo_input = st.text_area(
            "Nota comune per i turni (Opzionale):",
            placeholder="Scrivi qui eventuali note...",
            key="input_nota_multiplo",
        )

        submit_multiplo = st.button(
            label="Registra Tutti i Turni in Blocco 🚀", key="btn_submit_multiplo"
        )

        if submit_multiplo:
            orario_valido_m, msg_orario_m = valida_coerenza_orario(
                fascia_multiplo, ora_inizio_m, ora_fine_m, senza_fine_m
            )
            if not orario_valido_m:
                st.toast(msg_orario_m, icon="🚨")
                st.error(msg_orario_m)
            elif (
                prosegui_pome_m
                and not senza_fine_pome_cont_m
                and ora_fine_pome_cont_m <= time(14, 30)
            ):
                msg_err_pm = "❌ **Errore orario pomeriggio:** L'orario di fine del pomeriggio deve essere successivo alle 14:30."
                st.toast(msg_err_pm, icon="🚨")
                st.error(msg_err_pm)
            else:
                if not volontario_finale:
                    msg = "⚠️ Per favore, seleziona il tuo nome in alto prima di registrare."
                    st.toast(msg, icon="⚠️")
                    st.warning(msg)
                elif not giorni_scelti_multiplo:
                    msg = "❌ **Errore:** Seleziona almeno un giorno della settimana!"
                    st.toast(msg, icon="🚨")
                    st.error(msg)
                elif not cani_fatti_multiplo:
                    msg = "❌ **Errore:** Devi selezionare almeno un cane per i turni in blocco!"
                    st.toast(msg, icon="🚨")
                    st.error(msg)
                elif not valida_e_salva_turno(volontario_finale, cani_fatti_multiplo):
                    pass
                else:
                    if volontario_finale not in st.session_state.volontari_db:
                        st.session_state.volontari_db.append(volontario_finale)
                        db.collection("volontari").document("lista").set(
                            {"elementi": st.session_state.volontari_db}
                        )
                        st.cache_data.clear()

                    lista_turni = carica_turni_normalizzati()
                    volontario_normalizzato = volontario_finale.strip().lower()

                    turni_inseriti_count = 0
                    turni_saltati = []

                    for giorno_m in giorni_scelti_multiplo:
                        doppione = any(
                            t.get("volontario", "").strip().lower()
                            == volontario_normalizzato
                            and t.get("settimana_chiave", t.get("settimana"))
                            == settimana_scelta_chiave
                            and t.get("giorno") == giorno_m
                            and t.get("fascia") == fascia_multiplo
                            for t in lista_turni
                        )

                        doppione_pome_m = False
                        if prosegui_pome_m:
                            doppione_pome_m = any(
                                t.get("volontario", "").strip().lower()
                                == volontario_normalizzato
                                and t.get("settimana_chiave", t.get("settimana"))
                                == settimana_scelta_chiave
                                and t.get("giorno") == giorno_m
                                and t.get("fascia") == "Pomeriggio"
                                for t in lista_turni
                            )

                        if doppione or doppione_pome_m:
                            turni_saltati.append(giorno_m)
                        else:
                            base_ts_m = (
                                str(datetime.now().timestamp()) + f"_{giorno_m[:3]}"
                            )
                            id_turno = base_ts_m
                            gruppo_id_m = f"cont_{base_ts_m}" if prosegui_pome_m else ""

                            nuovo_turno = {
                                "id": id_turno,
                                "settimana": settimana_scelta_label,
                                "settimana_chiave": settimana_scelta_chiave,
                                "volontario": volontario_finale,
                                "giorno": giorno_m,
                                "fascia": fascia_multiplo,
                                "orario": orario_multiplo,
                                "cani_fatti": cani_fatti_multiplo,
                                "note": nota_multiplo_input.strip(),
                            }
                            if prosegui_pome_m:
                                nuovo_turno["gruppo_continuato_id"] = gruppo_id_m
                                nuovo_turno["continuato_ruolo"] = "mattina_prosegue"

                            try:
                                db.collection("turni").document(id_turno).set(
                                    nuovo_turno
                                )
                                turni_inseriti_count += 1

                                if prosegui_pome_m:
                                    id_turno_pome_m = f"{base_ts_m}_pome"
                                    orario_pome_str_m = (
                                        "Dalle 14:30"
                                        if senza_fine_pome_cont_m
                                        else f"14:30 - {ora_fine_pome_cont_m.strftime('%H:%M')}"
                                    )
                                    nuovo_turno_pome_m = {
                                        "id": id_turno_pome_m,
                                        "settimana": settimana_scelta_label,
                                        "settimana_chiave": settimana_scelta_chiave,
                                        "volontario": volontario_finale,
                                        "giorno": giorno_m,
                                        "fascia": "Pomeriggio",
                                        "orario": orario_pome_str_m,
                                        "cani_fatti": cani_fatti_multiplo,
                                        "note": nota_multiplo_input.strip(),
                                        "gruppo_continuato_id": gruppo_id_m,
                                        "continuato_ruolo": "pomeriggio_collegato",
                                    }
                                    db.collection("turni").document(
                                        id_turno_pome_m
                                    ).set(nuovo_turno_pome_m)
                            except Exception as e:
                                st.error(f"Errore su {giorno_m}: {e}")

                    st.cache_data.clear()
                    if turni_inseriti_count > 0:
                        st.toast(
                            f"Registrati con successo {turni_inseriti_count} giorni in blocco!",
                            icon="🎉",
                        )
                    if turni_saltati:
                        msg_saltati = f"⚠️ Alcuni giorni sono stati saltati perché avevi già un turno registrato: `{', '.join(turni_saltati)}`"
                        st.toast(msg_saltati, icon="⚠️")
                        st.warning(msg_saltati)

                    if turni_inseriti_count > 0:
                        st.rerun()

elif menu == "👀 Panoramica":
    st.header("Gestione Turni e Copertura")

    # --- FINESTRELLA RAPIDA PIANIFICAZIONE CANE CHIUSO / GRUPPO (SOLO ADMIN) ---
    if st.session_state.is_admin:
        @st.dialog("🎓 Dettagli Pianificazione")
        def modale_info_educatrice_cane(cane_nome, sett_chiave_rif, giorno_rif, fascia_rif):
            pian_db_mod = st.session_state.pianificazione_educatrice
            if not isinstance(pian_db_mod, dict):
                pian_db_mod = {}

            doc_id = f"{sett_chiave_rif}_{cane_nome}"
            dati_doc = pian_db_mod.get(doc_id, {})
            assegnazioni = (
                dati_doc.get("assegnazioni", {}) if isinstance(dati_doc, dict) else {}
            )
            nota_sett = (
                dati_doc.get("nota_settimana", "") if isinstance(dati_doc, dict) else ""
            )

            slot_key = f"{giorno_rif}_{fascia_rif}"
            val_slot = assegnazioni.get(slot_key, {})
            persone_slot, att_slot, att_libera_slot = parsa_slot_educatrice(val_slot)

            st.markdown(f"### 🐾 {cane_nome}")
            st.caption(f"📅 **{giorno_rif}** — {fascia_rif}")

            emoji_att, testo_att = descrivi_attivita_slot(att_slot, att_libera_slot)
            ha_persone = len(persone_slot) > 0
            ha_att = bool(testo_att)

            if ha_persone or ha_att:
                stile = ATTIVITA_EDUCATRICE_MAP.get(
                    att_slot, ATTIVITA_EDUCATRICE_MAP["— Nessuna specifica —"]
                )
                righe = []
                if ha_att:
                    righe.append(f"<b>{emoji_att} {testo_att}</b>".strip())
                if ha_persone:
                    righe.append(f"👉 <b>{', '.join(persone_slot)}</b>")

                st.markdown(
                    f"""
                    <div style="background:{stile['bg']}; color:{stile['text']}; border-left:5px solid {stile['border']}; padding:12px 14px; border-radius:8px; font-size:1.05rem; margin:8px 0; line-height:1.5;">
                        {'<br>'.join(righe)}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.info(
                    "Nessuna persona o attività specifica assegnata per questo turno."
                )

            if nota_sett:
                st.info(f"📝 **Nota settimana:** {nota_sett}")

            if st.button(
                f"Apri scheda completa di {cane_nome} ➡️",
                type="primary",
                use_container_width=True,
                key=f"btn_jump_ed_{cane_nome}_{giorno_rif}_{fascia_rif}",
            ):
                st.session_state["jump_ed_sett"] = sett_chiave_rif
                st.session_state["jump_ed_cane"] = cane_nome
                st.session_state["nav_jump_menu"] = "🎓 Cani Chiusi / Gruppo"
                st.rerun()

        if "pending_ed_dialog" in st.session_state:
            dati_pending = st.session_state.pop("pending_ed_dialog")
            if dati_pending.get("cane"):
                modale_info_educatrice_cane(
                    dati_pending["cane"],
                    dati_pending["sett"],
                    dati_pending["giorno"],
                    dati_pending["fascia"],
                )

    # --- FINESTRA MODALE PER MODIFICA TOTALE DEL TURNO ---
    @st.dialog("✏️ Modifica Completa Turno", width="large")
    def modale_modifica_turno(turno_da_modificare):
        t_id = turno_da_modificare["id"]
        vol_nome = turno_da_modificare["volontario"]
        giorni_lista = [
            "Lunedì",
            "Martedì",
            "Mercoledì",
            "Giovedì",
            "Venerdì",
            "Sabato",
            "Domenica",
        ]

        st.markdown(f"**Volontario:** 👤 {vol_nome}")

        col_dg1, col_dg2 = st.columns(2)
        with col_dg1:
            idx_g = (
                giorni_lista.index(turno_da_modificare.get("giorno"))
                if turno_da_modificare.get("giorno") in giorni_lista
                else 0
            )
            nuovo_giorno = st.selectbox(
                "Giorno della settimana:",
                giorni_lista,
                index=idx_g,
                key=f"dlg_giorno_{t_id}",
            )
        with col_dg2:
            fascia_att = turno_da_modificare.get("fascia", "Mattina")
            idx_f = 0 if fascia_att == "Mattina" else 1
            nuova_fascia = st.selectbox(
                "Fascia oraria:",
                ["Mattina", "Pomeriggio"],
                index=idx_f,
                key=f"dlg_fascia_{t_id}",
            )

        ora_in_salv, ora_out_salv, senza_fine_salv = estrai_orari_da_stringa(
            turno_da_modificare.get("orario", ""), fascia_att
        )

        if nuova_fascia != fascia_att:
            if nuova_fascia == "Mattina" and ora_in_salv >= time(13, 0):
                ora_in_salv, ora_out_salv = time(8, 30), time(12, 0)
            elif nuova_fascia == "Pomeriggio" and ora_in_salv < time(12, 0):
                ora_in_salv, ora_out_salv = time(14, 30), time(18, 0)

        st.markdown("**Orario del turno:**")
        col_do1, col_do2 = st.columns(2)
        with col_do1:
            m_inizio = st.time_input(
                "Da:", value=ora_in_salv, key=f"dlg_in_{t_id}_{nuova_fascia}"
            )

        m_senza_fine = st.checkbox(
            "Senza orario di fine (da quest'ora in poi)",
            value=senza_fine_salv,
            key=f"dlg_sf_{t_id}",
        )

        m_fine = None
        with col_do2:
            if not m_senza_fine:
                m_fine = st.time_input(
                    "A:", value=ora_out_salv, key=f"dlg_out_{t_id}_{nuova_fascia}"
                )
            else:
                st.markdown("<br><i>Nessun limite</i>", unsafe_allow_html=True)

        nuovo_orario_str = (
            f"Dalle {m_inizio.strftime('%H:%M')}"
            if m_senza_fine
            else f"{m_inizio.strftime('%H:%M')} - {m_fine.strftime('%H:%M')}"
        )

        nuovi_cani = st.pills(
            "🐾 Cani gestiti:",
            options=st.session_state.cani,
            default=[
                c
                for c in turno_da_modificare.get("cani_fatti", [])
                if c in st.session_state.cani
            ],
            selection_mode="multi",
            key=f"dlg_cani_{t_id}",
        )

        nuova_nota = st.text_area(
            "💬 Nota personale:",
            value=turno_da_modificare.get("note", ""),
            key=f"dlg_nota_{t_id}",
        )

        gruppo_cont_id = turno_da_modificare.get("gruppo_continuato_id", "")
        sync_continuato = False
        if gruppo_cont_id:
            sync_continuato = st.checkbox(
                "🔄 Sincronizza cani e note anche sulla fascia collegata (continuato)",
                value=True,
                key=f"dlg_sync_cont_{t_id}",
            )

        if st.button(
            "Salva Modifiche Turno ✅",
            type="primary",
            use_container_width=True,
            key=f"dlg_save_{t_id}",
        ):
            orario_ok, msg_err_orario = valida_coerenza_orario(
                nuova_fascia, m_inizio, m_fine, m_senza_fine
            )
            if not orario_ok:
                st.error(msg_err_orario)
            elif not nuovi_cani:
                st.error("❌ Errore: seleziona almeno un cane.")
            elif not valida_e_salva_turno(vol_nome, nuovi_cani):
                pass
            else:
                s_chiave_curr = turno_da_modificare.get("settimana_chiave", chiave_corr)
                s_label_curr = info_sett.get(
                    s_chiave_curr, turno_da_modificare.get("settimana", label_corr)
                )

                t_aggiornato = {
                    "id": t_id,
                    "settimana": s_label_curr,
                    "settimana_chiave": s_chiave_curr,
                    "volontario": vol_nome,
                    "giorno": nuovo_giorno,
                    "fascia": nuova_fascia,
                    "orario": nuovo_orario_str,
                    "cani_fatti": nuovi_cani,
                    "note": nuova_nota.strip(),
                }
                if gruppo_cont_id:
                    t_aggiornato["gruppo_continuato_id"] = gruppo_cont_id
                if turno_da_modificare.get("continuato_ruolo"):
                    t_aggiornato["continuato_ruolo"] = turno_da_modificare[
                        "continuato_ruolo"
                    ]

                salva_su_firestore("turni", t_id, t_aggiornato)

                if gruppo_cont_id and sync_continuato:
                    turni_collegati = [
                        item
                        for item in carica_turni_normalizzati()
                        if item.get("gruppo_continuato_id") == gruppo_cont_id
                        and item.get("id") != t_id
                    ]
                    for collegato in turni_collegati:
                        col_agg = dict(collegato)
                        col_agg["giorno"] = nuovo_giorno
                        col_agg["cani_fatti"] = nuovi_cani
                        col_agg["note"] = nuova_nota.strip()
                        salva_su_firestore("turni", collegato["id"], col_agg)

                st.toast("Turno modificato con successo!", icon="✅")
                st.rerun()

    modalita_vista_panoramica = st.pills(
        "Modalità di visualizzazione:",
        ["📅 Settimana Completa", "🎯 Solo Oggi (In evidenza)"],
        default="🎯 Solo Oggi (In evidenza)",
        key="pills_modalita_panoramica",
    )

    turni_attuali = carica_turni_normalizzati()

    if is_weekend_o_venerdi_sera:
        scelte_visualizzazione = [label_corr, label_pros]
        mappa_scelte_vis = {label_corr: chiave_corr, label_pros: chiave_pros}
    else:
        scelte_visualizzazione = [label_corr]
        mappa_scelte_vis = {label_corr: chiave_corr}

    settimana_vista_label = st.radio(
        "Seleziona la settimana da visualizzare:",
        scelte_visualizzazione,
        horizontal=True,
    )
    settimana_vista_chiave = mappa_scelte_vis[settimana_vista_label]

    try:
        anno_s, sett_s = settimana_vista_chiave.split("-W")
        lunedi_settimana_vista = datetime.fromisocalendar(
            int(anno_s), int(sett_s), 1
        ).date()
    except Exception:
        lunedi_settimana_vista = info_sett["lunedi_corrente"].date()

    turni_filtrati = [
        t
        for t in turni_attuali
        if t.get("settimana_chiave", t.get("settimana")) == settimana_vista_chiave
    ]

    if st.session_state.get("filtro_cane_side", "Tutti i cani") != "Tutti i cani":
        cane_scelto = st.session_state["filtro_cane_side"]
        turni_filtrati = [
            t for t in turni_filtrati if cane_scelto in t.get("cani_fatti", [])
        ]
        st.info(f"🔍 Filtro attivo nella sidebar per il cane: **{cane_scelto}**")

    if (
        st.session_state.get("filtro_vol_side", "Tutti i volontari")
        != "Tutti i volontari"
    ):
        vol_scelto = st.session_state["filtro_vol_side"]
        turni_filtrati = [
            t for t in turni_filtrati if t.get("volontario") == vol_scelto
        ]
        st.info(f"🔍 Filtro attivo nella sidebar per il volontario: **{vol_scelto}**")

    giorni_settimana = [
        "Lunedì",
        "Martedì",
        "Mercoledì",
        "Giovedì",
        "Venerdì",
        "Sabato",
        "Domenica",
    ]
    giorno_oggi_str = giorni_map_ita[adesso.weekday()]

    if modalita_vista_panoramica == "🎯 Solo Oggi (In evidenza)":
        giorni_da_mostrare = [(adesso.weekday(), giorno_oggi_str)]
        st.caption(
            f"📌 Stai visualizzando esclusivamente la giornata odierna: **{giorno_oggi_str}**"
        )
    else:
        giorni_da_mostrare = [(idx, g) for idx, g in enumerate(giorni_settimana)]

    if not turni_filtrati and modalita_vista_panoramica == "📅 Settimana Completa":
        st.info("Nessun turno trovato con i filtri selezionati per questo periodo.")
    else:
        for idx_g, giorno in giorni_da_mostrare:
            turni_giorno = [t for t in turni_filtrati if t["giorno"] == giorno]
            if (
                not turni_giorno
                and modalita_vista_panoramica == "📅 Settimana Completa"
                and (
                    st.session_state.get("filtro_cane_side", "Tutti i cani")
                    != "Tutti i cani"
                    or st.session_state.get("filtro_vol_side", "Tutti i volontari")
                    != "Tutti i volontari"
                )
            ):
                continue

            data_giorno_corrente = lunedi_settimana_vista + timedelta(days=idx_g)

            col_tit_giorno, col_btn_report = st.columns([3, 2])
            with col_tit_giorno:
                st.markdown(
                    f"## 📌 {giorno} ({data_giorno_corrente.strftime('%d/%m/%Y')})"
                )

            is_mattina_corrente = ((ora_attuale < 13) or st.session_state.is_admin) and (
                settimana_vista_chiave == chiave_corr
            )
            if giorno == giorno_oggi_str and is_mattina_corrente:
                with col_btn_report:
                    turni_oggi_report = [
                        t
                        for t in turni_attuali
                        if t.get("giorno") == giorno_oggi_str
                        and t.get("settimana_chiave", t.get("settimana"))
                        == chiave_corr
                    ]

                    cani_con_uscita = {}
                    for t in turni_oggi_report:
                        vol = t.get("volontario")
                        for c in t.get("cani_fatti", []):
                            if c not in cani_con_uscita:
                                cani_con_uscita[c] = []
                            if vol not in cani_con_uscita[c]:
                                cani_con_uscita[c].append(vol)

                    cani_che_escono = list(cani_con_uscita.keys())

                    cani_che_non_escono = []
                    for c in st.session_state.cani:
                        if c not in cani_con_uscita:
                            d_entrata_str = st.session_state.cani_dettagli.get(
                                c, {}
                            ).get("data_entrata", "01/01/2000")
                            try:
                                d_ent_date = datetime.strptime(
                                    d_entrata_str, "%d/%m/%Y"
                                ).date()
                            except Exception:
                                d_ent_date = datetime(2000, 1, 1).date()
                            if d_ent_date <= data_giorno_corrente:
                                cani_che_non_escono.append(c)

                    report_lines = [
                        f"REPORT GIORNALIERO CANILE - {giorno_oggi_str} ({adesso.strftime('%d/%m/%Y')})",
                        "=" * 50 + "\n",
                        "1. CANI CHE ESCONO:",
                    ]
                    if not cani_che_escono:
                        report_lines.append(
                            "   Nessun cane pianificato per l'uscita oggi."
                        )
                    else:
                        for c in sorted(cani_che_escono):
                            vols = ", ".join(cani_con_uscita[c])
                            report_lines.append(f"   - {c} (Gestito/a da: {vols})")

                    report_lines.append("\n2. CANI CHE NON ESCONO:")
                    if not cani_che_non_escono:
                        report_lines.append("   Tutti i cani idonei escono oggi!")
                    else:
                        for c in sorted(cani_che_non_escono):
                            report_lines.append(f"   - {c}")

                    report_testo = "\n".join(report_lines)

                    st.download_button(
                        label="📥 Scarica Report Mattina",
                        data=report_testo,
                        file_name=f"report_canile_{giorno_oggi_str.lower()}_{adesso.strftime('%Y%m%d')}.txt",
                        mime="text/plain",
                        key=f"btn_download_report_{giorno}_{settimana_vista_chiave}",
                    )

            col_m, col_p = st.columns(2)

            def mostra_fascia_calendario(fascia_nome, col_container):
                with col_container:
                    with st.container(border=True):
                        icona_fascia = "🌅" if fascia_nome == "Mattina" else "🌇"
                        st.markdown(f"### {icona_fascia} {fascia_nome}")

                        chiave_nota_turno = (
                            f"{settimana_vista_chiave}_{giorno}_{fascia_nome}"
                        )

                        if not isinstance(st.session_state.note_turni_db, dict):
                            st.session_state.note_turni_db = {}

                        nota_corrente_turno = st.session_state.note_turni_db.get(
                            chiave_nota_turno, {}
                        ).get("testo", "")

                        if nota_corrente_turno:
                            st.info(f"📝 **Nota del Turno:** {nota_corrente_turno}")

                        if st.session_state.is_admin:
                            with st.popover(
                                f"✏️ Gestisci Nota Turno ({fascia_nome})"
                            ):
                                with st.form(
                                    key=f"form_nota_gen_{chiave_nota_turno}"
                                ):
                                    nuova_nota_gen = st.text_area(
                                        "Nota / Appunto per questo turno:",
                                        value=nota_corrente_turno,
                                        key=f"inp_n_{chiave_nota_turno}",
                                    )
                                    btn_salva_ng = st.form_submit_button(
                                        "Salva Nota Turno 💾"
                                    )
                                    if btn_salva_ng:
                                        dati_nota = {
                                            "id": chiave_nota_turno,
                                            "settimana_chiave": settimana_vista_chiave,
                                            "giorno": giorno,
                                            "fascia": fascia_nome,
                                            "testo": nuova_nota_gen,
                                        }
                                        st.session_state.note_turni_db[
                                            chiave_nota_turno
                                        ] = dati_nota
                                        salva_su_firestore(
                                            "note_turni", chiave_nota_turno, dati_nota
                                        )
                                        st.success("Nota aggiornata!")
                                        st.rerun()

                        turni_fascia = [
                            t for t in turni_giorno if t["fascia"] == fascia_nome
                        ]

                        def ottieni_ordinamento_turno(turno):
                            id_t = str(turno.get("id", ""))
                            vol_t = str(turno.get("volontario", ""))
                            is_lpu = (
                                1
                                if (id_t.startswith("lpu_") or "(LPU)" in vol_t)
                                else 0
                            )

                            orario_str = turno.get("orario", "00:00")
                            try:
                                parte_ora = (
                                    orario_str.replace("Dalle ", "")
                                    .split("-")[0]
                                    .strip()
                                )
                                ora_inizio = datetime.strptime(
                                    parte_ora, "%H:%M"
                                ).time()
                            except Exception:
                                ora_inizio = time(0, 0)
                            return (is_lpu, ora_inizio)

                        turni_fascia_ordinati = sorted(
                            turni_fascia, key=ottieni_ordinamento_turno
                        )

                        cani_validi_oggi = []
                        for c in st.session_state.cani:
                            d_entrata_str = st.session_state.cani_dettagli.get(
                                c, {}
                            ).get("data_entrata", "01/01/2000")
                            try:
                                d_ent_date = datetime.strptime(
                                    d_entrata_str, "%d/%m/%Y"
                                ).date()
                            except Exception:
                                d_ent_date = datetime(2000, 1, 1).date()
                            if d_ent_date <= data_giorno_corrente:
                                cani_validi_oggi.append(c)

                        pian_db_pan = st.session_state.pianificazione_educatrice
                        if not isinstance(pian_db_pan, dict):
                            pian_db_pan = {}

                        def formatta_cane_inline(nome_cane_item):
                            if not st.session_state.is_admin:
                                return nome_cane_item

                            det_c = st.session_state.cani_dettagli.get(
                                nome_cane_item, {}
                            )
                            is_spec = det_c.get("cane_chiuso", False) or det_c.get(
                                "gruppo_dedicato", False
                            )
                            if not is_spec:
                                return nome_cane_item

                            doc_c = pian_db_pan.get(
                                f"{settimana_vista_chiave}_{nome_cane_item}", {}
                            )
                            ass_c = (
                                doc_c.get("assegnazioni", {})
                                if isinstance(doc_c, dict)
                                else {}
                            )
                            slot_c = ass_c.get(f"{giorno}_{fascia_nome}", {})
                            persone_c, att_c, att_lib_c = parsa_slot_educatrice(slot_c)
                            emoji_att, testo_att = descrivi_attivita_slot(
                                att_c, att_lib_c
                            )

                            if not persone_c and not testo_att:
                                return nome_cane_item

                            etichetta = (
                                f"{nome_cane_item} {emoji_att}".strip()
                                if emoji_att
                                else nome_cane_item
                            )
                            url_q = (
                                f"?ed_cane={quote(nome_cane_item)}"
                                f"&ed_sett={quote(settimana_vista_chiave)}"
                                f"&ed_g={quote(giorno)}"
                                f"&ed_f={quote(fascia_nome)}"
                            )
                            return (
                                f'<a href="{url_q}" target="_self" '
                                f'style="text-decoration: underline; font-weight: 600; color: inherit;">'
                                f"{etichetta}</a>"
                            )

                        if not turni_fascia_ordinati:
                            st.caption("Nessun volontario registrato.")
                            st.markdown("**Cani scoperti:**")
                            for c in sorted(cani_validi_oggi):
                                st.error(f"❌ {c}")
                        else:
                            st.markdown("**Volontari presenti:**")
                            for t in turni_fascia_ordinati:
                                lista_cani_t = t.get("cani_fatti") or []
                                if lista_cani_t:
                                    cani_formattati = ", ".join(
                                        formatta_cane_inline(c) for c in lista_cani_t
                                    )
                                    dettaglio_mostra = f"🐾 [{cani_formattati}]"
                                else:
                                    dettaglio_mostra = "🧹 <i>Pulizie / LPU</i>"

                                orario_mostra_str = formatta_orario_mostra(t)
                                badge_cont_str = (
                                    " <code>🔄 continuato</code>"
                                    if t.get("continuato_ruolo")
                                    in ("mattina_prosegue", "pomeriggio_collegato")
                                    else ""
                                )

                                st.markdown(
                                    f"• <b>{t['volontario']}</b> ({orario_mostra_str}){badge_cont_str} {dettaglio_mostra}",
                                    unsafe_allow_html=True,
                                )

                                nota_singolo = t.get("note", "")
                                if nota_singolo:
                                    st.markdown(f"> 💬 *Nota:* {nota_singolo}")

                                if st.session_state.is_admin:
                                    col_mod, col_del = st.columns(2)
                                    with col_mod:
                                        if not t["id"].startswith("lpu_"):
                                            if st.button(
                                                f"✏️ Modifica ({t['volontario']})",
                                                key=f"mod_btn_{giorno}_{fascia_nome}_{t['id']}",
                                            ):
                                                modale_modifica_turno(t)
                                        else:
                                            st.caption("*(LPU)*")

                                    with col_del:
                                        with st.popover(
                                            "🗑️ Elimina", key=f"del_pop_{t['id']}"
                                        ):
                                            gruppo_cont = t.get(
                                                "gruppo_continuato_id", ""
                                            )
                                            if gruppo_cont:
                                                st.write("Turno continuato collegato:")
                                                if st.button(
                                                    "Elimina solo questa fascia",
                                                    key=f"conf_del_solo_{t['id']}",
                                                ):
                                                    elimina_da_firestore(
                                                        "turni", t["id"]
                                                    )
                                                    st.success("Fascia eliminata!")
                                                    st.rerun()
                                                if st.button(
                                                    "Elimina tutta la giornata 🛑",
                                                    key=f"conf_del_tutto_{t['id']}",
                                                ):
                                                    collegati = [
                                                        item
                                                        for item in turni_attuali
                                                        if item.get(
                                                            "gruppo_continuato_id"
                                                        )
                                                        == gruppo_cont
                                                    ]
                                                    for item_c in collegati:
                                                        elimina_da_firestore(
                                                            "turni", item_c["id"]
                                                        )
                                                    st.success(
                                                        "Turno continuato eliminato!"
                                                    )
                                                    st.rerun()
                                            else:
                                                st.write("Eliminare questo turno?")
                                                if st.button(
                                                    "Conferma 🛑",
                                                    key=f"conf_del_{t['id']}",
                                                ):
                                                    if t["id"].startswith("lpu_"):
                                                        original_lpu_id = t[
                                                            "id"
                                                        ].replace("lpu_", "")
                                                        tutti_lpu = (
                                                            carica_da_firestore_live(
                                                                "turni_lpu", []
                                                            )
                                                        )
                                                        lpu_trovato = next(
                                                            (
                                                                item
                                                                for item in tutti_lpu
                                                                if item.get("id")
                                                                == original_lpu_id
                                                            ),
                                                            None,
                                                        )

                                                        if lpu_trovato:
                                                            nome_lp = lpu_trovato.get(
                                                                "lpu"
                                                            )
                                                            ore_storno = (
                                                                lpu_trovato.get(
                                                                    "ore", 0.0
                                                                )
                                                            )
                                                            if (
                                                                nome_lp
                                                                in st.session_state.lpu_data
                                                            ):
                                                                st.session_state.lpu_data[
                                                                    nome_lp
                                                                ][
                                                                    "ore_fatte"
                                                                ] = max(
                                                                    0.0,
                                                                    st.session_state.lpu_data[
                                                                        nome_lp
                                                                    ][
                                                                        "ore_fatte"
                                                                    ]
                                                                    - ore_storno,
                                                                )
                                                                salva_su_firestore(
                                                                    "lpu_data",
                                                                    nome_lp,
                                                                    st.session_state.lpu_data[
                                                                        nome_lp
                                                                    ],
                                                                )

                                                            elimina_da_firestore(
                                                                "turni_lpu",
                                                                original_lpu_id,
                                                            )

                                                    elimina_da_firestore(
                                                        "turni", t["id"]
                                                    )
                                                    st.success("Turno eliminato!")
                                                    st.rerun()

                            cani_coperti_fascia = set()
                            for t in turni_fascia_ordinati:
                                for c in t.get("cani_fatti", []):
                                    cani_coperti_fascia.add(c)

                            st.markdown("---")
                            st.markdown("**Cani scoperti:**")
                            cani_scoperti = [
                                c
                                for c in cani_validi_oggi
                                if c not in cani_coperti_fascia
                            ]

                            if cani_scoperti:
                                for c in sorted(cani_scoperti):
                                    st.error(f"❌ {c}")
                            else:
                                st.success("Tutti i cani sono coperti!")

            with col_m:
                mostra_fascia_calendario("Mattina", col_m)
            with col_p:
                mostra_fascia_calendario("Pomeriggio", col_p)

            st.markdown("---")

elif menu == "📓 Diario":
    st.header("📓 Diario Personale per Cane (Solo Admin)")

    if not st.session_state.is_admin:
        st.warning("🔒 Sezione riservata esclusivamente agli amministratori.")
    elif not st.session_state.cani:
        st.info("Nessun cane presente nell'elenco.")
    else:
        cane_diario_sel = st.selectbox(
            "🐾 Scegli il cane di cui aprire il Diario:",
            options=sorted(st.session_state.cani),
            key="diario_cane_singolo_sel",
        )

        st.markdown(f"### 📘 Diario di **{cane_diario_sel}**")
        st.caption(
            "Legenda: **B** = Boschivo • **R** = Rurale • **C** = Cittadino | "
            "**S/T/R** = Seduto, Terra, Resta | **\\*** = solo dopo attività in turni precedenti"
        )

        tab_compila, tab_registro = st.tabs(
            ["➕ Compila Giornata", f"📋 Storico di {cane_diario_sel}"]
        )

        CONTESTO_OPZIONI = ["B (Boschivo)", "R (Rurale)", "C (Cittadino)"]
        ATTIVITA_OPZIONI = [
            "Pass.",
            "Mastic. (relax)",
            "Sgambo",
            "S/T/R",
            "Ric. olfatt.",
            "Prob. solv.",
            "Gioco",
            "Rich. Auto*",
        ]
        giorni_7_diario = [
            "Lunedì",
            "Martedì",
            "Mercoledì",
            "Giovedì",
            "Venerdì",
            "Sabato",
            "Domenica",
        ]

        with tab_compila:
            data_diario = st.date_input(
                "📅 Seleziona la data:",
                value=datetime.now(tz_italia).date(),
                format="DD/MM/YYYY",
                key="diario_data_sel",
            )

            anno_d, sett_d, _ = data_diario.isocalendar()
            sett_chiave_d = f"{anno_d}-W{sett_d:02d}"
            giorno_nome_d = giorni_7_diario[data_diario.weekday()]
            data_str_d = data_diario.strftime("%d/%m/%Y")
            data_iso_d = data_diario.strftime("%Y-%m-%d")

            st.caption(f"Turno di **{giorno_nome_d} {data_str_d}** (settimana `{sett_chiave_d}`)")

            tutti_turni_diario = carica_turni_normalizzati()

            def ottieni_volontari_in_turno(fascia_nome):
                persone = []
                for t in tutti_turni_diario:
                    if (
                        t.get("settimana_chiave", t.get("settimana")) == sett_chiave_d
                        and t.get("giorno") == giorno_nome_d
                        and t.get("fascia") == fascia_nome
                    ):
                        v = str(t.get("volontario", "")).strip()
                        if v and "(LPU)" not in v and v not in persone:
                            persone.append(v)
                return sorted(persone)

            diario_db = st.session_state.diario_attivita
            if not isinstance(diario_db, dict):
                diario_db = {}

            col_dm, col_dp = st.columns(2)

            for fascia_nome, col_f in [("Mattina", col_dm), ("Pomeriggio", col_dp)]:
                icona_f = "🌅" if fascia_nome == "Mattina" else "🌇"
                vol_in_turno = ottieni_volontari_in_turno(fascia_nome)
                doc_id_fascia = f"{cane_diario_sel}__{data_iso_d}__{fascia_nome}"
                esistente = diario_db.get(doc_id_fascia, {}) if isinstance(diario_db, dict) else {}

                with col_f:
                    with st.container(border=True):
                        st.markdown(f"### {icona_f} {fascia_nome}")

                        if not vol_in_turno:
                            st.info(
                                f"Nessun volontario registrato in turno per {giorno_nome_d} ({fascia_nome})."
                            )

                        opzioni_op = list(vol_in_turno)
                        default_ops = [
                            p
                            for p in esistente.get("operatori", [])
                            if p in opzioni_op
                        ]

                        operatori_scelti = st.multiselect(
                            "Operatori (solo tra chi è in turno, puoi sceglierne più di uno):",
                            options=opzioni_op,
                            default=default_ops,
                            placeholder="Seleziona uno o più operatori in turno...",
                            key=f"diario_ops_{doc_id_fascia}",
                        )

                        contesti_scelti = st.pills(
                            "Contesto (B / R / C):",
                            options=CONTESTO_OPZIONI,
                            default=[
                                c
                                for c in esistente.get("contesto", [])
                                if c in CONTESTO_OPZIONI
                            ],
                            selection_mode="multi",
                            key=f"diario_ctx_{doc_id_fascia}",
                        )

                        attivita_scelte = st.pills(
                            "Attività svolte nel turno:",
                            options=ATTIVITA_OPZIONI,
                            default=[
                                a
                                for a in esistente.get("attivita", [])
                                if a in ATTIVITA_OPZIONI
                            ],
                            selection_mode="multi",
                            key=f"diario_att_{doc_id_fascia}",
                        )

                        picchi_default_idx = (
                            1 if esistente.get("picchi_emotivi") == "Sì" else 0
                        )
                        picchi_emotivi = st.radio(
                            "Picchi emotivi?",
                            options=["No", "Sì"],
                            index=picchi_default_idx,
                            horizontal=True,
                            key=f"diario_picchi_{doc_id_fascia}",
                        )

                        spiegazione_picchi = ""
                        if picchi_emotivi == "Sì":
                            spiegazione_picchi = st.text_area(
                                "Spiegazione picchi emotivi (trigger, durata, come è rientrato):",
                                value=esistente.get("spiegazione_picchi", ""),
                                placeholder="Es. forte reattività al passaggio di un altro cane vicino al cancello...",
                                height=75,
                                key=f"diario_picchi_txt_{doc_id_fascia}",
                            )

                        note_brevi = st.text_area(
                            "Note brevi (guinzaglio, cani, relax):",
                            value=esistente.get("note_brevi", ""),
                            placeholder="Es. buon relax dopo uscita, guinzaglio morbido...",
                            height=70,
                            key=f"diario_note_{doc_id_fascia}",
                        )

                        if st.button(
                            f"💾 Salva {fascia_nome}",
                            type="primary",
                            use_container_width=True,
                            key=f"btn_salva_diario_{doc_id_fascia}",
                        ):
                            if not operatori_scelti:
                                st.error(
                                    "⚠️ Seleziona almeno un operatore in turno per salvare."
                                )
                            elif (
                                picchi_emotivi == "Sì"
                                and not spiegazione_picchi.strip()
                            ):
                                st.error(
                                    "⚠️ Hai indicato picchi emotivi: inserisci una breve spiegazione prima di salvare."
                                )
                            else:
                                doc_record = {
                                    "id": doc_id_fascia,
                                    "cane": cane_diario_sel,
                                    "data": data_str_d,
                                    "data_iso": data_iso_d,
                                    "giorno": giorno_nome_d,
                                    "fascia": fascia_nome,
                                    "operatori": operatori_scelti,
                                    "operatore": ", ".join(operatori_scelti),
                                    "contesto": contesti_scelti or [],
                                    "attivita": attivita_scelte or [],
                                    "picchi_emotivi": picchi_emotivi,
                                    "spiegazione_picchi": (
                                        spiegazione_picchi.strip()
                                        if picchi_emotivi == "Sì"
                                        else ""
                                    ),
                                    "note_brevi": note_brevi.strip(),
                                }
                                st.session_state.diario_attivita[doc_id_fascia] = (
                                    doc_record
                                )
                                salva_su_firestore(
                                    "diario_attivita", doc_id_fascia, doc_record
                                )
                                st.success(
                                    f"Salvato nel diario di {cane_diario_sel} ({fascia_nome})!"
                                )
                                st.rerun()

        with tab_registro:
            diario_db = st.session_state.diario_attivita
            if not isinstance(diario_db, dict):
                diario_db = {}

            records = sorted(
                [
                    v
                    for v in diario_db.values()
                    if isinstance(v, dict) and v.get("cane") == cane_diario_sel
                ],
                key=lambda x: (
                    x.get("data_iso", ""),
                    1 if x.get("fascia") == "Pomeriggio" else 0,
                ),
                reverse=True,
            )

            if not records:
                st.info(
                    f"Nessuna registrazione ancora presente nel diario di **{cane_diario_sel}**."
                )
            else:
                righe_tabella = []
                for r in records:
                    ctx_list = r.get("contesto", [])
                    att_list = r.get("attivita", [])
                    ops_str = (
                        ", ".join(r.get("operatori", []))
                        if isinstance(r.get("operatori"), list)
                        else r.get("operatore", "")
                    )
                    picchi_val = r.get("picchi_emotivi", "No")
                    picchi_txt = r.get("spiegazione_picchi", "")
                    righe_tabella.append(
                        {
                            "DATA": r.get("data", ""),
                            "FASCIA": r.get("fascia", ""),
                            "OPERATORI": ops_str,
                            "B": "X" if "B (Boschivo)" in ctx_list else "",
                            "R": "X" if "R (Rurale)" in ctx_list else "",
                            "C": "X" if "C (Cittadino)" in ctx_list else "",
                            "Pass.": "X" if "Pass." in att_list else "",
                            "Mastic. (relax)": (
                                "X" if "Mastic. (relax)" in att_list else ""
                            ),
                            "Sgambo": "X" if "Sgambo" in att_list else "",
                            "S/T/R": "X" if "S/T/R" in att_list else "",
                            "Ric. olfatt.": "X" if "Ric. olfatt." in att_list else "",
                            "Prob. solv.": "X" if "Prob. solv." in att_list else "",
                            "Gioco": "X" if "Gioco" in att_list else "",
                            "Rich. Auto*": "X" if "Rich. Auto*" in att_list else "",
                            "PICCHI": picchi_val,
                            "SPIEGAZIONE PICCHI": picchi_txt,
                            "NOTE BREVI": r.get("note_brevi", ""),
                        }
                    )

                df_diario = pd.DataFrame(righe_tabella)
                st.dataframe(df_diario, use_container_width=True, hide_index=True)

                with st.expander(f"🗑️ Elimina una riga dal diario di {cane_diario_sel}"):
                    for r in records[:20]:
                        c1, c2 = st.columns([4, 1])
                        ops_str = (
                            ", ".join(r.get("operatori", []))
                            if isinstance(r.get("operatori"), list)
                            else r.get("operatore", "")
                        )
                        with c1:
                            st.write(
                                f"**{r.get('data')}** ({r.get('fascia')}) — {ops_str}"
                            )
                        with c2:
                            if st.button("Elimina", key=f"del_diario_{r['id']}"):
                                del st.session_state.diario_attivita[r["id"]]
                                elimina_da_firestore("diario_attivita", r["id"])
                                st.rerun()

elif menu == "🎓 Cani Chiusi / Gruppo":
    st.header("🎓 Pianificazione Cani Chiusi & Gruppo Dedicato")

    if not st.session_state.is_admin:
        st.warning("🔒 Sezione visibile e gestibile solo in Area Admin.")
    else:
        st.markdown(
            "Seleziona uno o più cani qui sotto: puoi scegliere **0, 1 o più persone** tra i volontari abilitati in turno e indicare (se serve) un'attività predefinita o libera."
        )

        st.markdown(
            """
            <div style="display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
                <span style="background:#DCFCE7; color:#14532D; border:1px solid #22C55E; padding:5px 12px; border-radius:14px; font-size:0.95rem; font-weight:600;">🟢 Passeggiata</span>
                <span style="background:#DBEAFE; color:#1E3A8A; border:1px solid #3B82F6; padding:5px 12px; border-radius:14px; font-size:0.95rem; font-weight:600;">🔵 Sgambo</span>
                <span style="background:#FEF9C3; color:#713F12; border:1px solid #EAB308; padding:5px 12px; border-radius:14px; font-size:0.95rem; font-weight:600;">🟡 Solo box</span>
                <span style="background:#F3E8FF; color:#581C87; border:1px solid #A855F7; padding:5px 12px; border-radius:14px; font-size:0.95rem; font-weight:600;">🟣 Inserimento</span>
                <span style="background:#FFEDD5; color:#7C2D12; border:1px solid #F97316; padding:5px 12px; border-radius:14px; font-size:0.95rem; font-weight:600;">🟠 Altro (testo libero)</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("---")

        tutti_turni_per_chiavi = carica_turni_normalizzati()
        pianificazione_db = st.session_state.pianificazione_educatrice
        if not isinstance(pianificazione_db, dict):
            pianificazione_db = {}

        chiavi_settimane_trovate = {chiave_corr}
        if is_weekend_o_venerdi_sera:
            chiavi_settimane_trovate.add(chiave_pros)

        for t_w in tutti_turni_per_chiavi:
            cw = t_w.get("settimana_chiave", "")
            if cw and "-W" in cw:
                chiavi_settimane_trovate.add(cw)

        for doc_p in pianificazione_db.values():
            if isinstance(doc_p, dict):
                cw_p = doc_p.get("settimana_chiave", "")
                if cw_p and "-W" in cw_p:
                    chiavi_settimane_trovate.add(cw_p)

        altre_settimane = sorted(
            [c for c in chiavi_settimane_trovate if c not in (chiave_corr, chiave_pros)],
            reverse=True,
        )
        lista_ordinata_chiavi_w = []
        if chiave_pros in chiavi_settimane_trovate:
            lista_ordinata_chiavi_w.append(chiave_pros)
        lista_ordinata_chiavi_w.append(chiave_corr)
        lista_ordinata_chiavi_w.extend(altre_settimane)

        if (
            "jump_ed_sett" in st.session_state
            and st.session_state["jump_ed_sett"] in lista_ordinata_chiavi_w
        ):
            st.session_state["sel_sett_educatrice_storico"] = st.session_state.pop(
                "jump_ed_sett"
            )
        elif (
            "sel_sett_educatrice_storico" not in st.session_state
            or st.session_state["sel_sett_educatrice_storico"]
            not in lista_ordinata_chiavi_w
        ):
            st.session_state["sel_sett_educatrice_storico"] = chiave_corr

        sett_ed_chiave = st.selectbox(
            "📅 Settimana (Corrente, Prossima o Storico):",
            options=lista_ordinata_chiavi_w,
            format_func=formatta_label_da_chiave_settimana,
            key="sel_sett_educatrice_storico",
        )

        cani_speciali = [
            c
            for c in st.session_state.cani
            if st.session_state.cani_dettagli.get(c, {}).get("cane_chiuso", False)
            or st.session_state.cani_dettagli.get(c, {}).get("gruppo_dedicato", False)
        ]

        if not cani_speciali:
            st.info(
                "Nessun cane è attualmente impostato come **🔒 Cane chiuso** o **👥 Cani con gruppo dedicato** nella scheda Cani."
            )
        else:
            if "jump_ed_cane" in st.session_state:
                cane_jump = st.session_state.pop("jump_ed_cane")
                if cane_jump in cani_speciali:
                    st.session_state["pills_filtro_cani_educatrice"] = [cane_jump]

            cani_da_mostrare = st.pills(
                "🐾 Seleziona i cani da visualizzare / pianificare:",
                options=cani_speciali,
                selection_mode="multi",
                key="pills_filtro_cani_educatrice",
            )

            if sett_ed_chiave not in (chiave_corr, chiave_pros):
                st.info(
                    f"📚 Stai consultando lo **storico** della settimana `{sett_ed_chiave}`."
                )

            if not cani_da_mostrare:
                st.info(
                    "👆 Clicca su uno o più cani qui sopra per aprire la loro pianificazione."
                )
            else:
                turni_sett_ed = [
                    t
                    for t in tutti_turni_per_chiavi
                    if t.get("settimana_chiave", t.get("settimana")) == sett_ed_chiave
                ]

                giorni_7 = [
                    "Lunedì",
                    "Martedì",
                    "Mercoledì",
                    "Giovedì",
                    "Venerdì",
                    "Sabato",
                    "Domenica",
                ]
                fasce_2 = ["Mattina", "Pomeriggio"]
                opzioni_attivita = list(ATTIVITA_EDUCATRICE_MAP.keys())

                for cane_sp in cani_da_mostrare:
                    det_sp = st.session_state.cani_dettagli.get(cane_sp, {})
                    tag_tipo = []
                    if det_sp.get("cane_chiuso", False):
                        tag_tipo.append("🔒 Cane chiuso")
                    if det_sp.get("gruppo_dedicato", False):
                        tag_tipo.append("👥 Gruppo dedicato")
                    tipo_label = " | ".join(tag_tipo)

                    with st.container(border=True):
                        st.markdown(f"## 🐾 {cane_sp}")
                        st.markdown(f"**{tipo_label}**")

                        doc_id_cane_sett = f"{sett_ed_chiave}_{cane_sp}"
                        dati_cane_sett = pianificazione_db.get(doc_id_cane_sett, {})
                        assegnazioni_slot = (
                            dati_cane_sett.get("assegnazioni", {})
                            if isinstance(dati_cane_sett, dict)
                            else {}
                        )
                        nota_generale_cane = (
                            dati_cane_sett.get("nota_settimana", "")
                            if isinstance(dati_cane_sett, dict)
                            else ""
                        )

                        nuove_assegnazioni_cane = {}

                        for giorno_d in giorni_7:
                            with st.container(border=True):
                                st.markdown(f"### 📅 {giorno_d}")
                                col_m_ed, col_p_ed = st.columns(2)
                                colonne_fasce = {
                                    "Mattina": col_m_ed,
                                    "Pomeriggio": col_p_ed,
                                }

                                for fascia_g in fasce_2:
                                    slot_key = f"{giorno_d}_{fascia_g}"
                                    turni_slot = [
                                        t
                                        for t in turni_sett_ed
                                        if t.get("giorno") == giorno_d
                                        and t.get("fascia") == fascia_g
                                    ]

                                    volontari_abilitati_in_slot = []
                                    for t in turni_slot:
                                        vol_n = str(t.get("volontario", "")).strip()
                                        if not vol_n or "(LPU)" in vol_n:
                                            continue
                                        if volontario_abilitato_a_cane(
                                            vol_n, cane_sp, det_sp
                                        ):
                                            if vol_n not in volontari_abilitati_in_slot:
                                                volontari_abilitati_in_slot.append(vol_n)

                                    valore_salvato = assegnazioni_slot.get(slot_key, {})
                                    persone_att, att_att, att_lib_att = (
                                        parsa_slot_educatrice(valore_salvato)
                                    )

                                    with colonne_fasce[fascia_g]:
                                        icona_f = (
                                            "🌅" if fascia_g == "Mattina" else "🌇"
                                        )
                                        st.markdown(f"#### {icona_f} {fascia_g}")

                                        if volontari_abilitati_in_slot:
                                            elenco_pillola = ", ".join(
                                                volontari_abilitati_in_slot
                                            )
                                            st.markdown(
                                                f"**Abilitati in turno:** {elenco_pillola}"
                                            )
                                        else:
                                            st.markdown(
                                                "*Nessun volontario abilitato in turno*"
                                            )

                                        opzioni_persone = list(volontari_abilitati_in_slot)
                                        for p_salv in persone_att:
                                            if p_salv not in opzioni_persone:
                                                opzioni_persone.append(p_salv)

                                        scelta_persone = st.multiselect(
                                            "👥 Persone assegnate (opzionale — 0, 1 o più):",
                                            options=opzioni_persone,
                                            default=persone_att,
                                            placeholder="Nessuno selezionato...",
                                            key=f"ed_pers_{sett_ed_chiave}_{cane_sp}_{slot_key}",
                                        )

                                        idx_att = opzioni_attivita.index(att_att)
                                        scelta_att = st.selectbox(
                                            "📋 Attività / Indicazione (opzionale):",
                                            options=opzioni_attivita,
                                            index=idx_att,
                                            format_func=lambda x: (
                                                f"{ATTIVITA_EDUCATRICE_MAP[x]['emoji']} {x}".strip()
                                                if ATTIVITA_EDUCATRICE_MAP[x]["emoji"]
                                                else "— Nessuna attività (opzionale) —"
                                            ),
                                            key=f"ed_att_{sett_ed_chiave}_{cane_sp}_{slot_key}",
                                        )

                                        scelta_att_libera = ""
                                        if scelta_att == "Altro (testo libero)":
                                            scelta_att_libera = st.text_input(
                                                "✍️ Scrivi l'attività o indicazione:",
                                                value=att_lib_att,
                                                placeholder="Es. Uscita breve con museruola, manipolazione in box...",
                                                key=f"ed_att_lib_{sett_ed_chiave}_{cane_sp}_{slot_key}",
                                            ).strip()

                                        nuove_assegnazioni_cane[slot_key] = {
                                            "volontari": scelta_persone,
                                            "attivita": scelta_att,
                                            "attivita_libera": scelta_att_libera,
                                        }

                                        emoji_card, testo_att_card = (
                                            descrivi_attivita_slot(
                                                scelta_att, scelta_att_libera
                                            )
                                        )
                                        ha_pers = len(scelta_persone) > 0
                                        ha_att = bool(testo_att_card)

                                        if ha_pers or ha_att:
                                            stile = ATTIVITA_EDUCATRICE_MAP.get(
                                                scelta_att,
                                                ATTIVITA_EDUCATRICE_MAP[
                                                    "— Nessuna specifica —"
                                                ],
                                            )
                                            righe_card = []
                                            if ha_att:
                                                righe_card.append(
                                                    f"<b>{emoji_card} {testo_att_card}</b>".strip()
                                                )
                                            if ha_pers:
                                                righe_card.append(
                                                    f"👉 <b>{', '.join(scelta_persone)}</b>"
                                                )

                                            st.markdown(
                                                f"""
                                                <div style="background:{stile['bg']}; color:{stile['text']}; border-left:5px solid {stile['border']}; padding:10px 12px; border-radius:8px; font-size:1.0rem; margin-top:6px; line-height:1.45;">
                                                    {'<br>'.join(righe_card)}
                                                </div>
                                                """,
                                                unsafe_allow_html=True,
                                            )

                        nuova_nota_ed = st.text_input(
                            f"📝 Nota settimanale per {cane_sp} (opzionale):",
                            value=nota_generale_cane,
                            key=f"ed_nota_{sett_ed_chiave}_{cane_sp}",
                        )
                        if st.button(
                            f"💾 Salva Pianificazione {cane_sp}",
                            type="primary",
                            use_container_width=True,
                            key=f"btn_salva_ed_{sett_ed_chiave}_{cane_sp}",
                        ):
                            payload_ed = {
                                "id": doc_id_cane_sett,
                                "settimana_chiave": sett_ed_chiave,
                                "cane": cane_sp,
                                "assegnazioni": nuove_assegnazioni_cane,
                                "nota_settimana": nuova_nota_ed.strip(),
                            }
                            st.session_state.pianificazione_educatrice[
                                doc_id_cane_sett
                            ] = payload_ed
                            salva_su_firestore(
                                "pianificazione_educatrice",
                                doc_id_cane_sett,
                                payload_ed,
                            )
                            st.success(f"Assegnazioni salvate per {cane_sp}!")
                            st.rerun()

elif menu == "🐶 Cani":
    st.header("🐾 Anagrafica e Mini-Schede Cani")

    @st.dialog("➕ Aggiungi Nuovo Cane")
    def modale_aggiungi_cane():
        n_cane = st.text_input("Nome del cane:")
        col_i1, col_i2 = st.columns(2)
        with col_i1:
            sesso_cane = st.selectbox("Sesso:", ["Maschio", "Femmina"])

            st.markdown("**Data di nascita:**")
            c_g, c_m, c_a = st.columns(3)
            with c_g:
                giorno_n = st.selectbox(
                    "Giorno", list(range(1, 32)), index=0, key="novo_g"
                )
            with c_m:
                mese_n = st.selectbox("Mese", list(range(1, 13)), index=0, key="novo_m")
            with c_a:
                anni_disponibili = list(range(datetime.now().year, 2004, -1))
                anno_n = st.selectbox(
                    "Anno",
                    anni_disponibili,
                    index=anni_disponibili.index(2012)
                    if 2012 in anni_disponibili
                    else 0,
                    key="novo_a",
                )

        with col_i2:
            taglia_cane = st.selectbox(
                "Taglia:",
                ["Piccola", "Media-contenuta", "Media", "Media-grande", "Grande"],
            )
            data_entrata_cane = st.date_input(
                "Data di entrata in canile:", value=datetime.now().date()
            )

        st.markdown("---")
        st.markdown("**⚙️ Impostazioni Gestione & Restrizioni:**")
        is_cane_chiuso_new = st.checkbox("🔒 Cane chiuso", key="novo_cane_chiuso")
        is_gruppo_dedicato_new = st.checkbox(
            "👥 Cani con gruppo dedicato (es. Giada)", key="novo_gruppo_dedicato"
        )

        if st.button("Salva Cane e Scheda 📝", use_container_width=True):
            if n_cane.strip() and n_cane.strip() not in st.session_state.cani:
                nome_pulito = n_cane.strip()
                cani_prima_aggiunta = list(st.session_state.cani)

                st.session_state.cani.append(nome_pulito)
                db.collection("cani").document("lista").set(
                    {"elementi": st.session_state.cani}
                )

                try:
                    data_nascita_str = f"{giorno_n:02d}/{mese_n:02d}/{anno_n}"
                except Exception:
                    data_nascita_str = "01/01/2012"

                dettagli_nuovi = {
                    "sesso": sesso_cane,
                    "data_nascita": data_nascita_str,
                    "taglia": taglia_cane,
                    "data_entrata": data_entrata_cane.strftime("%d/%m/%Y"),
                    "cane_chiuso": is_cane_chiuso_new,
                    "gruppo_dedicato": is_gruppo_dedicato_new,
                }
                st.session_state.cani_dettagli[nome_pulito] = dettagli_nuovi
                salva_su_firestore("cani_dettagli", nome_pulito, dettagli_nuovi)

                num_turni_agg = propaga_nuovo_cane_ai_turni_futuri(
                    nome_pulito, dettagli_nuovi, cani_prima_aggiunta
                )

                st.cache_data.clear()
                if num_turni_agg > 0:
                    st.success(
                        f"Cane '{nome_pulito}' aggiunto e assegnato automaticamente a {num_turni_agg} turni futuri!"
                    )
                else:
                    st.success(f"Cane '{nome_pulito}' aggiunto con successo!")
                st.rerun()
            elif n_cane.strip() in st.session_state.cani:
                st.warning("Questo cane è già presente nella lista.")

    if st.session_state.is_admin:
        if st.button("➕ Aggiungi Nuovo Cane", type="primary"):
            modale_aggiungi_cane()

    st.markdown("### Elenco Ospiti in Canile")
    if not st.session_state.cani:
        st.info("Nessun cane registrato nel sistema.")
    else:

        def ottieni_data_entrata(nome_cane):
            d = st.session_state.cani_dettagli.get(nome_cane, {}).get(
                "data_entrata", "01/01/2000"
            )
            try:
                return datetime.strptime(d, "%d/%m/%Y")
            except Exception:
                return datetime(2000, 1, 1)

        cani_ordinati_per_entrata = sorted(
            st.session_state.cani, key=ottieni_data_entrata
        )

        for dog in cani_ordinati_per_entrata:
            info_d = st.session_state.cani_dettagli.get(dog, {})
            sesso_str = info_d.get("sesso", "N/D")
            nascita_str = info_d.get("data_nascita", "N/D")
            taglia_str = info_d.get("taglia", "N/D")
            entrata_str = info_d.get("data_entrata", "N/D")
            is_chiuso = info_d.get("cane_chiuso", False)
            is_grup_ded = info_d.get("gruppo_dedicato", False)

            eta_calcolata = calcola_eta(nascita_str)

            with st.container(border=True):
                col_s1, col_s2 = st.columns([3, 1])
                with col_s1:
                    st.markdown(f"### 🐾 {dog}")
                    st.markdown(f"• **Sesso:** {sesso_str} | **Taglia:** {taglia_str}")
                    st.markdown(
                        f"• **Età:** {eta_calcolata} (Nascita: {nascita_str})"
                    )
                    st.markdown(f"• **In canile dal:** `{entrata_str}`")

                    badges = []
                    if is_chiuso:
                        badges.append("🔒 Cane chiuso")
                    if is_grup_ded:
                        badges.append("👥 Cani con gruppo dedicato")
                    if badges:
                        st.markdown(f"• **Stato:** {' | '.join(badges)}")

                with col_s2:
                    if st.session_state.is_admin:
                        with st.popover("🏡 Segna Adottato"):
                            st.write(f"Adozione di **{dog}**.")
                            with st.form(key=f"form_adozione_{dog}"):
                                st.write(f"Data entrata registrata: **{entrata_str}**")
                                data_uscita = st.date_input(
                                    "Data adozione (uscita):",
                                    value=datetime.now().date(),
                                    key=f"uscita_{dog}",
                                )
                                note_adozione = st.text_area(
                                    "Note / Famiglia (opzionale):",
                                    key=f"note_adoz_{dog}",
                                )

                                btn_conferma_adozione = st.form_submit_button(
                                    "Conferma e Archivia 🏡"
                                )
                                if btn_conferma_adozione:
                                    if dog in st.session_state.cani:
                                        st.session_state.cani.remove(dog)
                                        db.collection("cani").document("lista").set(
                                            {"elementi": st.session_state.cani}
                                        )

                                    dati_archivio = {
                                        "nome": dog,
                                        "sesso": sesso_str,
                                        "data_nascita": nascita_str,
                                        "taglia": taglia_str,
                                        "eta_al_momento": eta_calcolata,
                                        "data_entrata": entrata_str,
                                        "data_uscita": data_uscita.strftime("%d/%m/%Y"),
                                        "cane_chiuso": is_chiuso,
                                        "gruppo_dedicato": is_grup_ded,
                                        "note": note_adozione,
                                    }
                                    st.session_state.cani_archivio[dog] = dati_archivio
                                    salva_su_firestore(
                                        "cani_archivio", dog, dati_archivio
                                    )

                                    st.success(f"Cane '{dog}' archiviato con successo!")
                                    st.rerun()

                        if st.button(
                            "✏️ Modifica Scheda", key=f"btn_edit_scheda_{dog}"
                        ):
                            st.session_state[f"edit_dog_{dog}"] = (
                                not st.session_state.get(f"edit_dog_{dog}", False)
                            )
                            st.rerun()

                        with st.popover("🗑️ Elimina Cane"):
                            st.write(
                                f"Vuoi eliminare definitivamente **{dog}** dal sistema?"
                            )
                            if st.button(
                                "Conferma Eliminazione 🛑", key=f"conf_del_cane_{dog}"
                            ):
                                if dog in st.session_state.cani:
                                    st.session_state.cani.remove(dog)
                                    db.collection("cani").document("lista").set(
                                        {"elementi": st.session_state.cani}
                                    )
                                if dog in st.session_state.cani_dettagli:
                                    del st.session_state.cani_dettagli[dog]
                                elimina_da_firestore("cani_dettagli", dog)
                                st.success(f"Cane '{dog}' eliminato definitivamente!")
                                st.rerun()

            if st.session_state.is_admin and st.session_state.get(
                f"edit_dog_{dog}", False
            ):
                with st.form(key=f"form_mod_scheda_{dog}"):
                    st.subheader(f"Modifica Scheda di {dog}")
                    m_sesso = st.selectbox(
                        "Sesso:",
                        ["Maschio", "Femmina"],
                        index=0 if sesso_str == "Maschio" else 1,
                        key=f"m_sesso_{dog}",
                    )

                    try:
                        parti_data = nascita_str.split("/")
                        def_g = int(parti_data[0])
                        def_m = int(parti_data[1])
                        def_a = int(parti_data[2])
                    except Exception:
                        def_g, def_m, def_a = 1, 1, 2012

                    st.markdown("**Data di nascita:**")
                    m_cg, m_cm, m_ca = st.columns(3)
                    with m_cg:
                        mod_g = st.selectbox(
                            "Giorno",
                            list(range(1, 32)),
                            index=def_g - 1 if 1 <= def_g <= 31 else 0,
                            key=f"mg_{dog}",
                        )
                    with m_cm:
                        mod_m = st.selectbox(
                            "Mese",
                            list(range(1, 13)),
                            index=def_m - 1 if 1 <= def_m <= 12 else 0,
                            key=f"mm_{dog}",
                        )
                    with m_ca:
                        mod_anni_disp = list(range(datetime.now().year, 2004, -1))
                        idx_anno = (
                            mod_anni_disp.index(def_a)
                            if def_a in mod_anni_disp
                            else 0
                        )
                        mod_a = st.selectbox(
                            "Anno", mod_anni_disp, index=idx_anno, key=f"ma_{dog}"
                        )

                    opzioni_taglie = [
                        "Piccola",
                        "Media-contenuta",
                        "Media",
                        "Media-grande",
                        "Grande",
                    ]
                    idx_taglia = (
                        opzioni_taglie.index(taglia_str)
                        if taglia_str in opzioni_taglie
                        else 2
                    )
                    m_taglia = st.selectbox(
                        "Taglia:", opzioni_taglie, index=idx_taglia, key=f"m_taglia_{dog}"
                    )

                    try:
                        val_ent = datetime.strptime(entrata_str, "%d/%m/%Y").date()
                    except Exception:
                        val_ent = datetime.now().date()
                    m_entrata = st.date_input(
                        "Data di entrata in canile:",
                        value=val_ent,
                        key=f"m_entrata_{dog}",
                    )

                    st.markdown("---")
                    st.markdown("**⚙️ Impostazioni Gestione & Restrizioni:**")
                    m_chiuso = st.checkbox(
                        "🔒 Cane chiuso", value=is_chiuso, key=f"m_chiuso_{dog}"
                    )
                    m_grup_ded = st.checkbox(
                        "👥 Cani con gruppo dedicato",
                        value=is_grup_ded,
                        key=f"m_grup_{dog}",
                    )

                    btn_salva_mod_scheda = st.form_submit_button(
                        "Salva Modifiche Scheda ✅"
                    )
                    if btn_salva_mod_scheda:
                        nuova_data_nascita_str = f"{mod_g:02d}/{mod_m:02d}/{mod_a}"
                        dettagli_aggiornati = {
                            "sesso": m_sesso,
                            "data_nascita": nuova_data_nascita_str,
                            "taglia": m_taglia,
                            "data_entrata": m_entrata.strftime("%d/%m/%Y"),
                            "cane_chiuso": m_chiuso,
                            "gruppo_dedicato": m_grup_ded,
                        }
                        st.session_state.cani_dettagli[dog] = dettagli_aggiornati
                        salva_su_firestore("cani_dettagli", dog, dettagli_aggiornati)
                        st.session_state[f"edit_dog_{dog}"] = False
                        st.success(f"Scheda di {dog} aggiornata con successo!")
                        st.rerun()

elif menu == "👥 Volontari":
    st.header("Gestione Anagrafica & Abilitazioni Volontari")

    if not st.session_state.is_admin:
        st.warning("🔒 Area riservata agli amministratori.")
    else:
        st.markdown(
            "Aggiungi nuovi volontari o configura le **abilitazioni positive** sui cani chiusi e sui cani con gruppo dedicato per ciascun profilo."
        )

        with st.form("form_aggiungi_volontario_admin"):
            new_vol = st.text_input("Aggiungi manualmente un volontario:")
            btn_add_vol = st.form_submit_button("Aggiungi Volontario ➕")
            if btn_add_vol:
                if (
                    new_vol.strip()
                    and new_vol.strip() not in st.session_state.volontari_db
                ):
                    st.session_state.volontari_db.append(new_vol.strip())
                    db.collection("volontari").document("lista").set(
                        {"elementi": st.session_state.volontari_db}
                    )
                    st.cache_data.clear()
                    st.success(f"Volontario '{new_vol}' aggiunto con successo!")
                    st.rerun()
                elif new_vol.strip() in st.session_state.volontari_db:
                    st.warning("Questo volontario è già presente nella lista.")

        st.markdown("---")
        st.subheader("⚙️ Configurazione Abilitazioni per Volontario")

        volontari_lista = sorted(list(set(st.session_state.volontari_db)))
        if not volontari_lista:
            st.info("Nessun volontario registrato.")
        else:
            vol_selezionato_perm = st.selectbox(
                "Seleziona volontario da configurare:",
                volontari_lista,
                key="sel_vol_permessi",
            )

            cani_chiusi_disponibili = [
                c
                for c in st.session_state.cani
                if st.session_state.cani_dettagli.get(c, {}).get("cane_chiuso", False)
            ]
            cani_gruppo_dedicato_disponibili = [
                c
                for c in st.session_state.cani
                if st.session_state.cani_dettagli.get(c, {}).get(
                    "gruppo_dedicato", False
                )
            ]

            permessi_correnti = ottieni_permessi_volontario(vol_selezionato_perm)
            cani_chiusi_abilitati_attuali = [
                c
                for c in permessi_correnti.get("cani_chiusi_abilitati", [])
                if c in cani_chiusi_disponibili
            ]
            cani_gruppo_abilitati_attuali = [
                c
                for c in permessi_correnti.get("cani_gruppo_dedicato_abilitati", [])
                if c in cani_gruppo_dedicato_disponibili
            ]

            with st.form(f"form_permessi_{vol_selezionato_perm}"):
                st.markdown(f"**Abilitazioni per: {vol_selezionato_perm}**")

                cani_chiusi_abilitati_scelti = st.pills(
                    "🔒 Cani chiusi ABILITATI alla gestione:",
                    options=cani_chiusi_disponibili,
                    default=cani_chiusi_abilitati_attuali,
                    selection_mode="multi",
                    key=f"pills_chiusi_{vol_selezionato_perm}",
                )

                cani_gruppo_abilitati_scelti = st.pills(
                    "👥 Cani con gruppo dedicato ABILITATI alla gestione (es. Giada):",
                    options=cani_gruppo_dedicato_disponibili,
                    default=cani_gruppo_abilitati_attuali,
                    selection_mode="multi",
                    key=f"pills_gruppi_{vol_selezionato_perm}",
                )

                btn_salva_permessi = st.form_submit_button(
                    "Salva Abilitazioni Volontario 💾"
                )
                if btn_salva_permessi:
                    nuovi_dati_permessi = {
                        "cani_chiusi_abilitati": cani_chiusi_abilitati_scelti,
                        "cani_gruppo_dedicato_abilitati": cani_gruppo_abilitati_scelti,
                    }
                    st.session_state.volontari_permessi[
                        vol_selezionato_perm
                    ] = nuovi_dati_permessi
                    salva_su_firestore(
                        "volontari_permessi",
                        vol_selezionato_perm,
                        nuovi_dati_permessi,
                    )
                    st.success(
                        f"Abilitazioni aggiornate con successo per {vol_selezionato_perm}!"
                    )
                    st.rerun()

            st.markdown("---")
            st.subheader("📋 Elenco Completo Volontari")
            for vol in volontari_lista:
                col_v1, col_v2 = st.columns([4, 1])
                with col_v1:
                    p_vol = ottieni_permessi_volontario(vol)
                    info_stato = []
                    if p_vol.get("cani_chiusi_abilitati"):
                        info_stato.append(
                            f"Cani chiusi abilitati: {', '.join(p_vol['cani_chiusi_abilitati'])}"
                        )
                    if p_vol.get("cani_gruppo_dedicato_abilitati"):
                        info_stato.append(
                            f"Gruppo dedicato abilitati: {', '.join(p_vol['cani_gruppo_dedicato_abilitati'])}"
                        )

                    dettagli_str = (
                        f" ({' | '.join(info_stato)})" if info_stato else " ()"
                    )
                    st.write(f"👤 **{vol}**{dettagli_str}")
                with col_v2:
                    with st.popover("Elimina", key=f"pop_del_vol_{vol}"):
                        st.write(f"Confermi l'eliminazione di {vol}?")
                        if st.button("Sì, elimina", key=f"conf_del_vol_{vol}"):
                            st.session_state.volontari_db.remove(vol)
                            db.collection("volontari").document("lista").set(
                                {"elementi": st.session_state.volontari_db}
                            )
                            if vol in st.session_state.volontari_permessi:
                                del st.session_state.volontari_permessi[vol]
                                elimina_da_firestore("volontari_permessi", vol)
                            st.cache_data.clear()
                            st.success(f"Volontario '{vol}' eliminato.")
                            st.rerun()

elif menu == "🏡 Archivio Cani Adottati":
    st.header("🏡 Archivio Cani Adottati")
    st.markdown("Elenco dei cani adottati con relative schede e date storiche.")

    archivio_corrente = carica_da_firestore_live("cani_archivio", {})

    if not archivio_corrente:
        st.info("Nessun cane presente nell'archivio adozioni.")
    else:
        for nome_c, info_c in archivio_corrente.items():
            s_sesso = info_c.get("sesso", "N/D")
            s_taglia = info_c.get("taglia", "N/D")
            s_nas = info_c.get("data_nascita", "N/D")
            s_ent = info_c.get("data_entrata", "N/D")
            s_usc = info_c.get("data_uscita", "N/D")
            s_note = info_c.get("note", "Nessuna nota")

            with st.container(border=True):
                st.markdown(f"### 🐾 {nome_c}")
                col_ar1, col_ar2 = st.columns(2)
                with col_ar1:
                    st.markdown(f"• **Sesso:** {s_sesso} | **Taglia:** {s_taglia}")
                    st.markdown(f"• **Data di Nascita:** {s_nas}")
                with col_ar2:
                    st.markdown(f"• **Entrata in canile:** `{s_ent}`")
                    st.markdown(f"• **Data adozione (Uscita):** `{s_usc}`")

                if s_note:
                    st.info(f"📝 **Note adozione / Famiglia:** {s_note}")

                if st.session_state.is_admin:
                    col_act1, col_act2 = st.columns(2)
                    with col_act1:
                        if st.button("🔄 Riporta in Canile", key=f"btn_ripristina_{nome_c}"):
                            cani_prima_ripristino = list(st.session_state.cani)
                            if nome_c not in st.session_state.cani:
                                st.session_state.cani.append(nome_c)
                                db.collection("cani").document("lista").set(
                                    {"elementi": st.session_state.cani}
                                )

                            dettagli_ripristinati = {
                                "sesso": s_sesso,
                                "data_nascita": s_nas,
                                "taglia": s_taglia,
                                "data_entrata": s_ent,
                                "cane_chiuso": info_c.get("cane_chiuso", False),
                                "gruppo_dedicato": info_c.get("gruppo_dedicato", False),
                            }
                            st.session_state.cani_dettagli[
                                nome_c
                            ] = dettagli_ripristinati
                            salva_su_firestore(
                                "cani_dettagli", nome_c, dettagli_ripristinati
                            )

                            propaga_nuovo_cane_ai_turni_futuri(
                                nome_c, dettagli_ripristinati, cani_prima_ripristino
                            )

                            del archivio_corrente[nome_c]
                            elimina_da_firestore("cani_archivio", nome_c)

                            st.success(
                                f"Cane '{nome_c}' ripristinato tra gli ospiti attivi del canile!"
                            )
                            st.rerun()

                    with col_act2:
                        with st.popover("🗑️ Elimina Definitivamente"):
                            st.write(
                                f"Eliminare per sempre il record di **{nome_c}**?"
                            )
                            if st.button(
                                "Conferma Eliminazione 🛑", key=f"btn_del_arch_{nome_c}"
                            ):
                                del archivio_corrente[nome_c]
                                elimina_da_firestore("cani_archivio", nome_c)
                                st.success(
                                    f"Record di {nome_c} eliminato dall'archivio."
                                )
                                st.rerun()

elif menu == "📊 Statistiche":
    st.header("📊 Statistiche Uscite Cani")

    tutti_i_turni = carica_turni_normalizzati()

    settimane_map_stat = {}
    for t in tutti_i_turni:
        s_chiave = t.get("settimana_chiave", t.get("settimana"))
        s_label = t.get("settimana", s_chiave)
        settimane_map_stat[s_chiave] = s_label

    if chiave_corr not in settimane_map_stat:
        settimane_map_stat[chiave_corr] = label_corr
    if is_weekend_o_venerdi_sera and chiave_pros not in settimane_map_stat:
        settimane_map_stat[chiave_pros] = label_pros

    scelta_chiave_stat = st.selectbox(
        "Seleziona settimana da analizzare:",
        options=list(settimane_map_stat.keys()),
        format_func=lambda x: settimane_map_stat.get(x, x),
    )

    turni_stat = [
        t
        for t in tutti_i_turni
        if t.get("settimana_chiave", t.get("settimana")) == scelta_chiave_stat
    ]

    uscite_per_cane = {cane: 0 for cane in st.session_state.cani}
    giorni_settimana = [
        "Lunedì",
        "Martedì",
        "Mercoledì",
        "Giovedì",
        "Venerdì",
        "Sabato",
        "Domenica",
    ]

    for giorno in giorni_settimana:
        for fascia in ["Mattina", "Pomeriggio"]:
            turni_fascia = [
                t
                for t in turni_stat
                if t.get("giorno") == giorno and t.get("fascia") == fascia
            ]
            cani_in_questa_fascia = set()
            for t in turni_fascia:
                for c in t.get("cani_fatti", []):
                    cani_in_questa_fascia.add(c)

            for c in cani_in_questa_fascia:
                if c in uscite_per_cane:
                    uscite_per_cane[c] += 1

    if not st.session_state.cani:
        st.info("Nessun cane registrato nel sistema.")
    else:
        st.markdown("---")
        st.subheader("🎯 Riepilogo Uscite")
        cols = st.columns(3)

        lista_cani_ordinata = sorted(
            uscite_per_cane.items(), key=lambda x: x[1], reverse=True
        )

        for idx, (cane, conteggio) in enumerate(lista_cani_ordinata):
            col_corrente = cols[idx % 3]
            with col_corrente:
                st.metric(label=f"🐾 {cane}", value=f"{conteggio} uscite")

        st.markdown("---")
        col_grafico, col_tabella = st.columns([1.5, 1])

        with col_grafico:
            st.subheader("📈 Grafico a Barre")
            if sum(uscite_per_cane.values()) == 0:
                st.info("Nessuna uscita registrata per i cani in questa settimana.")
            else:
                df_stat = pd.DataFrame(
                    list(uscite_per_cane.items()),
                    columns=["Cane", "Numero Uscite"],
                ).set_index("Cane")
                st.bar_chart(df_stat)

        with col_tabella:
            st.subheader("📋 Tabella Dati")
            df_tabella = (
                pd.DataFrame(
                    list(uscite_per_cane.items()), columns=["Cane", "Uscite"]
                )
                .sort_values(by="Uscite", ascending=False)
                .reset_index(drop=True)
            )
            st.dataframe(df_tabella, use_container_width=True)

elif menu in ["📚 Archivio", "📚 Archivio Settimane"]:
    st.header("📚 Archivio Storico delle Settimane Passate")

    tutti_i_turni = carica_turni_normalizzati()

    if not tutti_i_turni:
        st.info("Nessun dato presente nell'archivio storico.")
    else:
        oggi = datetime.now(tz_italia).date()
        inizio_default = oggi - timedelta(days=7)

        range_date = st.date_input(
            "📅 Seleziona il periodo da controllare:",
            value=(inizio_default, oggi),
            format="DD/MM/YYYY",
        )

        if isinstance(range_date, tuple) and len(range_date) == 2:
            data_inizio, data_fine = range_date

            turni_storico = []
            for t in tutti_i_turni:
                s_chiave = t.get("settimana_chiave", "")
                try:
                    anno_str, sett_str = s_chiave.split("-W")
                    lunedi_rif = datetime.fromisocalendar(
                        int(anno_str), int(sett_str), 1
                    ).date()

                    giorni_offset = [
                        "Lunedì",
                        "Martedì",
                        "Mercoledì",
                        "Giovedì",
                        "Venerdì",
                        "Sabato",
                        "Domenica",
                    ].index(t["giorno"])
                    data_turno = lunedi_rif + timedelta(days=giorni_offset)

                    if data_inizio <= data_turno <= data_fine:
                        turni_storico.append((data_turno, t))
                except Exception:
                    continue

            if not turni_storico:
                st.warning("Nessun turno trovato nel periodo selezionato.")
            else:
                turni_storico.sort(key=lambda x: x[0], reverse=True)

                data_corrente_mostrata = None

                for data_turno, t in turni_storico:
                    if data_turno != data_corrente_mostrata:
                        st.markdown(
                            f"## 📌 {t['giorno']} ({data_turno.strftime('%d/%m/%Y')})"
                        )
                        data_corrente_mostrata = data_turno

                    cani_str = (
                        ", ".join(t["cani_fatti"])
                        if t.get("cani_fatti")
                        else "🧹 Pulizie / LPU"
                    )
                    orario_mostra_arch = formatta_orario_mostra(t)
                    badge_cont_arch = formatta_badge_continuato(t)
                    st.write(
                        f"• **{t['volontario']}** ({t['fascia']}, {orario_mostra_arch}){badge_cont_arch} - {cani_str}"
                    )

                st.markdown("---")

elif menu == "🛠️ Gestione LPU (Admin)":
    st.header("🛠️ Gestione Lavori Socialmente Utili (LPU)")

    if not st.session_state.is_admin:
        st.error("Area riservata esclusivamente agli amministratori.")
    else:
        st.markdown(
            "Gestisci il personale LPU, inserisci e modifica i turni con"
            " relative ore e monitora il monte ore totale e mancante."
        )

        tab_lpu_anagrafica, tab_lpu_inserisci, tab_lpu_storico = st.tabs(
            [
                "📋 Monte Ore & Ore Mancanti",
                "➕ Assegna Turno LPU",
                "📚 Storico & Modifica Turni LPU",
            ]
        )

        with tab_lpu_anagrafica:
            st.subheader("➕ Aggiungi o Configura un LPU")
            with st.form("form_aggiungi_lpu"):
                nome_lpu = st.text_input("Nome e Cognome LPU:")
                ore_totali_obbligatorie = st.number_input(
                    "Monte ore totale richiesto:",
                    min_value=1.0,
                    value=50.0,
                    step=1.0,
                )

                btn_salva_lpu = st.form_submit_button("Crea / Salva LPU 📝")
                if btn_salva_lpu:
                    if not nome_lpu.strip():
                        st.error("Inserisci un nome valido.")
                    else:
                        nome_pulito = nome_lpu.strip()
                        if nome_pulito not in st.session_state.lpu_data:
                            st.session_state.lpu_data[nome_pulito] = {
                                "ore_totali": float(ore_totali_obbligatorie),
                                "ore_fatte": 0.0,
                            }
                        else:
                            st.session_state.lpu_data[nome_pulito][
                                "ore_totali"
                            ] = float(ore_totali_obbligatorie)

                        salva_su_firestore(
                            "lpu_data",
                            nome_pulito,
                            st.session_state.lpu_data[nome_pulito],
                        )
                        st.success(f"LPU '{nome_lpu}' salvato con successo!")
                        st.rerun()

            st.markdown("---")
            st.subheader("📋 Monitoraggio Ore LPU (Fatte e Mancanti)")

            lpu_dict = st.session_state.lpu_data
            if not lpu_dict:
                st.info("Nessun LPU registrato nel sistema.")
            else:
                dati_tabella_lpu = []
                for nome, info in lpu_dict.items():
                    tot = info.get("ore_totali", 0.0)
                    fatte = info.get("ore_fatte", 0.0)
                    mancanti = max(0.0, tot - fatte)

                    dati_tabella_lpu.append(
                        {
                            "Nome LPU": nome,
                            "Ore Totali": tot,
                            "Ore Fatte": fatte,
                            "Ore Mancanti": mancanti,
                        }
                    )

                df_lpu = pd.DataFrame(dati_tabella_lpu)
                st.dataframe(df_lpu, use_container_width=True)

                st.markdown("### 🗑️ Gestione LPU")
                for nome in list(lpu_dict.keys()):
                    col_del_lpu, col_btn_lpu = st.columns([3, 1])
                    with col_del_lpu:
                        st.write(
                            f"• **{nome}** (Fatte:"
                            f" {lpu_dict[nome]['ore_fatte']}h / Totali:"
                            f" {lpu_dict[nome]['ore_totali']}h)"
                        )
                    with col_btn_lpu:
                        if st.button("Elimina 🗑️", key=f"btn_del_lpu_{nome}"):
                            del lpu_dict[nome]
                            elimina_da_firestore("lpu_data", nome)
                            st.success("LPU rimosso.")
                            st.rerun()

        with tab_lpu_inserisci:
            st.subheader("📅 Registra un Turno per LPU")
            lpu_nomi_disponibili = list(st.session_state.lpu_data.keys())

            if not lpu_nomi_disponibili:
                st.warning(
                    "Prima devi registrare almeno un LPU nella scheda 'Monte"
                    " Ore & Ore Mancanti'."
                )
            else:
                with st.form("form_turno_lpu"):
                    lpu_scelto = st.selectbox("Seleziona LPU:", lpu_nomi_disponibili)

                    if is_weekend_o_venerdi_sera:
                        opzioni_lpu_labels = [label_corr, label_pros]
                        opzioni_lpu_chiavi = {
                            label_corr: chiave_corr,
                            label_pros: chiave_pros,
                        }
                    else:
                        opzioni_lpu_labels = [label_corr]
                        opzioni_lpu_chiavi = {label_corr: chiave_corr}

                    settimana_lpu_label = st.selectbox(
                        "Settimana:", opzioni_lpu_labels
                    )
                    settimana_lpu_chiave = opzioni_lpu_chiavi[settimana_lpu_label]

                    giorno_lpu = st.selectbox(
                        "Giorno:",
                        [
                            "Lunedì",
                            "Martedì",
                            "Mercoledì",
                            "Giovedì",
                            "Venerdì",
                            "Sabato",
                            "Domenica",
                        ],
                        key="g_lpu",
                    )
                    fascia_lpu = st.selectbox(
                        "Fascia:", ["Mattina", "Pomeriggio"], key="f_lpu"
                    )

                    col_ol1, col_ol2 = st.columns(2)
                    with col_ol1:
                        ora_i_lpu = st.time_input(
                            "Ora Inizio:", value=time(8, 30), key="oi_lpu"
                        )
                    with col_ol2:
                        ora_f_lpu = st.time_input(
                            "Ora Fine:", value=time(12, 0), key="of_lpu"
                        )

                    orario_lpu_str = (
                        f"{ora_i_lpu.strftime('%H:%M')} -"
                        f" {ora_f_lpu.strftime('%H:%M')}"
                    )
                    ore_svolte_val = st.number_input(
                        "Quante ore di lavoro aggiungere al monte ore?",
                        min_value=0.5,
                        value=3.5,
                        step=0.5,
                    )

                    nota_lpu = st.text_area(
                        "Note / Attività di pulizia:",
                        value="Pulizie generali struttura",
                        key="note_lpu_in",
                    )

                    btn_registra_turno_lpu = st.form_submit_button(
                        "Assegna Turno e Aggiorna Ore 🚀"
                    )
                    if btn_registra_turno_lpu:
                        id_univoco = str(datetime.now().timestamp())
                        nuovo_t_lpu = {
                            "id": id_univoco,
                            "lpu": lpu_scelto,
                            "settimana": settimana_lpu_label,
                            "settimana_chiave": settimana_lpu_chiave,
                            "giorno": giorno_lpu,
                            "fascia": fascia_lpu,
                            "orario": orario_lpu_str,
                            "ore": float(ore_svolte_val),
                            "note": nota_lpu,
                        }
                        st.session_state.turni_lpu.append(nuovo_t_lpu)
                        salva_su_firestore("turni_lpu", id_univoco, nuovo_t_lpu)

                        st.session_state.lpu_data[lpu_scelto]["ore_fatte"] += float(
                            ore_svolte_val
                        )
                        salva_su_firestore(
                            "lpu_data",
                            lpu_scelto,
                            st.session_state.lpu_data[lpu_scelto],
                        )

                        turno_generale_equivalente = {
                            "id": f"lpu_{id_univoco}",
                            "settimana": settimana_lpu_label,
                            "settimana_chiave": settimana_lpu_chiave,
                            "volontario": f"{lpu_scelto} (LPU)",
                            "giorno": giorno_lpu,
                            "fascia": fascia_lpu,
                            "orario": orario_lpu_str,
                            "cani_fatti": [],
                            "note": (
                                f"[LPU - Pulizie / {ore_svolte_val}h] {nota_lpu}"
                            ),
                        }
                        salva_su_firestore(
                            "turni", f"lpu_{id_univoco}", turno_generale_equivalente
                        )

                        st.success(
                            f"Turno registrato per {lpu_scelto}! Aggiunte"
                            f" {ore_svolte_val} ore."
                        )
                        st.rerun()

        with tab_lpu_storico:
            st.subheader("📚 Storico, Modifica ed Eliminazione Turni LPU")
            tutti_turni_lpu = carica_da_firestore_live("turni_lpu", [])

            if not tutti_turni_lpu:
                st.info("Nessun turno LPU registrato.")
            else:
                for tl in reversed(tutti_turni_lpu):
                    st.markdown(
                        f"• **{tl.get('lpu')}** - {tl.get('settimana')} | 📅"
                        f" {tl.get('giorno')} ({tl.get('fascia')} -"
                        f" {tl.get('orario')}) | ⏱️ **{tl.get('ore')} ore** | 🧹 *Pulizie struttura*"
                    )
                    if tl.get("note"):
                        st.caption(f"Note: {tl.get('note')}")

                    col_m_lpu, col_d_lpu = st.columns(2)
                    with col_m_lpu:
                        if st.button(
                            "✏️ Modifica Ore/Dettagli",
                            key=f"edit_lpu_btn_{tl['id']}",
                        ):
                            st.session_state[f"editing_lpu_{tl['id']}"] = (
                                not st.session_state.get(
                                    f"editing_lpu_{tl['id']}", False
                                )
                            )
                            st.rerun()
                    with col_d_lpu:
                        if st.button(
                            "🗑️ Elimina Turno LPU", key=f"del_lpu_turno_{tl['id']}"
                        ):
                            nome_lpu_riferimento = tl.get("lpu")
                            ore_da_stornare = tl.get("ore", 0.0)

                            if nome_lpu_riferimento in st.session_state.lpu_data:
                                st.session_state.lpu_data[nome_lpu_riferimento][
                                    "ore_fatte"
                                ] = max(
                                    0.0,
                                    st.session_state.lpu_data[nome_lpu_riferimento][
                                        "ore_fatte"
                                    ]
                                    - ore_da_stornare,
                                )
                                salva_su_firestore(
                                    "lpu_data",
                                    nome_lpu_riferimento,
                                    st.session_state.lpu_data[nome_lpu_riferimento],
                                )

                            elimina_da_firestore("turni_lpu", tl["id"])
                            elimina_da_firestore("turni", f"lpu_{tl['id']}")

                            st.success(
                                "Turno LPU eliminato, ore stornate e rimosso dalla panoramica con successo!"
                            )
                            st.rerun()

                    if st.session_state.get(f"editing_lpu_{tl['id']}", False):
                        with st.form(key=f"form_mod_lpu_turno_{tl['id']}"):
                            st.subheader(f"Modifica Turno di {tl.get('lpu')}")
                            nuove_ore_val = st.number_input(
                                "Nuovo monte ore:",
                                min_value=0.5,
                                value=float(tl.get("ore", 3.5)),
                                step=0.5,
                                key=f"n_ore_{tl['id']}",
                            )
                            nuove_note_val = st.text_area(
                                "Note:",
                                value=tl.get("note", ""),
                                key=f"n_note_{tl['id']}",
                            )

                            btn_salva_mod_lpu = st.form_submit_button(
                                "Salva Modifiche LPU ✅"
                            )
                            if btn_salva_mod_lpu:
                                vecchie_ore = tl.get("ore", 0.0)
                                differenza_ore = nuove_ore_val - vecchie_ore

                                tl_aggiornato = {
                                    "id": tl["id"],
                                    "lpu": tl["lpu"],
                                    "settimana": tl["settimana"],
                                    "settimana_chiave": tl.get(
                                        "settimana_chiave", chiave_corr
                                    ),
                                    "giorno": tl["giorno"],
                                    "fascia": tl["fascia"],
                                    "orario": tl["orario"],
                                    "ore": float(nuove_ore_val),
                                    "note": nuove_note_val,
                                }
                                salva_su_firestore(
                                    "turni_lpu", tl["id"], tl_aggiornato
                                )

                                nome_lpu_riferimento = tl.get("lpu")
                                if (
                                    nome_lpu_riferimento
                                    in st.session_state.lpu_data
                                ):
                                    st.session_state.lpu_data[nome_lpu_riferimento][
                                        "ore_fatte"
                                    ] = max(
                                        0.0,
                                        st.session_state.lpu_data[
                                            nome_lpu_riferimento
                                        ]["ore_fatte"]
                                        + differenza_ore,
                                    )
                                    salva_su_firestore(
                                        "lpu_data",
                                        nome_lpu_riferimento,
                                        st.session_state.lpu_data[
                                            nome_lpu_riferimento
                                        ],
                                    )

                                turno_gen_esistente = carica_da_firestore_live(
                                    "turni", []
                                )
                                turno_gen_trovato = next(
                                    (
                                        item
                                        for item in turno_gen_esistente
                                        if item.get("id") == f"lpu_{tl['id']}"
                                    ),
                                    None,
                                )
                                if turno_gen_trovato:
                                    turno_gen_trovato["note"] = (
                                        f"[LPU - Pulizie / {nuove_ore_val}h] {nuove_note_val}"
                                    )
                                    salva_su_firestore(
                                        "turni",
                                        f"lpu_{tl['id']}",
                                        turno_gen_trovato,
                                    )

                                st.session_state[
                                    f"editing_lpu_{tl['id']}"
                                ] = False
                                st.success("Turno LPU modificato con successo!")
                                st.rerun()

                    st.markdown("---")
