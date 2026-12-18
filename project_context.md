# Contexto del proyecto GoalX

Documento de orientación para futuras modificaciones. Describe el repositorio
inspeccionado; verifica el código y la configuración antes de asumir que un
comportamiento sigue vigente. Las instrucciones para agentes están en
[AGENTS.md](AGENTS.md).

## Producto y arquitectura

GoalX, también llamado Goal Picks o MatchLab en distintas partes del
repositorio, es una aplicación de análisis de fútbol: permite seleccionar una
competición y equipos, consultar predicciones y estadísticas, revisar partidos
en vivo y destacados, y utilizar el chat público. Combina una SPA React con una
API FastAPI, modelos estadísticos y de aprendizaje automático, datos históricos
locales o PostgreSQL y servicios deportivos externos.

```text
Navegador React
  ├─ rutas y estado compartido de competición/autenticación
  └─ peticiones relativas /api
       └─ FastAPI
            ├─ runtime y modelos por competición
            ├─ histórico CSV o PostgreSQL y archivos JSON
            └─ servicios deportivos y, opcionalmente, OpenAI
```

En desarrollo Vite reenvía `/api` a FastAPI. En el contenedor se compila la
SPA y se copia a `web/` junto al servidor.

## Estructura principal

| Ruta | Responsabilidad |
| --- | --- |
| `src/main.jsx`, `src/App.jsx` | Punto de entrada, proveedores y rutas React. |
| `src/pages/` | Inicio, privacidad y páginas de login/administración. |
| `src/components/` | Navegación, analítica, partidos en vivo, chat, anuncios y otros componentes. |
| `src/context/` | Estado compartido de autenticación y competición. |
| `src/utils/` | i18n, logos de equipos y exportación de informes. |
| `src/locales/` | Traducciones JSON en seis idiomas. |
| `src/assets/imagenes/`, `public/` | Escudos, marcas e imágenes y archivos públicos. |
| `src/index.css`, `src/styles/tokens.css` | Estilos globales y tokens base. |
| `server/` | API, configuración de competiciones, modelos, servicios y datos. |
| `server/data/` | Históricos y JSON organizados por competición; también existen archivos históricos en la raíz de `server/`. |
| `tests/` | Prueba Python de migración de históricos. |
| `.github/workflows/` | Automatización de sincronización de datasets. |
| `Dockerfile`, `build_release.py` | Imagen de despliegue y empaquetado local para Windows, respectivamente. |

## Tecnologías

- **Interfaz:** React 19, React DOM, React Router 7, Vite 8 y JavaScript/JSX.
- **Bibliotecas:** Axios, i18next/react-i18next y detector de idioma, Recharts,
  Font Awesome, SweetAlert2, jsPDF y html2canvas.
- **Servidor:** Python, FastAPI y Uvicorn; el Dockerfile usa Python 3.12 y
  Node 22 para compilar el frontend.
- **Análisis:** NumPy, pandas, SciPy, scikit-learn y XGBoost.
- **Integraciones y persistencia:** requests, websockets, cliente OpenAI,
  python-dotenv, psycopg y tzdata; históricos CSV o PostgreSQL.
- **Calidad:** ESLint con reglas de JavaScript, React Hooks y React Refresh;
  `unittest` para la prueba Python localizada. Las dependencias Python en
  `server/requirements.txt` no tienen versiones fijadas.

Las versiones y scripts de JavaScript se definen en `package.json`.
`package-lock.json` está ignorado por Git; no debe asumirse que existe un
lockfile versionado.

## Frontend: composición y flujos

`src/main.jsx` monta React con `BrowserRouter` e inicializa i18n. `App.jsx`
envuelve las rutas en `AuthProvider` y `CompetitionProvider`. Además de `/` y
`/politica-de-privacidad`, `/admin/partidos` ofrece el registro administrativo
privado de partidos; no está enlazado desde la interfaz pública.

La página `src/pages/Home/Home.jsx` compone:

