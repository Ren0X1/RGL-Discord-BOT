"""
Módulo 28 — Wipes de los servidores de Rust donde juega la peña.

Staff vincula un servidor con su dirección y el bot lo vigila. Todo sale en el
hilo de Rust de las noticias de Steam (cogs/steamnews.py) y pinga a su rol:

  - ⏳ Un rato antes del wipe, aviso con cuenta atrás.
  - 🗺️ Cuando cambia el mapa, la tarjeta con la imagen del mapa nuevo, su
    semilla y la cuenta atrás hasta el siguiente.

Comandos:
  /wipes                 -> los servidores vigilados y cuánto falta (público)
  /rust_servidor         -> staff: vincula o actualiza un servidor
  /rust_servidor_borrar  -> staff: deja de vigilarlo

El wipe se detecta de verdad: el servidor publica cuándo se generó su mapa (ver
cogs/rustquery.py). Lo que NO publica es cuándo toca el siguiente, así que ese
horario se le dice al vincularlo (`dias` y `hora`). El wipe forzado de Facepunch
(primer jueves de mes, 19:00 de Londres) se tiene siempre en cuenta.

La cuenta atrás es un `<t:…:R>`: la mueve el propio Discord, sin editar nada.
Estado en data/rust_servidores.json.
"""

import asyncio
import datetime
import json
import logging
import os
import re
import time
import unicodedata
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands, tasks

import config
from cogs import httputil
from cogs import rustquery as rq

log = logging.getLogger("rustwipes")

_DIR_DATOS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
RUTA = os.path.join(_DIR_DATOS, "rust_servidores.json")

_TZ = ZoneInfo(config.TIMEZONE)
_LONDRES = ZoneInfo("Europe/London")
_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")

CADA_MIN = 3                  # minutos entre consultas a cada servidor (es un paquete UDP)
MARGEN_WIPE = 6 * 3600        # un wipe adelantado unos minutos no cuenta como "el siguiente"
ESPERA_IMAGEN = 15 * 60       # cuánto se espera a que el servidor suba la imagen del mapa
_COLOR = 0xCD412B             # el rojo de Rust


# ------------------------------------------------------------ horarios
def leer_dias(texto):
    """'lunes y viernes' -> [0, 4]. None si hay algo que no es un día."""
    limpio = unicodedata.normalize("NFD", (texto or "").lower())
    limpio = "".join(c for c in limpio if not unicodedata.combining(c))
    dias = set()
    for p in re.split(r"[\s,;/]+|\by\b", limpio):
        if not p:
            continue
        d = next((i for i, n in enumerate(("lunes", "martes", "miercoles", "jueves",
                                           "viernes", "sabado", "domingo"))
                  if len(p) >= 3 and n.startswith(p)), None)
        if d is None:
            return None
        dias.add(d)
    return sorted(dias)


def leer_hora(texto):
    """'15:00', '15' o '15h' -> '15:00'. None si no es una hora."""
    m = re.fullmatch(r"(\d{1,2})(?:[:.h](\d{2})?)?h?", (texto or "").strip().lower())
    if not m or int(m.group(1)) > 23 or int(m.group(2) or 0) > 59:
        return None
    return f"{int(m.group(1)):02d}:{int(m.group(2) or 0):02d}"


def _forzado(desde):
    """El primer wipe forzado (primer jueves de mes, 19:00 de Londres) tras `desde`."""
    d = datetime.datetime.fromtimestamp(desde, _LONDRES)
    anio, mes = d.year, d.month
    while True:
        primero = datetime.date(anio, mes, 1)
        jueves = primero + datetime.timedelta(days=(3 - primero.weekday()) % 7)
        t = datetime.datetime.combine(jueves, datetime.time(19), _LONDRES).timestamp()
        if t > desde:
            return int(t)
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)


def proximo_wipe(serv, ahora):
    """(epoch, es_forzado) del siguiente wipe según el horario apuntado.

    Los servidores generan el mapa unos minutos ANTES de la hora anunciada: sin
    el margen, nada más wipear diría que el siguiente es en tres minutos.
    """
    born = serv.get("born") or 0
    desde = max(ahora, born + MARGEN_WIPE)
    forzado = _forzado(desde)
    if not serv.get("dias"):
        return forzado, True
    semanas = max(1, int(serv.get("semanas") or 1))
    if semanas > 1 and born:
        desde = max(desde, born + (7 * semanas - 3) * 86400)
    h, m = map(int, serv["hora"].split(":"))
    dia = datetime.datetime.fromtimestamp(desde, _TZ).date()
    for n in range(8):
        d = dia + datetime.timedelta(days=n)
        t = int(datetime.datetime.combine(d, datetime.time(h, m), _TZ).timestamp())
        if d.weekday() in serv["dias"] and t > desde:
            return (t, False) if t < forzado else (forzado, True)
    return forzado, True


