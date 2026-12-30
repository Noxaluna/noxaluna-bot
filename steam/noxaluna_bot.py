#!/usr/bin/env python3
"""Steam a Discord. DRY_RUN=true para simular sin publicar."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import noxaluna_io as nio
from noxaluna_runtime import HistorialInvalido, monitored, required, warning
import time

import json, os, urllib.request
from datetime import datetime, timezone

CC = os.environ.get("STEAM_CC", "mx")
LANG = os.environ.get("STEAM_LANG", "spanish")
MIN_DISCOUNT = int(os.environ.get("MIN_DISCOUNT", "50"))

HILOS = {
    "ofertas": "1583580910383792252",
    "gratis": "1583581052276842669",
    "eventos": "1583581197060284627",
    "estado": "1583581326135525406",
}
CHANNEL = HILOS["ofertas"]
ROLES = {
    "ofertas": "1583593093964365844",
    "gratis": "1583593107541200946",
    "eventos": "1583593108812333117",
    "estado": "1583593114113810566",
}

def mencion(seccion):
    return {"content": f"<@&{ROLES[seccion]}>",
            "allowed_mentions": {"roles": [ROLES[seccion]]}}

def fetch(url):
    return nio.read(url, {"User-Agent": "NoxalunaBot/1.0"}, decode=json.loads)


def lista(value):
    if not isinstance(value, list):
        raise ValueError()
    return value


def ofertas():
    data = fetch(f"https://store.steampowered.com/api/featuredcategories/?cc={CC}&l={LANG}")
    items = lista(data["specials"]["items"])
    vistos, out = set(), []
    for i in items:
        if i.get("discount_percent", 0) >= MIN_DISCOUNT and i["id"] not in vistos:
            vistos.add(i["id"]); out.append(i)
    return out

def detalles(appid):
    started = time.monotonic()
    try:
        d = fetch(f"https://store.steampowered.com/api/appdetails?appids={appid}&cc={CC}&l={LANG}")
        return d.get(str(appid), {}).get("data", {})
    except Exception as exc:
        warning("appdetails", exc, started)
        return {}

def gratis():
    import re
    url = "https://store.steampowered.com/search/results/?query&start=0&count=50&specials=1&maxprice=free&json=1&cc=mx&l=spanish"
    d = nio.read(url, {"User-Agent": "Mozilla/5.0"}, decode=json.loads)
    out = []
    for it in lista(d["items"]):
        m = re.search(r"/apps/(\d+)/", it.get("logo", ""))
        if not m:
            continue
        appid = int(m.group(1))
        det = detalles(appid)
        if not det or det.get("type") != "game":
            continue
        po = det.get("price_overview") or {}
        if po.get("discount_percent") == 100 and str(po.get("final_formatted", "")).lower() in ("gratuito", "free", "gratis"):
            out.append({"id": appid, "name": det["name"], "discount_percent": 100,
                        "original_price": po.get("initial", 0), "final_price": 0,
                        "discount_expiration": None, "header_image": det.get("header_image", "")})
    return out


def embed(item, seccion="Ofertas"):
    gratis = item["discount_percent"] == 100
    det = detalles(item["id"])
    tipo = {"game": "Juego", "dlc": "DLC", "demo": "Demo"}.get(det.get("type"), "Juego")
    titulo_oferta = f"Gratis para conservar ({tipo})" if gratis else f"-{item['discount_percent']}% ({tipo})"
    fields = []
    if det.get("publishers"):
        fields.append({"name": "Editor", "value": ", ".join(det["publishers"]), "inline": False})
    if not gratis:
        fields.append({"name": "Precio", "value": f"~~${item['original_price']/100:,.2f}~~ ${item['final_price']/100:,.2f} MXN", "inline": False})
    if item.get("discount_expiration"):
        fin = datetime.fromtimestamp(item["discount_expiration"], tz=timezone.utc).strftime("%d/%m/%y")
        fields.append({"name": "La oferta termina", "value": fin, "inline": False})
    subs = [sub for g in det.get("package_groups", []) for sub in g.get("subs", [])]
    sub = min(subs, key=lambda x: x.get("price_in_cents_with_discount", 10**9), default=None)
    if sub:
        titulo_oferta += f" `!addlicense ASF s/{sub['packageid']}`"
    return {
        "author": {"name": f"Juego Hispano · {seccion}"},
        "title": item["name"],
        "url": f"https://store.steampowered.com/app/{item['id']}/",
        "description": f"**{titulo_oferta}**",
        "color": 0x7B2CBF,
        "thumbnail": {"url": item.get("large_capsule_image") or item.get("header_image", "")},
        "fields": fields,
    }

def eventos():
    d = fetch("https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=593110&count=20&maxlength=600")
    claves = ("sale", "fest", "rebajas", "festival")
    out = []
    for n in lista(d["appnews"]["newsitems"]):
        if any(c in n["title"].lower() for c in claves) and n["date"] > __import__("time").time() - 7*86400:
            out.append(n)
    return out

def imagen_evento(n):
    import re
    t = n["title"].lower()
    temporada = next((x for x in ("winter", "spring", "summer", "autumn") if x in t), None)
    if not temporada:
        return None
    import datetime
    for anio in (datetime.date.today().year, datetime.date.today().year - 1):
        started = time.monotonic()
        try:
            req = urllib.request.Request(f"https://store.steampowered.com/sale/{temporada}{anio}",
                                         headers={"User-Agent": "Mozilla/5.0"})
            html = nio.read(req.full_url, dict(req.header_items()), timeout=10, op="imagen").decode("utf-8", "ignore")
            m = re.search(r'property="og:image" content="([^"]+)"', html)
            if m:
                return m.group(1)
        except Exception as exc:
            warning("imagen_evento", exc, started)
    return None

def embed_evento(n):
    e = {
        "author": {"name": "Juego Hispano · Eventos"},
        "title": n["title"],
        "url": n["url"],
        "description": n.get("contents", "")[:500],
        "color": 0x7B2CBF,
    }
    img = imagen_evento(n)
    if img:
        e["image"] = {"url": img}
    return e


def _responde(url):
    import time as _t
    for intento in range(2):
        started = time.monotonic()
        try:
            t0 = _t.time()
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"}), timeout=8) as resp:
                ok = resp.status in (200, 301, 302)
            return ok, round(_t.time() - t0, 1)
        except Exception as exc:
            warning("sonda", exc, started, intento + 1)
            if getattr(exc, "code", 0) == 429:
                return None, None
            if intento == 0:
                _t.sleep(5)
    return False, None

def estado_steam():
    servicios = {"Tienda": "https://store.steampowered.com/",
                 "Comunidad": "https://steamcommunity.com/",
                 "API": "https://api.steampowered.com/ISteamWebAPIUtil/GetServerInfo/v1/",
                 "Descargas": "https://api.steampowered.com/IContentServerDirectoryService/GetServersForSteamPipe/v1/?cell_id=0",
                 "Inicio de sesion": "https://login.steampowered.com/",
                 "Ayuda": "https://help.steampowered.com/"}
    resultado = {}
    for nombre, url in servicios.items():
        ok, seg = _responde(url)
        if ok is None:
            raise ValueError()
        resultado[nombre] = ok and (seg is None or seg < 5)
    # Servidores de conexion (CM) por centro de datos
    started = time.monotonic()
    try:
        import socket
        d = fetch("https://api.steampowered.com/ISteamDirectory/GetCMListForConnect/v1/?cmtype=websockets")
        por_dc = {}
        for srv in d["response"]["serverlist"]:
            por_dc.setdefault(srv["dc"], srv["endpoint"])
        for dc, endpoint in list(por_dc.items())[:10]:
            host, puerto = endpoint.rsplit(":", 1)
            ok = False
            for intento in range(2):
                started = time.monotonic()
                try:
                    with socket.create_connection((host, int(puerto)), timeout=10):
                        ok = True
                    break
                except Exception as exc:
                    warning("servidores", exc, started, intento + 1)
            resultado[f"Conexion {dc}"] = ok
    except Exception as exc:
        warning("servidores", exc, started)
    return resultado

@monitored
def main(run):
    token = None if run.dry else required("DISCORD_BOT_TOKEN")
    run.step("steam", "historial")
    path = Path("historial.json")
    historial = nio.load(path, list, mandatory=not run.dry)
    if not isinstance(historial, list) or not all(
        isinstance(h, dict) and isinstance(h.get("clave"), str) and h["clave"].strip()
        for h in historial
    ):
        raise HistorialInvalido()
    delivery = nio.Delivery(run, "steam", token)
    vistos = {h["clave"] for h in historial}
    nuevas = []
    lote = []
    with run.isolate("ofertas", "preparar"):
        for i in ofertas():
            clave = f"oferta:{i['id']}:{i['discount_percent']}:{i.get('discount_expiration')}"
            if clave not in vistos:
                nuevas.append((clave, i))
        lote = nuevas
    estado_clave = None
    cambio_estado = False
    with run.isolate("estado", "consultar"):
        estado = estado_steam()
        principales = {k: v for k, v in estado.items() if not k.startswith("Conexion ")}
        caidos_ahora = sorted(k for k, v in principales.items() if not v)
        estado_clave = "estado:" + (",".join(caidos_ahora) if caidos_ahora else "ok")
        ultimo_estado = next((h["clave"] for h in reversed(historial) if h["clave"].startswith("estado:")), None)
        # Solo avisar al caer, y al recuperarse una sola vez tras una caida avisada
        cambio_estado = ultimo_estado is not None and estado_clave != ultimo_estado and (bool(caidos_ahora) or ultimo_estado != "estado:ok")
    eventos_nuevos = []
    with run.isolate("eventos", "consultar"):
        eventos_nuevos = [(f"evento:{n['gid']}", n) for n in eventos() if f"evento:{n['gid']}" not in vistos]
    gratis_nuevos = []
    with run.isolate("gratis", "consultar"):
        for i in gratis():
            clave = f"gratis:{i['id']}"
            if clave not in vistos:
                gratis_nuevos.append((clave, i))
    def enviar(seccion, clave, juego, e):
        def registrar(message_id):
            historial.append({"clave": clave, "juego": juego})
            nio.save(path, historial)
        delivery.send(HILOS[seccion], clave, {**mencion(seccion), "embeds": [e]}, registrar)

    for seccion, lista_items in (("ofertas", lote), ("gratis", gratis_nuevos), ("eventos", eventos_nuevos)):
        for clave, i in lista_items:
            if clave in vistos:
                continue
            vistos.add(clave)
            with run.isolate(seccion, "preparar_envio"):
                if seccion == "eventos":
                    enviar(seccion, clave, i["title"], embed_evento(i))
                else:
                    enviar(seccion, clave, i["name"], embed(i) if seccion == "ofertas" else embed(i, "Gratis para conservar"))
    if cambio_estado:
        caidos = caidos_ahora
        titulo = "Steam presenta fallas" if caidos else "Steam volvió a la normalidad"
        desc = ("Servicios con problemas: " + ", ".join(caidos)) if caidos else "Todos los servicios responden correctamente."
        e = {"author": {"name": "Juego Hispano · Estado de Steam"}, "title": titulo,
             "description": desc, "color": 0xE63946 if caidos else 0x2A9D8F}
        with run.isolate("estado", "preparar_envio"):
            enviar("estado", estado_clave, "Estado de Steam", e)
    elif estado_clave and estado_clave != ultimo_estado and not run.dry:
        historial.append({"clave": estado_clave, "juego": "Estado de Steam"})
        nio.save(path, historial)


if __name__ == "__main__":
    raise SystemExit(main())
