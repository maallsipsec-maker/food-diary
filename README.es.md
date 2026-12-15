# Diario de comidas y síntomas

[English](README.md) · [Magyar](README.hu.md) · [Deutsch](README.de.md) · **Español** · [Français](README.fr.md) · [Polski](README.pl.md) · [Português](README.pt.md) · [中文](README.zh.md)

Una pequeña aplicación web autoalojada para que las familias registren las comidas, los síntomas y las deposiciones de un niño y entreguen al médico un resumen claro. Interfaz en español, inglés, húngaro, alemán, francés, polaco, portugués y chino.

- Comidas con ingredientes, los 14 alérgenos de la UE, desencadenantes digestivos (FODMAP, histamina, grasa…) y origen de la comida
- Síntomas con intensidad, duración y la comida tras la que aparecieron; heces según la escala de Bristol
- Tablas de frecuencia frente a la media general, con una marca estadística de «conviene vigilar»
- Fases de eliminación / reintroducción / tratamiento, comparadas con el periodo anterior
- Informe imprimible (A4 / PDF) y enlace de solo lectura con caducidad y código QR para el médico
- Varios perfiles infantiles, inicio de sesión, tema claro/oscuro, copia de seguridad completa en JSON

Biblioteca estándar de Python + SQLite: sin dependencias externas, y el navegador no carga nada de otros servidores.

> **Importante:** el diario ofrece un recuento de frecuencias, no un diagnóstico, y no sustituye al médico. Eliminad alimentos solo tras consultar con el alergólogo o gastroenterólogo: una exclusión prematura puede alterar los resultados de las pruebas. Ante síntomas agudos (dificultad para respirar, hinchazón de cara o lengua, vómitos repetidos, somnolencia inusual) llamad de inmediato al 112.

## Inicio rápido (Docker)

Imagen lista en GitHub Packages (`ghcr.io/maallsipsec-maker/food-diary`, amd64 y arm64, se reconstruye en cada versión):

```
docker run -d --name food-diary --restart unless-stopped -p 127.0.0.1:8080:8080 -v naplo-data:/data \
  -e AUTH_USERS="ana:contraseña1,luis:contraseña2" ghcr.io/maallsipsec-maker/food-diary:latest
```

O con el `docker-compose.yml` incluido: `docker compose pull && docker compose up -d` (imagen lista) o `docker compose up -d --build` (compilar desde el código). Antes, cambia las contraseñas en él. La base de datos está en el volumen `naplo-data` y se conserva al actualizar la imagen.

El contenedor escucha en `127.0.0.1:8080`; delante debe ir un proxy inverso con HTTPS, por ejemplo Caddy:

```
diario.example.es {
    reverse_proxy 127.0.0.1:8080
}
```

No lo publiques sin HTTPS: la contraseña y la cookie de sesión viajarían sin cifrar.

Detrás de un proxy inverso, el contenedor ve el proxy como la puerta de enlace de la red de Docker. Indica esa dirección en `TRUSTED_PROXIES` (ver `docker network inspect`); si no, el límite de intentos de inicio de sesión trata a todos los clientes como una sola IP.

La imagen la construye y publica `.github/workflows/docker.yml` cada vez que se publica una nueva versión en GitHub (p. ej. la etiqueta `v1.2.0`); también puede lanzarse a mano desde la pestaña Actions.

## Proxmox LXC (sin Docker)

En un contenedor Debian/Ubuntu (no hace falta nesting), como root, desde la carpeta descomprimida:

```
sh install.sh
nano /etc/naplo.env        # cambiar las contraseñas
systemctl enable --now naplo
```

Actualizar a una nueva versión desde la carpeta descomprimida: `sh deploy.sh` (la base de datos y las contraseñas se conservan).

Actualización con un solo archivo: `sh tools/build-deploy.sh` genera `naplo-deploy.sh`, un único archivo con todo el programa (con copia de seguridad, suma de comprobación y vuelta atrás automática). Cópialo al contenedor y ejecuta `sh naplo-deploy.sh`. Ocupa unos 170 KB: transfiérelo como archivo, pegarlo en la terminal puede bloquear la consola. También va adjunto a cada versión en GitHub.

