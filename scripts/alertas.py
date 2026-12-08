"""Alertas: crea un 'issue' en GitHub por cada novedad relevante.
GitHub le manda automáticamente un mail al dueño del repositorio."""
import os

import requests

import common as cm

ETIQUETA = {
    "tender": "Nuevo llamado",
    "award": "Adjudicación",
    "tenderCancellation": "Llamado cancelado",
}


def _fmt_fecha(iso):
    if not iso:
        return "-"
    return f"{iso[8:10]}/{iso[5:7]}/{iso[0:4]} {iso[11:16]}".strip()


def _cuerpo(tag, c):
    lineas = [
        f"**Organismo:** {c['organismo']}",
        f"**Procedimiento:** {c['titulo']} ({c['tipo'] or '-'})",
        f"**Objeto:** {c['descripcion'] or '-'}",
        f"**Rubros:** {', '.join(_grupos(c) or c['categorias'])}",
        f"**Apertura:** {_fmt_fecha(c.get('apertura'))} (UTC)",
        "",
        "**Ítems:**",
    ]
    for it in c["items"][:15]:
        lineas.append(f"- {it['desc']} — {it.get('cant') or ''} {it.get('unidad') or ''}")
    if tag == "award":
        lineas.append("")
        lineas.append("**Adjudicado a:**")
        for a in c["adjudicaciones"]:
            totales = {}
            for it in a["items"]:
                if it.get("total") is not None:
                    totales[it.get("moneda") or "?"] = totales.get(it.get("moneda") or "?", 0) + it["total"]
            tot = ", ".join(f"{m} {v:,.0f}" for m, v in totales.items()) or "monto no informado"
            lineas.append(f"- {a['proveedor']}: {tot}")
        usd = cm.total_usd(c, _CFG.get("alertas", {}).get("cotizaciones_uyu", {}))
        if usd is not None:
            lineas.append(f"**Total aprox. en USD:** {usd:,.0f}")
    lineas += ["", f"[Ver en ARCE]({c['url']})"]
    for d in c.get("documentos", [])[:3]:
        lineas.append(f"[{d['titulo']}]({d['url']})")
    return "\n".join(lineas)


def _califica(tag, c, cfg):
    """True si la novedad supera el monto mínimo configurado."""
    minimo = float(cfg.get("monto_minimo_usd") or 0)
    if not minimo:
        return True
    if tag == "award":
        usd = cm.total_usd(c, cfg.get("cotizaciones_uyu", {}))
        return usd is not None and usd >= minimo
    # llamados y cancelaciones: ARCE no publica presupuesto, se usa el tipo de procedimiento
    return (c.get("tipo") or "") in set(cfg.get("procedimientos_llamado", []))


_CFG = cm.cargar_json(cm.ARCHIVO_RUBROS, {})
_CAT_GRUPO = {x["id"]: x.get("grupo", "") for x in _CFG.get("categorias", [])}
_GRUPO_NOMBRE = {g["id"]: g["nombre"] for g in _CFG.get("grupos", [])}


def _grupos(c):
    return sorted({_GRUPO_NOMBRE.get(_CAT_GRUPO.get(k), "") for k in c["categorias"]} - {""})


def enviar(eventos, cfg):
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    permitidas = set(cfg.get("categorias", []))
    maximo = int(cfg.get("maximo_por_corrida", 15))

    unicos = {}
    for tag, c in eventos:
        if tag not in ETIQUETA or not set(c["categorias"]) & permitidas:
            continue
        if not _califica(tag, c, cfg):
            continue
        unicos[(c["id"], tag)] = (tag, c)
    pendientes = list(unicos.values())
    print(f"Novedades que califican para alerta: {len(pendientes)}")

    if not cfg.get("activas", True) or not token or not repo:
        print("Alertas desactivadas o sin credenciales (normal si se corre en forma local).")
        return pendientes
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    url = f"https://api.github.com/repos/{repo}/issues"
    for tag, c in pendientes[:maximo]:
        titulo = f"{ETIQUETA[tag]}: {c['organismo']} — {(c['descripcion'] or c['titulo'])[:90]}"
        r = s.post(url, json={"title": titulo, "body": _cuerpo(tag, c),
                              "labels": [ETIQUETA[tag]] + _grupos(c)})
        print(f"Alerta '{titulo}': {r.status_code}")
    if len(pendientes) > maximo:
        resto = "\n".join(f"- {ETIQUETA[t]}: {c['organismo']} — {c['descripcion'][:80]} ({c['url']})"
                          for t, c in pendientes[maximo:])
        s.post(url, json={"title": f"{len(pendientes) - maximo} novedades más", "body": resto})
    return pendientes
