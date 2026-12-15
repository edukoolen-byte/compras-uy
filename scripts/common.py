"""Funciones compartidas: descarga, lectura de releases OCDS de ARCE,
clasificación por rubro y base de datos (archivos JSON)."""
import json
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVO_COMPRAS = os.path.join(RAIZ, "docs", "data", "compras.json")
ARCHIVO_META = os.path.join(RAIZ, "docs", "data", "meta.json")
ARCHIVO_CODIGOS = os.path.join(RAIZ, "docs", "data", "codigos.json")
ARCHIVO_ESTADO = os.path.join(RAIZ, "data", "estado.json")
ARCHIVO_RUBROS = os.path.join(RAIZ, "config", "rubros.json")

BASE = "http://www.comprasestatales.gub.uy"
URL_RSS = BASE + "/ocds/rss"
URL_RELEASE = BASE + "/ocds/release/{}"
URL_DETALLE = "https://www.comprasestatales.gub.uy/consultas/detalle/id/{}"

SESION = requests.Session()
SESION.headers["User-Agent"] = "monitor-compras-higiene-urbana/1.0 (uso personal)"


# ---------------------------------------------------------------- red
def descargar(url, intentos=4, timeout=60, binario=False):
    ultimo = None
    for i in range(intentos):
        try:
            r = SESION.get(url, timeout=timeout)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.content if binario else r.text
        except Exception as e:  # noqa: BLE001
            ultimo = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"No se pudo descargar {url}: {ultimo}")


def leer_rss(url=URL_RSS):
    """Devuelve lista de (release_id, id_compra, categoria, fecha) del feed."""
    texto = descargar(url, timeout=180)
    if not texto:
        return []
    raiz = ET.fromstring(texto.encode("utf-8") if isinstance(texto, str) else texto)
    salida = []
    for it in raiz.iter("item"):
        guid = (it.findtext("guid") or "").strip()
        titulo = it.findtext("title") or ""
        m = re.search(r"id_compra:(\d+)", titulo)
        salida.append({
            "release": guid,
            "compra": m.group(1) if m else None,
            "tipo": (it.findtext("category") or "").strip(),
            "fecha": (it.findtext("pubDate") or "").strip(),
        })
    return salida


def bajar_release(release_id):
    texto = descargar(URL_RELEASE.format(release_id))
    if not texto:
        return []
    paquete = json.loads(texto)
    return paquete.get("releases", [])


# ---------------------------------------------------------------- texto
def normalizar(t):
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t.lower()).strip()


class Clasificador:
    def __init__(self, ruta=ARCHIVO_RUBROS):
        with open(ruta, encoding="utf-8") as f:
            self.config = json.load(f)
        self.cats = []
        for c in self.config["categorias"]:
            self.cats.append({
                "id": c["id"],
                "inc": [re.compile(p) for p in c.get("incluir", [])],
                "exc": [re.compile(p) for p in c.get("excluir", [])],
                "codigos": {str(x) for x in c.get("codigos", [])},
                "residual": c.get("solo_si_no_hay_otra", False),
                "org": None,
            })
            po = c.get("por_organismo")
            if po:
                self.cats[-1]["org"] = {
                    "re": re.compile(po["organismo"]),
                    "inc": [re.compile(x) for x in po.get("incluir", [])],
                    "exc": [re.compile(x) for x in po.get("excluir", [])],
                }

    def texto(self, texto, codigo=None, organismo=""):
        """Categorías que aplican a un texto (y opcionalmente un código y organismo)."""
        n = normalizar(texto)
        org = normalizar(organismo)
        encontradas = []
        for c in self.cats:
            if c["residual"]:
                continue
            if self._aplica(c, n, codigo) or self._aplica_org(c, n, org):
                encontradas.append(c["id"])
        if not encontradas:
            for c in self.cats:
                if c["residual"] and self._aplica(c, n, codigo):
                    encontradas.append(c["id"])
        return encontradas

    @staticmethod
    def _aplica_org(c, n, org):
        o = c.get("org")
        if not o or not org or not o["re"].search(org):
            return False
        if any(p.search(n) for p in o["exc"]):
            return False
        return any(p.search(n) for p in o["inc"])

    @staticmethod
    def _aplica(c, n, codigo):
        if codigo is not None and str(codigo) in c["codigos"]:
            return True
        if any(p.search(n) for p in c["exc"]):
            return False
        return any(p.search(n) for p in c["inc"])

    def compra(self, c):
        """Clasifica una compra completa. Marca cada ítem y devuelve categorías."""
        cats = set()
        org = c.get("organismo", "")
        for it in c.get("items", []):
            it["cat"] = self.texto(it.get("desc", ""), it.get("cod"), org)
            cats.update(it["cat"])
        for a in c.get("adjudicaciones", []):
            for it in a.get("items", []):
                it["cat"] = self.texto(it.get("desc", ""), it.get("cod"), org)
                cats.update(it["cat"])
        cats.update(self.texto(c.get("descripcion", ""), None, org))
        # "otros" solo si no hay otra categoría más específica
        if len(cats) > 1:
            cats.discard("otros")
        orden = [x["id"] for x in self.cats]
        c["categorias"] = [x for x in orden if x in cats]
        return c["categorias"]


