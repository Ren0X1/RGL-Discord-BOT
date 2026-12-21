"""
Módulo 30 — Estadísticas de SMITE 2.

/smite [usuario|url]   -> horas, progreso por rol y logros
/smite_vincular <url>  -> vincula tu cuenta de Steam para SMITE 2
/smite_desvincular     -> la quita

La cuenta se vincula aparte de las de /cs y /rust, aunque sea la misma.

OJO con lo que hay: SMITE 2 NO tiene API pública de estadísticas (la de SMITE 1
no lo cubre, tracker.gg exige clave y SmiteSource no permite usar la suya), así
que KDA, rango y partidas no se pueden sacar. Lo que sale aquí es lo que publica
Steam: tiempo jugado y logros, que dicen cuánto se ha ganado con cada rol.
"""

import datetime
import logging

import discord
from discord import app_commands
from discord.ext import commands

import config
from cogs import httputil
from cogs import steamutil as su

log = logging.getLogger("smite")

APPID = 2437170
APPID_SMITE1 = 386360
COLOR = 0xE0A526
_PORTADA = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{APPID}/header.jpg"

# Los logros por rol van en tres escalones: ganar 1, 5 y 10 partidas
_ROLES = (("Solo", "Solo Lane", "🛡️"), ("Jungla", "Jungle", "🗡️"), ("Medio", "Mid Lane", "🔮"),
          ("Soporte", "Support", "🤝"), ("Carry", "Carry", "🏹"))
_ESCALONES = (("Novice", "1+"), ("Expert", "5+"), ("God", "10+"))
# (nombre, icono, logros de menos a más, lo que significa cada escalón)
_OBJETIVOS = (
    ("Minions", "🐜", ("Minion Killer", "Minion Slayer", "Minion Dominator"), ("500+", "1.000+", "5.000+")),
    ("Gold Fury", "🪙", ("Gold Fury Killer", "Gold Fury Slayer", "Gold Fury Dominator"),
     ("1+", "2 en una partida", "10+")),
    ("Fire Giant", "🔥", ("Fire Giant Killer", "Fire Giant Slayer", "Fire Giant Dominator"),
     ("1+", "2 en una partida", "10+")),
)


