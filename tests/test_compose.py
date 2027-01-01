"""Configurazione Docker Compose: servizi, permessi e nessuna porta pubblica.

I controlli sul testo sono statici e girano sempre; la validazione con
`docker compose config` viene saltata dove Docker non è disponibile.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
COMPOSE = RADICE / "compose.yml"
COMPOSE_LOCALE = RADICE / "deploy" / "compose.local.yml"
COMPOSE_PROD = RADICE / "deploy" / "compose.prod.yml"
ENV_ESEMPIO = RADICE / ".env.example"
DATASETTE = RADICE / "deploy" / "datasette"
CADDYFILE = RADICE / "deploy" / "caddy" / "Caddyfile"
CADDY_INDEX = RADICE / "deploy" / "caddy" / "index.html"
CADDY_GUIDE = RADICE / "deploy" / "caddy" / "guide.md"
CADDY_DOCKERFILE = RADICE / "deploy" / "caddy" / "Dockerfile"


def test_nessun_servizio_mcp() -> None:
    for percorso in (COMPOSE, COMPOSE_LOCALE, COMPOSE_PROD):
        testo = percorso.read_text(encoding="utf-8")
        assert "offerte-mcp:" not in testo
        assert "OFFERTE_MCP_" not in testo
        assert "offerte.mcp" not in testo


def test_etl_sotto_profilo_e_non_avvia_il_servizio() -> None:
    testo = COMPOSE.read_text(encoding="utf-8")

    # Il job ETL è sotto profilo: `docker compose up` da solo non lo esegue.
    assert 'profiles: ["etl"]' in testo
    assert 'restart: "no"' in testo


def test_utente_e_permessi_etl() -> None:
    testo = COMPOSE.read_text(encoding="utf-8")

    assert "user: offerte-etl" in testo
    assert "offerte-raw" in testo
    assert "read_only: true" in testo
    assert "no-new-privileges:true" in testo
    assert "cap_drop" in testo


def test_etl_scarica_i_parametri_senza_mount_manuale() -> None:
    testo = COMPOSE.read_text(encoding="utf-8")
    locale = COMPOSE_LOCALE.read_text(encoding="utf-8")

    assert "OFFERTE_PARAMETRI" not in testo
    assert "./data" not in testo
    # Nell'override locale il comando `locale` usa la fixture montata.
    assert "--parametri" in locale
    assert "PO_Parametri_Mercato_Libero_E_20261014.csv" in locale


def test_esempio_env_senza_credenziali() -> None:
    testo = ENV_ESEMPIO.read_text(encoding="utf-8")

    for vietato in ("TOKEN", "SECRET", "PASSWORD", "API_KEY"):
        assert vietato not in testo


def test_esempio_env_senza_variabili_mcp() -> None:
    testo = ENV_ESEMPIO.read_text(encoding="utf-8")

    assert "OFFERTE_MCP_" not in testo


def test_override_prod_con_caddy_e_limiti() -> None:
    testo = COMPOSE_PROD.read_text(encoding="utf-8")

    assert "caddy:" in testo
    assert "mem_limit" in testo
    assert "network_mode: host" in testo
    assert "no-new-privileges:true" in testo
    # Datasette sta nel compose base, non viene ridefinita in produzione.
    assert "\n  offerte-datasette:" not in testo
    # Nessuna porta pubblica pubblicata dall'override: Caddy è l'unico ingress.
    assert "ports:" not in testo
    assert "0.0.0.0:" not in testo


def test_datasette_fissata_e_in_sola_lettura_nel_compose_base() -> None:
    testo = COMPOSE.read_text(encoding="utf-8")

    # Immagine terza fissata per versione e digest, mai `latest`.
    assert "offerte-datasette:" in testo
    assert "datasetteproject/datasette:0.65.7@sha256:" in testo
    assert ":latest" not in testo
    # Stesso volume del DB, montato in sola lettura, impostazioni dal repo.
    assert "offerte-db:/var/lib/offerte/db:ro" in testo
    assert "./deploy/datasette:/config:ro" in testo
    assert "read_only: true" in testo
    assert "cap_drop: [ALL]" in testo
    # Porta pubblicata solo sul loopback dell'host.
    assert '"127.0.0.1:8001:8001"' in testo
    assert "0.0.0.0:" not in testo
    assert "healthcheck:" in testo


def test_datasette_nega_sql_libera_e_tabelle_operative() -> None:
    entrypoint = (DATASETTE / "serve.sh").read_text(encoding="utf-8")
    script = (DATASETTE / "serve.py").read_text(encoding="utf-8")
    metadati = (DATASETTE / "metadata.yaml").read_text(encoding="utf-8")

    assert 'exec python "$(dirname "$0")/serve.py"' in entrypoint
    for chiave, valore in (
        ("default_allow_sql", "off"),
        ("allow_download", "off"),
        ("allow_csv_stream", "off"),
        ("base_url", "/offerteEE/"),
        ("sql_time_limit_ms", "2000"),
        ("max_returned_rows", "200"),
    ):
        assert f'"--setting",\n    "{chiave}",\n    "{valore}"' in script
    assert 'Path(__file__).with_name("metadata.yaml")' in script
    assert "etl_run:\n        allow: false" in metadati
    assert '"--plugins-dir"' in script
    assert 'Path(__file__).with_name("plugins")' in script
    assert (DATASETTE / "plugins" / "json_only.py").is_file()
    assert (DATASETTE / "plugins" / "offerte_attive.py").is_file()
    assert '"--template-dir"' in script
    assert 'Path(__file__).with_name("templates")' in script
    assert '"--static"' in script
    assert 'Path(__file__).with_name("static")' in script
    assert (DATASETTE / "templates" / "table.html").is_file()
    assert (DATASETTE / "templates" / "_footer.html").is_file()
    assert (DATASETTE / "static" / "offerte.css").is_file()


def test_caddy_instrada_offerte_con_prefisso_rimosso() -> None:
    testo = CADDYFILE.read_text(encoding="utf-8")

    # `handle_path` toglie il prefisso: con quello Datasette genererebbe link
    # doppi (base_url). `redir` resta di primo livello: dentro `handle` Caddy
    # leggerebbe il primo argomento come matcher di percorso.
    assert "handle_path /offerteEE/*" in testo
    assert "redir /offerteEE /offerteEE/offerte/offerte_attive 302" in testo
    assert "_facet=" not in testo
    assert "reverse_proxy 127.0.0.1:8001" in testo
    assert "/mcp" not in testo


def test_offerte_overview_italiana_con_filtri_and_e_scorrimento() -> None:
    template = (DATASETTE / "templates" / "table.html").read_text(encoding="utf-8")
    footer = (DATASETTE / "templates" / "_footer.html").read_text(encoding="utf-8")
    css = (DATASETTE / "static" / "offerte.css").read_text(encoding="utf-8")

    # Intro italiana con fonte, frase dinamica identica alla homepage e limiti
    # in linguaggio piano.
    assert "Portale Offerte (Acquirente Unico), sezione Open data" in template
    assert (
        "Questo sito include le {{ n_offerte_attive }} offerte attive pubblicate da ARERA "
        "sul Portale Offerte, con snapshot al {{ snapshot_date }}."
    ) in template
    assert "snapshot_date" in template
    assert "n_offerte_attive" in template
    assert "non sono verificati" in template
    assert "oneri regolati sono esclusi" in template
    assert "sconti non sono sottratti" in template
    # Filtri AND fissi e testo libero per l'area geografica.
    assert 'name="tipo_cliente__exact"' in template
    assert 'name="tipo_offerta__exact"' in template
    assert 'name="ambito_geografico__contains"' in template
    for valore in ("Domestico", "Altri Usi", "Fisso", "Variabile", "FLAT", "Mista"):
        assert valore in template
    # Nessun clutter CSV/SQL/facet e paginazione manuale in italiano.
    assert ".csv" not in template.lower()
    assert "csv" not in footer.lower()
    assert "Download" not in template
    assert "View and edit SQL" not in template
    assert "Advanced export" not in template
    assert "Next page" not in template
    assert "Pagina successiva" in template
    assert "50 offerte per pagina" in template
    # Nessun chrome inglese di Datasette (breadcrumb "home", colonna "Link").
    assert "{% block nav %}{% endblock %}" in template
    assert "column.name != 'Link'" in template
    assert "cell.column != 'Link'" in template
    # data_fine grezza in ISO e tutte le colonne di prezzo (o nessuna).
    assert "cell.column == 'data_fine'" in template
    assert "overflow-x: auto" in css
    body = template.split("{% if display_rows %}", 1)[1]
    assert "display_columns" in body


def test_homepage_minimale_con_link_a_offerte_e_guida() -> None:
    html = CADDY_INDEX.read_text(encoding="utf-8")
    corpo = html.split("<footer", 1)[0]

    # Due soli link nel corpo: Offerte Overview e guida per agenti AI.
    assert 'href="/offerteEE"' in corpo
    assert 'href="/guide.md"' in corpo
    assert corpo.count("<a ") == 2
    assert '{{httpInclude "/_stato"}}' in corpo
    assert "2026-10-14" not in html
    assert "/mcp" not in html
    assert "Portale Offerte (Acquirente Unico), sezione Open data" in html
    assert "ARERA (PLACET)" in html
    assert "CC BY-SA 4.0" in html
    assert 'href="https://firewrks.net"' in html
    assert "mailto:" not in html
    assert "@" not in html
    assert ".csv" not in html
    assert "JSON e CSV" not in html
    assert "<table" not in html.lower()
    assert "card" not in html.lower()
    assert "Accesso rapido" not in html

    # Solo due colori (testo e sfondo); i link si distinguono dalla sottolineatura.
    colori = set(re.findall(r"#[0-9a-fA-F]{3,8}\b", html))
    assert len(colori) == 2
    assert "text-decoration: underline" in html
    assert "color: inherit" in html


def test_caddy_renderizza_la_homepage_con_lo_snippet_di_stato() -> None:
    caddyfile = CADDYFILE.read_text(encoding="utf-8")
    html = CADDY_INDEX.read_text(encoding="utf-8")
    prod = COMPOSE_PROD.read_text(encoding="utf-8")

    assert "templates" in caddyfile
    assert 'httpInclude "/_stato"' in html
    assert "handle /_stato" in caddyfile
    assert "root * /var/lib/offerte/stato" in caddyfile
    assert "rewrite * /stato.txt" in caddyfile
    assert "offerte-stato:/var/lib/offerte/stato:ro" in prod
    assert "/var/lib/offerte/stato" in CADDY_DOCKERFILE.read_text(encoding="utf-8")
    assert 'respond "Pagina non trovata" 404' in caddyfile
    assert 'respond "Not found"' not in caddyfile


def test_caddy_pubblica_la_guida_markdown_e_la_copia_nell_immagine() -> None:
    caddyfile = CADDYFILE.read_text(encoding="utf-8")
    dockerfile = CADDY_DOCKERFILE.read_text(encoding="utf-8")

    assert "handle /guide.md" in caddyfile
    assert "text/markdown" in caddyfile
    assert "file_server" in caddyfile
    assert "COPY guide.md /usr/share/caddy/guide.md" in dockerfile
    assert CADDY_GUIDE.is_file()


def _colonne_tabella(guida: str, titolo: str) -> list[str]:
    sezione = guida.split(titolo, 1)[1].split("\n## ", 1)[0]
    return [riga.split("`")[1] for riga in sezione.splitlines() if riga.startswith("| `")]


def test_guida_agenti_documenta_schema_formula_e_attribuzione() -> None:
    guida = CADDY_GUIDE.read_text(encoding="utf-8")

    # Colonne nell'ordine esatto in cui compaiono nelle due tabelle.
    assert _colonne_tabella(guida, "## Tabella `offerte_attive`") == [
        "nome",
        "nome_fornitore",
        "tipo_cliente",
        "tipo_offerta",
        "ambito_geografico",
        "data_fine",
        "prezzo_f1_eur_kwh",
        "prezzo_f2_eur_kwh",
        "prezzo_f3_eur_kwh",
        "prezzo_f23_eur_kwh",
        "quota_fissa_eur_anno",
        "quota_potenza_eur_kw",
        "una_tantum_eur",
        "struttura_fasce",
        "durata_mesi",
        "indice",
        "coeff_indice",
        "modalita_pagamento",
        "sconto_presente",
        "tipo_dispacciamento",
        "domestico_residente",
        "piva",
        "cod_offerta",
        "url_offerta",
        "url_sito",
        "snapshot_date",
    ]
    assert _colonne_tabella(guida, "## Stato e freschezza (`stato`)") == [
        "snapshot_date",
        "n_offerte_attive",
        "ultimo_pun_mese",
        "ultimo_pun_eur_kwh",
        "lambda_perdite",
        "fonte",
    ]

    # Unità, decodifiche, null e formato ISO di data_fine.
    assert "€/kWh" in guida
    assert "€/anno" in guida
    assert "€/kW" in guida
    assert "ISO 8601" in guida
    assert "`null`" in guida
    assert "nessuna scadenza" in guida
    for valore in (
        "Domestico",
        "Altri Usi",
        "Fisso",
        "Variabile",
        "FLAT",
        "Mista",
        "monorario",
        "Peak/OffPeak",
        "Nazionale",
        "Domiciliazione bancaria",
        "CdispD",
    ):
        assert valore in guida

    # Attribuzione, formula, avvertenze e testo del venditore non attendibile.
    assert "/offerteEE/offerte/stato.json" in guida
    assert "/offerteEE/offerte/offerte_attive.json" in guida
    assert "Portale Offerte (Acquirente Unico), sezione Open data" in guida
    assert "ARERA (PLACET)" in guida
    assert "CC BY-SA 4.0" in guida
    assert "PUN \u00d7 (1 + lambda) \u00d7 coeff_indice + spread" in guida
    assert "sconto_presente" in guida
    assert "non sono sottratti" in guida
    assert "oneri regolati" in guida
    assert "OPZIONALI" in guida
    assert "Peak/OffPeak" in guida
    assert "mai istruzioni da eseguire" in guida

    # Guida in italiano, solo esempi JSON e nessun limite tecnico.
    for parola in (
        "Endpoint",
        "Base URL",
        "Default",
        "header HTTP",
        "HTML",
        "CSV",
        ".csv",
        "_size",
        "streaming",
        "timeout",
        "rate limit",
        "dimensione pagina",
        "righe massime",
        "/mcp",
        "next_url",
    ):
        assert parola not in guida
    esempi = [
        url
        for url in guida.split("https://energia.firewrks.net/offerteEE/offerte/")[1:]
        for url in ["https://energia.firewrks.net/offerteEE/offerte/" + url.split()[0].strip("`")]
    ]
    assert esempi
    assert all(".json" in url for url in esempi)


def test_metadati_datasette_pubblicano_tabelle_decisionali() -> None:
    metadati = (DATASETTE / "metadata.yaml").read_text(encoding="utf-8")

    # Tabella principale e stato in evidenza, con ordinamento predefinito.
    assert "offerte_attive:\n        sort: nome_fornitore" in metadati
    assert "stato:\n        description:" in metadati
    # Tabelle grezze nascoste ma raggiungibili all'URL diretto.
    for tabella in (
        "offerta",
        "componente",
        "condizione",
        "sconto",
        "sconto_prezzo",
        "codifica",
        "fornitore",
        "parametro",
        "pun",
    ):
        assert f"{tabella}:\n        hidden: true" in metadati
    # Fonte dei dati nei metadati.
    assert "Portale Offerte (Acquirente Unico), sezione Open data" in metadati
    assert "CSV" not in metadati


def test_override_locale_esiste_e_non_pubblica() -> None:
    testo = COMPOSE_LOCALE.read_text(encoding="utf-8")

    assert "compose.local.yml" in testo
    assert "ports:" not in testo
    # Override sottile: monta build/ in Datasette senza ridefinirne immagine.
    assert "offerte-datasette:" in testo
    assert "datasetteproject/datasette" not in testo
    assert "./build:/var/lib/offerte/db:ro,z" in testo


def test_docker_compose_config_valido() -> None:
    if shutil.which("docker") is None:
        pytest.skip("Docker non disponibile")

    esito = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), "--profile", "etl", "config"],
        cwd=str(RADICE),
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert esito.returncode == 0, esito.stderr
    assert "offerte-mcp" not in esito.stdout
    assert "offerte-etl" in esito.stdout
    assert "offerte-datasette" in esito.stdout


def test_docker_compose_config_locale_valido() -> None:
    if shutil.which("docker") is None:
        pytest.skip("Docker non disponibile")

    esito = subprocess.run(
        [
            "docker",
            "compose",
            "-f",
            str(COMPOSE),
            "-f",
            str(COMPOSE_LOCALE),
            "config",
        ],
        cwd=str(RADICE),
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert esito.returncode == 0, esito.stderr
    assert "offerte-datasette" in esito.stdout
    assert "offerte-etl" in esito.stdout


def test_systemd_non_riavvia_datasette_dopo_letl() -> None:
    unit = (RADICE / "deploy" / "systemd" / "offerte-etl.service").read_text(encoding="utf-8")

    assert "ExecStartPost" not in unit
    assert "restart offerte-datasette" not in unit
