<p align="center"><img src="web/public/logo.svg" width="82" alt="Símbolo de NEXO"></p>

# NEXO AI

**Asistente personal y centro de control para tus servidores.** Conversa en español, organiza tareas, recibe avisos y supervisa tus equipos desde una instalación propia.

**Versión 0.1 · Desarrollo activo · Licencia MIT**

![Panel de NEXO AI con cuatro servidores simulados](.github/assets/panel.png)

*Captura real de la interfaz en modo demostración. Las métricas son ficticias.*

## Primer inicio

Necesitas Git y Docker con Compose v2. En Windows usa Docker Desktop con contenedores Linux. El entorno probado es Linux x86-64 con Podman, Python 3.12 y PostgreSQL 17.

```sh
git clone https://github.com/moder-io/nexo-ai.git
cd nexo-ai
sh scripts/install.sh
```

En PowerShell, después de clonar el repositorio y entrar en la carpeta, ejecuta `./scripts/install.ps1`.

1. Abre [localhost:8080](http://localhost:8080). Selecciona **Explorar demostración** para navegar sin cuenta ni equipos. La demo de solo lectura usa datos y respuestas locales simulados.
2. Para crear el propietario, introduce un usuario, una contraseña de 12 caracteres o más y el valor de `SETUP_TOKEN` del archivo local `.env`. Los instaladores generan los secretos si ese archivo aún no existe. No compartas el archivo.
3. Prueba `/tarea Revisar copias`, `/tareas`, `/estado` o «Recuérdame en 30 minutos revisar la agenda». El modo inicial reconoce comandos sin contratar un servicio de IA.
4. Activa TOTP desde **Seguridad**. Al confirmar tendrás que iniciar sesión de nuevo. El rol observador da acceso a la monitorización del conjunto de equipos.

El puerto se publica solo en la interfaz de bucle local. Para acceder desde fuera de la máquina usa una VPN o un proxy HTTPS que conserve Host y permita WebSocket. Configura `COOKIE_SECURE=1` al usar HTTPS. Limita la exposición pública a los webhooks que necesites. No publiques los puertos de PostgreSQL, Docker ni de los agentes.

## Inteligencia y canales

Edita `.env` y ejecuta `docker compose up -d --force-recreate nexo` después de cambiar las variables. En **Inteligencia artificial** elige el proveedor y escribe el identificador de un modelo disponible en tu cuenta. Para imágenes necesitas un modelo con visión.

| Proveedor | Configuración |
| --- | --- |
| OpenAI, Anthropic o Gemini | `OPENAI_KEY`, `ANTHROPIC_KEY` o `GEMINI_KEY` |
| Ollama | `OLLAMA_URL` con sufijo /v1 accesible desde el contenedor |
| API compatible con OpenAI | `COMPATIBLE_URL` y, si procede, `COMPATIBLE_KEY` |
| Voz | `OPENAI_KEY` para transcripción y síntesis, incluso con un modelo de chat local |
| Memoria semántica | `EMBED_URL` completa de embeddings, `EMBED_MODEL` y `EMBED_KEY` opcional. Mantén dimensiones constantes. Sin servicio se usa texto y recencia. |

La memoria incluye tareas, compras, contactos, proyectos, notas, instrucciones y documentos de texto. Puedes editar, archivar, borrar y exportar desde **Memoria**. El modelo elegido recibe contexto de la conversación, recuerdos y datos de monitorización. Un proveedor externo puede recibir datos privados. Las cuentas autorizadas en mensajería comparten un espacio personal y deben ser de confianza.

- **Telegram** requiere `TELEGRAM_TOKEN`, `TELEGRAM_SECRET` y una lista de identificadores privados separados por comas en `TELEGRAM_USERS`. Registra mediante [setWebhook](https://core.telegram.org/bots/api#setwebhook) la URL HTTPS terminada en `/api/hooks/telegram` y el mismo secreto como secret_token. Inicia el chat con el bot antes de recibir avisos.
- **WhatsApp Business Cloud API** permanece desactivado. Las [condiciones de Meta](https://www.whatsapp.com/legal/business-solution-terms/) restringen los asistentes de IA de propósito general. Verifica la elegibilidad de tu caso y región antes de habilitarlo. Solo si está permitido, configura las variables WHATSAPP de .env.example, el webhook `/api/hooks/whatsapp`, las plantillas aprobadas para avisos y `WHATSAPP_PERMITTED=yes`. No se automatiza WhatsApp Web.
- Puedes adjuntar imágenes, audio, texto y PDF con texto extraíble de hasta 60 páginas. Límite de adjunto de 8 MB. En mensajería, `/archivo` seguido de una petición devuelve la respuesta como TXT.
- Activa las consultas opcionales desde **Integraciones**. Usa `/agenda`, `/gmail`, `/drive`, `/github`, `/tiempo`, `/noticias`, `/buscar` y `/casa`. Google requiere un token de acceso o cliente OAuth con refresh token y permisos de lectura. RSS, Brave y Home Assistant requieren sus variables correspondientes.

## Vincular un equipo

1. Prepara un endpoint HTTPS válido para el núcleo. Instala Python 3.12 con venv en cada equipo. Ejecuta `sh scripts/agent.sh` o `./scripts/agent.ps1` para preparar el entorno y crear `agent/agent.json`.
2. Sustituye la URL de ejemplo por el origen HTTPS. En **Servidores** añade un nombre y copia el código de un solo uso, válido durante diez minutos.
3. Ejecuta el script otra vez e introduce el código en la terminal. Protege el archivo de configuración que ahora contiene el token individual. Para servicio continuo usa el supervisor del sistema operativo con una cuenta de permisos mínimos.

El agente inicia conexiones salientes. Recoge CPU, memoria, disco, red, procesos y servicios. Según el equipo y los permisos puede leer sensores, NVIDIA, SMART, Docker, Proxmox, disponibilidad web, energía y copias. Las estadísticas conservan 90 días por defecto. Los valores ausentes se indican como N/D. Tras 150 segundos sin informes, el panel marca los datos como desactualizados.

Las acciones están bloqueadas inicialmente. Puedes añadir al JSON local listas de nombres concretos en `manage_services` y `manage_containers`, o permitir explícitamente `reboot` y `poweroff` en `power_actions`. En `actions` admite alias de scripts locales con ruta absoluta y argumentos fijos o un objeto con campo `wol` para Wake-on-LAN. Reinicia el agente tras editar. Habilita cada acción también en la ficha del equipo. Propón desde la web o con `/accion ID alias` y confirma en el panel. El modelo carece de acceso directo a la ejecución.

## Rutinas y alertas

Configura los umbrales, horario, prioridad, espera y canales en **Alertas**. Los avisos también quedan en **Registros**. En **Automatizaciones** puedes escribir, por ejemplo, `cada día a las 08:00 resumen`, `08:30 tareas`, `avísame si el disco supera el 90 %`, `backup Copia finalizada` o `webhook/despliegue Despliegue completado`. Para este último envía un POST a `/api/hooks/event/despliegue` con Authorization Bearer y el valor de EVENT_TOKEN. Horario del planificador según TZ, inicialmente Europe/Madrid.

## Operación y desarrollo

Con el entorno Python de pruebas activo y las dependencias de `web` instaladas, ejecuta `make check` con GNU Make desde la raíz. Ejecuta pytest sin la base externa y compila el panel. Para probar PostgreSQL por separado, sigue la indicación de la tabla sobre la base desechable.

React, TypeScript y Tailwind se compilan en una imagen que sirve FastAPI. PostgreSQL y pgvector mantienen el estado. Un único proceso ejecuta APScheduler y entrega actualizaciones mediante WebSocket. La API REST incluye [OpenAPI interactivo](http://localhost:8080/api/docs). Las escrituras del panel requieren la cabecera `X-Nexo: 1` y, salvo inicio de sesión, una sesión válida.

| Operación | Comando |
| --- | --- |
| Copia de PostgreSQL | `sh scripts/backup.sh`. Custodia .env por separado y cifra las copias fuera del equipo. |
| Actualizar | Tras una copia, `git pull --ff-only` y `docker compose up -d --build` |
| Detener y conservar datos | `docker compose down` |
| Desinstalar y destruir el volumen | Solo tras verificar la copia, `docker compose down -v`. Elimina por separado las configuraciones y tokens locales. |
| Pruebas | En un entorno Python aislado, `pip install -r dev.in` y `python -m pytest -q`. NEXO_TEST_DB selecciona una base desechable nexo_test cuyas tablas se recrean. |
| Compilar panel | Desde web, `npm ci` y `npm run build` |

## Alcance de esta versión

- Primera versión funcional para un propietario. Las reglas reconocen formatos concretos de español. Las herramientas de consulta se invocan por comando. Google, GitHub y Home Assistant son de lectura.
- El límite DAILY_REQUESTS cubre solicitudes de chat al modelo. MODEL_PRICES es un objeto JSON cuyas claves son proveedor/modelo y cuyos valores son dos precios USD por millón de tokens de entrada y salida. DAILY_USD se comprueba antes de cada solicitud usando el gasto acumulado. La última puede sobrepasar el umbral. Voz y embeddings se facturan aparte.
- PostgreSQL guarda mensajes y muestras en claro. Protege el almacenamiento. Los secretos de entorno y las copias requieren custodia local. Los plugins se ejecutan dentro del proceso y requieren código de confianza.
- Se han probado localmente la imagen, el navegador y la API. Los proveedores comerciales, la entrega real de mensajes y los equipos Windows, ARM, CasaOS, NAS y Proxmox requieren validación en destino. No hay alta disponibilidad, cola duradera de avisos, migrador de esquemas ni auditoría de seguridad independiente.

[Licencia MIT](LICENSE)