# ---------------------------------------------------------------- releases
TIPOS = {
    "tender": "Llamado",
    "tenderUpdate": "Aclaración",
    "tenderAmendment": "Ajuste del llamado",
    "tenderCancellation": "Cancelación",
    "award": "Adjudicación",
    "awardUpdate": "Ajuste de adjudicación",
}


def id_compra(rel):
    ocid = rel.get("ocid") or ""
    return ocid.rsplit("-", 1)[-1] if ocid else None


def _item(it):
    unidad = it.get("unit") or {}
    valor = unidad.get("value") or {}
    cls = it.get("classification") or {}
    d = {
        "desc": (it.get("description") or cls.get("description") or "").strip(),
        "cod": cls.get("id"),
        "cant": it.get("quantity"),
        "unidad": unidad.get("name"),
    }
    if valor.get("amount") is not None:
        d["precio"] = valor.get("amount")
        d["moneda"] = valor.get("currency")
        try:
            d["total"] = round(float(valor["amount"]) * float(it.get("quantity") or 1), 2)
        except (TypeError, ValueError):
            pass
    return d


def compra_vacia(cid):
    return {
        "id": cid, "titulo": "", "descripcion": "", "organismo": "", "organismo_id": "",
        "tipo": "", "estado": "", "publicado": None, "apertura": None,
        "items": [], "adjudicaciones": [], "documentos": [], "eventos": [],
        "categorias": [], "url": URL_DETALLE.format(cid),
    }


def aplicar_release(c, rel):
    """Incorpora un release OCDS a la compra c (dict). Devuelve True si cambió algo."""
    rid = rel.get("id")
    tag = (rel.get("tag") or [""])[0]
    fecha = rel.get("date")
    if any(e["release"] == rid for e in c["eventos"]):
        return False
    c["eventos"].append({"release": rid, "tipo": tag, "fecha": fecha})
    c["eventos"].sort(key=lambda e: e.get("fecha") or "")

    comprador = rel.get("buyer") or {}
    if comprador.get("name"):
        c["organismo"] = comprador["name"].strip()
        c["organismo_id"] = comprador.get("id", "")

    t = rel.get("tender")
    if t:
        c["titulo"] = t.get("title") or c["titulo"]
        c["descripcion"] = (t.get("description") or c["descripcion"] or "").strip()
        c["tipo"] = t.get("procurementMethodDetails") or c["tipo"]
        if t.get("status"):
            c["estado"] = t["status"]
        if t.get("items"):
            c["items"] = [_item(i) for i in t["items"]]
        periodo = t.get("tenderPeriod") or {}
        if periodo.get("endDate"):
            c["apertura"] = periodo["endDate"]
        if tag == "tender" and not c["publicado"]:
            c["publicado"] = periodo.get("startDate") or fecha
        docs = t.get("documents") or []
        for d in docs:
            url = d.get("url")
            if url and all(x["url"] != url for x in c["documentos"]):
                c["documentos"].append({"url": url, "titulo": d.get("title") or d.get("documentType") or "Documento"})
    if tag == "tenderCancellation":
        c["estado"] = "cancelled"

    for a in rel.get("awards") or []:
        sup = (a.get("suppliers") or [{}])[0]
        adj = {
            "id": a.get("id"),
            "fecha": a.get("date") or fecha,
            "estado": a.get("status"),
            "proveedor": (sup.get("name") or "").strip(),
            "proveedor_id": sup.get("id"),
            "items": [_item(i) for i in a.get("items") or []],
            "release": rid,
        }
        c["adjudicaciones"] = [x for x in c["adjudicaciones"] if x.get("id") != adj["id"]]
        c["adjudicaciones"].append(adj)
        if tag == "award" and c["estado"] in ("", "active"):
            c["estado"] = "awarded"
    if not c["publicado"]:
        c["publicado"] = fecha
    return True


# ---------------------------------------------------------------- base
def cargar_json(ruta, defecto):
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    return defecto


def guardar_json(ruta, datos, compacto=False):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        if compacto:
            json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(datos, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)