El servicio se ejecuta con el usuario `naplo` y los datos están en `/var/lib/naplo/naplo.db`. Apunta el proxy inverso al puerto 8080 del contenedor y limita ese puerto al proxy con el cortafuegos. Las copias de seguridad de contenedores de Proxmox (`vzdump`) incluyen la base de datos.

## Configuración

Variables de entorno (`/etc/naplo.env` en LXC, `environment:` en Docker):

| Variable | Significado |
|---|---|
| `AUTH_USERS` | `ana:contraseña1,luis:contraseña2` – página de inicio de sesión con cookie. Sin comas en la contraseña ni dos puntos en el usuario. |
| `TRUSTED_PROXIES` | Direcciones IP del proxy inverso (por defecto `127.0.0.1,::1`). Solo de ellas se acepta el último elemento de `X-Forwarded-For` para el registro y el límite de intentos. |
| `TRUST_PROXY_USER_HEADER` | p. ej. `Remote-User`: el proxy inverso (Authelia, Authentik…) gestiona el inicio de sesión y envía el usuario en esta cabecera. El servidor solo debe ser accesible a través del proxy. |
| `DB_PATH` | Archivo SQLite (por defecto `./data/naplo.db`; Docker: `/data/naplo.db`) |
| `HOST`, `PORT` | por defecto `0.0.0.0`, `8080` |

Sin ninguna variable de autenticación, cualquiera puede acceder al diario: solo para pruebas.

## Inicio de sesión

- Página en `/login`, cookie de sesión (HttpOnly, SameSite=Lax, Secure detrás de un proxy HTTPS). «Mantener sesión iniciada» dura 30 días; si no, 1 día. Cada registro indica quién lo anotó. El menú de cierre de sesión permite cerrarla en este dispositivo o en todos.
- La autenticación HTTP Basic funciona para scripts (curl, Home Assistant…), pero no en el navegador: este reenviaría sin avisar las credenciales Basic guardadas tras cerrar sesión.
- Límite de intentos: en 5 minutos, 10 intentos fallidos por IP y 50 en total producen HTTP 429. El límite global protege frente al cambio de IP, pero durante un ataque también puede bloquear los inicios legítimos durante 5 minutos.
- Detrás de un proxy, el registro del servicio (`journalctl -u naplo`) muestra la IP real del cliente con la del proxy entre paréntesis; al arrancar muestra los proxies de confianza.
- Si el proxy gestiona el inicio de sesión, excluye `/r/*` y `/api/shared/*` de la protección; si no, el enlace del médico también pedirá iniciar sesión.

## Uso

**Tipos de registro**
- Comida: alimento, producto/ingredientes, cantidad, preparación, origen (casero / comedor, restaurante / comida preparada), alérgenos («contiene» y «puede contener trazas»), otros desencadenantes.
- Síntoma: etiquetas de síntomas, intensidad, tras qué comida, duración, medida tomada.
- Heces: escala de Bristol 1–7. Solo la consistencia anormal (1–2, 5–7) cuenta como síntoma en el resumen; el informe muestra la distribución aparte.

**Vista del diario.** Por defecto solo está desplegado el día de hoy (o el último día si hoy no hay registros); los demás días muestran un resumen y se abren al pulsarlos. El navegador recuerda la opción «Expandir todos los días».

**Resumen.** Las tablas muestran «seguida de síntoma / total» (p. ej. `4 / 6`) junto a la media de todas las comidas. «Conviene vigilar» solo aparece con al menos 5 casos cuyo límite inferior de Wilson al 95 % sigue por encima de la media; los elementos menos frecuentes aparecen atenuados. Son hipótesis, no pruebas: se comparan muchos elementos, los ingredientes van juntos y la ventana temporal también refleja la hora del día. Un síntoma vinculado a una comida posterior no se atribuye a esa comida, sino que cuenta según la ventana temporal. Los días de una fase de tratamiento se excluyen de las tablas por defecto (interruptor en el resumen y en el informe).

