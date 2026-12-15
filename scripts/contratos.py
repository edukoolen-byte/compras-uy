"""Datos de contratos cargados a mano desde la página (pestaña Estadísticas → Vencimientos).

La página abre un issue de GitHub con título "[contrato] ..." y un cuerpo de líneas "campo: valor".
Este script lee esos issues, arma docs/data/contratos_manual.json y cierra cada issue procesado
con un comentario. Si un mismo contrato se carga varias veces, vale el último.

Campos reconocidos: clave, compra, organismo, proveedor, rut, servicio, inicio (AAAA-MM-DD),
fin (AAAA-MM-DD), mensual (número), moneda (UYU/USD/UYI/EUR), nota, borrar (si).
"""
import os
import re
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm  # noqa: E402

ARCHIVO = os.path.join(cm.RAIZ, "docs", "data", "contratos_manual.json")
CAMPOS = {"clave", "compra", "organismo", "proveedor", "rut", "servicio", "inicio", "fin",
          "mensual", "moneda", "nota", "borrar"}


def parsear(cuerpo):
    datos = {}
    for linea in (cuerpo or "").splitlines():
        m = re.match(r"\s*[-*]?\s*([a-zA-Záéíóú_]+)\s*:\s*(.*?)\s*$", linea)
        if not m:
            continue
        k = cm.normalizar(m.group(1)).replace(" ", "_")
        if k in CAMPOS and m.group(2):
            datos[k] = m.group(2)
    for k in ("inicio", "fin"):
        if k in datos and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", datos[k]):
            m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", datos[k])
            datos[k] = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else None
    if "mensual" in datos:
        v = re.sub(r"[^\d,.\-]", "", datos["mensual"])
        if "," in v and "." in v:
            v = v.replace(".", "").replace(",", ".")
        elif "," in v:
            v = v.replace(",", ".")
        try:
            datos["mensual"] = float(v)
        except ValueError:
            datos.pop("mensual")
    if not datos.get("clave"):
        datos["clave"] = f"{datos.get('compra', '')}|{datos.get('rut') or datos.get('proveedor', '')}"
    return datos


def main():
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("Contratos manuales: sin credenciales (normal si se corre en forma local).")
        return
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    actuales = {x["clave"]: x for x in cm.cargar_json(ARCHIVO, [])}
    nuevos = 0
    pagina = 1
    while True:
        r = s.get(f"https://api.github.com/repos/{repo}/issues",
                  params={"state": "open", "per_page": 100, "page": pagina, "sort": "created", "direction": "asc"})
        r.raise_for_status()
        lote = r.json()
        if not lote:
            break
        for issue in lote:
            if "pull_request" in issue or not issue["title"].lower().startswith("[contrato]"):
                continue
            d = parsear(issue.get("body"))
            d["issue"] = issue["number"]
            d["cargado"] = issue["created_at"]
            if str(d.get("borrar", "")).lower() in ("si", "sí", "true", "1"):
                actuales.pop(d["clave"], None)
                texto = "Contrato borrado de los datos manuales."
            else:
                actuales[d["clave"]] = d
                texto = "Registrado. Se ve en Estadísticas → Vencimientos desde esta actualización."
            s.post(issue["comments_url"], json={"body": texto})
            s.patch(issue["url"], json={"state": "closed"})
            nuevos += 1
        pagina += 1
    if nuevos or not os.path.exists(ARCHIVO):
        cm.guardar_json(ARCHIVO, sorted(actuales.values(), key=lambda x: x["clave"]))
    print(f"Contratos manuales: {nuevos} issues procesados, {len(actuales)} contratos cargados.")


if __name__ == "__main__":
    main()
