import math
from datetime import datetime, date

import pandas as pd
import streamlit as st
from supabase import create_client

st.set_page_config(page_title="FantaGestionale", layout="wide")

# --- IMPAGINAZIONE MOBILE (solo CSS: non cambia nessuna funzione dell'app) ---
st.markdown("""
<style>
@media (max-width: 640px) {
    /* Margini più stretti: più spazio per i contenuti */
    .block-container, [data-testid="stMainBlockContainer"] {
        padding-left: 0.6rem !important;
        padding-right: 0.6rem !important;
        padding-top: 2.5rem !important;
    }
    [data-testid="stHeading"] h1, .stMarkdown h1, h1 { font-size: 1.45rem !important; }
    [data-testid="stHeading"] h2, .stMarkdown h2, h2 { font-size: 1.2rem !important; }
    [data-testid="stHeading"] h3, .stMarkdown h3, h3 { font-size: 1.05rem !important; }

    /* Schede in alto: testo più piccolo, scorrono di lato col dito */
    [data-baseweb="tab-list"] { overflow-x: auto !important; flex-wrap: nowrap !important; }
    [data-testid="stTab"], [role="tab"] { padding: 0.3rem 0.5rem !important; white-space: nowrap !important; }
    [data-testid="stTab"] *, [role="tab"] * { font-size: 0.8rem !important; }

    /* Righe-tabella (5 o più colonne, es. Rose e U21): restano su una riga, testo piccolo */
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) {
        flex-wrap: nowrap !important;
        gap: 0.25rem !important;
    }
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) > div {
        flex: 1 1 0 !important;
        width: auto !important;
        min-width: 0 !important;
    }
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) > div:first-child {
        flex: 2 1 0 !important;
    }
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) [data-testid="stMarkdownContainer"] *,
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) button * {
        font-size: 0.7rem !important;
        line-height: 1.2 !important;
        overflow-wrap: anywhere;
    }
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) input {
        font-size: 0.75rem !important;
        padding: 0.2rem !important;
        min-height: 0 !important;
    }
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) [data-baseweb="input"] {
        height: 1.9rem !important;
    }
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) button {
        padding: 0.15rem 0.3rem !important;
        min-height: 0 !important;
        white-space: normal !important;
    }
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) button p {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
    }
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) [data-testid="stNumberInputStepDown"],
    [data-testid="stHorizontalBlock"]:has(> div:nth-child(5)) [data-testid="stNumberInputStepUp"] {
        display: none !important;
    }

    /* Pulsanti a tutta larghezza, più facili da toccare */
    [data-testid="stElementContainer"]:has(> .stButton),
    [data-testid="stElementContainer"]:has(> .stFormSubmitButton) { width: 100% !important; }
    .stFormSubmitButton button, .stButton button,
    [data-testid="stFormSubmitButton"] button, [data-testid="stButton"] button { width: 100% !important; }

    /* Numeri in evidenza (cassa, stipendi, anni): tutti su una riga, più piccoli */
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) {
        flex-wrap: nowrap !important;
        gap: 0.4rem !important;
    }
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > div {
        flex: 1 1 0 !important;
        width: auto !important;
        min-width: 0 !important;
    }
    [data-testid="stMetricValue"], [data-testid="stMetricValue"] * { font-size: 1.05rem !important; }
    [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * { font-size: 0.7rem !important; }

    /* Tabelle: testo più piccolo, scorrono di lato */
    [data-testid="stDataFrame"] { font-size: 0.75rem; }
}
</style>
""", unsafe_allow_html=True)

# =====================================================================
# CONNESSIONE AL DATABASE (le chiavi stanno nei Secrets di Streamlit)
# =====================================================================
@st.cache_resource
def init_connection():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


supabase = init_connection()


def q(table):
    return supabase.table(table)


def safe_select(table, **eq):
    """Legge una tabella; se la tabella non esiste o c'è un errore restituisce una lista vuota."""
    out, start, passo = [], 0, 1000      # Supabase restituisce al massimo 1000 righe per volta
    try:
        while True:
            query = q(table).select("*")
            for k, v in eq.items():
                query = query.eq(k, v)
            blocco = query.range(start, start + passo - 1).execute().data or []
            out.extend(blocco)
            if len(blocco) < passo:
                return out
            start += passo
    except Exception:
        return out


# =====================================================================
# PARAMETRI DEL REGOLAMENTO
# Valori di partenza presi da fantacontratti_regolamento.docx e DECISIONI.md.
# L'admin li può cambiare (Admin → Regole) se la lega vota una modifica.
# =====================================================================
DEFAULT_RULES = {
    "tranche_value": 120,        # sez. 2: 4 tranche da 120
    "salary_cap": 380,           # sez. 4
    "max_contract_years": 55,    # sez. 7, monte contratti
    "paracadute_1": 15,          # sez. 12: ultima
    "paracadute_2": 10,          # penultima
    "paracadute_3": 5,           # terzultima
}
DEFAULT_SETTINGS = {
    "penale_svincolo_pct": 10,   # D7: 10% dello stipendio per anno residuo
    "luxury_pct": 50,            # sez. 4: 50% dell'eccedenza
    "luxury_min": 10,            # sez. 4: almeno 10
    "budget_u21_annuo": 30,      # sez. 3 + D20
    "quota_euro": 20,            # sez. 11
    "contratto_max_anni": 3,     # sez. 7: durata massima di un contratto
    "scambio_tolleranza": 10,    # sez. 6: differenza massima 10 crediti
    "stadio_piccolo_costo": 20, "stadio_piccolo_manut": 6, "stadio_piccolo_ricavi": 12,
    "stadio_medio_costo": 50, "stadio_medio_manut": 12, "stadio_medio_ricavi": 22,
    "stadio_grande_costo": 100, "stadio_grande_manut": 20, "stadio_grande_ricavi": 35,
}
STADI = ["Piccolo", "Medio", "Grande"]          # sez. 9
STADI_INFO = {"Piccolo": "15.000 posti, +0,5 in casa", "Medio": "35.000 posti, +1 in casa", "Grande": "75.000 posti, +1,5 in casa"}


def load_settings():
    out = {}
    for row in safe_select("global_settings"):
        if row.get("setting_key"):
            out[row["setting_key"]] = row.get("setting_value")
    return out


SETTINGS = load_settings()


def setting(key):
    v = SETTINGS.get(key)
    if v is None:
        return DEFAULT_SETTINGS.get(key)
    return int(round(float(v)))


def save_setting(key, value):
    existing = q("global_settings").select("id").eq("setting_key", key).execute().data
    if existing:
        q("global_settings").update({"setting_value": value}).eq("setting_key", key).execute()
    else:
        q("global_settings").insert({"setting_key": key, "setting_value": value}).execute()
    SETTINGS[key] = value


# Stagione attiva: salvata nel database (anno di inizio), non più scritta nel codice
ANNO = int(setting("stagione_attiva_anno") or 2026)
active_season = f"{ANNO}/{ANNO + 1}"
OGGI = date.today()


def get_rules(season_name):
    rows = safe_select("league_rules", season=season_name)
    if not rows:
        rows = safe_select("league_rules")
    base = dict(DEFAULT_RULES)
    if rows:
        for k in DEFAULT_RULES:
            if rows[0].get(k) is not None:
                base[k] = int(round(float(rows[0][k])))
    return base


rules = get_rules(active_season)

# Date economiche della stagione (sez. 2, 4, 7, 9, 12 + D4, D16)
DATE_STAGIONE = {
    "tranche_ott": date(ANNO, 10, 1),
    "tranche_gen": date(ANNO + 1, 1, 1),
    "rata1_gen": date(ANNO + 1, 1, 31),
    "tranche_apr": date(ANNO + 1, 4, 1),
    "chiusura_30giu": date(ANNO + 1, 6, 30),
    "apertura_1lug": date(ANNO + 1, 7, 1),
}
FINESTRA_SCAMBI = (date(ANNO, 9, 1), date(ANNO + 1, 3, 1))   # sez. 6


# =====================================================================
# ARROTONDAMENTI (tutti con numeri interi, niente errori di virgola)
# =====================================================================
def to_int(x, default=0):
    try:
        if x is None or (isinstance(x, float) and math.isnan(x)):
            return default
        return int(round(float(x)))
    except Exception:
        return default


def pct_mezzo_per_difetto(importo, pct):
    """pct% di importo, all'intero più vicino, 0,5 per difetto (regola del bonus alla firma)."""
    num = int(importo) * int(pct)
    quoz, resto = divmod(num, 100)
    return quoz + 1 if resto > 50 else quoz


def bonus_firma(stipendio):
    """Sez. 7: 10% dello stipendio, intero più vicino, 0,5 per difetto, minimo 1."""
    return max(1, pct_mezzo_per_difetto(stipendio, 10))


def penale_svincolo(stipendio, anni):
    """D7: penale del 10% (parametro) dello stipendio per ogni anno residuo, arrotondata come il bonus, minimo 1."""
    if anni <= 0:
        return 0
    return max(1, pct_mezzo_per_difetto(int(stipendio) * int(anni), setting("penale_svincolo_pct")))


def meta_per_eccesso(x):
    return int(math.ceil(float(x) / 2 - 1e-9))


def luxury_tax(eccedenza):
    """Sez. 4: 50% dell'eccedenza per eccesso, almeno 10."""
    if eccedenza <= 0:
        return 0
    return max(setting("luxury_min"), int(math.ceil(eccedenza * setting("luxury_pct") / 100 - 1e-9)))


