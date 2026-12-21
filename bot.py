"""
RGL Discord BOT — punto de entrada.

Crea el bot, carga los módulos de ``cogs/`` (tupla ``COGS``) y sincroniza los
slash commands en el servidor de ``GUILD_ID``. Toda la configuración sale de
``config.py`` (que lee ``.env`` y ``.env.avisos``).

Pensado para una Raspberry Pi Zero 2 W: una sola sesión HTTP para todo el
proceso (``cogs/httputil.py``) y nada de bucles que despierten sin motivo.
"""

import asyncio
import logging
import signal

import discord
from discord.ext import commands

import config
from cogs import httputil

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("bot")

# --- Intents (permisos de eventos que recibe el bot) ---
intents = discord.Intents.default()
intents.members = True          # entrar/salir, cambios de miembro
intents.presences = True        # detección de streaming
intents.message_content = True  # leer contenido para los logs
intents.voice_states = True     # canales de voz temporales
intents.guilds = True

COGS = (
    "cogs.logs",
    "cogs.tempvoice",
    "cogs.reminders",
    "cogs.streams",
    "cogs.events",
    "cogs.moderation",
    "cogs.stats",
    "cogs.welcome",
    "cogs.scrim",
    "cogs.autoreact",
    "cogs.owner_notify",
    "cogs.serverinfo",
    "cogs.serverstats",
    "cogs.template_sync",
    "cogs.polls",
    "cogs.tickets",
    "cogs.ai_chat",
    "cogs.github",
    "cogs.health",
    "cogs.automod",
    "cogs.botinfo",
    "cogs.csstats",
    "cogs.rust",
    "cogs.levels",
    "cogs.reactionroles",
    "cogs.backup",
    "cogs.steamnews",
    "cogs.cronista",
    "cogs.rustwipes",
    "cogs.smite",
    "cogs.lol",
)


def _actividad():
    """Actividad que sale bajo el nombre, según STATUS_TYPE y STATUS_TEXT."""
    tipos = {t: discord.ActivityType[t] for t in ("playing", "watching", "listening", "competing")}
    if config.STATUS_TYPE in tipos:
        return discord.Activity(type=tipos[config.STATUS_TYPE], name=config.STATUS_TEXT)
    if config.STATUS_TYPE != "custom":
        log.warning("STATUS_TYPE=%s no existe; uso 'custom'", config.STATUS_TYPE)
    return discord.CustomActivity(name=config.STATUS_TEXT)


class MiBot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=intents,
            help_command=None,
            # Bola verde + actividad. Va aquí y no en on_ready para que
            # se mande al identificarse y no se pierda en las reconexiones.
            status=discord.Status.online,
            activity=_actividad(),
        )

    async def setup_hook(self):
        for ext in COGS:
            try:
                await self.load_extension(ext)
                log.info("Módulo cargado: %s", ext)
            except Exception:
                log.exception("Error cargando %s", ext)

        # Sincronizar slash commands.
        if config.GUILD_ID:
            guild = discord.Object(id=config.GUILD_ID)
            # 1) Registrar los comandos en el servidor (aparecen al instante)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            # 2) Borrar los comandos GLOBALES antiguos para que no salgan
            #    duplicados/obsoletos en las sugerencias.
            self.tree.clear_commands(guild=None)
            await self.tree.sync()
            log.info("Comandos sincronizados en el servidor %s y limpiados los globales antiguos", config.GUILD_ID)
        else:
            synced = await self.tree.sync()
            log.info("Slash commands sincronizados globalmente (%d). Pueden tardar en propagarse.", len(synced))

    async def close(self):
        # Primero el bot (que aún puede usar la sesión al descargar cogs) y
        # después la sesión HTTP compartida, para no dejar conexiones colgando.
        await super().close()
        await httputil.cerrar()
        log.info("Bot desconectado de Discord")

    async def on_command_error(self, ctx, error):
        # Al mencionar al bot ("@bot lo que sea"), discord.py intenta interpretar
        # el texto como un comando de prefijo y llena el log de CommandNotFound.
        # Esas menciones las gestiona el módulo de IA, así que las ignoramos.
        if isinstance(error, commands.CommandNotFound):
            return
        log.warning("Error en comando de prefijo: %s", error)

    async def on_ready(self):
        log.info("Conectado como %s (ID %s)", self.user, self.user.id)
        log.info("En %d servidor(es)", len(self.guilds))


def main():
    if not config.TOKEN:
        raise SystemExit("Falta DISCORD_TOKEN en el archivo .env")
    bot = MiBot()
    # systemd para el servicio con SIGTERM, que discord.py no trata: el proceso
    # moría en seco, sin close(), y Discord seguía un rato enseñando el estado de
    # la sesión vieja. Se convierte en un Ctrl+C, que sí cierra todo en orden.
    signal.signal(signal.SIGTERM, lambda *_: signal.raise_signal(signal.SIGINT))
    # log_handler=None: el logging ya está configurado arriba y así no se duplica
    bot.run(config.TOKEN, log_handler=None)


if __name__ == "__main__":
    main()