class Smite(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # --------------------------------------------------------------- API
    async def _juegos(self, session, steam64):
        """{appid: datos} de SMITE 1 y 2. Vacío si no los tiene o los oculta."""
        async with session.get(
                f"{su.STEAM_API}/IPlayerService/GetOwnedGames/v1/",
                params={"key": config.STEAM_API_KEY, "steamid": steam64,
                        "include_played_free_games": 1}) as r:
            if r.status != 200:
                raise RuntimeError(f"GetOwnedGames respondió {r.status}")
            juegos = ((await r.json()).get("response") or {}).get("games") or []
        return {j["appid"]: j for j in juegos if j["appid"] in (APPID, APPID_SMITE1)}

    async def _logros(self, session, steam64):
        """{nombre en inglés: epoch o None}. None si son privados."""
        async with session.get(
                f"{su.STEAM_API}/ISteamUserStats/GetPlayerAchievements/v1/",
                params={"key": config.STEAM_API_KEY, "steamid": steam64,
                        "appid": APPID, "l": "english"}) as r:
            if r.status != 200:
                return None
            datos = (await r.json()).get("playerstats") or {}
        return {a.get("name"): (a.get("unlocktime") or 1) if a.get("achieved") else None
                for a in datos.get("achievements") or []}

    # --------------------------------------------------------- comandos
    @app_commands.command(name="smite_vincular",
                          description="Vincula tu cuenta de Steam para usar /smite sin pegar la URL")
    @app_commands.describe(url="URL de tu perfil de Steam (o el SteamID64)",
                           usuario="Solo staff: vincular la cuenta de otra persona")
    async def smite_vincular(self, interaction: discord.Interaction, url: str,
                             usuario: discord.Member = None):
        await interaction.response.defer(thinking=True, ephemeral=True)
        objetivo = usuario or interaction.user
        if objetivo.id != interaction.user.id and not interaction.user.guild_permissions.manage_guild:
            await interaction.followup.send("Solo el staff puede vincular a otra persona.")
            return
        async with httputil.sesion(20) as session:
            steam64, err = await su.resolver_steam64(session, url)
        if err:
            await interaction.followup.send(f"⚠️ {err}")
            return
        su.vincular(objetivo.id, steam64, "smite")
        await interaction.followup.send(
            f"✅ Cuenta de **SMITE 2** vinculada a **{objetivo.display_name}**: `{steam64}`\n"
            "Ya puedes usar `/smite` sin parámetros. Las de `/cs` y `/rust` se quedan como estaban.")

    @app_commands.command(name="smite_desvincular", description="Elimina tu cuenta de Steam de SMITE 2")
    async def smite_desvincular(self, interaction: discord.Interaction):
        quitada = su.desvincular(interaction.user.id, "smite")
        await interaction.response.send_message(
            "🗑️ Cuenta de SMITE 2 desvinculada. Las de `/cs` y `/rust` siguen donde estaban."
            if quitada else "No tenías ninguna cuenta vinculada para SMITE 2.", ephemeral=True)

    @app_commands.command(name="smite",
                          description="SMITE 2: horas, progreso por rol y logros de una cuenta de Steam")
    @app_commands.describe(url="URL de Steam o @usuario (vacío = tu cuenta vinculada)")
    async def smite(self, interaction: discord.Interaction, url: str = None):
        await interaction.response.defer(thinking=True)
        if not config.STEAM_API_KEY:
            await interaction.followup.send("⚠️ Falta la `STEAM_API_KEY` en el `.env`.")
            return
        if not url:
            url = su.link_de(interaction.user.id, "smite")
            if not url:
                await interaction.followup.send(
                    "No tienes cuenta vinculada para SMITE 2. Usa `/smite_vincular` con la URL de tu "
                    "Steam, o pásame la URL directamente.")
                return
        try:
            async with httputil.sesion(25) as session:
                steam64, _etiqueta, err = await su.resolver_objetivo(session, interaction.guild, url, "smite")
                if err:
                    await interaction.followup.send(f"⚠️ {err}")
                    return
                perfil = await su.perfil_steam(session, steam64)
                juegos = await self._juegos(session, steam64)
                logros = await self._logros(session, steam64) if APPID in juegos else None
        except Exception as exc:
            # sin el mensaje: la URL de Steam lleva la clave
            log.warning("Steam falló en /smite: %s", type(exc).__name__)
            await interaction.followup.send("⚠️ No pude conectar con Steam, prueba más tarde.")
            return
        nombre = (perfil or {}).get("personaname") or steam64
        if APPID not in juegos:
            await interaction.followup.send(
                f"⚠️ **{discord.utils.escape_markdown(nombre)}** no tiene SMITE 2 en Steam, o tiene "
                "oculto *Detalles del juego* (Perfil → Editar → Privacidad).")
            return
        await interaction.followup.send(embed=self._embed(nombre, steam64, perfil, juegos, logros))

    # ------------------------------------------------------------ embed
    def _embed(self, nombre, steam64, perfil, juegos, logros):
        j = juegos[APPID]
        e = discord.Embed(title=nombre[:256], color=COLOR,
                          url=(perfil or {}).get("profileurl")
                          or f"https://steamcommunity.com/profiles/{steam64}")
        e.set_author(name="SMITE 2", url=f"https://store.steampowered.com/app/{APPID}")
        if (perfil or {}).get("avatarfull"):
            e.set_thumbnail(url=perfil["avatarfull"])
        partes = [f"🕹️ **{su.miles(round(j.get('playtime_forever', 0) / 60))} h** jugadas"]
        if j.get("playtime_2weeks"):
            partes.append(f"**{j['playtime_2weeks'] / 60:.1f} h** en 2 semanas".replace(".", ","))
        if juegos.get(APPID_SMITE1, {}).get("playtime_forever"):
            partes.append(f"{su.miles(round(juegos[APPID_SMITE1]['playtime_forever'] / 60))} h al SMITE 1")
        e.description = " · ".join(partes)

        if not logros:
            e.add_field(name="🏆 Logros", value="Ocultos en Steam.", inline=False)
        else:
            roles = []
            for rol, ingles, emoji in _ROLES:
                hechos = [v for n, v in _ESCALONES if logros.get(f"{ingles} {n}")]
                roles.append(f"{emoji} `{rol:<8}` {su.barra(len(hechos), 3, 6)} "
                             f"{'**' + hechos[-1] + '** victorias' if hechos else 'sin estrenar'}")
            e.add_field(name="🎭 Victorias por rol", value="\n".join(roles), inline=False)
            objetivos = []
            for etiqueta, emoji, nombres, textos in _OBJETIVOS:
                hechos = [t for n, t in zip(nombres, textos) if logros.get(n)]
                objetivos.append(f"{emoji} `{etiqueta:<10}` {'**' + hechos[-1] + '**' if hechos else '—'}")
            if logros.get("Titan Killer"):
                objetivos.append("🗿 Ha rematado a un Titán")
            if logros.get("Last God Standing"):
                objetivos.append("💀 Ha sido el último dios en pie")
            e.add_field(name="⚔️ Objetivos", value="\n".join(objetivos), inline=False)
            hechos = {n: t for n, t in logros.items() if t}
            texto = f"{su.barra(len(hechos), len(logros))} **{len(hechos)}/{len(logros)}**"
            if hechos:
                ultimo = max(hechos, key=hechos.get)
                if hechos[ultimo] > 1:
                    texto += f"\nÚltimo: *{ultimo}* · <t:{hechos[ultimo]}:R>"
            e.add_field(name="🏆 Logros", value=texto, inline=False)
        if j.get("rtime_last_played", 0) > 86400:
            e.timestamp = datetime.datetime.fromtimestamp(j["rtime_last_played"], datetime.timezone.utc)
        e.set_image(url=_PORTADA)
        e.set_footer(text="Datos de Steam · SMITE 2 no publica KDA ni rango")
        return e


async def setup(bot):
    await bot.add_cog(Smite(bot))