**Fases.** En la pestaña de resumen se puede registrar una eliminación, reintroducción o tratamiento (p. ej. antibiótico): qué, desde cuándo, hasta cuándo (vacío: en curso). El diario muestra la fase activa y su número de día. El resumen y el informe comparan los días con síntomas de cada fase con un periodo previo de igual duración; en las eliminaciones avisan si aun así se tomó algún alimento que contenga lo excluido (o trazas).

**Perfiles.** El niño se elige en la cabecera; cada vista y cada enlace compartido muestra solo ese perfil. Un perfil solo puede eliminarse si está vacío y no es el último.

**Informe y enlace compartido.** La pestaña «Resumen para el médico» abre el informe: eventos de síntomas, tablas de alérgenos y alimentos, fases, distribución de heces y el diario completo por días. «Imprimir / Guardar en PDF» imprime en A4. «Compartir con enlace» crea un enlace imposible de adivinar y de solo lectura (`/r/<token>`, válido 1, 7 o 30 días) que se abre sin iniciar sesión; solo se guarda un hash y cualquier enlace puede revocarse. El informe muestra todo el diario (sin los nombres de quien registró): compártelo solo con el médico y revócalo tras la consulta. Las páginas compartidas envían `X-Robots-Tag: noindex`.

**Copia de seguridad.** Al final del resumen: «Descargar copia completa (JSON)» exporta todos los perfiles, registros y fases (`GET /api/export`). «Restaurar desde archivo» solo añade lo que falta: no se sobrescribe ni se borra nada, así que el mismo archivo puede importarse varias veces. Los enlaces compartidos no se incluyen. Tamaño máximo de importación: 20 MB; si hace falta, aumenta el límite del proxy (nginx por defecto 1 MB: `client_max_body_size`).

Copia de la base de datos en funcionamiento con Docker:

```
docker compose exec naplo python -c "import sqlite3;s=sqlite3.connect('/data/naplo.db');d=sqlite3.connect('/data/backup.db');s.backup(d)"
```

## Idiomas

Español, inglés, húngaro, alemán, francés, polaco, portugués y chino. La interfaz sigue el idioma del navegador (húngaro si no hay diccionario para él) y se puede cambiar en la cabecera, en la página de inicio de sesión y en el informe; la elección se guarda por navegador.

Los valores guardados (alérgenos, síntomas, desencadenantes, origen, preparación, duración) permanecen en húngaro en la base de datos, así que cambiar de idioma nunca afecta a los registros existentes; solo se traduce cómo se muestran.

Añadir un idioma:

1. Copia `static/js/lang/hu.js` como, por ejemplo, `it.js` y traduce los textos. Las claves y los parámetros como `{n}` se mantienen; `_locale` define el formato de fecha (p. ej. `it-IT`).
2. Los plurales pueden darse como objeto en una línea: `"log.count.meals": {"one": "{n} pasto", "other": "{n} pasti"}`.
3. Los valores guardados se traducen con claves como `"v.alg.Tej": "Latte"`; `python3 tools/i18n_check.py hu` muestra la lista completa.
4. En `static/js/i18n.js`: `import it from './lang/it.js';` y añádelo a `DICTS` y `LANGS`.
5. `python3 tools/i18n_check.py it` indica lo que aún falta. Las claves que faltan se muestran en húngaro.

Los textos generados por el servidor (página de enlace caducado, errores de la API) están en húngaro; la página de inicio de sesión traduce los errores según el código de estado.

## Estructura del proyecto

Ver el [README en inglés](README.md#project-layout).

Las listas de alérgenos, desencadenantes y origen están en dos sitios: `static/js/model.js` y `server.py`. Cámbialas siempre juntas.

## Pruebas

`sh tests/run.sh`: cada prueba usa su propia base de datos temporal y su propio puerto. Requiere `pip install playwright opencv-python` y `playwright install chromium`.

## Licencia

MIT, ver [LICENSE](LICENSE). La biblioteca de códigos QR incluida (`static/js/vendor/qrcode.js`, qrcode-generator, © Kazuhiko Arase) también tiene licencia MIT; su cabecera de licencia se conserva en el archivo.