def calcola_gol(score):
    """Sez. 10: primo gol a 66 punti, poi fasce da 4."""
    score = float(score or 0)
    if score < 66:
        return 0
    return int((score - 66) // 4) + 1


def ridistribuisci_luxury(totale, virtuose_dal_basso):
    """D17: 1 credito a testa a giri tra tutte le virtuose; l'avanzo 1 a testa partendo dalla più bassa."""
    n = len(virtuose_dal_basso)
    if n == 0 or totale <= 0:
        return {}
    giri, avanzo = divmod(int(totale), n)
    return {tid: giri + (1 if i < avanzo else 0) for i, tid in enumerate(virtuose_dal_basso)}


# =====================================================================
# LETTURA DATI
# =====================================================================
teams = sorted(safe_select("teams"), key=lambda t: (t.get("name") or "").lower())
players = safe_select("players")
u21_rows = safe_select("u21_players")
trades_all = safe_select("trades")
loans_all = safe_select("loans")
matches = safe_select("match_results", season=active_season)
delays = safe_select("line_up_delays", season=active_season)

TEAM = {t["id"]: t for t in teams}
PLAYER = {p["id"]: p for p in players}


def team_name(tid):
    return TEAM.get(tid, {}).get("name", "—")


def nome_stagione(anno):
    return f"{anno}/{anno + 1}"


# ---------------- Prestiti -----------------------------------------
# La tabella loans non ha una colonna "stato": lo stato si ricava così
#  - campo season = stagione in cui il prestito finisce (al 30 giugno), es. "2026/2027"
#  - "… | rifiutato", "… | ritirato", "… | concluso" = prestito chiuso
#  - giocatore ancora nella squadra proprietaria = proposta in attesa
#  - giocatore nella squadra che lo riceve = prestito attivo
def loan_end(l):
    return str(l.get("season") or active_season).split("|")[0].strip()


def loan_state(l):
    s = str(l.get("season") or "")
    if "|" in s:
        return s.split("|", 1)[1].strip()
    p = PLAYER.get(l.get("player_id"))
    if not p:
        return "concluso"
    if p.get("team_id") == l.get("borrower_team_id"):
        return "attivo"
    if p.get("team_id") == l.get("owner_team_id"):
        return "in attesa"
    return "concluso"


def active_loan(player_id):
    attivi = [l for l in loans_all if l.get("player_id") == player_id and loan_state(l) == "attivo"]
    return attivi[-1] if attivi else None


def pending_loan(player_id):
    return next((l for l in loans_all if l.get("player_id") == player_id and loan_state(l) == "in attesa"), None)


# ---------------- Giocatori -----------------------------------------
def is_u21(p):
    return bool(p.get("is_under_21"))


def is_abroad(p):
    return bool(p.get("is_abroad")) or str(p.get("serie_a_team") or "").strip().lower() == "estero"


def stipendio(p):
    return to_int(p.get("salary"))


def anni(p):
    return to_int(p.get("contract_years"))


def anni_futuri(p):
    return to_int(p.get("future_contract_years"))


def quotazione(p):
    return to_int(p.get("current_fg_value"))


def owner_of(p):
    """Squadra proprietaria del contratto (per un giocatore in prestito è chi lo presta)."""
    l = active_loan(p["id"])
    return l["owner_team_id"] if l else p.get("team_id")


def is_invernale(p):
    # Colonna esistente in_february_auction usata come "acquistato nella sessione invernale" (D5)
    return bool(p.get("in_february_auction"))


def quote_stipendio(tid):
    """Lista (giocatore, quota di stipendio a carico della squadra) – D10(b), D11, sez. 3 (U21 esclusi)."""
    out = []
    for p in players:
        if is_u21(p) or is_abroad(p) or not p.get("team_id"):
            continue
        s = stipendio(p)
        l = active_loan(p["id"])
        if l:
            pct = to_int(l.get("salary_percentage_borrower"), 100)
            if l.get("borrower_team_id") == tid:
                out.append((p, s * pct / 100))
            elif l.get("owner_team_id") == tid:
                out.append((p, s * (100 - pct) / 100))
        elif p.get("team_id") == tid:
            out.append((p, float(s)))
    return out


def monte_ingaggi(tid):
    return sum(v for _, v in quote_stipendio(tid))


def anni_monte(tid):
    """D1: anni residui + anni del rinnovo, dei giocatori di proprietà (anche in prestito o all'estero)."""
    tot = 0
    for p in players:
        if is_u21(p) or not p.get("team_id"):
            continue
        if owner_of(p) == tid:
            tot += anni(p) + anni_futuri(p)
    return tot


def rosa_proprieta(tid):
    return [p for p in players if p.get("team_id") and not is_u21(p) and owner_of(p) == tid]


def cassa(tid):
    """Cassa letta dal database al momento (per non sbagliare dopo più operazioni nello stesso clic)."""
    rows = q("teams").select("balance").eq("id", tid).execute().data
    return to_int(rows[0]["balance"]) if rows else 0


def bloccata_mercato(tid):
    """D19: cassa sotto zero = niente operazioni che aumentano gli stipendi."""
    return to_int(TEAM.get(tid, {}).get("balance")) < 0


def finestra_scambi_aperta():
    return FINESTRA_SCAMBI[0] <= OGGI <= FINESTRA_SCAMBI[1]


def stadio_val(livello, voce):
    if livello not in STADI:
        return 0
    return setting(f"stadio_{livello.lower()}_{voce}")


# =====================================================================
# SCRITTURE COMUNI (cassa, storico, registro attività)
# =====================================================================
def log_attivita(testo):
    try:
        q("activity_logs").insert({"username": st.session_state.get("username") or "visitatore", "action": testo}).execute()
    except Exception:
        pass


def muovi_cassa(tid, delta, etichetta):
    nuova = cassa(tid) + int(delta)
    q("teams").update({"balance": int(nuova)}).eq("id", tid).execute()
    try:
        q("financial_history").insert({"team_id": tid, "season": active_season, "event_label": etichetta,
                                       "balance_snapshot": int(nuova)}).execute()
    except Exception:
        pass
    return nuova


def ricalcola_anni(tid):
    """Aggiorna il campo teams.total_contract_years leggendo i dati freschi."""
    fresh = q("players").select("id,team_id,contract_years,future_contract_years,is_under_21").execute().data or []
    by_id = {p["id"]: p for p in fresh}
    tot = 0
    for p in fresh:
        if p.get("is_under_21") or not p.get("team_id"):
            continue
        l = next((l for l in loans_all if l.get("player_id") == p["id"] and "|" not in str(l.get("season") or "")
                  and by_id[p["id"]].get("team_id") == l.get("borrower_team_id")), None)
        prop = l["owner_team_id"] if l else p.get("team_id")
        if prop == tid:
            tot += to_int(p.get("contract_years")) + to_int(p.get("future_contract_years"))
    try:
        q("teams").update({"total_contract_years": tot}).eq("id", tid).execute()
    except Exception:
        pass
    return tot


def registra_uscita(p, tid):
    """D8: ogni uscita blocca il riacquisto per 12 mesi."""
    try:
        q("transfer_history").insert({"player_name": p["name"], "team_id": tid}).execute()
    except Exception:
        pass


def riacquisto_bloccato(tid, nome):
    rows = safe_select("transfer_history", team_id=tid)
    rows = [r for r in rows if str(r.get("player_name", "")).strip().lower() == str(nome).strip().lower()]
    if not rows:
        return False
    ultima = None
    for r in rows:
        try:
            d = datetime.fromisoformat(str(r["sale_date"]).replace("Z", "+00:00")).replace(tzinfo=None)
            ultima = d if ultima is None or d > ultima else ultima
        except Exception:
            continue
    return ultima is not None and (datetime.now() - ultima).days < 365


SVINCOLA = {"team_id": None, "salary": None, "contract_years": None, "is_under_21": False,
            "future_salary": None, "future_contract_years": None, "is_abroad": False,
            "in_february_auction": False}


def libera_giocatore(p, tid):
    q("players").update(SVINCOLA).eq("id", p["id"]).execute()
    registra_uscita(p, tid)


def evento_fatto(key, season=None):
    return bool(SETTINGS.get(f"evento|{season or active_season}|{key}"))


def segna_evento(key, season=None):
    save_setting(f"evento|{season or active_season}|{key}", 1)


def penalita_punti(tid, season=None):
    pref = f"penalita|{season or active_season}|{tid}|"
    return sum(to_int(v) for k, v in SETTINGS.items() if k.startswith(pref))


def aggiungi_penalita(tid, punti, season=None):
    save_setting(f"penalita|{season or active_season}|{tid}|{datetime.now().strftime('%Y%m%d%H%M%S%f')}", int(punti))


# =====================================================================
# OPERAZIONI DI GIOCO (ognuna controlla le regole e dice quale regola viola)
# =====================================================================
def op_svincolo(p):
    tid = owner_of(p)
    if active_loan(p["id"]) or pending_loan(p["id"]):
        return False, "Un giocatore in prestito (o con un prestito proposto) non può essere svincolato (sez. 6)."
    s, a = stipendio(p), anni(p)
    fs, fa = to_int(p.get("future_salary")), anni_futuri(p)
    stipendi_dovuti = s * a + fs * fa
    penale = penale_svincolo(s, a) + (penale_svincolo(fs, fa) if fa else 0)
    costo = stipendi_dovuti + penale
    if cassa(tid) < costo:
        return False, f"Cassa insufficiente: lo svincolo costa {costo} M ({stipendi_dovuti} di stipendi + {penale} di penale)."
    libera_giocatore(p, tid)
    muovi_cassa(tid, -costo, f"Svincolo {p['name']} (-{costo}M: stipendi {stipendi_dovuti} + penale {penale})")
    ricalcola_anni(tid)
    log_attivita(f"Svincolo {p['name']} da {team_name(tid)}: -{costo} M")
    return True, f"{p['name']} svincolato: pagati {costo} M ({stipendi_dovuti} di stipendi residui + {penale} di penale)."


def op_rinnovo(p, nuovi_anni):
    tid = owner_of(p)
    if anni(p) != 1:
        return False, "Si rinnova solo nell'ultimo anno di contratto (sez. 7)."
    if anni_futuri(p):
        return False, "Il giocatore è già stato rinnovato."
    if not 1 <= nuovi_anni <= setting("contratto_max_anni"):
        return False, f"Durata massima di un contratto: {setting('contratto_max_anni')} anni (sez. 7)."
    if bloccata_mercato(tid):
        return False, "Cassa negativa: la squadra è bloccata sul mercato (D19)."
    if anni_monte(tid) + nuovi_anni > rules["max_contract_years"]:
        return False, f"Si supererebbe il monte contratti di {rules['max_contract_years']} anni (D1, D2)."
    nuovo_stip = max(1, quotazione(p))          # D26: stipendio = quotazione attuale
    costo = bonus_firma(nuovo_stip)
    if cassa(tid) < costo:
        return False, f"Cassa insufficiente per il bonus alla firma ({costo} M)."
    q("players").update({"future_salary": nuovo_stip, "future_contract_years": int(nuovi_anni)}).eq("id", p["id"]).execute()
    muovi_cassa(tid, -costo, f"Rinnovo {p['name']} ({nuovi_anni} anni a {nuovo_stip}M, bonus -{costo}M)")
    ricalcola_anni(tid)
    log_attivita(f"Rinnovo {p['name']} ({team_name(tid)}): {nuovi_anni} anni a {nuovo_stip} M, bonus {costo} M")
    return True, f"Rinnovato: {nuovi_anni} anni a {nuovo_stip} M dal 1° luglio. Bonus alla firma pagato: {costo} M."


def rimborso_estero(p, prima_asta):
    """D9: prezzo originale × quotazione attuale / quotazione dell'ultimo contratto (× 0,5 prima asta), per eccesso (P4)."""
    prezzo = to_int(p.get("purchase_price")) or stipendio(p)
    base = stipendio(p) or 1
    v = prezzo * quotazione(p) / base * (0.5 if prima_asta else 1)
    return int(math.ceil(v - 1e-9))


def op_uscita_serie_a(p, tipo, prima_asta=False):
    tid = owner_of(p)
    if active_loan(p["id"]) or pending_loan(p["id"]):
        return False, "Il giocatore è in prestito a un'altra fantasquadra: prima va chiuso il prestito."
    if tipo == "cessione":
        incasso = rimborso_estero(p, prima_asta)
        libera_giocatore(p, tid)
        muovi_cassa(tid, incasso, f"Cessione all'estero {p['name']} (+{incasso}M)")
        msg = f"{p['name']} ceduto all'estero: incassati {incasso} M."
    elif tipo == "prestito_chiudo":
        incasso = quotazione(p)
        libera_giocatore(p, tid)
        muovi_cassa(tid, incasso, f"Prestito reale {p['name']}, contratto chiuso (+{incasso}M)")
        msg = f"Contratto di {p['name']} chiuso: incassati {incasso} M (quotazione attuale)."
    else:
        q("players").update({"is_abroad": True}).eq("id", p["id"]).execute()
        msg = f"{p['name']} resta in rosa mentre è via: contano solo gli anni di contratto, non lo stipendio (D10 b)."
    ricalcola_anni(tid)
    log_attivita(f"Uscita dalla Serie A ({tipo}) di {p['name']} – {team_name(tid)}")
    return True, msg


def valori_scambio(tr):
    off = [PLAYER[int(i)] for i in str(tr.get("offered_player_ids") or "").split(",") if i.strip() and int(i) in PLAYER]
    req = [PLAYER[int(i)] for i in str(tr.get("requested_player_ids") or "").split(",") if i.strip() and int(i) in PLAYER]
    cong = to_int(tr.get("cash_adjustment"))
    v_sender = sum(quotazione(p) for p in off) + max(cong, 0)
    v_receiver = sum(quotazione(p) for p in req) + max(-cong, 0)
    return off, req, cong, v_sender, v_receiver


def controlla_scambio(tr):
    """Controlli prima di eseguire uno scambio. Restituisce un messaggio di errore oppure None."""
    s_id, r_id = tr["sender_team_id"], tr["receiver_team_id"]
    off, req, cong, v_s, v_r = valori_scambio(tr)
    for p in off:
        if p.get("team_id") != s_id or active_loan(p["id"]) or pending_loan(p["id"]) or is_u21(p):
            return f"{p['name']} non è più disponibile nella rosa di {team_name(s_id)}."
    for p in req:
        if p.get("team_id") != r_id or active_loan(p["id"]) or pending_loan(p["id"]) or is_u21(p):
            return f"{p['name']} non è più disponibile nella rosa di {team_name(r_id)}."
    anni_off = sum(anni(p) + anni_futuri(p) for p in off)
    anni_req = sum(anni(p) + anni_futuri(p) for p in req)
    if anni_monte(s_id) - anni_off + anni_req > rules["max_contract_years"]:
        return f"{team_name(s_id)} supererebbe il monte contratti di {rules['max_contract_years']} anni (D2)."
    if anni_monte(r_id) - anni_req + anni_off > rules["max_contract_years"]:
        return f"{team_name(r_id)} supererebbe il monte contratti di {rules['max_contract_years']} anni (D2)."
    sal_off = sum(stipendio(p) for p in off)
    sal_req = sum(stipendio(p) for p in req)
    if bloccata_mercato(s_id) and sal_req > sal_off:
        return f"{team_name(s_id)} ha la cassa negativa: non può aumentare gli stipendi (D19)."
    if bloccata_mercato(r_id) and sal_off > sal_req:
        return f"{team_name(r_id)} ha la cassa negativa: non può aumentare gli stipendi (D19)."
    if cong > 0 and cassa(s_id) < cong:
        return f"{team_name(s_id)} non ha {cong} M per il conguaglio."
    if cong < 0 and cassa(r_id) < -cong:
        return f"{team_name(r_id)} non ha {-cong} M per il conguaglio."
    for p in req:
        if riacquisto_bloccato(s_id, p["name"]):
            return f"{team_name(s_id)} ha ceduto {p['name']} meno di 12 mesi fa (sez. 6, D8)."
    for p in off:
        if riacquisto_bloccato(r_id, p["name"]):
            return f"{team_name(r_id)} ha ceduto {p['name']} meno di 12 mesi fa (sez. 6, D8)."
    return None


def esegui_scambio(tr, fondo_perduto=None):
    s_id, r_id = tr["sender_team_id"], tr["receiver_team_id"]
    off, req, cong, v_s, v_r = valori_scambio(tr)
    for p in off:
        q("players").update({"team_id": r_id}).eq("id", p["id"]).execute()
        registra_uscita(p, s_id)
    for p in req:
        q("players").update({"team_id": s_id}).eq("id", p["id"]).execute()
        registra_uscita(p, r_id)
    if cong > 0:
        muovi_cassa(s_id, -cong, f"Conguaglio scambio a {team_name(r_id)} (-{cong}M)")
        muovi_cassa(r_id, cong, f"Conguaglio scambio da {team_name(s_id)} (+{cong}M)")
    elif cong < 0:
        muovi_cassa(r_id, cong, f"Conguaglio scambio a {team_name(s_id)} ({cong}M)")
        muovi_cassa(s_id, -cong, f"Conguaglio scambio da {team_name(r_id)} (+{-cong}M)")
    if fondo_perduto:
        tid, importo = fondo_perduto
        if importo > 0:
            muovi_cassa(tid, -importo, f"Scambio approvato in parità: fondo perduto (-{importo}M)")
    q("trades").update({"status": "Accettato"}).eq("id", tr["id"]).execute()
    ricalcola_anni(s_id)
    ricalcola_anni(r_id)
    nomi = ", ".join(p["name"] for p in off) or "—"
    nomi2 = ", ".join(p["name"] for p in req) or "—"
    log_attivita(f"Scambio eseguito: {team_name(s_id)} dà {nomi}, {team_name(r_id)} dà {nomi2}, conguaglio {cong}")


def stagioni_prestito_possibili(p):
    """D12: il prestito finisce a un 30 giugno, mai oltre il contratto."""
    ultimo = ANNO + max(1, anni(p) + anni_futuri(p)) - 1
    return [nome_stagione(a) for a in range(ANNO, ultimo + 1)]


# =====================================================================
# ACCESSO
# =====================================================================
for k, v in {"authenticated": False, "username": "", "is_admin": False, "team_id": None,
             "show_login": False, "mostra_cocco": False}.items():
    if k not in st.session_state:
        st.session_state[k] = v

IS_ADMIN = st.session_state.is_admin
LOGGED = st.session_state.authenticated
MY_TEAM = st.session_state.team_id if LOGGED else None

with st.sidebar:
    st.markdown(f"📅 Stagione **{active_season}**")
    if LOGGED:
        st.markdown(f"👤 **{team_name(MY_TEAM)}**" + (" · 🛠️ Admin" if IS_ADMIN else ""))
        if st.button("Esci 🚪"):
            for k in ["authenticated", "is_admin"]:
                st.session_state[k] = False
            st.session_state.team_id = None
            st.session_state.username = ""
            st.rerun()
    else:
        st.write("👁️ Stai guardando come visitatore.")
        if st.button("🔑 Entra come allenatore"):
            st.session_state.show_login = True
            st.rerun()

if not LOGGED and st.session_state.show_login:
    st.title("🔐 Accesso")
    tab_login, tab_register = st.tabs(["🔑 Accedi", "📝 Crea la tua squadra"])

    with tab_login:
        with st.form("login_form"):
            u_input = st.text_input("Username")
            p_input = st.text_input("Password", type="password")
            a_input = st.text_input("Password admin (solo per l'admin)", type="password")
            if st.form_submit_button("Accedi 🚀", width="stretch"):
                admin_pwd = st.secrets.get("ADMIN_PASSWORD", None)   # dai Secrets, mai nel codice
                match = next((t for t in teams if t.get("username") == u_input and t.get("password") == p_input), None)
                if match:
                    st.session_state.authenticated = True
                    st.session_state.username = u_input
                    st.session_state.team_id = match["id"]
                    st.session_state.show_login = False
                    st.session_state.is_admin = bool(admin_pwd and a_input == admin_pwd)
                    st.rerun()
                else:
                    st.error("Username o password sbagliati.")
        if st.button("Password dimenticata?"):
            st.session_state.mostra_cocco = True
        if st.session_state.mostra_cocco:
            st.info("SEI COCCO! (chiedi all'admin di reimpostarla)")
        if st.button("⬅️ Torna indietro"):
            st.session_state.show_login = False
            st.rerun()

    with tab_register:
        st.write("Serve il **codice invito** della lega: chiedilo all'admin.")
        with st.form("register_team_form"):
            reg_team_name = st.text_input("Nome della squadra")
            reg_stadium = st.text_input("Nome dello stadio", value="Stadio Comunale")
            reg_user = st.text_input("Scegli uno username")
            reg_pass = st.text_input("Scegli una password", type="password")
            reg_invite = st.text_input("Codice invito", type="password")
            if st.form_submit_button("Crea squadra ✍️", width="stretch"):
                invite = st.secrets.get("INVITE_CODE", None)
                if not invite or reg_invite != invite:
                    st.error("Codice invito non valido.")
                elif not reg_team_name or not reg_user or not reg_pass:
                    st.error("Compila tutti i campi.")
                elif any(t.get("username") == reg_user for t in teams):
                    st.error("Username già usato: scegline un altro.")
                else:
                    q("teams").insert({"name": reg_team_name, "stadium_name": reg_stadium, "username": reg_user,
                                       "password": reg_pass, "balance": 500,
                                       "u21_balance": setting("budget_u21_annuo"),
                                       "total_contract_years": 0, "stadium_level": "Nessuno", "ranking": 0}).execute()
                    log_attivita(f"Nuova squadra registrata: {reg_team_name}")
                    st.success("Squadra creata! Ora vai su **Accedi**.")
    st.stop()


def msg(ok_text):
    ok, text = ok_text
    (st.success if ok else st.error)(text)
    if ok:
        st.session_state["_flash"] = text
        st.rerun()


if st.session_state.get("_flash"):
    st.toast(st.session_state.pop("_flash"), icon="✅")


# =====================================================================
# CALCOLI DI STAGIONE (usati da Home e dal calendario economico admin)
# =====================================================================
def rata_stipendi(tid, prima_rata):
    """D4/D5: ogni rata è il 50% per eccesso, giocatore per giocatore. Chi è comprato d'inverno salta la 1ª."""
    tot = 0
    for p, quota in quote_stipendio(tid):
        if prima_rata and is_invernale(p):
            continue
        tot += meta_per_eccesso(quota)
    return tot


def luxury_squadra(tid):
    ecc = monte_ingaggi(tid) - rules["salary_cap"]
    return luxury_tax(int(math.ceil(ecc - 1e-9))) if ecc > 0 else 0


def manutenzione(tid):
    return stadio_val(TEAM[tid].get("stadium_level"), "manut")


def stima_30_giugno(tid):
    c = to_int(TEAM[tid].get("balance"))
    for key in ["tranche_ott", "tranche_gen", "tranche_apr"]:
        if not evento_fatto(key):
            c += rules["tranche_value"]
    if not evento_fatto("chiusura_30giu"):
        if not evento_fatto("rata1_gen"):
            c -= rata_stipendi(tid, True)
        c += rules["tranche_value"] - rata_stipendi(tid, False) - manutenzione(tid) - luxury_squadra(tid)
    return c


def classifica():
    righe = {t["id"]: {"id": t["id"], "Squadra": t["name"], "Pt": 0, "G": 0, "V": 0, "N": 0, "P": 0,
                       "GF": 0, "GS": 0, "Fanta": 0.0} for t in teams}
    h2h = {}
    for m in matches:
        tid, opp = m.get("team_id"), m.get("opponent_team_id")
        if tid not in righe:
            continue
        gf, gs = calcola_gol(m.get("team_score")), calcola_gol(m.get("opponent_score"))
        r = righe[tid]
        r["G"] += 1
        r["GF"] += gf
        r["GS"] += gs
        r["Fanta"] += float(m.get("team_score") or 0)
        pts = 3 if gf > gs else (1 if gf == gs else 0)
        r["Pt"] += pts
        r["V" if pts == 3 else ("N" if pts == 1 else "P")] += 1
        d = h2h.setdefault((tid, opp), [0, 0])
        d[0] += pts
        d[1] += gf - gs
    for r in righe.values():
        r["Pen."] = penalita_punti(r["id"])
        r["Pt"] -= r["Pen."]
        r["DR"] = r["GF"] - r["GS"]
    # Criteri Serie A prima degli spareggi (sez. 10): punti, scontri diretti, differenza reti, gol fatti
    lista = list(righe.values())
    out = []
    for pt in sorted({r["Pt"] for r in lista}, reverse=True):
        gruppo = [r for r in lista if r["Pt"] == pt]
        ids = {r["id"] for r in gruppo}
        for r in gruppo:
            r["_h2h_pt"] = sum(h2h.get((r["id"], o), [0, 0])[0] for o in ids if o != r["id"])
            r["_h2h_dr"] = sum(h2h.get((r["id"], o), [0, 0])[1] for o in ids if o != r["id"])
        gruppo.sort(key=lambda r: (r["_h2h_pt"], r["_h2h_dr"], r["DR"], r["GF"], r["Fanta"]), reverse=True)
        out.extend(gruppo)
    return out


CLASSIFICA = classifica()
POSIZIONE = {r["id"]: i + 1 for i, r in enumerate(CLASSIFICA)}


def euro_promemoria():
    """D23: solo promemoria in euro (quote, multe formazione, penali ultime tre, premi)."""
    n = len(teams)
    quota = setting("quota_euro")
    resto = max(0, n - 1) * quota
    righe = []
    for i, r in enumerate(CLASSIFICA):
        pos = i + 1
        multe = sum(to_int(d.get("fine_amount")) for d in delays if d.get("team_id") == r["id"])
        penale = 10 if pos >= n - 1 and n >= 3 else (5 if pos == n - 2 and n >= 3 else 0)
        premio = resto * 0.7 if pos == 1 else (resto * 0.3 if pos == 2 else (quota if pos == 3 else 0))
        righe.append({"Pos": pos, "Squadra": r["Squadra"], "Quota €": quota, "Multe formazione €": multe,
                      "Penale piazzamento €": penale, "Premio €": round(premio, 2)})
    return pd.DataFrame(righe)


EVENTI = [
    ("tranche_ott", "1° ottobre: tranche +{t}"),
    ("tranche_gen", "1° gennaio: tranche +{t}"),
    ("rata1_gen", "31 gennaio: 1ª rata stipendi (50%)"),
    ("tranche_apr", "1° aprile: tranche +{t}"),
    ("chiusura_30giu", "30 giugno: tranche, 2ª rata stipendi, manutenzione stadio, luxury tax"),
    ("apertura_1lug", "1° luglio: ricavi stadio, paracaduti, ridistribuzione luxury, contratti, nuova stagione"),
]


def prossimo_evento():
    for key, testo in EVENTI:
        if not evento_fatto(key):
            return DATE_STAGIONE[key], testo.format(t=rules["tranche_value"])
    return None, None


# =====================================================================
# SCHEDE
# =====================================================================
st.title("⚽ FantaGestionale")

nomi_tab = ["🏠 Home", "📋 Squadre", "🤝 Mercato", "📚 Archivio"] + (["⚙️ Admin"] if IS_ADMIN else [])
tabs = st.tabs(nomi_tab)
tab_home, tab_squadre, tab_mercato, tab_archivio = tabs[:4]
tab_admin = tabs[4] if IS_ADMIN else None


def proposte_per(tid):
    scambi = [t for t in trades_all if t.get("receiver_team_id") == tid and t.get("status") == "In Attesa"]
    prestiti = [l for l in loans_all if l.get("borrower_team_id") == tid and loan_state(l) == "in attesa"]
    return scambi, prestiti


# ------------------------------- HOME --------------------------------
with tab_home:
    if LOGGED and MY_TEAM in TEAM:
        st.subheader(f"👋 {team_name(MY_TEAM)}")
        c1, c2, c3 = st.columns(3)
        c1.metric("Cassa", f"{to_int(TEAM[MY_TEAM].get('balance'))} M")
        c2.metric("Stipendi / tetto", f"{round(monte_ingaggi(MY_TEAM))} / {rules['salary_cap']}")
        c3.metric("Anni contratto", f"{anni_monte(MY_TEAM)} / {rules['max_contract_years']}")

        avvisi = []
        sc, pr = proposte_per(MY_TEAM)
        if sc or pr:
            n_prop = len(sc) + len(pr)
            avvisi.append(f"📨 Hai **{n_prop} {'proposta' if n_prop == 1 else 'proposte'}** da valutare → scheda **Mercato**.")
        da_rinnovare = [p for p in rosa_proprieta(MY_TEAM) if anni(p) == 1 and not anni_futuri(p)]
        if da_rinnovare:
            avvisi.append(f"⏳ **{len(da_rinnovare)} contratti** scadono il 30 giugno (rinnovo o svincolo automatico): "
                          + ", ".join(p["name"] for p in da_rinnovare[:6]) + ("…" if len(da_rinnovare) > 6 else ""))
        if bloccata_mercato(MY_TEAM):
            avvisi.append("🚫 Cassa negativa: sei **bloccato sul mercato** finché non rientri (D19).")
        lt = luxury_squadra(MY_TEAM)
        if lt:
            avvisi.append(f"💸 Sei sopra il tetto stipendi: luxury tax stimata **{lt} M** al 30 giugno.")
        stima = stima_30_giugno(MY_TEAM)
        if stima < 0:
            avvisi.append(f"⚠️ Al 30 giugno la cassa stimata è **{stima} M**: rischio svincoli forzati e -3 punti (sez. 5).")
        u21_pronti = [u for u in u21_rows if u.get("team_id") == MY_TEAM and to_int(u.get("presenze")) >= 6]
        if u21_pronti:
            avvisi.append("🎓 U21 promossi (6 presenze): dai loro un contratto entro il 30 giugno: "
                          + ", ".join(u["name"] for u in u21_pronti))
        for a in avvisi:
            st.markdown(f"- {a}")
        if not avvisi:
            st.success("Tutto in ordine 👍")
        st.divider()

    data_ev, testo_ev = prossimo_evento()
    if data_ev:
        st.info(f"📅 Prossima scadenza economica: **{data_ev.strftime('%d/%m/%Y')}** – {testo_ev}")

    st.subheader("🏆 Classifica")
    if CLASSIFICA:
        df = pd.DataFrame(CLASSIFICA)[["Squadra", "Pt", "G", "V", "N", "P", "GF", "GS", "DR", "Fanta", "Pen."]]
        df["Fanta"] = df["Fanta"].round(1)
        df.index = range(1, len(df) + 1)
        st.dataframe(df, width="stretch")
    else:
        st.info("Nessuna squadra.")

    with st.expander("💰 Conti di tutte le squadre"):
        righe = []
        for t in teams:
            tid = t["id"]
            righe.append({"Squadra": t["name"], "Cassa": to_int(t.get("balance")),
                          "Stima 30/6": stima_30_giugno(tid),
                          "Stipendi": round(monte_ingaggi(tid)),
                          "Luxury": luxury_squadra(tid),
                          "Anni": f"{anni_monte(tid)}/{rules['max_contract_years']}",
                          "Stadio": t.get("stadium_level") or "—",
                          "Budget U21": to_int(t.get("u21_balance"))})
        if righe:
            st.dataframe(pd.DataFrame(righe), width="stretch", hide_index=True)
        st.caption(f"Tetto stipendi {rules['salary_cap']} M. \"Stima 30/6\" = cassa di oggi + tranche ancora da "
                   "ricevere − rate stipendi − manutenzione stadio − luxury tax (senza nuovi acquisti).")

        virtuose = [r["id"] for r in reversed(CLASSIFICA) if luxury_squadra(r["id"]) == 0]
        tot_lux = sum(luxury_squadra(t["id"]) for t in teams)
        if tot_lux:
            st.markdown(f"**Luxury tax stimata: {tot_lux} M**, ridistribuita il 1° luglio così (D17):")
            rid = ridistribuisci_luxury(tot_lux, virtuose)
            st.dataframe(pd.DataFrame([{"Squadra": team_name(k), "Riceve": v} for k, v in rid.items()]),
                         width="stretch", hide_index=True)

    with st.expander("📈 Crediti in circolazione (inflazione)"):
        somma = sum(to_int(t.get("balance")) for t in teams)
        st.metric("Somma delle casse di tutte le squadre", f"{somma} M")
        storico = safe_select("financial_history")
        if storico:
            dfh = pd.DataFrame(storico)
            dfh = dfh.sort_values("timestamp") if "timestamp" in dfh.columns else dfh
            ultimi = dfh.groupby(["season", "team_id"]).tail(1).groupby("season")["balance_snapshot"].sum()
            if len(ultimi) > 1:
                st.line_chart(ultimi)
            st.caption("Somma delle casse a fine di ogni stagione (D24). Se cresce di anno in anno, i crediti si stanno gonfiando.")

    with st.expander("💶 Soldi veri: quote, multe e premi (promemoria)"):
        if teams:
            st.dataframe(euro_promemoria(), width="stretch", hide_index=True)
            st.caption("Solo promemoria (D23): l'app non registra i pagamenti. Montepremi = quote meno il rimborso al 3°, "
                       "diviso 70% / 30%. Multe e penali non sono sommate al montepremi.")

    with st.expander("⚽ Risultati"):
        giornate = sorted({to_int(m.get("matchday")) for m in matches}, reverse=True)
        if not giornate:
            st.info("Nessun risultato inserito in questa stagione.")
        else:
            g_sel = st.selectbox("Giornata", giornate, key="home_giornata")
            visti = set()
            for m in [m for m in matches if to_int(m.get("matchday")) == g_sel]:
                coppia = frozenset([m.get("team_id"), m.get("opponent_team_id")])
                if coppia in visti:
                    continue
                visti.add(coppia)
                st.write(f"**{team_name(m.get('team_id'))}** {calcola_gol(m.get('team_score'))} – "
                         f"{calcola_gol(m.get('opponent_score'))} **{team_name(m.get('opponent_team_id'))}** "
                         f"({float(m.get('team_score') or 0):g} – {float(m.get('opponent_score') or 0):g})")

    st.subheader("🕑 Ultimi movimenti")
    mov = sorted(safe_select("financial_history", season=active_season), key=lambda r: str(r.get("timestamp")), reverse=True)[:8]
    if mov:
        for r in mov:
            st.caption(f"{str(r.get('timestamp'))[:10]} · **{team_name(r.get('team_id'))}** · {r.get('event_label')}")
    else:
        st.caption("Nessun movimento in questa stagione.")


# ------------------------------ SQUADRE -------------------------------
def tabella_rosa(tid):
    righe = []
    vista = [p for p in players if p.get("team_id") == tid and not is_u21(p)]
    vista += [p for p in players if not is_u21(p) and p.get("team_id") != tid and owner_of(p) == tid]
    ordine = {"POR": 0, "P": 0, "DS": 1, "DC": 1, "DD": 1, "B": 1, "E": 2, "M": 2, "C": 2, "W": 3, "T": 3, "A": 4, "PC": 4}
    for p in vista:
        ruoli = str(p.get("roles") or "").replace(";", "/").replace(",", "/")
        primo = ruoli.split("/")[0].strip().upper() if ruoli else ""
        note = []
        l = active_loan(p["id"])
        if l and l["owner_team_id"] == tid:
            note.append(f"in prestito a {team_name(l['borrower_team_id'])} ({to_int(l.get('salary_percentage_borrower'))}% stip.) fino al 30/6 {loan_end(l)[-4:]}")
        elif l:
            note.append(f"in prestito da {team_name(l['owner_team_id'])} (paghi {to_int(l.get('salary_percentage_borrower'))}%)")
        if is_abroad(p):
            note.append("fuori dalla Serie A: conta solo negli anni")
        if is_invernale(p):
            note.append("preso d'inverno")
        rinnovo = (f"{anni_futuri(p)} {'anno' if anni_futuri(p) == 1 else 'anni'} a {to_int(p.get('future_salary'))} M"
                   if anni_futuri(p) else "")
        righe.append({"_o": ordine.get(primo, 9), "Ruolo": ruoli, "Giocatore": p.get("name"),
                      "Squadra": p.get("serie_a_team") or "", "Stip.": stipendio(p), "Quot.": quotazione(p),
                      "Var.": quotazione(p) - stipendio(p), "Anni": anni(p), "Rinnovo": rinnovo,
                      "Note": "; ".join(note)})
    if not righe:
        return pd.DataFrame()
    df = pd.DataFrame(righe).sort_values(["_o", "Giocatore"]).drop(columns="_o")
    df = df[["Giocatore", "Ruolo", "Stip.", "Anni", "Quot.", "Var.", "Rinnovo", "Squadra", "Note"]]
    return df


with tab_squadre:
    if not teams:
        st.info("Nessuna squadra registrata.")
    else:
        ids = [t["id"] for t in teams]
        default = ids.index(MY_TEAM) if MY_TEAM in ids else 0
        sel = st.selectbox("Squadra", ids, index=default, format_func=team_name, key="sq_sel")
        T = TEAM[sel]
        puo_gestire = IS_ADMIN or (LOGGED and sel == MY_TEAM)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Cassa", f"{to_int(T.get('balance'))} M")
        c2.metric("Stipendi", f"{round(monte_ingaggi(sel))} / {rules['salary_cap']}")
        c3.metric("Anni", f"{anni_monte(sel)} / {rules['max_contract_years']}")
        c4.metric("Stadio", T.get("stadium_level") or "—")
        info = [f"🏟️ {T.get('stadium_name')}" if T.get("stadium_name") else "", STADI_INFO.get(T.get("stadium_level"), ""),
                f"{POSIZIONE.get(sel, '—')}° in classifica"]
        st.caption(" · ".join(i for i in info if i))

        df_rosa = tabella_rosa(sel)
        if df_rosa.empty:
            st.info("Nessun giocatore in rosa.")
        else:
            n_por = sum(1 for r in df_rosa["Ruolo"] if str(r).upper().split("/")[0].strip() in ("POR", "P"))
            st.caption(f"{len(df_rosa)} giocatori · {n_por} portieri · minimo richiesto 3 portieri + 21 di movimento (sez. 1)")
            st.dataframe(df_rosa, width="stretch", hide_index=True,
                         column_config={"Var.": st.column_config.NumberColumn(format="%+d")})

        # ---- Azioni sul proprio giocatore ----
        if puo_gestire:
            st.markdown("#### ✋ Gestisci un giocatore")
            gestibili = sorted([p for p in rosa_proprieta(sel)], key=lambda p: p["name"])
            if not gestibili:
                st.caption("Nessun giocatore di proprietà.")
            else:
                pid = st.selectbox("Giocatore", [p["id"] for p in gestibili],
                                   format_func=lambda i: f"{PLAYER[i]['name']} · {stipendio(PLAYER[i])} M · {anni(PLAYER[i])} anni",
                                   key=f"az_player_{sel}")
                P = PLAYER[pid]
                in_prestito = bool(active_loan(pid) or pending_loan(pid))
                azioni = ["Rinnova", "Svincola", "Uscita dalla Serie A"] if not is_abroad(P) else ["Svincola", "Rientro in Serie A"]
                azione = st.radio("Cosa vuoi fare?", azioni, horizontal=True, key=f"az_tipo_{sel}")

                if in_prestito and azione != "Rinnova":
                    st.warning("Giocatore in prestito: non puoi svincolarlo né farlo uscire finché il prestito non finisce (sez. 6).")
                elif azione == "Rinnova":
                    if anni(P) != 1:
                        st.info(f"Si rinnova solo nell'ultimo anno di contratto: a {P['name']} restano {anni(P)} anni.")
                    elif anni_futuri(P):
                        st.info(f"Già rinnovato: {anni_futuri(P)} anni a {to_int(P.get('future_salary'))} M dal 1° luglio.")
                    else:
                        nuovo = max(1, quotazione(P))
                        n_anni = st.select_slider("Anni del nuovo contratto", options=list(range(1, setting("contratto_max_anni") + 1)), value=1, key=f"rin_y_{pid}")
                        st.write(f"Nuovo stipendio: **{nuovo} M** (quotazione attuale) dal 1° luglio · "
                                 f"Costo oggi: **{bonus_firma(nuovo)} M** di bonus alla firma · "
                                 f"Anni dopo il rinnovo: {anni_monte(sel) + n_anni}/{rules['max_contract_years']}")
                        if st.button("✍️ Firma il rinnovo", key=f"rin_btn_{pid}", width="stretch"):
                            msg(op_rinnovo(P, n_anni))
                elif azione == "Svincola":
                    s, a = stipendio(P), anni(P)
                    fs, fa = to_int(P.get("future_salary")), anni_futuri(P)
                    dovuti = s * a + fs * fa
                    pen = penale_svincolo(s, a) + (penale_svincolo(fs, fa) if fa else 0)
                    st.write(f"Costo: **{dovuti + pen} M** = stipendi residui {dovuti} + penale {pen} (D7). "
                             f"Per 12 mesi non potrai riprenderlo (D8).")
                    ok = st.checkbox(f"Confermo lo svincolo di {P['name']}", key=f"sv_ok_{pid}")
                    if st.button("❌ Svincola", key=f"sv_btn_{pid}", disabled=not ok, width="stretch"):
                        msg(op_svincolo(P))
                elif azione == "Uscita dalla Serie A":
                    tipo = st.radio("Cosa è successo nella realtà?", ["cessione", "prestito_chiudo", "prestito_tengo"],
                                    format_func={"cessione": "Ceduto all'estero (definitivo)",
                                                 "prestito_chiudo": "In prestito fuori dalla Serie A: chiudo il contratto",
                                                 "prestito_tengo": "In prestito fuori dalla Serie A: lo tengo"}.get,
                                    key=f"es_tipo_{pid}")
                    if tipo == "cessione":
                        prima = st.checkbox("Comprato alla prima asta (09/09/2025): rimborso × 0,5", key=f"es_pa_{pid}")
                        st.write(f"Incasso: **{rimborso_estero(P, prima)} M** = prezzo d'acquisto "
                                 f"{to_int(P.get('purchase_price')) or stipendio(P)} × quotazione {quotazione(P)} / "
                                 f"stipendio {stipendio(P) or 1}" + (" × 0,5" if prima else "") + " (D9)")
                    elif tipo == "prestito_chiudo":
                        prima = False
                        st.write(f"Incasso: **{quotazione(P)} M** (quotazione attuale, D10 a)")
                    else:
                        prima = False
                        st.write("Resta in rosa: conta negli anni di contratto, ma lo stipendio non si paga (D10 b).")
                    ok = st.checkbox("Confermo", key=f"es_ok_{pid}")
                    if st.button("✈️ Registra", key=f"es_btn_{pid}", disabled=not ok, width="stretch"):
                        msg(op_uscita_serie_a(P, tipo, prima))
                elif azione == "Rientro in Serie A":
                    st.write("Il giocatore torna in Serie A: lo stipendio torna a contare.")
                    if st.button("🇮🇹 Registra il rientro", key=f"rientro_{pid}", width="stretch"):
                        q("players").update({"is_abroad": False}).eq("id", pid).execute()
                        log_attivita(f"Rientro in Serie A di {P['name']}")
                        msg((True, f"{P['name']} è rientrato."))

        # ---- Under 21 ----
        with st.expander(f"👶 Under 21 · budget {to_int(T.get('u21_balance'))} M"):
            giovani = [u for u in u21_rows if u.get("team_id") == sel]
            if giovani:
                st.dataframe(pd.DataFrame([{"Giocatore": u["name"], "Ruolo": u.get("roles") or "",
                                            "Squadra": u.get("serie_a_team") or "",
                                            "Costo U21": to_int(u.get("budget_used")),
                                            "Presenze": f"{to_int(u.get('presenze'))}/6",
                                            "Stato": "🎓 da contrattualizzare entro 30/6" if to_int(u.get("presenze")) >= 6 else ""}
                                           for u in giovani]), width="stretch", hide_index=True)
            else:
                st.caption("Nessun Under 21.")
            st.caption("Gli U21 non pesano sugli stipendi. Alla 6ª presenza in formazione passano in prima squadra: "
                       "contratto entro il 30 giugno o vengono svincolati a 0 (sez. 3, D21). Budget +30 ogni stagione (D20). "
                       "Ingaggi e promozioni li registra l'admin.")


# ------------------------------ MERCATO -------------------------------
def descrivi_scambio(tr):
    off, req, cong, v_s, v_r = valori_scambio(tr)
    a = ", ".join(f"{p['name']} ({quotazione(p)})" for p in off) or "nessun giocatore"
    b = ", ".join(f"{p['name']} ({quotazione(p)})" for p in req) or "nessun giocatore"
    soldi = ""
    if cong > 0:
        soldi = f" + {cong} M da {team_name(tr['sender_team_id'])}"
    elif cong < 0:
        soldi = f" + {-cong} M da {team_name(tr['receiver_team_id'])}"
    return (f"**{team_name(tr['sender_team_id'])}** dà {a} · **{team_name(tr['receiver_team_id'])}** dà {b}{soldi} "
            f"· differenza di valore {abs(v_s - v_r)}")


def accetta_scambio(tr):
    if not finestra_scambi_aperta() and not IS_ADMIN:
        return False, "Il mercato tra squadre è aperto dal 1° settembre al 1° marzo (sez. 6)."
    err = controlla_scambio(tr)
    if err:
        return False, err
    _, _, _, v_s, v_r = valori_scambio(tr)
    if abs(v_s - v_r) > setting("scambio_tolleranza"):
        q("trades").update({"status": "In Votazione"}).eq("id", tr["id"]).execute()
        log_attivita(f"Scambio {tr['id']} accettato, va in votazione (differenza {abs(v_s - v_r)})")
        return True, ("Accettato. La differenza supera i 10 crediti: ora votano gli altri partecipanti nel gruppo "
                      "e l'admin inserisce l'esito (sez. 6, D13).")
    esegui_scambio(tr)
    return True, "Scambio eseguito! Giocatori e crediti sono già stati spostati."


def accetta_prestito(l):
    if not finestra_scambi_aperta() and not IS_ADMIN:
        return False, "Il mercato tra squadre è aperto dal 1° settembre al 1° marzo (sez. 6)."
    p = PLAYER.get(l["player_id"])
    if not p or p.get("team_id") != l["owner_team_id"]:
        return False, "Il giocatore non è più disponibile."
    if bloccata_mercato(l["borrower_team_id"]) and to_int(l.get("salary_percentage_borrower")) > 0:
        return False, "Cassa negativa: non puoi prendere giocatori che aumentano gli stipendi (D19)."
    if riacquisto_bloccato(l["borrower_team_id"], p["name"]):
        return False, f"Hai ceduto {p['name']} meno di 12 mesi fa (D8)."
    q("players").update({"team_id": l["borrower_team_id"]}).eq("id", p["id"]).execute()
    log_attivita(f"Prestito attivo: {p['name']} da {team_name(l['owner_team_id'])} a {team_name(l['borrower_team_id'])}")
    return True, f"{p['name']} è in prestito fino al 30 giugno {loan_end(l)[-4:]}."


def chiudi_prestito(l, stato):
    q("loans").update({"season": f"{loan_end(l)} | {stato}"}).eq("id", l["id"]).execute()


with tab_mercato:
    aperto = finestra_scambi_aperta()
    st.caption(("🟢 Mercato tra squadre aperto" if aperto else "🔴 Mercato tra squadre chiuso") +
               f" (dal 1/9 al 1/3). Uno scambio è valido da solo se la differenza di valore è al massimo "
               f"{setting('scambio_tolleranza')} crediti; oltre, votano gli altri.")

    if LOGGED and MY_TEAM in TEAM:
        sc, pr = proposte_per(MY_TEAM)
        st.subheader(f"📨 Da valutare ({len(sc) + len(pr)})")
        if not sc and not pr:
            st.caption("Nessuna proposta in attesa.")
        for tr in sc:
            with st.container(border=True):
                st.markdown("🔄 " + descrivi_scambio(tr))
                c1, c2 = st.columns(2)
                if c1.button("✅ Accetta", key=f"acc_tr_{tr['id']}", width="stretch"):
                    msg(accetta_scambio(tr))
                if c2.button("❌ Rifiuta", key=f"rif_tr_{tr['id']}", width="stretch"):
                    q("trades").update({"status": "Rifiutato"}).eq("id", tr["id"]).execute()
                    log_attivita(f"Scambio {tr['id']} rifiutato")
                    msg((True, "Proposta rifiutata."))
        for l in pr:
            p = PLAYER.get(l["player_id"], {"name": "?"})
            with st.container(border=True):
                pct = to_int(l.get("salary_percentage_borrower"))
                st.markdown(f"📋 **{team_name(l['owner_team_id'])}** ti presta **{p['name']}** fino al 30/6/{loan_end(l)[-4:]}: "
                            f"paghi il {pct}% dello stipendio ({round(stipendio(p) * pct / 100)} M l'anno).")
                c1, c2 = st.columns(2)
                if c1.button("✅ Accetta", key=f"acc_l_{l['id']}", width="stretch"):
                    msg(accetta_prestito(l))
                if c2.button("❌ Rifiuta", key=f"rif_l_{l['id']}", width="stretch"):
                    chiudi_prestito(l, "rifiutato")
                    msg((True, "Prestito rifiutato."))

        st.subheader("➕ Nuova proposta")
        if not aperto and not IS_ADMIN:
            st.info("Il mercato è chiuso: riapre il 1° settembre.")
        else:
            altri = [t["id"] for t in teams if t["id"] != MY_TEAM]
            tipo = st.radio("Tipo", ["Scambio / cessione", "Prestito"], horizontal=True, key="np_tipo")
            if not altri:
                st.caption("Non ci sono altre squadre.")
            elif tipo == "Scambio / cessione":
                dest = st.selectbox("Con chi?", altri, format_func=team_name, key="np_dest")
                miei = [p for p in players if p.get("team_id") == MY_TEAM and not is_u21(p)
                        and not active_loan(p["id"]) and not pending_loan(p["id"])]
                loro = [p for p in players if p.get("team_id") == dest and not is_u21(p)
                        and not active_loan(p["id"]) and not pending_loan(p["id"])]
                fmt = lambda i: f"{PLAYER[i]['name']} · quot. {quotazione(PLAYER[i])} · {anni(PLAYER[i])} anni"
                off = st.multiselect("Dai", [p["id"] for p in miei], format_func=fmt, key="np_off", placeholder="Scegli i tuoi giocatori")
                req = st.multiselect("Chiedi", [p["id"] for p in loro], format_func=fmt, key="np_req", placeholder="Scegli i loro giocatori")
                cong = st.number_input("Crediti: positivo se li dai tu, negativo se li ricevi", value=0, step=1, key="np_cong")
                bozza = {"sender_team_id": MY_TEAM, "receiver_team_id": dest, "offered_player_ids": ",".join(map(str, off)),
                         "requested_player_ids": ",".join(map(str, req)), "cash_adjustment": int(cong)}
                _, _, _, v_s, v_r = valori_scambio(bozza)
                diff = abs(v_s - v_r)
                if off or req:
                    if diff <= setting("scambio_tolleranza"):
                        st.success(f"Differenza di valore {diff}: valido senza votazione.")
                    else:
                        st.warning(f"Differenza di valore {diff}: dopo l'accettazione serve il voto degli altri partecipanti.")
                if st.button("📤 Invia proposta", key="np_send", width="stretch"):
                    if not off and not req:
                        st.error("Scegli almeno un giocatore.")
                    else:
                        err = controlla_scambio({**bozza, "id": 0})
                        if err:
                            st.error(err)
                        else:
                            q("trades").insert({**bozza, "status": "In Attesa", "season": active_season}).execute()
                            log_attivita(f"Proposta di scambio a {team_name(dest)}")
                            msg((True, "Proposta inviata."))
            else:
                prestabili = [p for p in players if p.get("team_id") == MY_TEAM and not is_u21(p)
                              and not active_loan(p["id"]) and not pending_loan(p["id"]) and not is_abroad(p)]
                if not prestabili:
                    st.caption("Nessun giocatore prestabile.")
                else:
                    pid = st.selectbox("Giocatore", [p["id"] for p in prestabili],
                                       format_func=lambda i: f"{PLAYER[i]['name']} · {stipendio(PLAYER[i])} M", key="np_lp")
                    dest = st.selectbox("A chi?", altri, format_func=team_name, key="np_ld")
                    fine = st.selectbox("Fino al 30 giugno della stagione", stagioni_prestito_possibili(PLAYER[pid]), key="np_lf")
                    pct = st.slider("Quanta parte dello stipendio paga chi lo riceve (%)", 0, 100, 100, 10, key="np_lpct")
                    st.caption("Stipendio e tetto stipendi si dividono in proporzione; gli anni di contratto restano a te (D11). "
                               "Il prestito non si può annullare da soli e il giocatore non si può svincolare (sez. 6).")
                    if st.button("📤 Proponi il prestito", key="np_lsend", width="stretch"):
                        q("loans").insert({"player_id": pid, "owner_team_id": MY_TEAM, "borrower_team_id": dest,
                                           "salary_percentage_borrower": int(pct), "season": fine}).execute()
                        log_attivita(f"Proposta di prestito di {PLAYER[pid]['name']} a {team_name(dest)}")
                        msg((True, "Proposta di prestito inviata."))

        miei_inviati = [t for t in trades_all if t.get("sender_team_id") == MY_TEAM and t.get("status") == "In Attesa"]
        miei_prestiti = [l for l in loans_all if l.get("owner_team_id") == MY_TEAM and loan_state(l) == "in attesa"]
        if miei_inviati or miei_prestiti:
            st.subheader("📤 Le tue proposte in attesa")
            for tr in miei_inviati:
                c1, c2 = st.columns([4, 1])
                c1.markdown("🔄 " + descrivi_scambio(tr))
                if c2.button("Ritira", key=f"rit_tr_{tr['id']}"):
                    q("trades").update({"status": "Ritirato"}).eq("id", tr["id"]).execute()
                    msg((True, "Proposta ritirata."))
            for l in miei_prestiti:
                c1, c2 = st.columns([4, 1])
                c1.markdown(f"📋 Prestito di **{PLAYER.get(l['player_id'], {}).get('name', '?')}** a {team_name(l['borrower_team_id'])}")
                if c2.button("Ritira", key=f"rit_l_{l['id']}"):
                    chiudi_prestito(l, "ritirato")
                    msg((True, "Proposta ritirata."))

    st.subheader("🔎 Giocatori liberi")
    liberi = [p for p in players if not p.get("team_id") and not p.get("is_out_of_list")]
    c1, c2 = st.columns(2)
    cerca = c1.text_input("Cerca nome o squadra", key="lib_cerca")
    ruolo = c2.text_input("Ruolo (es. DC, A)", key="lib_ruolo")
    righe = [{"Giocatore": p["name"], "Ruolo": p.get("roles") or "", "Squadra": p.get("serie_a_team") or "",
              "Quot.": quotazione(p)} for p in liberi
             if (not cerca or cerca.lower() in (p["name"] + " " + str(p.get("serie_a_team") or "")).lower())
             and (not ruolo or ruolo.upper() in str(p.get("roles") or "").upper())]
    if righe:
        st.dataframe(pd.DataFrame(righe).sort_values("Quot.", ascending=False), width="stretch", hide_index=True, height=300)
    else:
        st.caption("Nessun giocatore trovato.")
    st.caption("Gli acquisti dal listone (aste) li registra l'admin.")

    with st.expander("📜 Storico scambi e prestiti"):
        for tr in sorted(trades_all, key=lambda t: t["id"], reverse=True)[:40]:
            st.markdown(f"- {tr.get('status')} · " + descrivi_scambio(tr))
        for l in sorted(loans_all, key=lambda l: l["id"], reverse=True)[:40]:
            st.markdown(f"- Prestito {loan_state(l)} · **{PLAYER.get(l['player_id'], {}).get('name', '?')}** da "
                        f"{team_name(l['owner_team_id'])} a {team_name(l['borrower_team_id'])} "
                        f"({to_int(l.get('salary_percentage_borrower'))}%) fino al 30/6/{loan_end(l)[-4:]}")


# ------------------------------ ARCHIVIO ------------------------------
REGOLAMENTO_MD = """
**Attenzione alla scadenza dei contratti al 30 giugno.**

**1. Budget iniziale e rosa.** Alla prima stagione 500 milioni solo per l'asta iniziale (giocatori + stadio); quello che avanza
viene azzerato. Rosa minima: 3 portieri e 21 giocatori di movimento, nessun massimo. Modalità Mantra.

**2. Fondi annuali.** 480 milioni a stagione in 4 tranche da 120: 1° ottobre, 1° gennaio, 1° aprile, 30 giugno.
La cassa è cumulabile e senza limiti.

**3. Under 21.** Budget di 30 milioni a stagione. Chi è preso all'asta principale non può andare nella rosa U21.
L'asta U21 si fa subito dopo l'asta principale. Gli U21 non pesano sul monte stipendi. Dopo più di 5 presenze
(alla 6ª) l'U21 passa in prima squadra: contratto entro il 30 giugno, altrimenti svincolato a 0.
A 22 anni passa in prima squadra ed entra a libro paga al 30 giugno, con le normali regole; senza contratto entro il 30 giugno è svincolato a 0.

**4. Salary cap e luxury tax.** Tetto stipendi 380. Si può superare pagando la luxury tax: il 50% dell'eccedenza
per eccesso, minimo 10. Si riscuote entro il 30 giugno e si ridistribuisce interamente il 1° luglio tra chi ha
rispettato il tetto, privilegiando le ultime in classifica, con al massimo 1 credito di differenza tra due squadre vicine.
Vale anche con il bilancio negativo.

**5. Bilancio negativo.** Se al 30 giugno la cassa non basta per gli stipendi, viene svincolato il giocatore con la
quotazione più alta; la squadra incassa il 50% del prezzo d'acquisto diviso per gli anni di contratto (per eccesso; per un
giocatore arrivato con uno scambio vale il prezzo pagato dalla prima squadra). Si ripete finché gli stipendi rimasti si
possono pagare. In più, 3 punti di penalizzazione nella stagione successiva.

**6. Trasferimenti e scambi.** Ammesse cessioni, prestiti, scambi, clausole, obblighi di riscatto, rateizzazioni e bonus.
Uno scambio è valido da solo se la differenza tra i valori attuali dei giocatori (conguagli compresi) non supera 10 crediti;
altrimenti serve la maggioranza dei partecipanti non coinvolti; in parità la squadra che riceve più valore paga la differenza a
fondo perduto. Vietato usare denaro reale: esclusione dal mercato e dagli introiti per una stagione e -20 punti.
Prestiti: diritto di riscatto escluso; stipendio divisibile; durata minima fino a fine stagione; non annullabili da soli;
giocatore in prestito non svincolabile. Non si può riacquistare un giocatore ceduto nei 12 mesi precedenti.
Finestra scambi: dal 1° settembre al 1° marzo.

**7. Contratti e stipendi.** Durata massima 3 anni, tutti con riferimento al 1° luglio (un contratto di 1 anno firmato a
gennaio scade il 30 giugno). Chi è comprato d'inverno pesa per intero sul tetto ma per metà sulla cassa (per eccesso).
Stipendio = quotazione Mantra alla firma, fisso per tutto il contratto. Bonus alla firma (anche nei rinnovi) = 10% dello
stipendio, all'intero più vicino, 0,5 per difetto, minimo 1 (esclusa la prima asta del 09/09/2025). Si rinnova solo
nell'ultimo anno; il nuovo contratto parte dal 1° luglio con la quotazione al momento del rinnovo. Monte contratti: massimo 55 anni.

**8. Svincolo e cessioni.** Svincolo volontario: si pagano gli stipendi promessi per gli anni di contratto.
Cessione all'estero: rimborso = costo d'acquisto × quotazione attuale / quotazione all'acquisto (× 0,5 per la prima asta).
Prestito nella realtà: crediti in base alla quotazione attuale; con riscatto, alla cessione definitiva si applica la formula dell'estero.

**9. Stadi.** Grande: 75.000 posti, costo 100, manutenzione 20, ricavi 35, +1,5 in casa · Medio: 35.000, 50, 12, 22, +1 ·
Piccolo: 15.000, 20, 6, 12, +0,5. Manutenzione entro il 30 giugno, ricavi il 1° luglio. Solo upgrade, pagando la
differenza, entro la prima asta della stagione. Senza manutenzione lo stadio scende di un livello la stagione dopo.

**10. Punteggi.** Classico Fantacalcio (+3 gol, +1 assist, -0,5 ammonizione, -1 espulsione, D-Factor tranne il portiere).
Primo gol a 66 punti, poi fasce da 4. Vittoria 3, pareggio 1, sconfitta 0. Bonus stadio solo in casa. Calendario dall'app
Fantagazzetta; partite rinviate recuperate entro la giornata dopo, altrimenti 6 politico. Classifica con i criteri della Serie A
prima degli spareggi.

**11. Quote e premi (euro).** Quota 20 €. Formazione non inserita: 1ª volta gratis, poi 1, 2, 3 € … (si usa quella della
giornata prima). Ultime tre: 6ª 5 €, 7ª 10 €, 8ª 10 €. Il 3° riprende la quota; il resto 70% al 1° e 30% al 2°.
Chi lascia trova un sostituto.

**12. Fine stagione.** Cassa e paracaduti si regolano il 1° luglio: ultima +15, penultima +10, terzultima +5.
Quota da pagare entro l'asta di riparazione, poi penalità di 1, 2, 3… punti per giornata. Contratto da assegnare entro la
giornata successiva all'acquisto. Casi non previsti: decidono gli altri partecipanti. Modifiche al regolamento: maggioranza 50% + 1.
"""

DECISIONI_MD = """
- **Monte contratti** = anni residui + anni del rinnovo, sempre ≤ 55 (blocco automatico).
- **Acquisto**: subito prezzo d'asta + bonus alla firma. **Stipendi in due rate** (31 gennaio e 30 giugno), ognuna metà per eccesso; chi è preso d'inverno paga solo quella di giugno.
- **Svincolo volontario**: subito stipendio × anni residui + penale del 10% dello stipendio per ogni anno residuo.
- **Blocco 12 mesi** per qualsiasi uscita.
- **Estero**: prezzo d'acquisto originale × quotazione attuale / stipendio dell'ultimo contratto (× 0,5 prima asta).
  Prestito nella realtà: o chiudi il contratto e incassi la quotazione attuale, o lo tieni (contano solo gli anni).
- **Prestiti tra squadre**: stipendio e tetto divisi in proporzione, anni al proprietario; durata fino al 30 giugno scelto.
- **Scambi oltre 10**: votazione nel gruppo, esito inserito dall'admin.
- **Luxury tax**: un solo controllo al 30 giugno. Ridistribuzione: 1 credito a testa a giri, l'avanzo alle più basse.
- **30 giugno**: tutto insieme; se la cassa va sotto zero scattano gli svincoli forzati. Cassa negativa = mercato bloccato.
- **U21**: +30 a stagione cumulabili; presenza = inserito in formazione.
- **Risultati** da Leghe Fantacalcio; i soldi veri sono solo un promemoria.
- **Rinnovo**: lo fa l'allenatore, stipendio = quotazione attuale, costo = bonus alla firma. **Stadio**: lo potenzia l'admin.
"""

with tab_archivio:
    parte = st.radio("Sezione", ["📖 Regolamento", "🏛️ Albo d'oro", "💰 Movimenti", "🗒️ Registro attività"],
                     horizontal=True, key="arch_sez")
    if parte == "📖 Regolamento":
        st.markdown(REGOLAMENTO_MD)
        with st.expander("Come l'app interpreta i punti non chiari (DECISIONI)"):
            st.markdown(DECISIONI_MD)
    elif parte == "🏛️ Albo d'oro":
        hof = sorted(safe_select("hall_of_fame_seasons"), key=lambda h: str(h.get("season")), reverse=True)
        if not hof:
            st.info("Nessuna stagione archiviata.")
        else:
            s = st.selectbox("Stagione", [h["season"] for h in hof], key="hof_s")
            h = next(x for x in hof if x["season"] == s)
            fs = h.get("final_standings") or []
            if fs:
                df = pd.DataFrame(fs)
                nomi = {"name": "Squadra", "Squadra": "Squadra", "pt": "Punti", "Pt": "Punti", "tot_score": "Fanta", "Fanta": "Fanta"}
                cols = [c for c in df.columns if c in nomi]
                df = df[cols].rename(columns=nomi)
                df.index = range(1, len(df) + 1)
                st.dataframe(df, width="stretch")
                st.markdown(f"🥇 **{df.iloc[0]['Squadra']}**")
    elif parte == "💰 Movimenti":
        stag = st.selectbox("Stagione", sorted({r.get("season") for r in safe_select("financial_history")} | {active_season}, reverse=True), key="mov_s")
        filtro = st.selectbox("Squadra", [None] + [t["id"] for t in teams], format_func=lambda i: "Tutte" if i is None else team_name(i), key="mov_t")
        rows = safe_select("financial_history", season=stag)
        if filtro:
            rows = [r for r in rows if r.get("team_id") == filtro]
        if rows:
            df = pd.DataFrame(rows).sort_values("timestamp", ascending=False)
            df["Data"] = df["timestamp"].astype(str).str[:16].str.replace("T", " ")
            df["Squadra"] = df["team_id"].map(team_name)
            st.dataframe(df[["Data", "Squadra", "event_label", "balance_snapshot"]].rename(
                columns={"event_label": "Movimento", "balance_snapshot": "Cassa dopo"}), width="stretch", hide_index=True)
        else:
            st.caption("Nessun movimento.")
    else:
        rows = sorted(safe_select("activity_logs"), key=lambda r: str(r.get("created_at")), reverse=True)[:200]
        if rows:
            st.dataframe(pd.DataFrame([{"Quando": str(r.get("created_at"))[:16].replace("T", " "), "Chi": r.get("username"),
                                        "Cosa": r.get("action")} for r in rows]), width="stretch", hide_index=True)
        else:
            st.caption("Registro vuoto.")


# =============================== ADMIN ===============================
def svincoli_forzati(tid, saldo):
    """Sez. 5: svincola dalla quotazione più alta finché gli stipendi si possono pagare."""
    candidati = sorted([p for p in players if p.get("team_id") == tid and owner_of(p) == tid and not is_u21(p)
                        and not is_abroad(p) and not active_loan(p["id"])], key=lambda p: -quotazione(p))
    quote = {p["id"]: v for p, v in quote_stipendio(tid)}
    out = []
    while saldo < 0 and candidati:
        p = candidati.pop(0)
        rata_tolta = meta_per_eccesso(quote.get(p["id"], 0))
        incasso = int(math.ceil((to_int(p.get("purchase_price")) or stipendio(p)) / max(1, to_int(p.get("initial_contract_years"), 1)) / 2 - 1e-9))
        saldo += rata_tolta + incasso
        out.append((p, rata_tolta, incasso))
    return out, saldo


def prospetto_30_giugno(non_pagano_manut):
    righe = []
    for t in teams:
        tid = t["id"]
        man = 0 if tid in non_pagano_manut else manutenzione(tid)
        r2, lux = rata_stipendi(tid, False), luxury_squadra(tid)
        saldo = to_int(t.get("balance")) + rules["tranche_value"] - r2 - man - lux
        forzati, saldo_fin = svincoli_forzati(tid, saldo) if saldo < 0 else ([], saldo)
        righe.append({"tid": tid, "Squadra": t["name"], "Cassa": to_int(t.get("balance")), "Tranche": rules["tranche_value"],
                      "2ª rata": -r2, "Manutenzione": -man, "Luxury": -lux, "Saldo": saldo, "forzati": forzati,
                      "Svincoli forzati": ", ".join(f"{p['name']} (+{a + b})" for p, a, b in forzati), "Cassa finale": saldo_fin})
    return righe


def esegui_30_giugno(non_pagano_manut):
    for r in prospetto_30_giugno(non_pagano_manut):
        tid = r["tid"]
        delta = r["Tranche"] + r["2ª rata"] + r["Manutenzione"] + r["Luxury"]
        muovi_cassa(tid, delta, f"30 giugno: tranche +{r['Tranche']}, 2ª rata {r['2ª rata']}, manutenzione "
                                f"{r['Manutenzione']}, luxury {r['Luxury']}")
        save_setting(f"luxury|{active_season}|{tid}", -r["Luxury"])
        if tid in non_pagano_manut:
            save_setting(f"declassa|{active_season}|{tid}", 1)
        for p, rata, incasso in r["forzati"]:
            libera_giocatore(p, tid)
            muovi_cassa(tid, rata + incasso, f"Svincolo forzato {p['name']} (bilancio negativo, +{incasso} e rata tolta {rata})")
        if r["forzati"]:
            aggiungi_penalita(tid, 3, nome_stagione(ANNO + 1))
            log_attivita(f"Bilancio negativo {team_name(tid)}: {len(r['forzati'])} svincoli forzati, -3 punti la prossima stagione")
        ricalcola_anni(tid)
    segna_evento("chiusura_30giu")


def prospetto_1_luglio():
    lux = {t["id"]: to_int(SETTINGS.get(f"luxury|{active_season}|{t['id']}")) for t in teams}
    totale = sum(lux.values())
    virtuose = [r["id"] for r in reversed(CLASSIFICA) if lux.get(r["id"], 0) == 0]
    rid = ridistribuisci_luxury(totale, virtuose)
    ultimi = [r["id"] for r in reversed(CLASSIFICA)][:3]
    para = {tid: rules[f"paracadute_{i + 1}"] for i, tid in enumerate(ultimi)}
    righe = []
    for t in teams:
        tid = t["id"]
        ricavi = stadio_val(t.get("stadium_level"), "ricavi")
        righe.append({"tid": tid, "Squadra": t["name"], "Ricavi stadio": ricavi, "Paracadute": para.get(tid, 0),
                      "Luxury ricevuta": rid.get(tid, 0), "Totale": ricavi + para.get(tid, 0) + rid.get(tid, 0)})
    return righe, totale


def esegui_1_luglio():
    righe, _ = prospetto_1_luglio()
    for r in righe:
        if r["Totale"]:
            muovi_cassa(r["tid"], r["Totale"], f"1° luglio: ricavi stadio {r['Ricavi stadio']}, paracadute "
                                               f"{r['Paracadute']}, luxury {r['Luxury ricevuta']}")
    # Albo d'oro (i risultati restano nel database, filtrati per stagione)
    payload = {"season": active_season,
               "final_standings": [{k: v for k, v in r.items() if not k.startswith("_")} for r in CLASSIFICA],
               "match_results": matches}
    if safe_select("hall_of_fame_seasons", season=active_season):
        q("hall_of_fame_seasons").update(payload).eq("season", active_season).execute()
    else:
        q("hall_of_fame_seasons").insert(payload).execute()
    # Prestiti che finiscono in questa stagione
    for l in loans_all:
        if loan_state(l) == "attivo" and loan_end(l) <= active_season:
            q("players").update({"team_id": l["owner_team_id"]}).eq("id", l["player_id"]).execute()
            q("loans").update({"season": f"{loan_end(l)} | concluso"}).eq("id", l["id"]).execute()
        elif loan_state(l) == "in attesa":
            q("loans").update({"season": f"{loan_end(l)} | ritirato"}).eq("id", l["id"]).execute()
    # Contratti (D1): scadono, si attivano i rinnovi, gli altri scendono di 1 anno
    fresh = q("players").select("*").execute().data or []
    for p in fresh:
        if not p.get("team_id") or p.get("is_under_21"):
            continue
        a, fa = to_int(p.get("contract_years")), to_int(p.get("future_contract_years"))
        if a <= 1 and fa:
            q("players").update({"salary": to_int(p.get("future_salary")), "contract_years": fa,
                                 "initial_contract_years": fa, "future_salary": None, "future_contract_years": None,
                                 "in_february_auction": False}).eq("id", p["id"]).execute()
        elif a <= 1:
            prop = owner_of(PLAYER.get(p["id"], p))
            libera_giocatore(p, prop)
        else:
            q("players").update({"contract_years": a - 1, "in_february_auction": False}).eq("id", p["id"]).execute()
    # Under 21: budget +30 (D20); i promossi senza contratto vengono svincolati a 0 (sez. 3)
    for u in u21_rows:
        if u.get("team_id") and to_int(u.get("presenze")) >= 6:
            q("u21_players").update({"team_id": None}).eq("id", u["id"]).execute()
            pl = next((p for p in players if p.get("name") == u["name"] and p.get("is_under_21")), None)
            if pl:
                libera_giocatore(pl, u["team_id"])
    for t in teams:
        upd = {"u21_balance": to_int(t.get("u21_balance")) + setting("budget_u21_annuo")}
        if SETTINGS.get(f"declassa|{active_season}|{t['id']}") and t.get("stadium_level") in STADI:
            i = STADI.index(t["stadium_level"])
            upd["stadium_level"] = STADI[i - 1] if i > 0 else "Nessuno"
        q("teams").update(upd).eq("id", t["id"]).execute()
    segna_evento("apertura_1lug")
    # Nuova stagione con le stesse regole
    nuova = nome_stagione(ANNO + 1)
    if not safe_select("league_rules", season=nuova):
        try:
            nuovo_id = max([to_int(r.get("id")) for r in safe_select("league_rules")] + [0]) + 1
            q("league_rules").insert({"id": nuovo_id, "season": nuova, **{k: rules[k] for k in DEFAULT_RULES}}).execute()
        except Exception:
            pass
    save_setting("stagione_attiva_anno", ANNO + 1)
    for t in teams:
        ricalcola_anni(t["id"])
    log_attivita(f"Chiusa la stagione {active_season}, aperta la {nuova}")


def avvisi_admin():
    out = []
    for k, atteso in DEFAULT_RULES.items():
        if rules[k] != atteso:
            out.append(f"Regola **{k}** = {rules[k]}, nel regolamento è {atteso}. Se non l'avete cambiata col voto, correggila in *Regole*.")
    for t in teams:
        tid = t["id"]
        if t.get("stadium_level") not in STADI + ["Nessuno", None, ""]:
            out.append(f"🏟️ {t['name']}: stadio \"{t.get('stadium_level')}\" non esiste nel regolamento (Piccolo/Medio/Grande): sistemalo in *Squadre*.")
        if anni_monte(tid) > rules["max_contract_years"]:
            out.append(f"📜 {t['name']}: {anni_monte(tid)} anni di contratto, oltre il limite di {rules['max_contract_years']}.")
        if to_int(t.get("balance")) < 0:
            out.append(f"💸 {t['name']}: cassa negativa ({to_int(t.get('balance'))} M), mercato bloccato.")
    for key, testo in EVENTI:
        if DATE_STAGIONE[key] <= OGGI and not evento_fatto(key):
            out.append(f"📅 La scadenza del {DATE_STAGIONE[key].strftime('%d/%m/%Y')} ({testo.format(t=rules['tranche_value'])}) "
                       "non risulta fatta: eseguila, oppure, se l'avevi già fatta con la vecchia app, premi "
                       "**Segna come già fatta** in *Calendario economico*.")
    n_voti = sum(1 for tr in trades_all if tr.get("status") == "In Votazione")
    if n_voti:
        out.append(f"🗳️ {n_voti} scambi aspettano l'esito della votazione (*Mercato*).")
    for p in players:
        if is_u21(p) and p.get("birthdate"):
            try:
                nato = date.fromisoformat(str(p["birthdate"])[:10])
                if (OGGI - nato).days >= 22 * 365.25:
                    out.append(f"🎂 {p['name']} ha compiuto 22 anni: passa in prima squadra, contratto entro il 30 giugno (sez. 3).")
            except Exception:
                pass
    return out


if IS_ADMIN:
    with tab_admin:
        sezione = st.selectbox("Sezione", ["🚦 Avvisi", "📅 Calendario economico", "🛒 Aste e mercato", "⚽ Risultati e penalità",
                                           "🏟️ Squadre", "👶 Under 21", "✏️ Correggi giocatori", "📥 Import", "⚖️ Regole"],
                               key="adm_sez")

        if sezione == "🚦 Avvisi":
            av = avvisi_admin()
            if av:
                for a in av:
                    st.markdown(f"- {a}")
            else:
                st.success("Nessun problema trovato.")

        elif sezione == "📅 Calendario economico":
            st.write("Esegui ogni scadenza **una volta**, il giorno indicato. L'app ricorda cosa hai già fatto in questa stagione. "
                     "Se una scadenza l'hai già fatta con la vecchia app, premi **Segna come già fatta** (non muove crediti).")
            for key, testo in EVENTI:
                fatto = evento_fatto(key)
                with st.container(border=True):
                    st.markdown(f"{'✅' if fatto else '⏳'} **{DATE_STAGIONE[key].strftime('%d/%m/%Y')}** – {testo.format(t=rules['tranche_value'])}")
                    if fatto:
                        continue
                    if key.startswith("tranche"):
                        if st.button(f"Accredita +{rules['tranche_value']} a tutte", key=f"ev_{key}", width="stretch"):
                            for t in teams:
                                muovi_cassa(t["id"], rules["tranche_value"], f"Tranche {DATE_STAGIONE[key].strftime('%d/%m')} (+{rules['tranche_value']}M)")
                            segna_evento(key)
                            log_attivita(f"Evento {key} eseguito")
                            msg((True, "Tranche accreditata."))
                    elif key == "rata1_gen":
                        st.dataframe(pd.DataFrame([{"Squadra": t["name"], "1ª rata": rata_stipendi(t["id"], True),
                                                    "Cassa dopo": to_int(t.get("balance")) - rata_stipendi(t["id"], True)} for t in teams]),
                                     width="stretch", hide_index=True)
                        if st.button("Preleva la 1ª rata", key=f"ev_{key}", width="stretch"):
                            for t in teams:
                                muovi_cassa(t["id"], -rata_stipendi(t["id"], True), "31 gennaio: 1ª rata stipendi")
                            segna_evento(key)
                            log_attivita("Evento rata1_gen eseguito")
                            msg((True, "1ª rata prelevata. Chi è andato sotto zero è bloccato sul mercato."))
                    elif key == "chiusura_30giu":
                        non_pagano = st.multiselect("Squadre che NON pagano la manutenzione (lo stadio scende di livello la stagione dopo)",
                                                    [t["id"] for t in teams], format_func=team_name, key="ev_np", placeholder="Nessuna")
                        pr = prospetto_30_giugno(non_pagano)
                        st.dataframe(pd.DataFrame(pr).drop(columns=["tid", "forzati"]), width="stretch", hide_index=True)
                        if any(r["forzati"] for r in pr):
                            st.warning("Alcune squadre vanno sotto zero: verranno fatti gli svincoli forzati indicati e avranno -3 punti la prossima stagione (sez. 5).")
                        ok = st.checkbox("Ho controllato il prospetto", key="ev_30_ok")
                        if st.button("Esegui il 30 giugno", key=f"ev_{key}", disabled=not ok, width="stretch"):
                            esegui_30_giugno(non_pagano)
                            msg((True, "30 giugno eseguito."))
                    elif key == "apertura_1lug":
                        if not evento_fatto("chiusura_30giu"):
                            st.info("Prima esegui il 30 giugno.")
                        else:
                            righe, tot = prospetto_1_luglio()
                            st.write(f"Luxury tax raccolta: **{tot} M**")
                            st.dataframe(pd.DataFrame(righe).drop(columns=["tid"]), width="stretch", hide_index=True)
                            scad = [p for p in players if p.get("team_id") and not is_u21(p) and anni(p) <= 1 and not anni_futuri(p)]
                            st.write(f"Contratti che scadono e vengono svincolati: **{len(scad)}** · "
                                     f"rinnovi che partono: **{sum(1 for p in players if anni_futuri(p))}** · "
                                     f"tutti gli altri perdono 1 anno. Prestiti in scadenza tornano a casa. U21 +{setting('budget_u21_annuo')}. "
                                     f"La classifica viene salvata nell'Albo d'oro e si passa alla stagione {nome_stagione(ANNO + 1)}.")
                            if scad:
                                st.caption("In scadenza: " + ", ".join(f"{p['name']} ({team_name(owner_of(p))})" for p in scad))
                            ok = st.checkbox("Ho controllato: chiudi la stagione", key="ev_1l_ok")
                            if st.button("Esegui il 1° luglio", key=f"ev_{key}", disabled=not ok, width="stretch"):
                                esegui_1_luglio()
                                msg((True, "Nuova stagione aperta!"))
                    if st.button("Segna come già fatta", key=f"mark_{key}"):
                        segna_evento(key)
                        msg((True, "Segnata come fatta."))

        elif sezione == "🛒 Aste e mercato":
            st.subheader("Acquisto all'asta")
            liberi = sorted([p for p in players if not p.get("team_id")], key=lambda p: p["name"])
            if teams and liberi:
                tid = st.selectbox("Squadra", [t["id"] for t in teams], format_func=team_name, key="asta_t")
                pid = st.selectbox("Giocatore", [p["id"] for p in liberi],
                                   format_func=lambda i: f"{PLAYER[i]['name']} · {PLAYER[i].get('roles') or ''} · quot. {quotazione(PLAYER[i])}", key="asta_p")
                P = PLAYER[pid]
                c1, c2 = st.columns(2)
                prezzo = c1.number_input("Prezzo d'asta", min_value=0, value=max(1, quotazione(P)), step=1, key=f"asta_pr_{pid}")
                n_anni = c2.number_input("Anni di contratto", 1, setting("contratto_max_anni"), 1, key=f"asta_y_{pid}")
                inverno = st.checkbox("Sessione invernale (paga solo la rata di giugno, D5)",
                                      value=date(ANNO + 1, 1, 1) <= OGGI <= date(ANNO + 1, 6, 30), key=f"asta_inv_{pid}")
                sal = max(1, quotazione(P))
                costo = int(prezzo) + bonus_firma(sal)
                st.write(f"Stipendio **{sal} M** · costo oggi **{costo} M** (prezzo {prezzo} + bonus {bonus_firma(sal)})")
                if st.button("✍️ Registra l'acquisto", key="asta_ok", width="stretch"):
                    if riacquisto_bloccato(tid, P["name"]):
                        st.error("Questa squadra lo ha ceduto meno di 12 mesi fa (D8).")
                    elif bloccata_mercato(tid):
                        st.error("Cassa negativa: squadra bloccata sul mercato (D19).")
                    elif anni_monte(tid) + n_anni > rules["max_contract_years"]:
                        st.error(f"Si supererebbe il monte contratti di {rules['max_contract_years']} anni (D2).")
                    elif cassa(tid) < costo:
                        st.error(f"Cassa insufficiente ({cassa(tid)} M).")
                    else:
                        q("players").update({"team_id": tid, "salary": sal, "contract_years": int(n_anni),
                                             "purchase_price": int(prezzo), "initial_contract_years": int(n_anni),
                                             "in_february_auction": bool(inverno), "is_abroad": False, "is_under_21": False,
                                             "future_salary": None, "future_contract_years": None}).eq("id", pid).execute()
                        muovi_cassa(tid, -costo, f"Acquisto {P['name']} (prezzo {prezzo} + bonus {bonus_firma(sal)})")
                        ricalcola_anni(tid)
                        log_attivita(f"Asta: {P['name']} a {team_name(tid)} per {prezzo}, {n_anni} anni")
                        msg((True, f"{P['name']} è di {team_name(tid)}."))

            st.subheader("Esito delle votazioni (scambi oltre 10)")
            in_voto = [tr for tr in trades_all if tr.get("status") == "In Votazione"]
            if not in_voto:
                st.caption("Nessuno scambio in votazione.")
            for tr in in_voto:
                with st.container(border=True):
                    st.markdown(descrivi_scambio(tr))
                    _, _, _, v_s, v_r = valori_scambio(tr)
                    esito = st.radio("Esito", ["Approvato", "Respinto", "Parità"], horizontal=True, key=f"vt_{tr['id']}")
                    fp = None
                    if esito == "Parità":
                        chi = tr["receiver_team_id"] if v_s > v_r else tr["sender_team_id"]
                        imp = st.number_input(f"Quanto paga a fondo perduto {team_name(chi)} (riceve più valore)",
                                              min_value=0, value=max(0, abs(v_s - v_r) - setting("scambio_tolleranza")), key=f"vt_fp_{tr['id']}")
                        fp = (chi, int(imp))
                    if st.button("Registra esito", key=f"vt_ok_{tr['id']}"):
                        if esito == "Respinto":
                            q("trades").update({"status": "Respinto (voto)"}).eq("id", tr["id"]).execute()
                            msg((True, "Scambio respinto."))
                        else:
                            err = controlla_scambio(tr)
                            if err:
                                st.error(err)
                            else:
                                esegui_scambio(tr, fp)
                                msg((True, "Scambio eseguito."))

            st.subheader("Prestiti attivi")
            attivi = [l for l in loans_all if loan_state(l) == "attivo"]
            if not attivi:
                st.caption("Nessun prestito attivo.")
            for l in attivi:
                c1, c2 = st.columns([4, 1])
                c1.markdown(f"**{PLAYER.get(l['player_id'], {}).get('name', '?')}**: {team_name(l['owner_team_id'])} → "
                            f"{team_name(l['borrower_team_id'])} ({to_int(l.get('salary_percentage_borrower'))}%) fino al 30/6/{loan_end(l)[-4:]}")
                if c2.button("Chiudi ora", key=f"adm_l_{l['id']}"):
                    q("players").update({"team_id": l["owner_team_id"]}).eq("id", l["player_id"]).execute()
                    chiudi_prestito(l, "concluso")
                    ricalcola_anni(l["owner_team_id"])
                    log_attivita(f"Admin: prestito {l['id']} chiuso in anticipo")
                    msg((True, "Prestito chiuso: il giocatore è tornato alla sua squadra."))

        elif sezione == "⚽ Risultati e penalità":
            st.write("I punteggi arrivano da Leghe Fantacalcio: qui si copiano i totali (D22). Gol: 66 punti, poi ogni 4.")
            with st.form("ris_form"):
                giornata = st.number_input("Giornata", 1, 38, min(38, max([to_int(m.get("matchday")) for m in matches] + [0]) + 1), key="r_g")
                c1, c2 = st.columns(2)
                casa = c1.selectbox("Casa", [t["id"] for t in teams], format_func=team_name, key="r_c")
                p_casa = c1.number_input("Punteggio casa", value=66.0, step=0.5, key="r_pc")
                rit_c = c1.checkbox("Formazione non inserita", key="r_rc")
                fuori = c2.selectbox("Ospite", [t["id"] for t in teams], index=min(1, len(teams) - 1), format_func=team_name, key="r_f")
                p_fuori = c2.number_input("Punteggio ospite", value=66.0, step=0.5, key="r_pf")
                rit_f = c2.checkbox("Formazione non inserita", key="r_rf")
                st.caption("U21 inseriti in formazione (contano come presenza, D21):")
                u21_c = c1.multiselect("U21 casa", placeholder="Nessuno", options= [u["id"] for u in u21_rows if u.get("team_id") == casa],
                                       format_func=lambda i: next(u["name"] for u in u21_rows if u["id"] == i), key="r_uc")
                u21_f = c2.multiselect("U21 ospite", placeholder="Nessuno", options= [u["id"] for u in u21_rows if u.get("team_id") == fuori],
                                       format_func=lambda i: next(u["name"] for u in u21_rows if u["id"] == i), key="r_uf")
                if st.form_submit_button("Salva risultato", width="stretch"):
                    gia = [m for m in matches if to_int(m.get("matchday")) == giornata and m.get("team_id") in (casa, fuori)]
                    if casa == fuori:
                        st.error("Scegli due squadre diverse.")
                    elif gia:
                        st.error(f"La giornata {giornata} di una di queste squadre è già inserita. Se è sbagliata, cancellala qui sotto.")
                    else:
                        gc, gf = calcola_gol(p_casa), calcola_gol(p_fuori)
                        pc = 3 if gc > gf else (1 if gc == gf else 0)
                        pf = 3 if gf > gc else (1 if gc == gf else 0)
                        q("match_results").insert([
                            {"matchday": int(giornata), "team_id": casa, "opponent_team_id": fuori, "team_score": p_casa,
                             "opponent_score": p_fuori, "match_points": pc, "season": active_season,
                             "u21_convocati": ", ".join(next(u["name"] for u in u21_rows if u["id"] == i) for i in u21_c)},
                            {"matchday": int(giornata), "team_id": fuori, "opponent_team_id": casa, "team_score": p_fuori,
                             "opponent_score": p_casa, "match_points": pf, "season": active_season,
                             "u21_convocati": ", ".join(next(u["name"] for u in u21_rows if u["id"] == i) for i in u21_f)}]).execute()
                        for tid, rit in [(casa, rit_c), (fuori, rit_f)]:
                            if rit:
                                n = sum(1 for d in delays if d.get("team_id") == tid) + 1
                                q("line_up_delays").insert({"team_id": tid, "matchday": int(giornata), "fine_amount": n - 1,
                                                            "season": active_season}).execute()
                        for i in list(u21_c) + list(u21_f):
                            u = next(u for u in u21_rows if u["id"] == i)
                            q("u21_players").update({"presenze": to_int(u.get("presenze")) + 1}).eq("id", i).execute()
                        log_attivita(f"Risultato G{giornata}: {team_name(casa)} {gc}-{gf} {team_name(fuori)}")
                        msg((True, f"Giornata {giornata}: {team_name(casa)} {gc} – {gf} {team_name(fuori)}"))

            with st.expander("Cancella una giornata inserita male"):
                giornate = sorted({to_int(m.get("matchday")) for m in matches})
                if giornate:
                    g = st.selectbox("Giornata", giornate, key="del_g")
                    ok = st.checkbox(f"Confermo: cancella tutti i risultati della giornata {g}", key="del_ok")
                    if st.button("Cancella", disabled=not ok, key="del_btn"):
                        q("match_results").delete().eq("season", active_season).eq("matchday", g).execute()
                        log_attivita(f"Cancellati i risultati della giornata {g}")
                        msg((True, f"Giornata {g} cancellata (le presenze U21 vanno corrette a mano)."))

            with st.expander("Penalizzazione in punti"):
                tid = st.selectbox("Squadra", [t["id"] for t in teams], format_func=team_name, key="pen_t")
                pts = st.number_input("Punti da togliere", 1, 50, 1, key="pen_p")
                motivo = st.text_input("Motivo (es. quota pagata in ritardo)", key="pen_m")
                if st.button("Applica", key="pen_ok"):
                    aggiungi_penalita(tid, pts)
                    log_attivita(f"Penalità -{pts} punti a {team_name(tid)}: {motivo}")
                    msg((True, "Penalità registrata."))

        elif sezione == "🏟️ Squadre":
            tid = st.selectbox("Squadra", [t["id"] for t in teams], format_func=team_name, key="adm_sq")
            T = TEAM.get(tid, {})
            with st.expander("🏟️ Stadio", expanded=True):
                attuale = T.get("stadium_level")
                st.write(f"Oggi: **{attuale or 'nessuno'}**")
                superiori = [s for s in STADI if attuale not in STADI or STADI.index(s) > STADI.index(attuale)]
                if superiori:
                    nuovo = st.selectbox("Potenzia a", superiori, key="st_up")
                    costo = stadio_val(nuovo, "costo") - (stadio_val(attuale, "costo") if attuale in STADI else 0)
                    st.write(f"Costo: **{costo} M** (differenza tra i livelli, sez. 9, D25)")
                    if st.button("Potenzia e addebita", key="st_up_ok"):
                        q("teams").update({"stadium_level": nuovo}).eq("id", tid).execute()
                        muovi_cassa(tid, -costo, f"Stadio potenziato a {nuovo} (-{costo}M)")
                        log_attivita(f"Stadio di {team_name(tid)} → {nuovo}")
                        msg((True, "Stadio potenziato."))
                st.caption("Correzione senza addebito (per sistemare dati vecchi):")
                c1, c2 = st.columns(2)
                liv = c1.selectbox("Livello", ["Nessuno"] + STADI, key="st_fix")
                nome = c2.text_input("Nome stadio", value=T.get("stadium_name") or "", key="st_nome")
                if st.button("Salva correzione", key="st_fix_ok"):
                    q("teams").update({"stadium_level": liv, "stadium_name": nome}).eq("id", tid).execute()
                    msg((True, "Stadio aggiornato."))
            with st.expander("💰 Correggi la cassa"):
                delta = st.number_input("Crediti da aggiungere (negativo per togliere)", value=0, step=1, key="cs_d")
                motivo = st.text_input("Motivo", key="cs_m")
                if st.button("Registra", key="cs_ok", disabled=not motivo or not delta):
                    muovi_cassa(tid, delta, f"Correzione admin: {motivo} ({delta:+d}M)")
                    log_attivita(f"Correzione cassa {team_name(tid)} {delta:+d}: {motivo}")
                    msg((True, "Cassa corretta."))
            with st.expander("🔑 Accesso"):
                new_u = st.text_input("Username", value=T.get("username") or "", key=f"cr_u_{tid}")
                new_p = st.text_input("Nuova password (vuoto = non cambiarla)", type="password", key=f"cr_p_{tid}")
                new_n = st.text_input("Nome squadra", value=T.get("name") or "", key=f"cr_n_{tid}")
                if st.button("Salva", key="cr_ok"):
                    upd = {"username": new_u, "name": new_n}
                    if new_p:
                        upd["password"] = new_p
                    q("teams").update(upd).eq("id", tid).execute()
                    msg((True, "Dati di accesso aggiornati."))
            with st.expander("🗑️ Elimina squadra"):
                ok = st.checkbox(f"Confermo: elimina {T.get('name')} e libera i suoi giocatori (non si può annullare)", key=f"del_t_{tid}")
                if st.button("Elimina", disabled=not ok, key="del_t_ok"):
                    q("players").update({"team_id": None, "salary": None, "contract_years": None}).eq("team_id", tid).execute()
                    q("teams").delete().eq("id", tid).execute()
                    log_attivita(f"Eliminata la squadra {T.get('name')}")
                    msg((True, "Squadra eliminata."))

        elif sezione == "👶 Under 21":
            tid = st.selectbox("Squadra", [t["id"] for t in teams], format_func=team_name, key="u_t")
            T = TEAM.get(tid, {})
            st.write(f"Budget U21: **{to_int(T.get('u21_balance'))} M**")
            giovani = [u for u in u21_rows if u.get("team_id") == tid]
            st.markdown("**Ingaggia dal listone**")
            liberi = sorted([p for p in players if not p.get("team_id")], key=lambda p: p["name"])
            if liberi:
                pid = st.selectbox("Giocatore", [p["id"] for p in liberi], format_func=lambda i: f"{PLAYER[i]['name']} ({PLAYER[i].get('serie_a_team') or ''})", key="u_p")
                costo = st.number_input("Prezzo (dal budget U21)", 0, max(0, to_int(T.get("u21_balance"))), min(1, max(0, to_int(T.get("u21_balance")))), key="u_c")
                if st.button("Ingaggia", key="u_ok"):
                    P = PLAYER[pid]
                    q("u21_players").insert({"name": P["name"], "roles": P.get("roles") or "", "serie_a_team": P.get("serie_a_team") or "",
                                             "team_id": tid, "budget_used": int(costo), "presenze": 0}).execute()
                    q("players").update({"team_id": tid, "salary": 0, "contract_years": 0, "is_under_21": True}).eq("id", pid).execute()
                    q("teams").update({"u21_balance": to_int(T.get("u21_balance")) - int(costo)}).eq("id", tid).execute()
                    log_attivita(f"U21: {P['name']} a {team_name(tid)} per {costo}")
                    msg((True, f"{P['name']} è nella U21."))
            if giovani:
                st.markdown("**Gestisci un U21**")
                uid = st.selectbox("U21", [u["id"] for u in giovani], format_func=lambda i: next(f"{u['name']} · {to_int(u.get('presenze'))} presenze" for u in giovani if u["id"] == i), key="u_sel")
                U = next(u for u in giovani if u["id"] == uid)
                PL = next((p for p in players if p.get("name") == U["name"] and p.get("team_id") == tid), None)
                azione = st.radio("Azione", ["Correggi presenze", "Promuovi in prima squadra", "Svincola"], horizontal=True, key="u_az")
                if azione == "Correggi presenze":
                    pres = st.number_input("Presenze", 0, 50, to_int(U.get("presenze")), key=f"u_pr_{uid}")
                    if st.button("Salva", key="u_pr_ok"):
                        q("u21_players").update({"presenze": int(pres)}).eq("id", uid).execute()
                        msg((True, "Presenze aggiornate."))
                elif azione == "Promuovi in prima squadra":
                    if not PL:
                        st.error("Non trovo il giocatore collegato nella tabella dei giocatori: sistemalo in *Correggi giocatori*.")
                    else:
                        sal = max(1, quotazione(PL))
                        y = st.number_input("Anni di contratto", 1, setting("contratto_max_anni"), 1, key="u_y")
                        st.write(f"Stipendio {sal} M · bonus alla firma {bonus_firma(sal)} M dalla cassa")
                        if st.button("Promuovi", key="u_pro"):
                            if anni_monte(tid) + y > rules["max_contract_years"]:
                                st.error("Si supererebbe il monte contratti (D2).")
                            else:
                                q("players").update({"is_under_21": False, "salary": sal, "contract_years": int(y),
                                                     "purchase_price": to_int(U.get("budget_used")), "initial_contract_years": int(y)}).eq("id", PL["id"]).execute()
                                q("u21_players").update({"team_id": None}).eq("id", uid).execute()
                                muovi_cassa(tid, -bonus_firma(sal), f"Promozione U21 {U['name']} (bonus -{bonus_firma(sal)}M)")
                                ricalcola_anni(tid)
                                log_attivita(f"U21 promosso: {U['name']} ({team_name(tid)})")
                                msg((True, f"{U['name']} è in prima squadra."))
                else:
                    rimborso = st.checkbox(f"Rimborsa {to_int(U.get('budget_used'))} M sul budget U21 (il regolamento non lo prevede: decidete voi)", key="u_rimb")
                    if st.button("Svincola", key="u_sv"):
                        q("u21_players").update({"team_id": None}).eq("id", uid).execute()
                        if PL:
                            libera_giocatore(PL, tid)
                        if rimborso:
                            q("teams").update({"u21_balance": to_int(T.get("u21_balance")) + to_int(U.get("budget_used"))}).eq("id", tid).execute()
                        log_attivita(f"U21 svincolato: {U['name']} ({team_name(tid)})")
                        msg((True, "U21 svincolato."))

        elif sezione == "✏️ Correggi giocatori":
            st.write("Correzioni dirette dei dati (non muovono crediti). Per le operazioni normali usa le altre schede.")
            tid = st.selectbox("Squadra", [None] + [t["id"] for t in teams], format_func=lambda i: "Svincolati" if i is None else team_name(i), key="cg_t")
            lista = [p for p in players if p.get("team_id") == tid]
            if lista:
                cols = ["id", "name", "roles", "salary", "contract_years", "future_salary", "future_contract_years",
                        "purchase_price", "initial_contract_years", "current_fg_value", "in_february_auction", "is_abroad", "is_under_21"]
                df = pd.DataFrame(lista)
                for c in cols:
                    if c not in df.columns:
                        df[c] = None
                df = df[cols].sort_values("name")
                ed = st.data_editor(df, hide_index=True, disabled=["id", "name"], width="stretch", key=f"cg_ed_{tid}",
                                    column_config={"in_february_auction": st.column_config.CheckboxColumn("preso d'inverno"),
                                                   "is_abroad": st.column_config.CheckboxColumn("fuori Serie A"),
                                                   "is_under_21": st.column_config.CheckboxColumn("U21")})
                if st.button("Salva le modifiche", key="cg_ok"):
                    orig = df.set_index("id")
                    n = 0
                    for _, r in ed.iterrows():
                        o = orig.loc[r["id"]]
                        upd = {}
                        for c in cols[2:]:
                            a, b = r[c], o[c]
                            if (pd.isna(a) and pd.isna(b)) or a == b:
                                continue
                            upd[c] = None if pd.isna(a) else (bool(a) if c in ("in_february_auction", "is_abroad", "is_under_21") else (str(a) if c == "roles" else int(a)))
                        if upd:
                            q("players").update(upd).eq("id", int(r["id"])).execute()
                            n += 1
                    if tid:
                        ricalcola_anni(tid)
                    log_attivita(f"Correzione dati di {n} giocatori")
                    msg((True, f"{n} giocatori aggiornati."))
            st.markdown("**Sposta un giocatore** (senza movimenti di crediti)")
            pid = st.selectbox("Giocatore", [p["id"] for p in sorted(players, key=lambda p: p["name"])],
                               format_func=lambda i: f"{PLAYER[i]['name']} · {team_name(PLAYER[i].get('team_id')) if PLAYER[i].get('team_id') else 'libero'}", key="sp_p")
            dest = st.selectbox("In", [None] + [t["id"] for t in teams], format_func=lambda i: "Libero" if i is None else team_name(i), key="sp_t")
            if st.button("Sposta", key="sp_ok"):
                vecchia = PLAYER[pid].get("team_id")
                q("players").update({"team_id": dest} if dest else SVINCOLA).eq("id", pid).execute()
                for t in {vecchia, dest} - {None}:
                    ricalcola_anni(t)
                log_attivita(f"Admin sposta {PLAYER[pid]['name']} in {team_name(dest) if dest else 'liberi'}")
                msg((True, "Fatto."))

        elif sezione == "📥 Import":
            st.subheader("Listone (Excel di Fantacalcio)")
            up = st.file_uploader("File .xlsx", type=["xlsx", "xls"], key="imp_l")
            if up is not None:
                try:
                    raw = pd.read_excel(up)
                    st.dataframe(raw.head(3), width="stretch")
                    cols = list(raw.columns)
                    with st.form("imp_map"):
                        c_nome = st.selectbox("Colonna nome", cols)
                        c_ruolo = st.selectbox("Colonna ruolo Mantra", cols)
                        c_sq = st.selectbox("Colonna squadra", cols)
                        c_val = st.selectbox("Colonna quotazione", cols)
                        if st.form_submit_button("Aggiorna il listone"):
                            per_nome = {str(p["name"]).strip().lower(): p for p in players}
                            nuovi, agg = 0, 0
                            barra = st.progress(0.0)
                            for i, row in raw.iterrows():
                                barra.progress((i + 1) / len(raw))
                                nome = str(row[c_nome]).strip()
                                if not nome or nome.lower() == "nan":
                                    continue
                                dati = {"roles": str(row[c_ruolo]).strip().upper(),
                                        "serie_a_team": "" if str(row[c_sq]).lower() == "nan" else str(row[c_sq]).strip(),
                                        "current_fg_value": to_int(str(row[c_val]).replace(",", "."), 1), "is_out_of_list": False}
                                p = per_nome.get(nome.lower())
                                if p:
                                    if any(str(p.get(k)) != str(v) for k, v in dati.items()):
                                        q("players").update(dati).eq("id", p["id"]).execute()
                                        agg += 1
                                else:
                                    q("players").insert({"name": nome, **dati}).execute()
                                    nuovi += 1
                            log_attivita(f"Import listone: {nuovi} nuovi, {agg} aggiornati")
                            msg((True, f"Listone aggiornato: {nuovi} nuovi, {agg} aggiornati."))
                except Exception as e:
                    st.error(f"Non riesco a leggere il file: {e}")

            st.subheader("Rosa da CSV (solo per caricare dati iniziali)")
            st.caption("Formato: colonne Nome e Quotazione Attuale separate da punto e virgola. Non muove crediti.")
            tid = st.selectbox("Squadra", [t["id"] for t in teams], format_func=team_name, key="imp_r_t")
            y = st.number_input("Anni di contratto per tutti", 1, 3, 1, key="imp_r_y")
            f = st.file_uploader("File .csv", type=["csv"], key="imp_r_f")
            if f is not None and st.button("Importa la rosa", key="imp_r_ok"):
                try:
                    dfc = pd.read_csv(f, sep=";")
                    per_nome = {str(p["name"]).strip().lower(): p for p in players}
                    ok_n, ko = 0, []
                    for _, row in dfc.iterrows():
                        nome = str(row.get("Nome", "")).strip()
                        p = per_nome.get(nome.lower())
                        if not p:
                            if nome and nome.lower() != "nan":
                                ko.append(nome)
                            continue
                        v = to_int(str(row.get("Quotazione Attuale", 1)).replace(",", "."), 1)
                        q("players").update({"team_id": tid, "salary": v, "contract_years": int(y), "purchase_price": v,
                                             "initial_contract_years": int(y), "is_abroad": False}).eq("id", p["id"]).execute()
                        ok_n += 1
                    ricalcola_anni(tid)
                    if ko:
                        st.warning("Non trovati: " + ", ".join(ko))
                    msg((True, f"Importati {ok_n} giocatori."))
                except Exception as e:
                    st.error(f"Errore nel file: {e}")

        elif sezione == "⚖️ Regole":
            st.write("Cambiale solo se la lega ha votato una modifica (sez. 12: maggioranza 50% + 1).")
            with st.form("regole"):
                c1, c2 = st.columns(2)
                nuove = {k: c1.number_input(k, value=int(rules[k]), step=1) for k in DEFAULT_RULES}
                nuovi_set = {k: c2.number_input(k, value=int(setting(k)), step=1) for k in DEFAULT_SETTINGS}
                anno = st.number_input("Anno di inizio della stagione attiva", 2025, 2100, ANNO)
                if st.form_submit_button("Salva regole"):
                    payload = {"season": active_season, **{k: int(v) for k, v in nuove.items()}}
                    esistenti = safe_select("league_rules", season=active_season)
                    if esistenti:
                        q("league_rules").update(payload).eq("season", active_season).execute()
                    else:
                        payload["id"] = max([to_int(r.get("id")) for r in safe_select("league_rules")] + [0]) + 1
                        q("league_rules").insert(payload).execute()
                    for k, v in nuovi_set.items():
                        if int(v) != setting(k):
                            save_setting(k, int(v))
                    if int(anno) != ANNO:
                        save_setting("stagione_attiva_anno", int(anno))
                    log_attivita("Regole aggiornate")
                    msg((True, "Regole salvate."))
