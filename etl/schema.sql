-- Schema del database delle offerte (docs/architecture.md §6).
-- Formato "long": fasce F1/F2/F3 e quote fisse sono righe di `componente`.
-- I CHECK non ripetono i domini di `codifica`: il parser è tollerante e un
-- codice non previsto non deve far fallire il caricamento.

PRAGMA foreign_keys = ON;

-- Un'offerta per (venditore, codice offerta). `extra_json` raccoglie i percorsi
-- XML noti ma senza colonna dedicata e gli elementi non previsti.
CREATE TABLE IF NOT EXISTS offerta (
    piva                 TEXT NOT NULL,
    cod_offerta          TEXT NOT NULL,
    nome                 TEXT,
    descrizione          TEXT,
    tipo_mercato         TEXT,
    offerta_singola      TEXT,
    tipo_cliente         TEXT,
    tipo_offerta         TEXT,
    tipologia_att_contr  TEXT,
    durata               TEXT,
    garanzie             TEXT,
    idx_prezzo_energia   TEXT,
    data_inizio          TEXT,   -- ISO 8601, fuso Europe/Rome
    data_fine            TEXT,   -- ISO 8601, fuso Europe/Rome
    modalita_pagamento   TEXT,
    tipo_dispacciamento  TEXT,
    url_sito             TEXT,
    url_offerta          TEXT,
    telefono             TEXT,
    extra_json           TEXT,
    snapshot_date        TEXT NOT NULL,
    PRIMARY KEY (piva, cod_offerta),
    CHECK (extra_json IS NULL OR json_valid(extra_json)),
    CHECK (data_inizio IS NULL OR data_inizio LIKE '____-__-__T%'),
    CHECK (data_fine IS NULL OR data_fine LIKE '____-__-__T%')
);

-- Componenti di prezzo: una riga per fascia, più le quote fisse.
CREATE TABLE IF NOT EXISTS componente (
    piva          TEXT NOT NULL,
    cod_offerta   TEXT NOT NULL,
    nome          TEXT,
    descrizione   TEXT,
    tipologia     TEXT,
    macroarea     TEXT,
    fascia        TEXT,
    prezzo        REAL,
    unita_misura  TEXT,
    extra_json    TEXT,
    FOREIGN KEY (piva, cod_offerta) REFERENCES offerta (piva, cod_offerta)
        ON DELETE CASCADE,
    CHECK (extra_json IS NULL OR json_valid(extra_json))
);

CREATE INDEX IF NOT EXISTS idx_componente_offerta
    ON componente (piva, cod_offerta);