| Componente | Función |
| --- | --- |
| `Navbar` y `LanguageSelector` | Navegación, competición e idioma. |
| `SeasonHighlights` | Destacados de temporada. |
| `MatchAnalytics` | Selección de partido, predicción y presentación de analítica. |
| `LiveCenter` | Partidos y datos en vivo. |
| `LiveChat` y `LiveChatFloating` | Interfaz del chat público y acceso flotante. |
| `AdBanner`, `MonetagAd` | Integraciones de anuncios. |
| `Footer` | Pie y navegación complementaria. |

También existen `SportsSelect`, `OnlineUsers`, `ExportPdfButton` y `AdminRoute`.
Su presencia no significa que estén montados en todas las páginas.

`MatchAnalytics` divide responsabilidades entre `hooks/useMatchData.js`,
`useMatchPrediction.js` y `useMatchSummary.js`, y las secciones
`MatchFixture`, `MatchSummary`, `Match1x2`, `MatchForm`, `MatchGoals`,
`MatchScores`, `MatchCorners`, `MatchCards`, `MatchShots`, `MatchQuickNav` y
`CollapsibleSection`. El flujo consulta catálogos y envía la selección a
`/api/prediccion`. La exportación usa `ExportPdfButton` y
`src/utils/exportMatchReport.js`; `src/utils/teamLogos.js` centraliza escudos.

`CompetitionContext` obtiene las competiciones de la API y resuelve la
selección a partir de la URL, `localStorage`, el valor predeterminado del
backend o la primera opción disponible. Persiste la selección y actualiza el
query string en inicio. Al cambiar la competición se reinicia la selección de
partido. `AuthContext` consulta y modifica la sesión con cookies.

La configuración de `src/utils/i18n.js` carga traducciones de alemán, inglés,
español, francés, portugués y ruso; detecta idioma con `sessionStorage` y el
navegador y usa inglés como respaldo. No toda la interfaz está traducida:
existen textos y formatos en español codificados en componentes de vivo.

## Backend: servicios y datos

`server/api_server.py` crea la aplicación FastAPI, inicializa servicios y
modelos y expone rutas para salud, presencia, competiciones, catálogos,
predicción, vivo, autenticación, transmisiones, datasets y destacados.
`server/public_chat.py` agrega las rutas de chat. Consulta los decoradores y
modelos del servidor para conocer contratos y permisos exactos.

- `competitions.py` describe las competiciones, proveedores y archivos;
  `competition_config.py` contiene la configuración general, alias y equipos.
  Hay diez competiciones configuradas, incluidas Liga MX, Liga MX Femenil,
  ligas europeas y competiciones UEFA. El valor predeterminado global es
  `liga-mx`.
- `competition_manager.py` prepara un runtime por competición, datos y modelos;
  `prediccion_ligamx.py` y `ml_models.py` contienen lógica de predicción,
  características y modelos, incluidos Dixon-Coles y XGBoost.
- `match_history_service.py`, `dataset_sync_service.py` y
  `postgres_history_repository.py` gestionan históricos, sincronización y
  persistencia. PostgreSQL es el backend predeterminado; `GOALX_HISTORY_BACKEND=csv`
  conserva la alternativa para rollback. PostgreSQL requiere conexión, esquema,
  columnas y un índice único sobre `fixture_id` en cada tabla.
- `live_service.py` integra datos de partidos en vivo; `sportsdb_service.py`
  utiliza TheSportsDB; `live_intelligence.py` y `live_ai.py` apoyan el análisis
  en vivo, con integración opcional de OpenAI.
- Los archivos CSV y JSON incluyen históricos, transmisiones, destacados y
  estado. Sus rutas varían según la competición y existen tanto ubicaciones
  heredadas como carpetas bajo `server/data/`; no intercambiarlos sin revisar
  la configuración y los servicios.
- `backfill_competition_history.py` y `verificar_postgres.py` son utilidades
  para históricos y PostgreSQL. El backfill escribe directamente en PostgreSQL
  cuando ese backend está seleccionado; si un evento no tiene un `fixture_id`
  numérico, queda pendiente en vez de escribirlo a un CSV ajeno a la BD. No
  ejecutar estas utilidades sobre datos reales sin conocer su efecto.

