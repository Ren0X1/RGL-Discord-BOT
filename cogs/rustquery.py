"""
Consulta directa a servidores de Rust (no es un cog).

No hace falta ninguna web de terceros (BattleMetrics pide suscripción para su
API): el propio servidor contesta por UDP con el protocolo A2S de Steam.

  - A2S_INFO  -> nombre, jugadores y unas etiquetas, entre ellas `born<epoch>`:
                 el momento en que se generó el mapa, o sea, EL WIPE.
  - A2S_RULES -> semilla, tamaño, descripción y `map_image_url`, la imagen del
                 mapa que el servidor sube a files.facepunch.com.

Uso::

    datos = await consultar("eu3xm5.warbandits.gg", 28015)   # None si no contesta
"""

from __future__ import annotations

import asyncio
import logging
import re
import socket
import struct

import config

log = logging.getLogger("rustquery")

APPID = 252490
PUERTO_RUST = 28015
_CAB = b"\xff\xff\xff\xff"
_LISTA = "https://api.steampowered.com/IGameServersService/GetServerList/v1/"


def _pedir(s: socket.socket, destino, peticion: bytes, con_reto: bool) -> bytes:
    """Manda una petición A2S y junta la respuesta (puede venir en trozos)."""
    s.sendto(peticion + (_CAB if con_reto else b""), destino)
    r = s.recv(8192)
    if r[4:5] == b"A":                       # el servidor pide repetir con su reto
        s.sendto(peticion + r[5:9], destino)
        r = s.recv(8192)
    if r[:4] == b"\xfe\xff\xff\xff":         # respuesta partida en varios paquetes
        total, trozos = r[8], {r[9]: r[12:]}
        while len(trozos) < total:
            p = s.recv(8192)
            trozos[p[9]] = p[12:]
        r = b"".join(trozos[i] for i in sorted(trozos))
    return r[4:] if r[:4] == _CAB else r


def _texto(b: bytes, i: int) -> tuple[str, int]:
    fin = b.index(b"\0", i)
    return b[i:fin].decode("utf-8", "replace"), fin + 1


def _leer_info(b: bytes) -> dict:
    """A2S_INFO: nombre, puerto de juego y etiquetas."""
    i = 2                                    # 'I' + versión del protocolo
    nombre, i = _texto(b, i)
    for _ in range(3):                       # mapa, carpeta y juego
        _, i = _texto(b, i)
    i += 2 + 7                               # appid + jugadores, máx, bots, tipo, SO, clave, VAC
    _, i = _texto(b, i)                      # versión
    puerto, etiquetas = None, ""
    if i < len(b):
        edf = b[i]
        i += 1
        if edf & 0x80:
            puerto = struct.unpack_from("<H", b, i)[0]
            i += 2
        if edf & 0x10:
            i += 8
        if edf & 0x40:
            i += 2
            _, i = _texto(b, i)
        if edf & 0x20:
            etiquetas, i = _texto(b, i)
    return {"nombre": nombre, "puerto_juego": puerto, "etiquetas": etiquetas.split(",")}


def _leer_reglas(b: bytes) -> dict:
    trozos = b[3:].split(b"\0")
    return {trozos[i].decode("utf-8", "replace"): trozos[i + 1].decode("utf-8", "replace")
            for i in range(0, len(trozos) - 1, 2)}


def _numero(etiquetas, prefijo):
    """'born1797861436' con prefijo 'born' -> 1797861436."""
    for t in etiquetas:
        m = re.fullmatch(prefijo + r"(\d+)", t)
        if m:
            return int(m.group(1))
    return None