-- Condizioni contrattuali (recesso, oneri, attivazione…).
CREATE TABLE IF NOT EXISTS condizione (
    piva         TEXT NOT NULL,
    cod_offerta  TEXT NOT NULL,
    tipologia    TEXT,
    descrizione  TEXT,
    limitante    TEXT,
    FOREIGN KEY (piva, cod_offerta) REFERENCES offerta (piva, cod_offerta)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_condizione_offerta
    ON condizione (piva, cod_offerta);

-- Sconti: una riga per ogni blocco <Sconto>, così i campi di blocchi diversi
-- non si mescolano in liste parallele.
CREATE TABLE IF NOT EXISTS sconto (
    piva                       TEXT NOT NULL,
    cod_offerta                TEXT NOT NULL,
    posizione                  INTEGER NOT NULL,
    nome                       TEXT,
    descrizione                TEXT,
    validita                   TEXT,
    iva_sconto                 TEXT,
    condizione_applicazione    TEXT,
    condizione_descrizione     TEXT,
    periodo_durata             TEXT,
    periodo_mese_validita      TEXT,
    periodo_valido_fino        TEXT,
    extra_json                 TEXT,
    PRIMARY KEY (piva, cod_offerta, posizione),
    FOREIGN KEY (piva, cod_offerta) REFERENCES offerta (piva, cod_offerta)
        ON DELETE CASCADE,
    CHECK (extra_json IS NULL OR json_valid(extra_json))
);

-- Fasce di prezzo di uno sconto: una riga per <PrezziSconto>.
CREATE TABLE IF NOT EXISTS sconto_prezzo (
    piva               TEXT NOT NULL,
    cod_offerta        TEXT NOT NULL,
    sconto_posizione   INTEGER NOT NULL,
    posizione          INTEGER NOT NULL,
    tipologia          TEXT,
    unita_misura       TEXT,
    prezzo             REAL,
    valido_da          TEXT,
    valido_fino        TEXT,
    extra_json         TEXT,
    PRIMARY KEY (piva, cod_offerta, sconto_posizione, posizione),
    FOREIGN KEY (piva, cod_offerta, sconto_posizione)
        REFERENCES sconto (piva, cod_offerta, posizione)
        ON DELETE CASCADE,
    CHECK (extra_json IS NULL OR json_valid(extra_json))
);

-- Tabelle di decodifica dei codici del tracciato (dominio → codice → descrizione).
CREATE TABLE IF NOT EXISTS codifica (
    dominio     TEXT NOT NULL,
    codice      TEXT NOT NULL,
    descrizione TEXT NOT NULL,
    PRIMARY KEY (dominio, codice)
);

-- Ragioni sociali dei venditori dall'export ARERA (Anagrafica Operatori).
-- La PIVA assente dall'export non ha riga: il nome resta NULL, mai derivato.
CREATE TABLE IF NOT EXISTS fornitore (
    piva            TEXT NOT NULL PRIMARY KEY,
    ragione_sociale TEXT NOT NULL
);

-- Parametri regolati dal CSV PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv.
-- `riferimento` è la data nel nome del file.
CREATE TABLE IF NOT EXISTS parametro (
    nome        TEXT NOT NULL,
    valore      TEXT,
    descrizione TEXT,
    riferimento TEXT NOT NULL,
    PRIMARY KEY (nome, riferimento)
);

-- PUN: una serie alla volta, mensile o giornaliera. `serie` dice quale è stata salvata.
CREATE TABLE IF NOT EXISTS pun (
    data            TEXT NOT NULL,   -- ISO 8601, giorno
    valore_eur_mwh  REAL,
    serie           TEXT NOT NULL,
    PRIMARY KEY (data, serie)
);

-- Registro delle esecuzioni dell'ETL.
CREATE TABLE IF NOT EXISTS etl_run (
    id                   INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    inizio               TEXT,
    fine                 TEXT,
    esito                TEXT,
    sorgente             TEXT,
    sha256               TEXT,
    n_offerte            INTEGER,
    percorsi_sconosciuti INTEGER,
    note                 TEXT
);

-- Tabella decisionale piatta: solo offerte attive allo snapshot, con etichette
-- decodificate e prezzi espliciti per unità e fascia (docs/architecture/database.md).
CREATE TABLE IF NOT EXISTS offerte_attive (
    nome                  TEXT,
    nome_fornitore        TEXT,
    tipo_cliente          TEXT,
    tipo_offerta          TEXT,
    ambito_geografico     TEXT,
    data_fine             TEXT,
    prezzo_f1_eur_kwh     REAL,
    prezzo_f2_eur_kwh     REAL,
    prezzo_f3_eur_kwh     REAL,
    prezzo_f23_eur_kwh    REAL,
    quota_fissa_eur_anno  REAL,
    quota_potenza_eur_kw  REAL,
    una_tantum_eur        REAL,
    struttura_fasce       TEXT,
    durata_mesi           INTEGER,
    indice                TEXT,
    coeff_indice          REAL,
    modalita_pagamento    TEXT,
    sconto_presente       INTEGER NOT NULL CHECK (sconto_presente IN (0, 1)),
    tipo_dispacciamento   TEXT,
    domestico_residente   TEXT,
    piva                  TEXT NOT NULL,
    cod_offerta           TEXT NOT NULL,
    url_offerta           TEXT,
    url_sito              TEXT,
    snapshot_date         TEXT NOT NULL,
    PRIMARY KEY (piva, cod_offerta)
);

CREATE INDEX IF NOT EXISTS idx_offerte_attive_cliente_offerta
    ON offerte_attive (tipo_cliente, tipo_offerta);
CREATE INDEX IF NOT EXISTS idx_offerte_attive_fasce
    ON offerte_attive (struttura_fasce);
CREATE INDEX IF NOT EXISTS idx_offerte_attive_ambito
    ON offerte_attive (ambito_geografico);
CREATE INDEX IF NOT EXISTS idx_offerte_attive_prezzo_f1
    ON offerte_attive (prezzo_f1_eur_kwh);
CREATE INDEX IF NOT EXISTS idx_offerte_attive_fornitore
    ON offerte_attive (nome_fornitore);

-- Una sola riga: freschezza e riferimenti di mercato dello snapshot corrente.
CREATE TABLE IF NOT EXISTS stato (
    snapshot_date      TEXT NOT NULL PRIMARY KEY,
    n_offerte_attive   INTEGER NOT NULL,
    ultimo_pun_mese    TEXT,
    ultimo_pun_eur_kwh REAL,
    lambda_perdite     REAL,
    fonte              TEXT NOT NULL
);