El registro manual administrativo usa la sesión de administrador y escribe
en PostgreSQL para la competición seleccionada, sin modificar los CSV. La
configuración de autenticación se describe en `server/.env.example`; la
persistencia requiere además el backend PostgreSQL y su conexión configurados.
`server/manual_registration.py` proporciona los endpoints protegidos
`GET /api/admin/matches/form` y `POST /api/admin/matches`: la competición
selecciona el repositorio y la tabla mediante configuración interna.
Las inserciones señalan los históricos modificados para el refresco de modelos.
Cada tabla necesita una restricción o índice único sobre `fixture_id`, que
permite rechazar duplicados de manera atómica. No se crean migraciones.

El workflow `.github/workflows/sync-matchlab-dataset.yml` se ejecuta
manualmente o a las 12:15 UTC, descarga y valida históricos y destacados de
Liga MX y Champions desde una URL configurada mediante secretos, y hace commit
si cambian. No cubre automáticamente todas las competiciones.

## Diseño y estilos

- CSS plano distribuido junto a cada componente, con clases generalmente
  prefijadas (`match-`, `live-center__`, `sports-navbar__`, etc.). No hay una
  biblioteca de componentes o framework CSS declarados.
- `src/styles/tokens.css` define tipografía de sistema, tamaños, pesos,
  espaciado, radios, bordes y colores. Entre los colores base están fondo
  `#f5f5f7`, superficie blanca y acento `#65c58a`; define también colores
  semánticos para local, visitante y árbitro.
- `src/index.css` importa esos tokens, establece el reset y usa una pila que
  empieza por Inter, con fondo `#f4f7fb` y texto `#182234`. No debe asumirse
  que todos los componentes consumen todos los tokens.
- La identidad visual combina superficies claras de estadísticas con cabeceras
  azul marino oscuro, acentos verde/menta y cian, gradientes, tarjetas
  redondeadas, sombras y transparencias. `MatchAnalytics.css` y
  `LiveCenter.css` definen además variables específicas de sus áreas.
- `App.css` dispone el contenido central y las columnas publicitarias; estas se
  ocultan a partir de 1500 px hacia abajo. Navbar, analítica, vivo, destacados
  y chat tienen sus propios breakpoints y animaciones. Algunas hojas incluyen
  `prefers-reduced-motion`; no es una garantía de cobertura global.
- Las hojas de analítica, vivo, navegación y destacados son extensas. Hay
  reglas y media queries posteriores que pueden sobrescribir las primeras;
  inspecciona la cascada completa antes de modificar estilos.

## Desarrollo, validación y despliegue

Requisitos: Node/npm y Python con las dependencias de `server/requirements.txt`.
El README describe la preparación del entorno virtual. En dos terminales:

```powershell
# Terminal 1: desde server/, con el entorno Python activado
python -m uvicorn api_server:app --host 127.0.0.1 --port 8000

# Terminal 2: desde la raíz
npm run dev
```

Vite escucha en el puerto 5173 y configura el proxy `/api` hacia
`127.0.0.1:8000`. Los scripts disponibles son `npm run dev`, `npm run build`,
`npm run lint` y `npm run preview`. La prueba localizada se ejecuta desde la
raíz con `python -m unittest discover -s tests`; utiliza un repositorio
PostgreSQL simulado y no acredita cobertura integral.

El `Dockerfile` construye la SPA con Node y ejecuta FastAPI con Uvicorn, usando
`PORT` o 8000. `python build_release.py` ejecuta la compilación, elimina la
carpeta `release/MatchLab` anterior y genera allí una distribución Windows.
El script copia una lista limitada de archivos del servidor; verifica su
integridad frente a los módulos actuales antes de confiar en ese empaquetado.

## Precauciones y límites conocidos

- `.env` y `server/.env` están rastreados y la regla `.env` en `.gitignore`
  está comentada. No incluir su contenido ni valores sensibles en cambios,
  registros o documentación. `server/.env.example` muestra parte de la
  configuración; el código consulta otras variables adicionales.
- La funcionalidad de vivo, sincronización, IA o PostgreSQL depende de
  configuración y servicios externos; su disponibilidad no está garantizada
  por un build local.
- La traducción y los ajustes de movimiento reducido no son completos en toda
  la aplicación.
- El repositorio incluye datos versionados y estado de ejecución mezclados.
  Evita regenerarlos o limpiarlos accidentalmente; revisa diferencias antes de
  incluirlos en un cambio.
