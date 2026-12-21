"""
Módulo 29 — Cronista de Counter-Strike.

Cuando alguien con la cuenta vinculada (/cs_vincular) termina una partida, el
bot la cuenta en el hilo de Counter de las noticias de Steam: marcador, cómo le
fue a cada uno y una pulla de la IA. Si iban varios juntos sale UNA tarjeta con
todos. No pinga a nadie.

Comando:
  /cronista  -> staff: mira ahora mismo; con `repetir` saca otra vez la última

Los datos son de Leetify, que tarda un rato en procesar cada partida (de minutos
a unas horas), y solo ve las de quien tenga la cuenta conectada allí.

La primera vez que se ve a un jugador se apuntan sus partidas SIN publicarlas.
Estado en data/cs_cronista.json: {"vistas": {steam64: [ids]}, "publicadas": [ids]}
"""

import asyncio
import datetime
import json
import logging
import os

import discord
from discord import app_commands
from discord.ext import commands, tasks

import config
from cogs import httputil
from cogs import steamutil as su
from cogs.csstats import CS_ICONO, LEETIFY_BASE

log = logging.getLogger("cronista")

RUTA = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "cs_cronista.json")
APPID_CS = 730
MAX_HORAS = 48          # más vieja que esto no es noticia (Leetify a veces importa de golpe)
MAX_POR_VUELTA = 4      # anti-avalancha; el resto sale en la siguiente vuelta

_MAPAS = {"cbble": "Cobblestone", "dust2": "Dust II"}
_MODOS = {"matchmaking": "Premier", "matchmaking_competitive": "Competitivo",
          "matchmaking_wingman": "Wingman", "faceit": "FACEIT", "renown": "Renown"}


def nombre_mapa(m):
    """'de_dust2' -> 'Dust II'."""
    corto = (m or "").split("_", 1)[-1]
    return _MAPAS.get(corto, corto.replace("_", " ").title() or "mapa desconocido")


def _fecha(m):
    try:
        return datetime.datetime.fromisoformat(m["finished_at"].replace("Z", "+00:00"))
    except (KeyError, ValueError, AttributeError):
        return None


def _marcador(partida, equipo):
    """(rondas propias, rondas rivales) para ese equipo."""
    propias = rivales = 0
    for t in partida.get("team_scores") or []:
        if t.get("team_number") == equipo:
            propias = t.get("score") or 0
        else:
            rivales = t.get("score") or 0
    return propias, rivales


