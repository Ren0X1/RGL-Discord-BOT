# 📓 Changelog

Todas las novedades destacables de **RGL Discord BOT**.
Formato basado en [Keep a Changelog](https://keepachangelog.com/es/).

> ℹ️ **Versionado propio**: `MAJOR.FEATURE.MINOR.fFIX` (ej. `1.2.3.f1`).
> El workflow detecta el tipo por el mensaje del commit y sube la parte que toca:
> `major`/BREAKING → **MAJOR** · `feat` → **FEATURE** · `fix` → **FIX** · resto (refactor, chore, docs…) → **MINOR**.
> Al subir una parte, las de su derecha se reinician. Números calculados **simulando** todo el historial desde el primer commit.

---

## [3.0.0.f0] - 2026-12-21 · 💥 major
### ✨ Añadido
- 📣 **Cronista de CS**: cuando alguien vinculado acaba una partida, sale en el hilo de Counter con el marcador, cómo le fue a cada uno y una **pulla de la IA** hecha con los datos reales. Si iban varios juntos, una sola tarjeta. `/cronista` lo fuerza a mano.
- 🗺️ **Wipes de Rust por servidor**: el staff vincula un servidor con `/rust_servidor` y el bot avisa en el hilo de Rust un rato antes del wipe, con **cuenta atrás**, y cuando cambia el mapa publica **la imagen del mapa nuevo**, su semilla y lo que falta para el siguiente. `/wipes` enseña cómo va cada servidor.
- ⚡ **`/smite`**: horas, victorias por rol, objetivos y logros de SMITE 2, con `/smite_vincular`. SMITE 2 no publica KDA ni rango, así que sale lo que da Steam.
- 🏆 **`/lol`**: rango de SoloQ y Flex, campeones más jugados y últimas 10 partidas, con `/lol_vincular Nombre#TAG` (EUW por defecto).

---

## [2.0.0.f3] - 2026-12-08 · 🔧 fix
### 🐛 Arreglado
- 👻 **El estado viejo se quedaba pegado tras reiniciar el bot**: systemd lo para con `SIGTERM`, que no se trataba, y el proceso moría sin cerrar la sesión con Discord. Ahora se desconecta limpiamente.

---

## [2.0.0.f2] - 2026-12-08 · 🔧 fix
### 🧠 Mejorado
- 🏆 El estado pasa a **Compitiendo en alejandromz.es**. El tipo se elige con `STATUS_TYPE` (`custom`, `playing`, `watching`, `listening` o `competing`).

---

## [2.0.0.f1] - 2026-12-08 · 🔧 fix
### 🧠 Mejorado
- 🟢 El bot sale **Online** (antes, ausente y "Transmitiendo") con **https://alejandromz.es/** como estado personalizado. Se cambia con `STATUS_TEXT`; `STATUS_URL` desaparece.

---

## [2.0.0.f0] - 2026-11-26 · 💥 major
### 💥 Cambia
- 🖥️ **Adiós al panel web propio del bot.** Todo lo que hacía (estado, logs, editor del `.env`, memoria e interruptor de la IA, reiniciar / actualizar) se ha pasado a **[ZeroDesk](https://github.com/Ren0X1/ZeroDesk)**, el panel que ya corría en la Pi para el PC. Un panel, un servicio y menos RAM. Se van `panel/`, `panel.service` y las variables `PANEL_*`.
- 🐍 **Python 3.15** (instalado con `uv`, binario ya compilado: nada de compilar en la Zero 2 W). `startup.sh` recoge solo los parches nuevos (`uv python upgrade 3.15`).

### ⚡ Consume menos
- 🌐 **Una sola sesión HTTP para todo el bot** (`cogs/httputil.py`) en vez de abrir una nueva en cada comando: se reutilizan conexiones y se cachea el DNS.
- 😴 **Recordatorios y encuestas ya no miran la base de datos cada 15–30 s**: el bot duerme hasta que vence lo siguiente y se despierta al crear uno nuevo (`cogs/util.py`, `Programador`).
- 💾 **SQLite en modo WAL** en niveles, encuestas, recordatorios y tickets: menos escrituras en la tarjeta SD y sin bloqueos entre lecturas y escrituras.
- 📦 **Fuera `google-api-python-client`**: el backup habla con la API REST de Drive directamente. Esa librería cargaba al arrancar el documento de descubrimiento de Drive y se quedaba con varios MB para siempre.

### 🧠 IA más lista
- 🐛 **La IA llevaba tiempo sin personalidad**: con `AI_SYSTEM_PROMPT=` vacío en el `.env`, `getenv` devolvía `""` en vez del prompt por defecto. Ahora vacío = el de serie.
- 🤔 Piensa más antes de contestar: `reasoning_effort` pasa de `low` a **`medium`** (configurable con `AI_REASONING`), lee el doble de cada mensaje y sabe la fecha, la hora y **a quién está contestando**.
- 🎯 El prompt deja claro que ser gracioso no es ser tonto: si le preguntan algo en serio, contesta bien (y si no lo sabe, lo dice en vez de inventárselo).
- 🧹 **Memoria con criterio**: la captura ya no apunta enlaces, subidas de nivel, citas ni "fulano compartió algo"; solo lo que siga siendo verdad dentro de un mes, como mucho 2 datos por persona, sin mensajes de bots y con temperatura baja. La memoria aprendida que había se ha vaciado.

### 💾 Backups más completos
- 🗃️ Las bases SQLite se copian con la **API de backup de SQLite**: una foto consistente aunque el bot esté escribiendo (con WAL, copiar el `.db` a pelo podía dejar fuera lo último).
- 🖥️ Entra **ZeroDesk**: su `.env`, `estado.json`, `eventos.json`, `telemetria.db` y el unit `recarga-web.service` (`BACKUP_ZERODESK_DIR`).
- 📋 **`MANIFIESTO.txt`** dentro del zip: versión, commit, Python, paquetes exactos del venv y cómo restaurar.

### 🧠 Mejorado
- 🔧 `startup.sh` repone solo los permisos del repo antes del `git fetch` (el fallo de *insufficient permission* que dejaba el código viejo) y avisa a gritos si la sincronización falla.
- ⬆️ `pip install --upgrade-strategy eager`: también se actualizan las dependencias de las dependencias.
- 🧹 `bot.py` cierra la sesión HTTP al apagarse y no duplica el logging de discord.py.

---

## [1.5.1.f0] - 2026-09-07 · 🧹 limpieza
### 🗑️ Quitado
- 📤 **Fuera los avisos de commits**. Anunciar cada push a la rama principal llenaba el canal de ruido: lo que interesa es la **versión publicada**, no cada commit. Se van el aviso, `GITHUB_AVISAR_COMMITS`, `GITHUB_COMMITS_MAX` y `GITHUB_COMMITS_MENTION`, y con ellos la petición de commits por repo (una llamada menos a la API en cada vuelta).

### 🧠 Mejorado
- 🔔 El aviso de 📁 **repo nuevo** ya tiene su propia mención, `GITHUB_REPOS_MENTION` (antes iba con la de los commits). Los `.env` viejos siguen valiendo: si no está puesta, se usa `GITHUB_COMMITS_MENTION`.
- 🚀 En el canal de GitHub se quedan **releases**, **despliegues** y **repos nuevos**.

---

## [1.5.0.f0] - 2026-09-07 · ✨ feature
### ✨ Añadido
- 🐙 **Se vigilan usuarios de GitHub enteros, no repos sueltos**: se pone `GITHUB_USERS=Ren0X1` en el `.env.avisos` y el bot se baja **todos los repos públicos** de ese usuario y los sigue. Crear un repo nuevo ya no obliga a editar el `.env` ni a reiniciar: aparece solo, y encima se anuncia con un 📁 **Repo nuevo**. `GITHUB_REPOS` se queda para seguir repos de otra gente.
- 📤 **Avisos de commits**: hay repos que no sacan releases nunca (PibesMecanicos y compañía), así que ahora también se anuncian los **pushes a la rama principal**, agrupados en un solo embed con el hash, el mensaje y el autor de cada commit, y enlace al `compare` de GitHub. Se listan `GITHUB_COMMITS_MAX` (5) y el resto sale como *"y N más"*.
- 🌐 **Avisos de despliegues**: los *Deployments* de GitHub (Pages, Vercel, lo que sea). El aviso lleva el **estado** (🟢 success / 🔴 failure), la rama, el commit y el **enlace de la web recién publicada**. Los despliegues a medias no se anuncian: se dejan pendientes y se miran en la vuelta siguiente.
- 🎛️ **Panel de roles de noticias automatizado**: al añadir un juego con `/noticias_juego`, el bot **le crea el rol, lo mete en el panel de reaction roles y republica el panel** él solo. El rol se llama con `STEAM_NEWS_ROL_FORMATO` (por defecto `{emoji}︙Noticias {nombre}` → `⛑️︙Noticias Rust`), o sea **con el emoji que se le pase al comando**, y se **clona de `STEAM_NEWS_ROL_PLANTILLA`**: permisos, si destaca y si se puede mencionar salen de ese rol, y se coloca a su lado. El color va rotando por la paleta `STEAM_NEWS_ROL_COLORES`.
- 🔄 **`/noticias_panel`**: rehace el panel con todos los juegos vigilados de golpe, creando los roles que falten. Con `limpiar:True` limpia el canal y lo publica de cero.
- 🔍 **`/github`** fuerza una comprobación al momento (con barrido completo de releases) y **`/github_lista`** enseña los usuarios y repos vigilados con la última tag o commit de cada uno.

### 🧠 Mejorado
- 📍 **Republicar un panel de roles ya no ensucia el canal**: cada panel recuerda su canal y su mensaje, así que `/roles_publicar` **edita el de siempre**. El panel no se mueve de sitio y nadie se queda con botones huérfanos de paneles viejos. Con `limpiar:True` se borran los mensajes que el bot tuviera sueltos ahí y se publica uno nuevo.
- ♻️ **Los roles que pone el bot en un panel se marcan como `auto`**: al dejar de vigilar un juego se le quita su botón solo, y las entradas puestas a mano **nunca** se tocan.
- ✏️ Cambiarle el emoji o el nombre a un juego con `/noticias_juego` ahora **renombra también su rol** (solo si lo creó el bot), además del hilo.
- 🗑️ `/noticias_borrar` gana `borrar_rol:True`, que se lleva también el rol si lo había creado el bot.
- ⚙️ **Todo configurable por servidor**: panel, canal del panel, rol plantilla, formato del nombre y paleta de colores viven en `.env.avisos`. No hay ni un ID en el código, así que esto vale tal cual en otro servidor. Con `STEAM_NEWS_PANEL` vacío, la automatización se queda apagada.

### 🐛 Arreglado
- 🚦 **No se revienta el límite de la API de GitHub**. Sin token son **60 peticiones/hora** y fichar 15 repos preguntando releases + commits + despliegues por cada uno se las comía de una sentada. Ahora la lista de repos del usuario (**una sola petición**) ya dice quién se ha movido por su `pushed_at`, y solo a esos se les mira dentro; un repo recién fichado se apunta y no se le pregunta nada hasta que se mueva. En reposo son 4 peticiones/hora. Las releases se repasan enteras cada 2 h por si alguien publica una desde una tag vieja, que eso no cambia el `pushed_at`.

### 🔧 Interno
- El cog `releases` pasa a llamarse **`github`** y el estado se muda a `data/github_state.json`. El `releases_state.json` de antes **se migra solo**, conservando la tag de cada repo para no reanunciar nada.
- Los nombres viejos `GITHUB_RELEASES_REPOS`, `GITHUB_RELEASES_CHANNEL_ID` y `GITHUB_RELEASES_INTERVAL` **siguen valiendo**, para que un `.env` antiguo no se rompa.

---

## [1.4.0.f0] - 2026-09-06 · ✨ feature
### ✨ Añadido
- 🧵 **Los hilos de noticias ya no se archivan**: Discord cierra un hilo si nadie habla en él (7 días como mucho) y entonces desaparece de la lista del canal. Ahora, **cada día a las 11:00** (`STEAM_NEWS_KEEPALIVE_HOUR`, hora de `TIMEZONE`), el bot pasa por todos los hilos, **desarchiva** el que se hubiera cerrado, suelta un mensaje y **lo borra al momento**: cuenta como actividad, así que el contador de archivado vuelve a cero, y no queda rastro en el hilo. Se puede apagar con `STEAM_NEWS_KEEPALIVE=false` y probar a mano con `/noticias mantener:True`.
- 🎮 **`/noticias_juego`: añadir juegos por App ID desde Discord**, sin tocar el `.env.avisos` ni reiniciar el bot. Le pasas el `appid` (el número de `store.steampowered.com/app/730/`) y, si quieres, el `rol` al que pingar, el `nombre` y el `emoji`. Comprueba que el App ID existe **en la tienda de Steam** y coge de ahí el nombre si no se lo das, crea el hilo, lo estrena y **apunta por dónde va el feed sin publicar el histórico**. Si el juego ya estaba, lo actualiza (y le cambia el nombre al hilo si hace falta).
- 🗑️ **`/noticias_borrar`**: deja de vigilar un juego, con autocompletado de los que hay puestos. Con `borrar_hilo:True` se lleva también el hilo y sus noticias.
- 📋 **`/noticias_lista`**: todos los juegos vigilados de un vistazo — App ID, si viene del comando o del `.env.avisos`, rol al que avisa, hilo y cuándo fue su última noticia.

### 🧠 Mejorado
- 📐 **Noticias a ancho máximo**: Discord estrecha un embed hasta el texto más largo **salvo que lleve imagen**, y entonces lo estira al ancho máximo. Como no todas las noticias traen foto, las que no la llevan van ahora con un **PNG transparente de 1024x2 px** (88 bytes, embebido en el propio código) que no se ve pero fuerza el ancho máximo. El mismo parche va en el mensaje de estreno del hilo. Resultado: las mismas noticias ocupan bastante menos alto y hay que scrollear mucho menos.
- ✂️ **Se enseña más texto de cada noticia** (de 1400 a 2200 caracteres, que ahora caben en menos líneas) y, cuando hay que cortar, se remata con un enlace **«Seguir leyendo en Steam»** en vez del `[…]` seco de antes.
- ⚙️ **Los juegos ya no viven solo en el `.env.avisos`**: se fusionan los de `STEAM_NEWS_JUEGOS` con los de `data/steam_juegos.json` (los del comando), y si un appid está en los dos manda el del comando. El módulo arranca aunque no haya ningún juego configurado, para poder añadirlos en caliente. Como el fichero está en `data/`, entra en los backups automáticos.

## [1.3.0.f2] - 2026-09-02 · 🛠️ fix
### ✨ Añadido
- 🧵 **Mensaje de estreno de cada hilo de noticias**: hasta ahora el hilo de un juego no aparecía hasta que ese juego publicaba algo, así que el canal se veía vacío y no había forma de saber si estaba bien configurado. Ahora, la primera vez que el bot ve un juego, le crea el hilo y suelta dentro una presentación con **el rol al que va a avisar**, el App ID y cada cuánto comprueba. Sale **una sola vez por juego** y **no pinga a nadie** (el rol se enseña, pero sin notificar: todavía no lo tiene nadie). Añadir un juego nuevo a `STEAM_NEWS_JUEGOS` le crea su hilo en la siguiente vuelta.

## [1.3.0.f1] - 2026-09-02 · 🛠️ fix
### 📚 Documentación
- ⚠️ **`CLAUDE.md`**: documentado el fallo silencioso del despliegue. `startup.sh` corre como root pero hace el `git` como `renox`; si algún fichero del repo se queda de root, el fetch muere con *insufficient permission for adding an object* y **el script sigue y reinicia el bot con el código viejo**, diciendo "Hecho" igualmente. Se arregla con `sudo chown -R renox:renox /home/renox/discord-bot` y se comprueba siempre con `cat VERSION` en la Pi.

## [1.3.0.f0] - 2026-09-02 · ✨ feature
### ✨ Añadido
- 📰 **Noticias de Steam (`steamnews`)**: el bot vigila los juegos que le digas y publica en un canal lo que los **desarrolladores anuncian en Steam** (parches, devblogs, eventos). Cada juego tiene **su propio hilo** dentro del canal, así el canal principal se queda libre para el panel de reaction roles, y cada noticia **pinga al rol** de ese juego. Filtra el feed para quedarse solo con los anuncios oficiales (fuera PC Gamer, PCGamesN y SteamDB) y traduce el BBCode de Steam a markdown de Discord, con la imagen de cabecera y el vídeo de YouTube si los lleva. `/noticias` (staff) fuerza una comprobación.
- ⚙️ **`.env.avisos`**: fichero de configuración aparte para todo lo que el bot vigila (repos de GitHub y juegos de Steam). Las listas largas ya no ensucian el `.env` normal. Plantilla en `.env.avisos.example`; si el fichero no existe, esas funciones simplemente quedan apagadas.

### 🧠 Mejorado
- 💾 **El backup ya vale para levantar el bot en una máquina limpia**: además de `data/` y los `.env*` (incluido el nuevo `.env.avisos`), ahora se lleva el **`CLAUDE.md`** y los **units de systemd** (`discordbot.service`, `panel.service`, `bot-startup.service`), que viven fuera del repo y sin ellos el bot no arranca solo tras un reinicio. Lo único que sigue sin guardarse son las credenciales de Google Drive.
- 📚 **`CLAUDE.md` al día**: documenta los tres servicios de systemd **enteros y cómo instalarlos**, los dos ficheros de configuración, la vinculación de Steam por juego, el presupuesto de anchura de los embeds y el módulo de noticias. Y va dentro del backup.

## [1.2.0.f0] - 2026-09-02 · ✨ feature
### ✨ Añadido
- ⚔️ **`/rust_comparar`**: compara hasta 4 cuentas de Rust. Cada una con su medalla (ordenadas por K/D), K/D, bajas, muertes, horas, logros, puntería con barra, farmeo, caza y bloques puestos. Y al final un **"quién gana qué"** apartado por apartado, con el rey de la partida y el premio *manazas* para el que más veces se ha suicidado.

### 🧠 Mejorado
- 🏅 **`/cs_comparar` rediseñado** al estilo del nuevo `/cs`: jugadores ordenados por Leetify rating con 🥇🥈🥉, puntos verde/rojo en el rating y en clutch/aperturas, habilidades con barra, y un **"quién gana qué"** con 10 apartados (rating, winrate, puntería, posición, utilidad, headshots, reacción, preaim, clutch y aperturas) que corona al que más se lleva. Antes el veredicto era una sola línea en el pie.

### 🛠️ Corregido
- 🔗 **Vincular Rust ya no te desvincula de CS**: la cuenta de Steam se guardaba una sola vez para los dos juegos, así que quien usa una cuenta para CS y otra para Rust se pisaba la anterior con `/rust_vincular`. Ahora `data/steam_links.json` guarda **una cuenta por juego**. La primera vinculación sigue rellenando las dos (lo normal es tener una sola cuenta) y a partir de ahí cada comando toca solo la suya. Las vinculaciones que ya existían se migran solas a los dos juegos, así que nadie se queda fuera; si usas cuentas distintas, vuelve a lanzar el `/cs_vincular` o `/rust_vincular` que te falte.
- 🧹 `/cs_desvincular` y `/rust_desvincular` quitan solo lo suyo y lo dicen claro.

## [1.1.0.f0] - 2026-09-02 · ✨ feature
### 🧠 Mejorado
- 🎨 **Logo del juego en `/cs` y `/rust`**: los dos mensajes llevan ahora el icono oficial de Steam (Counter-Strike 2 y Rust) en la cabecera, con el avatar del jugador donde estaba. Si prefieres subir los logos como emojis del servidor, se pueden enchufar con `CS_EMOJI` y `RUST_EMOJI` en el `.env`.
- 🟢 **Verde y rojo en los números que lo piden**: Discord no deja pintar texto de color dentro de un embed, así que va un punto delante: el Leetify rating, el impacto por ronda (clutch, apertura, como CT/T), el LR de cada partida y el K/D de Rust salen con 🟢 si van a favor y 🔴 si van en contra.
- ✅ **Adiós a los cuadraditos**: las últimas partidas de `/cs` se marcan con ✅ ganada, ❌ perdida y 🟰 empate, que se distinguen de un vistazo (los 🟩🟥🟨 no).
- 📐 **`/rust` mejor repartido**: *Caza*, *Farmeo* y *Cómo la palma* van en ese orden para que los títulos no queden pegados, y las cantidades grandes se abrevian (`462,5K` en vez de `462.537`) para que quepan en su columna.

### 🛠️ Corregido
- 📏 **El texto ya no se cae debajo de su etiqueta**: en las columnas estrechas de Discord solo entran unos 15 caracteres entre etiqueta y valor, y varias filas de `/cs` (*Mecánica*, *Duelos de apertura*) y de `/rust` (*Farmeo*) se pasaban, así que el dato saltaba a la línea siguiente. Se han acortado las etiquetas, se ha reordenado la parrilla (*Trades* sube a la fila de tres columnas y el impacto por ronda baja a la de dos, que es más ancha) y todas las líneas se han medido para dejar margen.

## [1.0.0.f1] - 2026-09-02 · 🛠️ fix
### 🛠️ Corregido
- 🔫 **`/rust` culpaba a la privacidad sin motivo**: Steam responde lo mismo (error 400) cuando el perfil oculta las stats que cuando la cuenta no tiene el juego, y el bot soltaba siempre las instrucciones para cambiar la privacidad. Ahora consulta la lista de juegos para saber cuál de los dos es y responde lo que toca: *"esa cuenta no tiene Rust"* o las instrucciones de privacidad.

## [1.0.0.f0] - 2026-09-02 · 💥 major
### ✨ Añadido
- 🔫 **Stats de Rust**: `/rust [@usuario|url]` con enlace al perfil de Steam, K/D, horas jugadas, logros, puntería por arma con barra, cómo la palma, caza, farmeo, construcción y curiosidades (notas tocadas, metros a caballo, tiempo irradiado…). Los datos salen de la **Steam Web API**, gratis, que publica ~150 contadores del juego. Además `/rust_vincular` y `/rust_desvincular`.
- 🔗 **Una sola vinculación para los dos juegos**: la cuenta de Steam se guarda ahora en `data/steam_links.json` y la comparten `/cs` y `/rust`. Las vinculaciones que ya existían en `data/cs_links.json` **se migran solas** la primera vez, sin tener que volver a vincular a nadie.

### 🧠 Mejorado
- 📊 **`/cs` rediseñado y con mucha más chicha**: la API de Leetify publica 21 métricas y el bot solo usaba 9. Ahora enseña el **Leetify rating** como titular, los rangos que faltaban (**Premier** y **Renown**), las tres habilidades con **barra de progreso**, el impacto por ronda (clutch, apertura y rendimiento **como CT vs como T**), mecánica fina (**counter-strafing**, precisión al avistar), **duelos de apertura** separados por bando, **trades** (a cuántos venga y cuántas veces le vengan), **uso de utilidad** (flashes a rivales y a colegas, flashes que acaban en baja, daño de HE, utilidad sin gastar al morir) y la **forma de las últimas 10 partidas** en cuadritos, con el LR medio y la fuente de cada partida (FACEIT/Premier).
- 👥 **Compañeros del server**: si alguien con quien ha jugado últimamente tiene su Steam vinculado en el Discord, `/cs` lo menciona.
- 🎨 **El color del mensaje habla**: verde, azul, rosa o rojo según el Leetify rating del jugador. Y se pone el **avatar de Steam** como miniatura.
- ⚔️ **`/cs_comparar`** usa también el Leetify rating (antes decidía el ganador solo por puntería) y pinta las habilidades con barras.

### 🛠️ Corregido
- 🔢 **Números mal interpretados en `/cs`**: `clutch`, `apertura` y el rendimiento por bando son ratios por ronda, y se enseñaban en crudo junto a puntuaciones de 0 a 100 (salía un absurdo *"Clutch 0.1"* al lado de *"Aim 98.5"*). Ahora se muestran ×100 y con signo, como los pinta Leetify.
- 📈 Los porcentajes ya no se adivinan con una heurística (`si el valor es ≤ 1, multiplícalo por 100`), que era frágil: cada métrica se formatea según lo que de verdad devuelve la API.
- 🔐 **Los scripts perdían los permisos en cada actualización**: `startup.sh` y `update.sh` estaban guardados en git como `100644`, así que cada `git reset --hard` de la Pi los dejaba sin permiso de ejecución y había que hacerles `chmod` a mano. Ahora git guarda el **bit de ejecución** (`100755`) y se restauran solos al sincronizar; por si acaso, `startup.sh` también repone el permiso de todos los `.sh` después de cada sincronización.

## [0.27.0.f4] - 2026-08-27 · 🛠️ fix
### 🛠️ Corregido
- 📦 **Dependencias al día**: `requirements.txt` fija ahora los mínimos en las últimas versiones publicadas (discord.py 2.7.1, Flask 3.1.3, waitress 3.0.2, python-dotenv 1.2.3, tzdata 2026.3, google-api-python-client 2.199.0, google-auth 2.57.0, google-auth-oauthlib 1.4.1) y declara `aiohttp` y `Werkzeug`, que los cogs y el panel ya importaban directamente sin listarlos.
- 🧹 **`.gitignore`**: se ignora la carpeta `.claude/` (sesiones y ajustes locales de Claude Code).

## [0.27.0.f3] - 2026-08-17 · 🛠️ fix
### 🛠️ Corregido
- 🤫 **El bot no respondía con el modelo nuevo**: `gpt-oss-120b` es un modelo de razonamiento y se gastaba todos los tokens 'pensando', devolviendo respuestas vacías. Ahora se le manda `reasoning_effort=low`, `reasoning_format=hidden` y un presupuesto de tokens suficiente. También se limpian los tokens de control y se avisa en el log si llega una respuesta vacía.

## [0.27.0.f2] - 2026-08-17 · 🛠️ fix
### 🛠️ Corregido
- 🤖 **Modelo de IA actualizado**: Groq apagó `llama-3.3-70b-versatile` el 16/08/2026; ahora se usa `openai/gpt-oss-120b`. Además, si el modelo vuelve a caducar el bot avisa por DM al owner en vez de fallar en silencio.
- 🔇 Silenciados los `CommandNotFound` que llenaban el log al mencionar al bot.

## [0.26.0.f0] - 2026-08-06 · ✨ feature
### ✨ Añadido
- 💾 **Backups a Google Drive**: comprime `data/` cada X horas, lo sube a tu Drive (cuenta de servicio), rota los antiguos y avisa por DM. Comandos `/backup` y `/backups`.

## [0.25.0.f0] - 2026-08-06 · ✨ feature
### ✨ Añadido
- 🧠 **Control de la memoria de la IA**: `/ia_memoria` (ver numerado), `/ia_olvidar` (borrar un dato concreto) y `/ia_reset` (resetear usuario o servidor).
- 🎯 **Perfiles de CS vinculados**: `/cs_vincular` y `/cs_desvincular`; `/cs` ya funciona sin parámetros y acepta @menciones.
- ⚔️ **`/cs_comparar`**: compara hasta 4 perfiles o usuarios (los usuarios deben tener perfil vinculado).
- 🏅 **Niveles y XP**: XP por participar, `/rank` con barra de progreso, `/leaderboard` top 10 y `/xp_dar` / `/xp_reset` para staff.
- 🎛️ **Roles por botón**: paneles configurables por comando (`/roles_crear`, `/roles_add`, `/roles_quitar`, `/roles_listar`, `/roles_publicar`, `/roles_borrar`) con botones persistentes.

## [0.23.0.f0] - 2026-08-06 · ✨ feature
### 🧠 Mejorado
- **Memoria de la IA mucho más lista**: aprende cada 5 mensajes (aunque no responda), de forma **aditiva** (ya no se pisa lo aprendido), mapea a la gente **por número** (no se pierden datos), **refuerza** lo que se repite (`veces`) y **consolida a diario** fusionando duplicados. Migra sola el formato antiguo.
### 🔧 Cambiado
- 🗂️ Los ficheros de la IA (`ai_context.json`, `ai_saved.json`, `ai_state.json`) se guardan ahora en **`data/`** para dejar la raíz más limpia.

## [0.22.0.f0] - 2026-06-20 · ✨ feature
### ✨ Añadido
- 🩺 **Resumen del sistema al arrancar**: publica en el log CPU, RAM, temperatura, disco y versión al iniciarse.
- 📦 **Auto-versionado y releases** con GitHub Actions (formato `MAJOR.FEATURE.MINOR.fFIX`, detectado por el commit), fichero `VERSION` y este `CHANGELOG.md`.
- 🏷️ `/bot` muestra también la versión del bot.
### 🛠️ Corregido
- 🔕 `template_sync` deja de escribir "Plantilla sincronizada" en el log en cada sync (sincroniza en silencio).

## [0.21.0.f0] - 2026-06-19 · ✨ feature
- 🎯 **`/cs`**: estadísticas de Counter-Strike vía **Leetify** (rangos FACEIT/Premier/Wingman/Competitivo, Leetify rating, puntería, winrate y últimas partidas) + enlace a csstats.gg.

## [0.20.0.f0] - 2026-06-19 · ✨ feature
- 🌡️ **Alertas de salud** (DM al owner por temperatura/RAM/disco) y 🚫 **automod** (anti-invitaciones y anti-spam).

## [0.19.0.f0] - 2026-06-19 · ✨ feature
- 🚀 **Avisos de releases de GitHub** con `@everyone`.

## [0.18.0.f0] - 2026-06-15 · ✨ feature
- 🗣️ Ajuste de las directrices de estilo de la IA (respuestas más naturales).

## [0.17.0.f0] - 2026-06-15 · ✨ feature
- 🌅 **Resumen diario** gracioso del chat por la IA.

## [0.16.0.f0] - 2026-06-15 · ✨ feature
- 🏷️ Autocompletado de **nombre y mote** de los usuarios al arrancar (IA).

## [0.15.0.f0] - 2026-06-15 · ✨ feature
- 📖 Mejora de documentación y del manejo de contexto por usuario en la IA.

## [0.14.0.f0] - 2026-06-14 · ✨ feature
- ✂️ **División de mensajes largos** y adaptación de estilo en la IA.

## [0.13.0.f0] - 2026-06-14 · ✨ feature
- 🤖 **Módulo de charla con IA** con memoria y probabilidad de respuesta configurable.

## [0.12.0.f0] - 2026-06-10 · ✨ feature
- 😜 **Probabilidad configurable** en las auto-reacciones.

## [0.11.0.f0] - 2026-06-10 · ✨ feature
- 🎫 **Sistema de tickets** con panel y canales privados.

## [0.10.0.f1] - 2026-06-10 · 🛠️ fix
- 🗳️ Las encuestas **borran el mensaje original** al cerrarse (en vez de desactivar botones).

## [0.10.0.f0] - 2026-06-10 · ✨ feature
- 🗳️ **Encuestas** con botones persistentes y cierre temporizado.

## [0.9.0.f0] - 2026-06-09 · ✨ feature
- 🔄 **Auto-sync de la plantilla** del servidor con intervalo configurable.

## [0.8.2.f0] - 2026-06-09 · 🧹 minor
- ♻️ Refactor de la estructura del código (legibilidad).

## [0.8.1.f0] - 2026-06-09 · 🧹 minor
- ♻️ Refactor de la estructura del código.

## [0.8.0.f0] - 2026-06-09 · ✨ feature
- 🔐 Panel con **HTTPS** (werkzeug, sustituye a cheroot).

## [0.7.0.f0] - 2026-06-09 · ✨ feature
- ℹ️ Módulos **serverinfo** y **stats** + contadores de voz.

## [0.6.0.f0] - 2026-06-08 · ✨ feature
- 😜 Mejoras en **auto-reacciones** y en la carga de logs del dashboard.

## [0.5.0.f0] - 2026-06-08 · ✨ feature
- 😜 **Auto-reacciones** y 📬 **aviso al owner** al arrancar.

## [0.4.0.f0] - 2026-06-08 · ✨ feature
- 🎨 Rediseño del **login** y el **dashboard** del panel.

## [0.3.0.f0] - 2026-06-08 · ✨ feature
- 🖥️ **Panel web** con autenticación y monitorización del sistema.

## [0.2.0.f0] - 2026-06-05 · ✨ feature
- 📅 **Eventos**, 👋 **bienvenidas** y 🎲 **scrims**.

## [0.1.0.f0] - 2026-06-04 · ✨ feature
- 🧱 **Bot base**: 📋 logs, 🔊 voz temporal, ⏰ recordatorios y 📢 avisos de directos.

## [0.0.1.f0] - 2026-06-04 · 🌱 inicial
- 🌱 **Subida inicial**: estructura base del proyecto.
