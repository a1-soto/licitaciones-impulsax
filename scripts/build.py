"""Builds the tender database, the Markdown documents and the data file read by index.html.

Usage: python3 scripts/build.py
Input: data/day.json (output of fetch.py) and data/sheets.json (the four blocks, read from PCAP/PPT).
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIMIT = 70000
CPV = re.compile(r"^(72|48|73)|^79822500|^79342")
WORDS = re.compile(r"\bweb\b|p[aá]gina|portal|software|programari|inform[aáà]ti|aplicaci[oó]|aplicatiu|\bapps?\b|inteligencia artificial|"
                   r"intel·lig[eè]ncia artificial|\bIA\b|chat ?bot|asistente virtual|plataforma (digital|tecnol|online|de gesti)|"
                   r"sede electr[oó]nica|digitalizaci|SaaS|licencias|llic[eè]ncies|\bERP\b|\bCRM\b|sistema de (informaci|gesti[oó]n)|"
                   r"machine learning|ciberseg|hosting|webgune|aplikazio", re.I)
# Manual review of the keyword matches under the limit. Key: expediente.
BORDERLINE = {
    "PR-2027-50": "Servicio de gestión documental (anonimizar documentos del portal de transparencia); no pide desarrollar software.",
    "2026-02": "Comunicación y gestión del entorno digital de un proyecto de datos; el objeto principal es comunicación.",
    "CMENOR/2026/CONSE/024": "Comunicación mediante la web y X; contrato menor ya resuelto.",
}
DISCARDED = {
    "CMENOR/2026/FIBHGM": "Hardware.",
    "EA0414": "Logística y distribución de material.",
    "1218494D": "Campaña de promoción comercial; no es desarrollo ni software.",
}
DISCARD_BY_TITLE = [("Equipo informático para el grupo", "Hardware, contrato menor."), ("apoyo logístico", "Logística y distribución."),
                    ("Acuerdo Marco, es el suministro de equipos", "Hardware; valor estimado superior al límite."), ("Londres - Linea", "Línea de internet y firewall."),
                    ("sostenibilidad urbana", "Consultoría de sostenibilidad."), ("fauna invertebrada", "Estudio de fauna."),
                    ("Cieza florece", "Campaña de promoción comercial."), ("electrodomésticos", "Hardware y electrodomésticos."),
                    ("megafonía", "Equipo de megafonía.")]
GROUPS = {"desarrollo": "Desarrollo web, IA y oficina técnica", "software": "Software como servicio y mantenimiento de aplicaciones",
          "licencias": "Licencias y suscripciones de software", "mantenimiento": "Mantenimiento informático"}


def money(item):
    value = item["without_tax"] if item["without_tax"] not in (None, "0") else item["estimated"]
    return float(value) if value else None


def eur(value):
    return "no consta" if value is None else f"{float(value):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def when(item):
    date, time = item["deadline"]
    return f"{date[8:10]}/{date[5:7]}/{date[:4]} {(time or '')[:5]}" if date else "no consta"


def first_notice(item):
    return min((d for t, _, d in item["notices"] if t == "DOC_CN"), default=None)


def cpvs(item):
    return item["cpv"] + [c for lot in item["lots"] for c in lot["cpv"]]


def matches(item):
    text = " ".join([item["title"] or ""] + [lot["name"] or "" for lot in item["lots"]])
    return bool(WORDS.search(text)) or any(CPV.search(c) for c in cpvs(item))


def collect(data):
    day = data["day"]
    published = [i for i in data["items"] if first_notice(i) == day]
    found = [i for i in published if matches(i)]
    detail = json.loads((ROOT / "data/sheets.json").read_text(encoding="utf-8"))
    chosen = []
    for d in detail:
        hits = [i for i in published if i["expediente"] == d["exp"]]
        assert hits, f"{d['exp']} is not among the tenders first published on {day}"
        assert money(hits[0]) < LIMIT, f"{d['exp']} is not under the limit"
        chosen.append(d | {"item": hits[0]})
    used = {d["exp"] for d in detail}
    rest = []
    for i in published:
        e = i["expediente"]
        if e in used or not (i in found or e in BORDERLINE):
            continue
        if e in BORDERLINE:
            rest.append(("Frontera", BORDERLINE[e], i))
        elif money(i) is not None and money(i) >= LIMIT:
            rest.append(("Descartada", "Importe igual o superior a 70.000 € sin IVA.", i))
        else:
            reason = DISCARDED.get(e) or next((r for t, r in DISCARD_BY_TITLE if t.lower() in i["title"].lower()), None)
            rest.append(("Descartada", reason or "Coincide por CPV o palabra clave, pero el objeto no es web, software ni IA.", i))
    # Specifications published that day without a tender notice: shown as borderline, never silently dropped.
    rest += [("Frontera", "Pliegos publicados el 24 sin anuncio de licitación en el feed.", i) for i in data["items"]
             if not first_notice(i) and any(t == "DOC_CD" and d == day for t, _, d in i["notices"])
             and money(i) is not None and money(i) < LIMIT and matches(i)]
    rectified = [i for i in data["items"] if first_notice(i) and first_notice(i) < day
                 and any(t == "DOC_CN" and d == day for t, _, d in i["notices"])
                 and money(i) is not None and money(i) < LIMIT
                 and (any(c.startswith(("72", "48")) for c in cpvs(i)) or re.search(r"software|inform[aá]ti|aplicaci|\bweb\b|licencias", i["title"], re.I))]
    return published, chosen, rest, rectified


def stats_lines(data, published, chosen, rest):
    s = data["stats"]
    return [("Entradas leídas en los tres feeds", sum(v["entries_read"] for v in s.values())),
            ("Con algún anuncio fechado el 24/11/2026", sum(v["with_notice_that_day"] for v in s.values())),
            ("Con su primer anuncio de licitación ese día", len(published)),
            ("Revisadas por CPV o palabras clave", len(chosen) + len(rest)),
            ("Incluidas (web, software o IA, menos de 70.000 € sin IVA)", len(chosen))]


NOTES = [
    "Fuente: feeds ATOM de datos abiertos de la Plataforma de Contratación del Sector Público (perfiles del contratante, plataformas agregadas y contratos menores), recorridos hasta el 29/11/2026.",
    "\"Publicada el 24\" = el primer anuncio de licitación (DOC_CN) tiene esa fecha. \"Inferior a 70.000 €\" = presupuesto base sin IVA; algunas superan esa cifra con IVA o con prórrogas.",
    "TED (diario oficial europeo) y las plataformas que no agregan al feed no se han consultado por separado.",
    "Los números de página son los del PDF. Los pliegos se leyeron por secciones: antes de presentar una oferta hay que revisar el documento completo.",
    "El robots.txt del portal de la Plataforma prohíbe el rastreo general. Se usaron sus feeds de datos abiertos y se descargaron, de uno en uno, los pliegos que esos feeds enlazan.",
]


def clean(text):
    return " ".join(text.split()).replace("|", "/")


def sheet(n, d):
    i = d["item"]
    docs = " · ".join(f"[{x['kind']}]({x['url']})" for x in i["documents"] if x["kind"] in ("PCAP", "PPT") and x["url"])
    flag = f"> Tiene {len(d['issues'])} incidencia(s): [ver detalle](incidencias.md#ficha-{n})." if d["issues"] else "> Sin incidencias."
    out = ["", f'<a id="ficha-{n}"></a>', f"### {n}. {d['name']}", "", flag, "",
           f"- **Expediente:** {i['expediente']}", f"- **Órgano:** {i['organo']}", f"- **Título:** {clean(i['title'])}",
           f"- **Enlace:** {i['link']}", f"- **Pliegos:** {docs or 'no disponibles en el feed'}", "",
           "#### Qué piden", d["que"], "", "#### Cuánto pagan",
           f"- Sin IVA: {d['sin']}", f"- Con IVA: {d['con']}", f"- Duración: {d['dur']}", f"- Prórrogas: {d['pro']}", f"- Forma de pago: {d['pago']}", "",
           "#### Baremo", "| Criterio | Puntos | Cómo se calcula |", "|---|---|---|"]
    out += [f"| {a} | {b} | {c} |" for a, b, c in d["baremo"]]
    return out + [f"\n**Baja anormal o temeraria:** {d['anormal']}", "", "#### Cierre", f"- Fecha y hora: **{when(i)}** (anuncio)", f"- Dónde: {d['donde']}"]


def table(rows):
    out = ["| Expediente | Órgano | Título | Sin IVA | Motivo |", "|---|---|---|---|---|"]
    return out + [f"| {i['expediente']} | {clean(i['organo'])} | [{clean(i['title'])[:140]}]({i['link']}) | {eur(money(i))} | {r} |" for r, i in rows]


def documents(stats, ordered, rest, rectified):
    main = ["# Licitaciones del 24/11/2026", "", "Web, software e inteligencia artificial, con presupuesto base sin IVA inferior a 70.000 €.", "",
            "| # | Licitación | Sin IVA | Cierre | Incidencias |", "|---|---|---|---|---|"]
    main += [f"| {n} | [{d['name']}](#ficha-{n}) | {eur(money(d['item']))} | {when(d['item'])} | {len(d['issues']) or '—'} |" for n, d in ordered]
    for title, group in (("Completas", [x for x in ordered if not x[1]["issues"]]), ("Con incidencias", [x for x in ordered if x[1]["issues"]])):
        main += ["", f"## {title} ({len(group)})"]
        for n, d in group:
            main += sheet(n, d)

    inc = ["# Incidencias", "", "**Falta**: un dato que pide el reto no está. **Aviso**: está, con una reserva.", "", "## Por tipo", "",
           "| Tipo | Fichas |", "|---|---|"]
    kinds = {}
    for n, d in ordered:
        for x in d["issues"]:
            kinds.setdefault(x["type"], set()).add(n)
    inc += [f"| {k} | {', '.join(f'[{n}](#ficha-{n})' for n in sorted(v))} |" for k, v in sorted(kinds.items())]
    inc += ["", "## Por licitación"]
    for n, d in ordered:
        if d["issues"]:
            inc += ["", f'<a id="ficha-{n}"></a>', f"### [{n}. {d['name']}](licitaciones.md#ficha-{n})", ""]
            inc += [f"- **{x['level']} · {x['type']}:** {x['text']}" for x in d["issues"]]
    inc += ["", f"## Casos frontera ({sum(k == 'Frontera' for k, _, _ in rest)})", ""] + table([(r, i) for k, r, i in rest if k == "Frontera"])
    inc += ["", f"## Publicadas antes y con un nuevo anuncio el 24/11 ({len(rectified)})", ""]
    inc += table([(f"Primer anuncio: {first_notice(i)}", i) for i in rectified])
    inc += ["", f"## Revisadas y descartadas ({sum(k == 'Descartada' for k, _, _ in rest)})", ""] + table([(r, i) for k, r, i in rest if k == "Descartada"])
    credit = ["", "---", "© 2026 Angelica Soto. Todos los derechos reservados. Ver [LICENSE](../LICENSE)."]
    main += credit
    inc += credit
    (ROOT / "docs/licitaciones.md").write_text("\n".join(main) + "\n", encoding="utf-8")
    (ROOT / "docs/incidencias.md").write_text("\n".join(inc) + "\n", encoding="utf-8")


def database(stats, published, ordered, rest, rectified):
    def row(kind, reason, i, detail=None):
        return {"kind": kind, "reason": reason, "exp": i["expediente"], "organo": i["organo"], "title": " ".join(i["title"].split()),
                "link": i["link"], "amount": money(i), "close": when(i), "cpv": ", ".join(sorted(set(cpvs(i))))[:60], "d": detail}

    rows = [row("Incluida", GROUPS[d["group"]], d["item"], {k: v for k, v in d.items() if k != "item"} | {"n": n,
                "docs": [x for x in d["item"]["documents"] if x["kind"] in ("PCAP", "PPT") and x["url"]]}) for n, d in ordered]
    rows += [row(k, r, i) for k, r, i in rest]
    rows += [row("Nuevo anuncio", f"Primer anuncio: {first_notice(i)}", i) for i in rectified]
    seen = {(r["exp"], r["organo"]) for r in rows}
    rows += [row("Resto del día", "Sin coincidencia de CPV ni palabras clave.", i) for i in published if (i["expediente"], i["organo"]) not in seen]
    payload = json.dumps({"rows": rows, "stats": stats, "notes": NOTES}, ensure_ascii=False, separators=(",", ":"))
    (ROOT / "data/tenders.js").write_text(f"window.DATA = {payload};\n", encoding="utf-8")


if __name__ == "__main__":
    data = json.loads((ROOT / "data/day.json").read_text(encoding="utf-8"))
    published, chosen, rest, rectified = collect(data)
    ordered = list(enumerate((d for g in GROUPS for d in chosen if d["group"] == g), 1))
    stats = stats_lines(data, published, chosen, rest)
    documents(stats, ordered, rest, rectified)
    database(stats, published, ordered, rest, rectified)
    print(f"published {len(published)}, included {len(chosen)}, with issues {sum(bool(d['issues']) for d in chosen)}, "
          f"borderline {sum(k == 'Frontera' for k, _, _ in rest)}, discarded {sum(k == 'Descartada' for k, _, _ in rest)}, re-announced {len(rectified)}")
