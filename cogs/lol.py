"""
Módulo 31 — Estadísticas de League of Legends.

/lol [quien] [region]               -> rango, campeones y últimas partidas
/lol_vincular <Nombre#TAG> [region] -> vincula tu Riot ID (EUW por defecto)
/lol_desvincular                    -> lo quita

Los datos salen del servidor MCP público de OP.GG (https://mcp-api.op.gg/mcp),
que no pide clave. La API oficial de Riot sí, y la gratuita caduca cada 24 h.

OP.GG no contesta en JSON normal: manda una cabecera con las clases y sus campos
y luego los datos como llamadas, `Stats(17,28805,...)`. `leer_opgg()` lo pasa a
diccionarios recorriendo el árbol sintáctico, sin ejecutar nada.

Vinculaciones en data/lol_links.json: {uid: {"id": "Nombre#TAG", "region": "EUW"}}
"""

import ast
import datetime
import json
import logging
import os
import re
import urllib.parse

import discord
from discord import app_commands
from discord.ext import commands

from cogs import httputil
from cogs import steamutil as su

log = logging.getLogger("lol")

RUTA = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "lol_links.json")
MCP = "https://mcp-api.op.gg/mcp"
REGIONES = ("EUW", "EUNE", "NA", "KR", "BR", "LAN", "LAS", "OCE", "TR", "JP", "RU")
_COLOR = 0xC89B3C

_TIERS = {"IRON": ("Hierro", 0x6B5B53), "BRONZE": ("Bronce", 0x8C5A3C), "SILVER": ("Plata", 0x8A9BA8),
          "GOLD": ("Oro", 0xD4A645), "PLATINUM": ("Platino", 0x4E9996), "EMERALD": ("Esmeralda", 0x2AA55A),
          "DIAMOND": ("Diamante", 0x576BCE), "MASTER": ("Maestro", 0x9A4EAE),
          "GRANDMASTER": ("Gran Maestro", 0xCD4545), "CHALLENGER": ("Aspirante", 0xF4C874)}
_SIN_DIVISION = ("MASTER", "GRANDMASTER", "CHALLENGER")
_COLAS = {"SOLORANKED": "SoloQ", "FLEXRANKED": "Flex", "NORMAL": "Normal", "ARAM": "ARAM",
          "ARENA": "Arena", "URF": "URF", "QUICKPLAY": "Rápida", "SWIFTPLAY": "Swiftplay"}

_PERFIL = ["data.summoner.{game_name,tagline,level,profile_image_url,updated_at}",
           "data.summoner.league_stats[].{game_type,win,lose,is_hot_streak}",
           "data.summoner.league_stats[].tier_info.{division,lp,tier}",
           "data.summoner.most_champions.{game_type,play,win,lose}",
           "data.summoner.most_champions.champion_stats[].{champion_name,play,win,lose,kill,death,assist}"]


class NoEncontrado(Exception):
    """OP.GG no conoce a ese invocador."""


# ------------------------------------------------------------- OP.GG
def leer_opgg(texto):
    """La respuesta de OP.GG -> diccionarios y listas."""
    clases = {m.group(1): m.group(2).split(",")
              for m in re.finditer(r"^class (\w+): (.+)$", texto, re.M)}
    cuerpo = texto.split("\n\n", 1)[1].strip()
    constantes = {"null": None, "true": True, "false": False}

    def valor(n):
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.List):
            return [valor(x) for x in n.elts]
        if isinstance(n, ast.Name) and n.id in constantes:
            return constantes[n.id]
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -valor(n.operand)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in clases:
            return dict(zip(clases[n.func.id], (valor(a) for a in n.args)))
        raise ValueError(f"OP.GG ha mandado algo que no entiendo: {ast.dump(n)[:80]}")

    return valor(ast.parse(cuerpo, mode="eval").body)


async def _mcp(session, herramienta, **args):
    async with session.post(MCP, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": herramienta, "arguments": {"lang": "es_ES", **args}}},
            headers={"Accept": "application/json, text/event-stream",
                     "User-Agent": "RGL-Discord-BOT"}) as r:
        if r.status != 200:
            raise RuntimeError(f"OP.GG respondió {r.status}")
        d = await r.json(content_type=None)
    if "error" in d:
        mensaje = str(d["error"].get("message") or "")
        if "not found" in mensaje.lower():
            raise NoEncontrado(mensaje)
        raise RuntimeError(f"OP.GG: {mensaje[:120]}")
    return leer_opgg(d["result"]["content"][0]["text"])["data"]