class Cronista(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self._lock = asyncio.Lock()
        self._estado = self._cargar()
        if config.CRONISTA_ENABLED:
            self.vigilar.change_interval(minutes=config.CRONISTA_INTERVAL)
            self.vigilar.start()

    def cog_unload(self):
        self.vigilar.cancel()

    # ------------------------------------------------------------ estado
    def _cargar(self):
        try:
            with open(RUTA, encoding="utf-8") as f:
                d = json.load(f)
        except FileNotFoundError:
            d = {}
        except (OSError, ValueError) as exc:
            log.warning("No pude leer %s: %s", RUTA, exc)
            d = {}
        return {"vistas": d.get("vistas") or {}, "publicadas": d.get("publicadas") or []}

    def _guardar(self):
        self._estado["publicadas"] = self._estado["publicadas"][-200:]
        try:
            os.makedirs(os.path.dirname(RUTA), exist_ok=True)
            with open(RUTA + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self._estado, f)
            os.replace(RUTA + ".tmp", RUTA)
        except OSError as exc:
            log.warning("No pude guardar %s: %s", RUTA, exc)

    # --------------------------------------------------------------- API
    async def _leetify(self, session, ruta, **params):
        cab = {"Accept": "application/json", "User-Agent": "RGL-Discord-BOT"}
        if config.LEETIFY_API_KEY:
            cab["Authorization"] = f"Bearer {config.LEETIFY_API_KEY}"
        try:
            async with session.get(f"{LEETIFY_BASE}{ruta}", params=params, headers=cab) as r:
                if r.status != 200:
                    log.info("Leetify respondió %s en %s", r.status, ruta)
                    return None
                return await r.json()
        except Exception as exc:
            log.warning("Leetify falló en %s: %s", ruta, exc or type(exc).__name__)
            return None

    # -------------------------------------------------------------- loop
    @tasks.loop(minutes=10)
    async def vigilar(self):
        try:
            async with self._lock:
                await self._vuelta()
        except Exception:
            log.exception("Fallo en la vuelta del cronista")

    @vigilar.before_loop
    async def _antes(self):
        await self.bot.wait_until_ready()

    async def _vuelta(self):
        """Busca partidas nuevas y las publica. Devuelve cuántas."""
        cuentas = self._cuentas()
        pendientes, ids_de = {}, {}
        ahora = datetime.datetime.now(datetime.timezone.utc)
        async with httputil.sesion(30) as session:
            for steam64 in cuentas:
                partidas = await self._leetify(session, "/v3/profile/matches", steam64_id=steam64)
                if not isinstance(partidas, list):
                    continue
                ids_de[steam64] = [m["id"] for m in partidas if m.get("id")]
                if steam64 not in self._estado["vistas"]:
                    # Recién vinculado: se apunta por dónde va y no se suelta el histórico
                    self._estado["vistas"][steam64] = ids_de[steam64]
                    log.info("Cronista: %s fichado con %d partidas", steam64, len(ids_de[steam64]))
                    continue
                vistas = set(self._estado["vistas"][steam64])
                for m in partidas:
                    fin = _fecha(m)
                    if (m.get("id") and m["id"] not in vistas and fin
                            and m["id"] not in self._estado["publicadas"]
                            and ahora - fin < datetime.timedelta(hours=MAX_HORAS)):
                        pendientes[m["id"]] = fin

            hechas, falladas = 0, set()
            for n, mid in enumerate(sorted(pendientes, key=pendientes.get)):
                if n >= MAX_POR_VUELTA or not await self._contar(session, mid, cuentas):
                    falladas.add(mid)        # queda para la próxima vuelta
                    continue
                self._estado["publicadas"].append(mid)
                self._guardar()
                hechas += 1
                await asyncio.sleep(2)
        for steam64, ids in ids_de.items():
            self._estado["vistas"][steam64] = [i for i in ids if i not in falladas]
        self._guardar()
        return hechas

    @staticmethod
    def _cuentas():
        """{steam64: id de Discord} de quien tiene /cs_vincular puesto."""
        return {j["cs"]: int(uid) for uid, j in su.links().items() if j.get("cs")}

    async def _contar(self, session, mid, cuentas):
        """Publica una partida entera. False si hay que reintentarla."""
        partida = await self._leetify(session, f"/v2/matches/{mid}")
        if not partida or not partida.get("stats"):
            return False
        noticias = self.bot.get_cog("SteamNews")
        hilo, _ = await noticias.hilo_de(APPID_CS) if noticias else (None, None)
        if hilo is None:
            log.warning("Partida %s sin publicar: no hay hilo de Counter en las noticias", mid)
            return False

        nuestros = [p for p in partida["stats"] if str(p.get("steam64_id")) in cuentas]
        if not nuestros:
            log.info("En la partida %s no reconozco a nadie, la salto", mid)
            return True
        nuestros.sort(key=lambda p: p.get("leetify_rating") or 0, reverse=True)
        gente = []
        for p in nuestros:
            uid = cuentas[str(p["steam64_id"])]
            miembro = hilo.guild.get_member(uid)
            gente.append((p, uid, miembro.display_name if miembro else p.get("name") or "?"))
        embed = self._embed(partida, gente)
        pulla = await self._pulla(partida, gente)
        if pulla:
            embed.description = f"*{pulla}*\n\n{embed.description}"
        try:
            await hilo.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException as exc:
            log.warning("No pude publicar la partida %s: %s", mid, exc)
            return False
        log.info("Partida publicada: %s (%d de los nuestros)", mid, len(gente))
        return True

    # ------------------------------------------------------------- embed
    def _embed(self, partida, gente):
        equipos = {p.get("initial_team_number") for p, _, _ in gente}
        mapa = nombre_mapa(partida.get("map_name"))
        propias, rivales = _marcador(partida, gente[0][0].get("initial_team_number"))
        if len(equipos) > 1:
            titulo, color = f"⚔️ Guerra civil en {mapa} · {propias}-{rivales}", 0xF1C40F
        elif propias > rivales:
            titulo, color = f"✅ Victoria en {mapa} · {propias}-{rivales}", 0x43B581
        elif propias < rivales:
            titulo, color = f"❌ Derrota en {mapa} · {propias}-{rivales}", 0xE74C3C
        else:
            titulo, color = f"🟰 Empate en {mapa} · {propias}-{rivales}", 0x95A5A6

        lineas = []
        for n, (p, uid, _) in enumerate(gente):
            marca = ""
            if len(gente) > 1:
                marca = "🐐 " if n == 0 else "🪦 " if n == len(gente) - 1 else ""
            r = (p.get("leetify_rating") or 0) * 100
            hs = p.get("total_hs_kills") or 0
            k = p.get("total_kills") or 0
            extra = [f"{p['mvps']} MVP" if p.get("mvps") else "",
                     f"{p['multi5k']} ACE" if p.get("multi5k") else "",
                     f"{p['multi4k']}×4K" if p.get("multi4k") else ""]
            lineas.append(
                f"{marca}<@{uid}> · **{k}/{p.get('total_deaths') or 0}/{p.get('total_assists') or 0}**\n"
                f"{'🟢' if r > 0 else '🔴' if r < 0 else '⚪'} Rating **{r:+.1f}** · "
                f"{p.get('dpr') or 0:.0f} ADR · {hs / k * 100 if k else 0:.0f}% HS"
                + "".join(f" · {x}" for x in extra if x))
        e = discord.Embed(title=titulo, color=color, timestamp=_fecha(partida),
                          url=f"https://leetify.com/app/match-details/{partida['id']}",
                          description="\n".join(lineas))
        modo = _MODOS.get(partida.get("data_source"), "Counter-Strike 2")
        e.set_author(name=f"{config.CS_EMOJI} {modo}".strip(), icon_url=CS_ICONO)

        # Quién mandó en el servidor, sea de los nuestros o no
        top = max(partida["stats"], key=lambda p: p.get("leetify_rating") or 0)
        nuestro = next((n for p, _, n in gente if p is top), None)
        e.set_footer(text=f"👑 Mejor de la partida: {nuestro or top.get('name') or '?'} "
                          f"({top.get('total_kills') or 0}/{top.get('total_deaths') or 0}) · Leetify")
        return e

    async def _pulla(self, partida, gente):
        """Una frase de la IA con los datos de verdad. None si está apagada."""
        ia = self.bot.get_cog("AIChat")
        if ia is None or not config.CRONISTA_PULLA:
            return None
        datos = [f"Mapa: {nombre_mapa(partida.get('map_name'))}"]
        for p, _, nombre in gente:
            propias, rivales = _marcador(partida, p.get("initial_team_number"))
            equipo = sorted((x for x in partida["stats"]
                             if x.get("initial_team_number") == p.get("initial_team_number")),
                            key=lambda x: x.get("leetify_rating") or 0, reverse=True)
            datos.append(
                f"{nombre}: {'gana' if propias > rivales else 'pierde' if propias < rivales else 'empata'} "
                f"{propias}-{rivales}; {p.get('total_kills')} bajas, {p.get('total_deaths')} muertes, "
                f"{p.get('total_assists')} asistencias, {p.get('dpr') or 0:.0f} de daño por ronda, "
                f"puesto {equipo.index(p) + 1} de {len(equipo)} en su equipo, "
                f"con sus flashes cegó a {p.get('flashbang_hit_foe') or 0} enemigos y a "
                f"{p.get('flashbang_hit_friend') or 0} compañeros, "
                f"{p.get('multi5k') or 0} aces")
        return await ia.comentar(
            "Acaba de terminar esta partida de Counter-Strike de gente del grupo. Suelta UNA frase "
            "(dos como mucho, menos de 200 caracteres) comentándola: vacila al que haya ido mal y "
            "reconoce al que se haya salido. Usa solo estos datos: no te inventes jugadas, cifras ni comparaciones que no cuadren, "
            "y no recites la tabla, que ya sale debajo.", "\n".join(datos))

    # ----------------------------------------------------------- comando
    @app_commands.command(name="cronista",
                          description="Solo staff: busca ahora partidas de CS nuevas de la gente vinculada")
    @app_commands.describe(repetir="Vuelve a publicar la última partida, aunque ya saliera")
    async def cronista(self, interaction: discord.Interaction, repetir: bool = False):
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("Necesitas **Gestionar servidor**.", ephemeral=True)
            return
        await interaction.response.defer(thinking=True, ephemeral=True)
        cuentas = self._cuentas()
        if not cuentas:
            await interaction.followup.send("No hay nadie con `/cs_vincular` puesto.")
            return
        async with self._lock:
            n = await self._vuelta()
            if repetir and not n:
                n = int(await self._repetir_ultima(cuentas))
        await interaction.followup.send(
            f"✅ Partidas publicadas: **{n}**." if n else
            f"Nada nuevo. Sigo a **{len(cuentas)}** jugador(es); Leetify tarda un rato en procesar "
            "cada partida.")

    async def _repetir_ultima(self, cuentas):
        async with httputil.sesion(30) as session:
            ultimas = []
            for steam64 in cuentas:
                partidas = await self._leetify(session, "/v3/profile/matches", steam64_id=steam64)
                ultimas += [m for m in partidas or [] if m.get("id") and _fecha(m)]
            if not ultimas:
                return False
            return await self._contar(session, max(ultimas, key=_fecha)["id"], cuentas)


async def setup(bot):
    await bot.add_cog(Cronista(bot))