def cargar_base():
    lista = cargar_json(ARCHIVO_COMPRAS, [])
    return {c["id"]: c for c in lista}


def guardar_base(base, clasif, nota=""):
    corregidos = corregir_montos(base, clasif.config.get("alertas", {}))
    if corregidos:
        print(f"Montos corregidos por inverosímiles: {corregidos}")
    lista = sorted(base.values(), key=lambda c: c.get("publicado") or "", reverse=True)
    guardar_json(ARCHIVO_COMPRAS, lista, compacto=True)
    # resumen de códigos de catálogo encontrados, para afinar reglas
    cods = {}
    for c in lista:
        for it in c["items"] + [i for a in c["adjudicaciones"] for i in a["items"]]:
            if not it.get("cod") or not it.get("cat"):
                continue
            k = str(it["cod"])
            x = cods.setdefault(k, {"cod": k, "desc": it["desc"], "veces": 0, "cat": set()})
            x["veces"] += 1
            x["cat"].update(it["cat"])
    codigos = sorted(({**v, "cat": sorted(v["cat"])} for v in cods.values()), key=lambda v: -v["veces"])
    guardar_json(ARCHIVO_CODIGOS, codigos)
    meta = cargar_json(ARCHIVO_META, {})
    meta.update({
        "actualizado": ahora_iso(),
        "compras": len(lista),
        "grupos": clasif.config.get("grupos", []),
        "categorias": [{"id": c["id"], "nombre": c["nombre"], "grupo": c.get("grupo", "")}
                       for c in clasif.config["categorias"]],
        "cotizaciones_uyu": clasif.config.get("alertas", {}).get("cotizaciones_uyu", {}),
        "cotizaciones_anuales": clasif.config.get("alertas", {}).get("cotizaciones_anuales", {}),
    })
    if nota:
        meta["nota"] = nota
    guardar_json(ARCHIVO_META, meta)


def tasa(moneda, fecha, cfg_alertas):
    """Pesos por unidad de 'moneda' en el año de 'fecha' (promedio anual), o la cotización actual."""
    anuales = cfg_alertas.get("cotizaciones_anuales", {})
    actual = cfg_alertas.get("cotizaciones_uyu", {})
    tabla = anuales.get((fecha or "")[:4]) or actual
    return tabla.get(moneda or "UYU", actual.get(moneda or "UYU")), tabla.get("USD", actual.get("USD"))


def item_usd(it, fecha, cfg_alertas, campo="total"):
    if it.get(campo) is None:
        return None
    t, usd = tasa(it.get("moneda"), fecha, cfg_alertas)
    if not t or not usd:
        return None
    return it[campo] * t / usd


def total_usd(c, cfg_alertas):
    """Monto adjudicado total de la compra en USD (tipo de cambio del año de cada adjudicación)."""
    if "cotizaciones_uyu" not in cfg_alertas and "USD" in cfg_alertas:  # compatibilidad: dict de cotizaciones
        cfg_alertas = {"cotizaciones_uyu": cfg_alertas}
    total, hay = 0.0, False
    for a in c.get("adjudicaciones", []):
        for it in a.get("items", []):
            u = item_usd(it, a.get("fecha"), cfg_alertas)
            if u is not None:
                total += u
                hay = True
    return round(total, 2) if hay else None


def corregir_montos(base, cfg_alertas):
    """Detecta montos imposibles (errores de carga en ARCE). Si el precio unitario es creíble como
    total del lote, lo usa como total; si no, deja el monto afuera. Marca el ítem con 'corregido'."""
    tope = float(cfg_alertas.get("monto_maximo_creible_usd") or 0)
    if not tope:
        return 0
    n = 0
    for c in base.values():
        for a in c.get("adjudicaciones", []):
            for it in a.get("items", []):
                if it.get("corregido"):
                    continue
                u = item_usd(it, a.get("fecha"), cfg_alertas)
                if u is None or u <= tope:
                    continue
                it["total_original"] = it["total"]
                pu = item_usd(it, a.get("fecha"), cfg_alertas, "precio")
                if pu is not None and pu <= tope and (it.get("cant") or 1) > 1:
                    it["total"] = it["precio"]
                    it["corregido"] = "precio tomado como total del lote"
                else:
                    it["total"] = None
                    it["corregido"] = "monto excluido por inverosímil"
                n += 1
    return n


def reclasificar(base, clasif):
    """Vuelve a aplicar las reglas a toda la base y saca lo que ya no aplica."""
    for cid in list(base):
        if not clasif.compra(base[cid]):
            del base[cid]


def ahora_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