# ----------------------------------------------------- vinculaciones
def _links():
    try:
        with open(RUTA, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.warning("No pude leer %s: %s", RUTA, exc)
        return {}


def _guardar(d):
    os.makedirs(os.path.dirname(RUTA), exist_ok=True)
    with open(RUTA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(RUTA + ".tmp", RUTA)


def partir_riot_id(texto):
    """'Ren0X#RGL' -> ('Ren0X', 'RGL'). None si no lo parece."""
    m = re.fullmatch(r"\s*([^#]{2,32}?)\s*#\s*(\w{2,8})\s*", texto or "")
    return (m.group(1), m.group(2)) if m else None


def _wr(g, p):
    total = (g or 0) + (p or 0)
    return f"{(g or 0) / total * 100:.0f}%" if total else "—"


def _kda(k, d, a):
    return f"{((k or 0) + (a or 0)) / d:.2f}" if d else "perfecto"


_opciones_region = [app_commands.Choice(name=r, value=r) for r in REGIONES]


class LoL(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # --------------------------------------------------------- comandos
    @app_commands.command(name="lol_vincular", description="Vincula tu Riot ID para usar /lol sin escribirlo")
    @app_commands.describe(riot_id="Tu Riot ID completo: Nombre#TAG", region="Por defecto EUW",
                           usuario="Solo staff: vincular a otra persona")
    @app_commands.choices(region=_opciones_region)
    async def lol_vincular(self, interaction: discord.Interaction, riot_id: str,
                           region: app_commands.Choice[str] = None, usuario: discord.Member = None):
        await interaction.response.defer(thinking=True, ephemeral=True)
        objetivo = usuario or interaction.user
        if objetivo.id != interaction.user.id and not interaction.user.guild_permissions.manage_guild:
            await interaction.followup.send("Solo el staff puede vincular a otra persona.")
            return
        partes = partir_riot_id(riot_id)
        if not partes:
            await interaction.followup.send("⚠️ Ponlo completo, con la almohadilla: `Nombre#TAG`.")
            return
        reg = region.value if region else "EUW"
        try:
            async with httputil.sesion(25) as session:
                s = (await _mcp(session, "lol_get_summoner_profile", game_name=partes[0], tag_line=partes[1],
                                region=reg, desired_output_fields=_PERFIL[:1]))["summoner"]
        except NoEncontrado:
            await interaction.followup.send(
                f"⚠️ OP.GG no encuentra **{'#'.join(partes)}** en {reg}. ¿Es otra región?")
            return
        except Exception as exc:
            log.warning("OP.GG falló al vincular: %s", exc or type(exc).__name__)
            await interaction.followup.send("⚠️ OP.GG no contesta, prueba más tarde.")
            return
        d = _links()
        d[str(objetivo.id)] = {"id": f"{s['game_name']}#{s['tagline']}", "region": reg}
        _guardar(d)
        await interaction.followup.send(
            f"✅ **{s['game_name']}#{s['tagline']}** ({reg}, nivel {s['level']}) vinculado a "
            f"**{objetivo.display_name}**. Ya puedes usar `/lol` a secas.")

    @app_commands.command(name="lol_desvincular", description="Elimina tu Riot ID vinculado")
    async def lol_desvincular(self, interaction: discord.Interaction):
        d = _links()
        habia = d.pop(str(interaction.user.id), None)
        if habia:
            _guardar(d)
        await interaction.response.send_message(
            f"🗑️ **{habia['id']}** desvinculado." if habia else "No tenías ningún Riot ID vinculado.",
            ephemeral=True)

    @app_commands.command(name="lol", description="League of Legends: rango, campeones y últimas partidas")
    @app_commands.describe(quien="Nombre#TAG o @usuario (vacío = tu cuenta vinculada)",
                           region="Solo si pones un Nombre#TAG. Por defecto EUW")
    @app_commands.choices(region=_opciones_region)
    async def lol(self, interaction: discord.Interaction, quien: str = None,
                  region: app_commands.Choice[str] = None):
        await interaction.response.defer(thinking=True)
        uid = su.id_de_mencion(quien) if quien else interaction.user.id
        reg = region.value if region else "EUW"
        if uid:
            link = _links().get(str(uid))
            if not link:
                await interaction.followup.send(
                    "No tienes Riot ID vinculado. Usa `/lol_vincular` con tu `Nombre#TAG`." if not quien else
                    "Esa persona no ha vinculado su Riot ID (`/lol_vincular`).")
                return
            partes, reg = partir_riot_id(link["id"]), link["region"]
        else:
            partes = partir_riot_id(quien)
        if not partes:
            await interaction.followup.send("⚠️ Ponlo completo, con la almohadilla: `Nombre#TAG`.")
            return
        quien_es = {"game_name": partes[0], "tag_line": partes[1], "region": reg}
        try:
            async with httputil.sesion(25) as session:
                s = (await _mcp(session, "lol_get_summoner_profile", **quien_es,
                                desired_output_fields=_PERFIL))["summoner"]
                try:
                    partidas = (await _mcp(session, "lol_list_summoner_matches", **quien_es, limit=10,
                                           desired_output_fields=["data.game_history"]))["game_history"] or []
                except Exception as exc:     # el perfil ya vale por sí solo
                    log.warning("OP.GG sin partidas de %s: %s", partes, exc or type(exc).__name__)
                    partidas = None
        except NoEncontrado:
            await interaction.followup.send(
                f"⚠️ OP.GG no encuentra **{discord.utils.escape_markdown('#'.join(partes))}** en {reg}.",
                allowed_mentions=discord.AllowedMentions.none())
            return
        except Exception as exc:
            log.warning("OP.GG falló: %s", exc or type(exc).__name__)
            await interaction.followup.send("⚠️ OP.GG no contesta, prueba más tarde.")
            return
        await interaction.followup.send(embed=self._embed(s, partidas, reg))

    # ------------------------------------------------------------ embed
    def _embed(self, s, partidas, reg):
        rid = f"{s['game_name']}-{s['tagline']}"
        e = discord.Embed(title=f"{s['game_name']}#{s['tagline']}", color=_COLOR,
                          url=f"https://op.gg/es/lol/summoners/{reg.lower()}/{urllib.parse.quote(rid)}")
        e.set_author(name="League of Legends")
        if s.get("profile_image_url"):
            e.set_thumbnail(url=s["profile_image_url"])
        e.description = f"🌍 **{reg}** · Nivel **{s.get('level') or '?'}**"

        # --- rangos (el color del embed es el del rango más importante) ---
        for cola in ("SOLORANKED", "FLEXRANKED"):
            r = next((x for x in s.get("league_stats") or [] if x.get("game_type") == cola), {})
            t = r.get("tier_info") or {}
            if t.get("tier"):
                nombre, color = _TIERS.get(t["tier"], (t["tier"].title(), _COLOR))
                if e.color.value == _COLOR:
                    e.color = color
                division = "" if t["tier"] in _SIN_DIVISION else f" {t.get('division') or ''}"
                texto = (f"**{nombre}{division}** · {t.get('lp') or 0} LP\n"
                         f"{r.get('win') or 0}V {r.get('lose') or 0}D · **{_wr(r.get('win'), r.get('lose'))}**"
                         + (" 🔥" if r.get("is_hot_streak") else ""))
            else:
                texto = "Sin clasificar"
            e.add_field(name=f"🏅 {_COLAS[cola]}", value=texto, inline=True)

        # --- campeones ---
        camp = (s.get("most_champions") or {}).get("champion_stats") or []
        if camp:
            e.add_field(name="⭐ Más jugados en ranked", inline=False, value="\n".join(
                f"**{c['champion_name']}** · {c['play']} partidas · {_wr(c['win'], c['lose'])} · "
                f"KDA {_kda(c['kill'], c['death'], c['assist'])}" for c in camp[:5]))

        # --- últimas partidas ---
        lineas, ganadas, jugadas = [], 0, 0
        for g in partidas or []:
            p = (g.get("participants") or [{}])[0]
            st = p.get("stats") or {}
            if not st:
                continue
            # lo que no es ni ganar ni perder es un remake
            icono = {"WIN": "✅", "LOSE": "❌", "LOSS": "❌"}.get(st.get("result"), "➖")
            if icono != "➖":
                jugadas += 1
                ganadas += icono == "✅"
            cola = g.get("game_type") or ""
            fecha = datetime.datetime.fromisoformat(g["created_at"])
            lineas.append(
                f"{icono} **{p.get('champion_name') or '?'}** {st.get('kill') or 0}/{st.get('death') or 0}/"
                f"{st.get('assist') or 0} · {_COLAS.get(cola, cola.replace('_', ' ').title())} · "
                f"<t:{int(fecha.timestamp())}:R>")
        if lineas:
            e.add_field(name=f"📜 Últimas {len(lineas)} · {ganadas}V {jugadas - ganadas}D",
                        value="\n".join(lineas)[:1024], inline=False)
        elif partidas is not None:
            e.add_field(name="📜 Últimas partidas", inline=False,
                        value="OP.GG no tiene ninguna. Si has jugado hace poco, abre el perfil "
                              "(arriba, en el nombre) y dale a **Actualizar**.")
        if s.get("updated_at"):
            e.timestamp = datetime.datetime.fromisoformat(s["updated_at"])
        e.set_footer(text="Datos de OP.GG · actualizado")
        return e


async def setup(bot):
    await bot.add_cog(LoL(bot))
