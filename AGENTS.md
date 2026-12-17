# Guía para agentes

Este archivo contiene instrucciones para trabajar en GoalX. Antes de modificar
el proyecto, consulta [project_context.md](project_context.md) y después los
archivos concretos relacionados con la tarea. El código es la fuente de verdad.

## Alcance y forma de trabajo

- Haz cambios acotados, coherentes con los patrones existentes y sin alterar
  funcionalidad no solicitada. No sobrescribas cambios ajenos.
- El frontend usa JavaScript y JSX con React funcional; el backend usa Python y
  FastAPI. No introduzcas TypeScript, un framework CSS u otra arquitectura sin
  que la tarea lo requiera.
- Las funciones y textos mezclan español e inglés. Respeta los nombres y el
  idioma de la zona que modifiques.
- Mantén explícitos los errores y los estados de carga y vacío. No simules
  respuestas exitosas si fallan los datos, los modelos o un proveedor externo.
- Actualiza este archivo o el contexto cuando un cambio altere una convención,
  flujo, comando o ubicación documentada.

## Frontend

- `src/App.jsx` define las rutas efectivamente montadas. La existencia de una
  página o un componente no implica que tenga una ruta activa.
- Usa `useCompetition` para la competición seleccionada; conserva el
  aislamiento por competición, los parámetros de API y el reinicio del estado
  derivado cuando corresponda. Usa `useAuth` para la sesión compartida.
- Las peticiones existentes emplean rutas `/api` relativas al origen; Vite
  proporciona el proxy en desarrollo. Al cambiar contratos, modifica y verifica
  tanto el cliente como el backend.
- La analítica vive en `src/components/MatchAnalytics/`, separada en hooks y
  secciones. Reutiliza sus utilidades y patrones antes de añadir otros.
- Para texto nuevo visible al usuario, utiliza i18next y actualiza las
  traducciones correspondientes en los seis idiomas de `src/locales/`.
  Verifica también formatos de fechas y números. Hay texto existente que aún
  no está internacionalizado; no presupongas cobertura completa.
- Conserva el diseño adaptable y las clases con prefijo del componente. Los
  estilos se encuentran junto a los componentes; los tokens comunes están en
  `src/styles/tokens.css`. Antes de modificar un selector, revisa toda su
  cascada y sus media queries: hay hojas largas con reglas posteriores.
- Considera teclado, foco, contraste y movimiento reducido, especialmente al
  agregar controles o animaciones. Conserva los estados móviles y de escritorio.

## Backend y datos

- `server/api_server.py` reúne la API; las competiciones y sus rutas de datos se
  configuran en `server/competitions.py` y `server/competition_config.py`.
  Revisa también `competition_manager.py` y los consumidores antes de modificar
  el comportamiento de una competición.
- Los históricos pueden usar CSV o PostgreSQL. Preserva el esquema, las
  convenciones de nombres y el aislamiento entre competiciones; no ejecutes
  migraciones, sincronizaciones, escrituras remotas ni cambios de datos sin
  necesidad y autorización apropiada.
- Las predicciones, datos en vivo, chat y sincronización pueden depender de
  modelos, archivos, credenciales y servicios externos. No asumas que una
  prueba local demuestra su funcionamiento en producción.
- No copies ni expongas credenciales, cookies, tokens o contenido de `.env`.
  Usa `server/.env.example` para identificar configuración documentada.
  Los archivos `.env` existentes están rastreados: no supongas que Git los ignora.
- Los CSV y JSON de `server/` incluyen datos y estado; trátalos como datos del
  proyecto, no como archivos temporales descartables. El workflow de
  sincronización actualiza algunos de ellos.

## Validación

Ejecuta la validación más pequeña que cubra el cambio y comunica fallos o
limitaciones. Desde la raíz:

```powershell
npm run lint
npm run build
python -m unittest discover -s tests
```

Los dos primeros requieren dependencias de Node instaladas; el último necesita
las dependencias Python del servidor en el intérprete activo. No existe un
script de pruebas frontend en `package.json`. Para cambios visuales, revisa
también la interfaz en tamaños móvil y escritorio cuando sea posible.
Para cambios exclusivamente documentales no se requiere compilación.

`python build_release.py` limpia y regenera `release/MatchLab`; no lo ejecutes
para una comprobación ordinaria sin considerar su efecto sobre ese directorio.