def nombre_corto(nombre):
    """Quita el 'JUST WIPED' y demás coletillas que cambian solas."""
    limpio = re.sub(r"\s*[|\-(\[]*\s*(just|last|full|map)?\s*wiped?\b.*$", "", nombre, flags=re.I)
    return (limpio.strip(" |-") or nombre)[:100]


def _horario(serv):
    if not serv.get("dias"):
        return "solo el forzado (primer jueves de mes)"
    dias = [_DIAS[d] for d in serv["dias"]]
    texto = (", ".join(dias[:-1]) + " y " + dias[-1]) if len(dias) > 1 else dias[0]
    cada = f", cada {serv['semanas']} semanas" if (serv.get("semanas") or 1) > 1 else ""
    return f"{texto} a las {serv['hora']}{cada}"


class RustWipes(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self._lock = asyncio.Lock()
        self._serv = self._cargar()
        self.vigilar.start()

    def cog_unload(self):
        self.vigilar.cancel()

    # ------------------------------------------------------------ estado
    def _cargar(self):
        try:
            with open(RUTA, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            log.warning("No pude leer %s: %s", RUTA, exc)
            return {}

    def _guardar(self):
        try:
            os.makedirs(_DIR_DATOS, exist_ok=True)
            with open(RUTA + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self._serv, f, ensure_ascii=False, indent=2)
            os.replace(RUTA + ".tmp", RUTA)
        except OSError as exc:
            log.warning("No pude guardar %s: %s", RUTA, exc)

    async def _hilo(self):
        """(hilo, id del rol) de Rust en las noticias. (None, 0) si no hay."""
        noticias = self.bot.get_cog("SteamNews")
        if noticias is None:
            return None, 0
        hilo, juego = await noticias.hilo_de(rq.APPID)
        return hilo, (juego or {}).get("rol") or 0

    # ------------------------------------------------------------ embeds
    def _tarjeta(self, s):
        prox, forzado = proximo_wipe(s, time.time())
        e = discord.Embed(title=f"🗺️ {s['nombre']}"[:256], url=s.get("rustmaps"), color=_COLOR,
                          description=f"Mapa nuevo desde <t:{s['born']}:f> (<t:{s['born']}:R>)")
        e.add_field(name="⏳ Próximo wipe" + (" (forzado)" if forzado else ""),
                    value=f"<t:{prox}:R>\n<t:{prox}:F>", inline=True)
        e.add_field(name="🌍 Mapa",
                    value=f"Tamaño **{s.get('tamano') or '?'}**\nSemilla `{s.get('semilla') or '?'}`",
                    inline=True)
        e.add_field(name="🔌 Entrar", value=f"`client.connect {s['conectar']}`", inline=False)
        if s.get("imagen"):
            e.set_image(url=s["imagen"])
        e.set_footer(text=f"Wipes: {_horario(s)}")
        return e

    async def _publicar(self, s, avisar):
        """Suelta la tarjeta del mapa en el hilo. True si ha salido."""
        hilo, rol = await self._hilo()
        if hilo is None:
            log.warning("Wipe de %s sin publicar: no hay hilo de Rust en las noticias", s["nombre"])
            return False
        texto = f"🪓 **{s['nombre']}** acaba de wipear. ¡Mapa nuevo!" if avisar else None
        if avisar and rol:
            texto = f"<@&{rol}> {texto}"
        try:
            msg = await hilo.send(texto, embed=self._tarjeta(s), allowed_mentions=discord.AllowedMentions(
                roles=True, everyone=False, users=False))
        except discord.HTTPException as exc:
            log.warning("No pude publicar el wipe de %s: %s", s["nombre"], exc)
            return False
        s["msg"] = msg.id
        return True

    async def _retirar(self, s, nuevo_born):
        """El mapa viejo se queda en el hilo, pero sin cuenta atrás, y se borra
        el aviso previo: ya no pinta nada."""
        hilo, _ = await self._hilo()
        if hilo is None:
            return
        if s.get("msg_aviso"):
            try:
                await hilo.get_partial_message(s["msg_aviso"]).delete()
            except discord.HTTPException as exc:
                log.info("No pude borrar el aviso previo de %s: %s", s["nombre"], exc)
        if s.get("msg") and s.get("born"):
            try:
                msg = await hilo.fetch_message(s["msg"])
                if msg.embeds and msg.embeds[0].fields:
                    e = msg.embeds[0]
                    horas = round((nuevo_born - s["born"]) / 3600)
                    duro = f"{horas // 24} d {horas % 24} h" if horas >= 24 else f"{horas} h"
                    e.title = f"🪦 {s['nombre']} · mapa anterior"[:256]
                    e.set_field_at(0, name="⌛ Duró", value=duro, inline=True)
                    await msg.edit(embed=e)
            except discord.HTTPException as exc:
                log.info("No pude retirar el mapa viejo de %s: %s", s["nombre"], exc)

    # -------------------------------------------------------------- loop
    @tasks.loop(minutes=CADA_MIN)
    async def vigilar(self):
        for clave in list(self._serv):
            try:
                async with self._lock:
                    if clave in self._serv:
                        await self._mirar(self._serv[clave])
            except Exception:
                log.exception("Fallo vigilando %s", clave)

    @vigilar.before_loop
    async def _antes(self):
        await self.bot.wait_until_ready()

    async def _mirar(self, s):
        await self._aviso_previo(s)
        d = await rq.consultar(s["host"], s["puerto"])
        if not d or not d["born"]:
            return                       # apagado o reiniciando: justo lo normal en un wipe
        # `born` puede bailar unos segundos al reiniciar con el mismo mapa
        if d["born"] - (s.get("born") or 0) < 600:
            return
        # Mapa nuevo. La imagen tarda un poco en subir: se le da un margen, y si
        # no llega se publica sin ella antes que quedarse callado.
        ahora = time.time()
        if not d["imagen"] or d["imagen"] == s.get("imagen"):
            if ahora - s.setdefault("espera", int(ahora)) < ESPERA_IMAGEN:
                self._guardar()
                return
        nuevo = {**s, **self._datos(d)}
        nuevo.pop("espera", None)
        if not await self._publicar(nuevo, avisar=True):
            return                       # se reintenta en la siguiente vuelta
        await self._retirar(s, d["born"])
        nuevo.pop("msg_aviso", None)
        s.clear()
        s.update(nuevo)
        self._guardar()
        log.info("Wipe de %s: semilla %s, tamaño %s", s["nombre"], s["semilla"], s["tamano"])

    async def _aviso_previo(self, s):
        """El toque de 'va a wipear', una sola vez por wipe."""
        if not config.RUST_WIPE_AVISO_MIN:
            return
        ahora = time.time()
        prox, forzado = proximo_wipe(s, ahora)
        if prox - ahora > config.RUST_WIPE_AVISO_MIN * 60 or s.get("avisado") == prox:
            return
        hilo, rol = await self._hilo()
        if hilo is None:
            return
        texto = (f"⏳ **{s['nombre']}** wipea <t:{prox}:R> (<t:{prox}:t>)"
                 + (" · wipe forzado de Facepunch" if forzado else "") + ". Id calentando la piedra.")
        try:
            msg = await hilo.send(f"<@&{rol}> {texto}" if rol else texto,
                                  allowed_mentions=discord.AllowedMentions(
                                      roles=True, everyone=False, users=False))
        except discord.HTTPException as exc:
            log.warning("No pude avisar del wipe de %s: %s", s["nombre"], exc)
            return
        s["avisado"], s["msg_aviso"] = prox, msg.id
        self._guardar()

    @staticmethod
    def _datos(d):
        return {"nombre": nombre_corto(d["nombre"]), "born": d["born"], "semilla": d["semilla"],
                "tamano": d["tamano"], "imagen": d["imagen"], "rustmaps": d["rustmaps"]}

    # ---------------------------------------------------------- comandos
    @app_commands.command(name="wipes", description="Cuánto falta para el wipe de nuestros servidores de Rust")
    async def wipes(self, interaction: discord.Interaction):
        if not self._serv:
            await interaction.response.send_message(
                "No hay ningún servidor de Rust vinculado. El staff puede añadir uno con `/rust_servidor`.",
                ephemeral=True)
            return
        await interaction.response.defer(thinking=True)
        servidores = [dict(s) for s in self._serv.values()][:10]
        vivos = await asyncio.gather(*(rq.consultar(s["host"], s["puerto"], 2) for s in servidores))
        embeds = []
        for s, d in zip(servidores, vivos):
            prox, forzado = proximo_wipe(s, time.time())
            gente = "🔴 No contesta (¿reiniciando?)"
            if d:
                cola = f" · {d['cola']} en cola" if d["cola"] else ""
                gente = f"🟢 **{d['jugadores']}/{d['maximo']}** jugadores{cola}"
            e = discord.Embed(
                title=s["nombre"], url=s.get("rustmaps"), color=_COLOR,
                description=(f"⏳ Próximo wipe <t:{prox}:R> · <t:{prox}:f>"
                             + (" (forzado)" if forzado else "")
                             + f"\n🗺️ Mapa actual desde <t:{s['born']}:R>\n{gente}\n"
                               f"🔌 `client.connect {s['conectar']}`"))
            if s.get("imagen"):
                e.set_thumbnail(url=s["imagen"])
            embeds.append(e)
        await interaction.followup.send(embeds=embeds)

    @app_commands.command(name="rust_servidor",
                          description="Solo staff: vincula (o actualiza) un servidor de Rust para seguir sus wipes")
    @app_commands.describe(
        direccion="La del connect: eu3xm5.warbandits.gg o 1.2.3.4:28015",
        dias="Días de wipe: 'lunes viernes'. Vacío = solo el forzado mensual",
        hora="Hora del wipe en hora española: 15:00",
        semanas="Cada cuántas semanas wipea (1 = todas)")
    async def rust_servidor(self, interaction: discord.Interaction, direccion: str,
                            dias: str = None, hora: str = None,
                            semanas: app_commands.Range[int, 1, 8] = 1):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("Necesitas **Gestionar servidor**.", ephemeral=True)
            return
        partes = rq.partir_direccion(direccion)
        lista = leer_dias(dias) if dias else []
        h = leer_hora(hora) if hora else None
        error = None
        if not partes:
            error = "Esa dirección no me vale. Pásame la del `client.connect`, tipo `eu3xm5.warbandits.gg`."
        elif lista is None:
            error = "No entiendo los días. Ponlos así: `lunes viernes`."
        elif hora and not h:
            error = "No entiendo la hora. Ponla así: `15:00`."
        elif bool(lista) != bool(h):
            error = "Si pones días, pon también la hora (y al revés)."
        if error:
            await interaction.response.send_message(f"⚠️ {error}", ephemeral=True)
            return

        await interaction.response.defer(thinking=True, ephemeral=True)
        host, puerto = partes
        async with httputil.sesion(15) as session:
            consulta, d = await rq.buscar(session, host, puerto)
        if not d or not d["born"]:
            await interaction.followup.send(
                "⚠️ Ese servidor no me contesta. Comprueba la dirección, o prueba en un rato por si "
                "se está reiniciando.")
            return

        async with self._lock:
            clave = f"{host}:{consulta}"
            antes = self._serv.get(clave)
            s = {**(antes or {}), "host": host, "puerto": consulta,
                 "conectar": f"{host}:{puerto}" if puerto else host,
                 "dias": lista, "hora": h, "semanas": semanas, **self._datos(d)}
            s.pop("avisado", None)
            publicado = True
            if antes and antes.get("born") == s["born"] and antes.get("msg"):
                await self._refrescar(s)            # mismo mapa: se corrige la tarjeta y ya
            else:
                publicado = await self._publicar(s, avisar=False)
            self._serv[clave] = s
            self._guardar()
        prox, forzado = proximo_wipe(s, time.time())
        await interaction.followup.send(
            f"✅ **{s['nombre']}** {'actualizado' if antes else 'vinculado'}.\n"
            f"⏳ Próximo wipe: <t:{prox}:F> (<t:{prox}:R>){' · forzado' if forzado else ''}\n"
            f"🗓️ Horario: {_horario(s)}"
            + ("" if publicado else "\n⚠️ No encuentro el hilo de Rust de las noticias, así que no he "
                                    "podido publicar el mapa. Míralo con `/noticias_lista`.")
            + ("" if lista else "\nSi wipea más a menudo, repite el comando con `dias` y `hora`."))

    async def _refrescar(self, s):
        hilo, _ = await self._hilo()
        if hilo is None:
            return
        try:
            await hilo.get_partial_message(s["msg"]).edit(embed=self._tarjeta(s))
        except discord.HTTPException as exc:
            log.info("No pude corregir la tarjeta de %s: %s", s["nombre"], exc)

    @app_commands.command(name="rust_servidor_borrar",
                          description="Solo staff: deja de seguir los wipes de un servidor de Rust")
    @app_commands.describe(servidor="Cuál")
    async def rust_servidor_borrar(self, interaction: discord.Interaction, servidor: str):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("Necesitas **Gestionar servidor**.", ephemeral=True)
            return
        async with self._lock:
            s = self._serv.pop(servidor, None)
            if s:
                self._guardar()
        await interaction.response.send_message(
            f"🗑️ Ya no sigo los wipes de **{s['nombre']}**." if s else
            "No tengo ese servidor. Elige uno de la lista.", ephemeral=True)

    @rust_servidor_borrar.autocomplete("servidor")
    async def _ac_servidor(self, interaction: discord.Interaction, actual: str):
        return [app_commands.Choice(name=s["nombre"][:100], value=k[:100])
                for k, s in self._serv.items() if actual.lower() in (s["nombre"] + k).lower()][:25]


async def setup(bot):
    await bot.add_cog(RustWipes(bot))