def _consultar(host: str, puerto: int, timeout: float) -> dict | None:
    try:
        destino = (socket.gethostbyname(host), puerto)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(timeout)
            info = _leer_info(_pedir(s, destino, _CAB + b"TSource Engine Query\0", False))
            reglas = _leer_reglas(_pedir(s, destino, _CAB + b"V", True))
    except (OSError, ValueError, IndexError, struct.error) as exc:
        log.info("%s:%s no contesta: %s", host, puerto, exc or type(exc).__name__)
        return None

    et = info["etiquetas"]
    if "gmrust" not in et and "world.seed" not in reglas:
        return None                          # contesta, pero no es un Rust
    m = re.search(r"maps\.rustmaps\.com/\d+/([0-9a-f]{32})/", reglas.get("level_url", ""))
    imagen = reglas.get("map_image_url", "")
    return {
        "nombre": info["nombre"].strip(),
        "puerto_juego": info["puerto_juego"],
        "born": _numero(et, "born"),
        "jugadores": _numero(et, "cp"),
        "maximo": _numero(et, "mp"),
        "cola": _numero(et, "qp"),
        "semilla": reglas.get("world.seed"),
        "tamano": reglas.get("world.size"),
        "imagen": imagen if imagen.startswith("https://") else None,
        "cabecera": (reglas.get("headerimage") or "") if
                    (reglas.get("headerimage") or "").startswith("https://") else None,
        "web": (reglas.get("url") or "") if (reglas.get("url") or "").startswith("http") else None,
        "rustmaps": f"https://rustmaps.com/map/{m.group(1)}" if m else None,
    }


async def consultar(host: str, puerto: int, timeout: float = 4) -> dict | None:
    """Estado del servidor, o None si no contesta. UDP se pierde: dos intentos."""
    for _ in range(2):
        d = await asyncio.to_thread(_consultar, host, puerto, timeout)
        if d:
            return d
    return None


def partir_direccion(texto: str) -> tuple[str, int | None] | None:
    """'client.connect host:puerto' (o variantes) -> (host, puerto o None)."""
    t = re.sub(r"^(client\.)?connect\s+|^steam://connect/", "", (texto or "").strip(), flags=re.I)
    m = re.fullmatch(r"([A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z0-9-]+)(?::(\d{2,5}))?/?", t)
    if not m or (m.group(2) and not 0 < int(m.group(2)) < 65536):
        return None
    return m.group(1).lower(), int(m.group(2)) if m.group(2) else None


async def buscar(session, host: str, puerto: int | None) -> tuple[int | None, dict | None]:
    """Encuentra el puerto de consulta. Devuelve (puerto, datos).

    El puerto con el que se entra a jugar NO suele ser el que responde a las
    consultas. Steam sabe los dos, así que se le pregunta por esa IP; si no hay
    clave o no aparece, se prueban los habituales.
    """
    candidatos = []
    if config.STEAM_API_KEY:
        try:
            ip = await asyncio.to_thread(socket.gethostbyname, host)
            async with session.get(_LISTA, params={
                    "key": config.STEAM_API_KEY, "limit": 50,
                    "filter": f"\\appid\\{APPID}\\gameaddr\\{ip}"}) as r:
                lista = ((await r.json()).get("response") or {}).get("servers") or [] \
                    if r.status == 200 else []
            for x in lista:
                consulta = int(x["addr"].rsplit(":", 1)[1])
                if puerto is None or puerto in (consulta, x.get("gameport")):
                    candidatos.append((x.get("players") or 0, consulta))
            # sin puerto y con varios servidores en la IP: el que más gente tenga
            candidatos = [p for _, p in sorted(candidatos, reverse=True)]
        except (OSError, ValueError, KeyError) as exc:
            log.info("Steam no me dice los puertos de %s: %s", host, type(exc).__name__)
        except Exception as exc:             # errores de red de aiohttp
            log.info("Steam no contesta buscando %s: %s", host, type(exc).__name__)
    base = puerto or PUERTO_RUST
    for p in dict.fromkeys(candidatos[:3] + [base, base + 1, base + 2]):
        if p < 65536:
            datos = await consultar(host, p, 2.5)
            if datos:
                return p, datos
    return None, None
