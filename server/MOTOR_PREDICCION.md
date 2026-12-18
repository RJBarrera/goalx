# Motores de prediccion de GoalX

Este documento describe el comportamiento implementado en `server/`. Sirve como
referencia para futuras mejoras y separa el comportamiento comprobado de las
hipotesis que todavia requieren evaluacion.

## Flujo general

`CompetitionManager.initialize_models` carga el historico de cada competencia,
normaliza los nombres de equipo y entrena por separado el modelo Dixon-Coles,
los mercados especiales y los modelos XGBoost. Las caracteristicas ML se
preparan con `preparar_features_al_vuelo`; despues, `CrossCompetitionForm`
incorpora forma de competencias del mismo grupo de equipos.

Los modelos se ajustan con todo el historico disponible al inicializar o
refrescar el motor. El flujo de produccion no hace una particion temporal para
validar, ni calibra las probabilidades antes de devolverlas.

## Motor estadistico de goles: Dixon-Coles

- Ajusta parametros de ataque y defensa por equipo, ventaja local (`gamma`) y
  correccion de baja anotacion (`rho`) mediante maxima verosimilitud.
- Da mas peso a partidos recientes usando
  `exp(-0.003 * dias_desde_el_partido_mas_reciente)`.
- Calcula goles esperados con tasas exponenciales:
  `lambda_local = exp(ataque_local + defensa_visitante + gamma)` y
  `mu_visitante = exp(ataque_visitante + defensa_local)`.
- Construye una matriz de marcadores Poisson con correccion Dixon-Coles para
  0-0, 0-1, 1-0 y 1-1. La matriz se limita a 0-8 goles por equipo y se
  renormaliza despues del truncamiento.
- Deriva de esa matriz 1X2, Over/Under 1.5 y 2.5, BTTS y los cinco marcadores
  exactos mas probables.
- Para un equipo sin parametros aprendidos usa ataque y defensa iguales a cero.

## Mercados estadisticos especiales

`SpecialMarketsModel` usa promedios de todo el historico disponible, sin
decaimiento temporal:

- Corners: suma los corners promedio del local jugando en casa y del visitante
  jugando fuera. Si existe H2H, combina 75% de esa expectativa y 25% del
  promedio H2H; luego reparte el total segun la contribucion de cada equipo.
- Tarjetas: suma los promedios de tarjetas del local en casa y del visitante
  fuera. Aplica la misma ponderacion H2H 75/25 y un multiplicador del arbitro.
  El multiplicador es el promedio de tarjetas del arbitro dividido por el
  promedio de liga, solo si hay al menos tres partidos; de lo contrario vale
  1.
- Si un equipo no tiene partidos en la condicion local/visitante requerida,
  usa 5 corners y 2 tarjetas como valores predeterminados.
- Las probabilidades se derivan de una distribucion Poisson. Las lineas
  principales de corners y tarjetas son fijas; no se seleccionan segun la
  distribucion observada.
- La estimacion de corners de primer tiempo usa 45% del total en el modelo
  estadistico, mientras que la salida ML usa 47% de sus corners esperados.
  Esta diferencia sigue pendiente de evaluacion.

Estos promedios no son una evaluacion temporal: al calcular el partido futuro
usan todo el historico que tiene cargado el motor. Para simular partidos
pasados, las estadisticas y H2H deben recalcularse con un corte a la fecha
objetivo.

## Modelos ML (XGBoost)

### Variables

`preparar_features_al_vuelo` calcula, para cada lado del partido, variables
con los ultimos diez partidos del equipo en cualquier condicion:

- goles a favor y en contra;
- tarjetas recibidas;
- corners a favor y en contra;
- tiros a puerta y tiros totales;
- puntos obtenidos;
- dias desde el partido anterior.

Los promedios y puntos usan `shift(1)` antes de `rolling`, por lo que el
resultado del partido objetivo no alimenta su propia prediccion. Los valores
ausentes de las variables de entrada se sustituyen por cero.

`CrossCompetitionForm` puede mezclar forma reciente de otros torneos del mismo
grupo de equipos. Busca hasta diez partidos anteriores en otras competencias y
combina sus estadisticas con las de la competencia objetivo con peso 25%.
Descarta eventos de la misma fecha o posteriores. Los dias de descanso de una
prediccion futura se fijan en siete porque la peticion actual no incluye la
fecha del encuentro.

### Objetivos y parametros

Los entrenadores usan XGBoost con 100 arboles, `learning_rate=0.1` y
`max_depth=4`:

- Regresion: goles local/visitante, tarjetas, corners, tiros a puerta y tiros
  totales.
- Clasificacion: 1X2, marcador exacto, Over 1.5/2.5, BTTS, Over 9.5 corners,
  lineas de corners por equipo y Over 4.5 tarjetas.

Las clases 1X2 son local, empate y visitante. Los marcadores exactos se
codifican como etiquetas categoricas con `LabelEncoder`. Las probabilidades de
las clases no se calibran despues del entrenamiento. Para tiros, las
expectativas de regresion se convierten en lineas Over mediante una
distribucion Poisson.

### Correcciones realizadas en esta iteracion

- La API ahora usa `prepare_prediction_features` y la salida con contexto entre
  competencias, en vez de combinar la ultima aparicion del equipo local solo
  cuando jugo en casa y la ultima del visitante solo cuando jugo fuera. Ese
  armado anterior podia usar forma desactualizada y no coincidia con las
  variables contextuales usadas para entrenar.
- El preprocesamiento ya no convierte cualquier valor ausente del DataFrame en
  cero: rellena unicamente las variables de entrada. Los objetivos ausentes de
  tiros permanecen ausentes y cada regresor de tiros excluye sus propias filas
  sin etiqueta valida.
- El historico de Champions tiene 261 valores no reportados en cada una de las
  columnas de tiros (`home_sont`, `away_sont`, `home_shots_total` y
  `away_shots_total`). Antes se interpretaban como cero al preparar el
  DataFrame.

## Evaluacion temporal exploratoria

Se hizo una particion cronologica unica por competencia: primeras 80% de fechas
para entrenar y 20% finales para evaluar. La tabla compara el armado anterior
de variables de la API, el helper ya integrado (con descanso fijado en siete,
como en produccion) y un baseline que asigna a todos los partidos las
frecuencias 1X2 del periodo de entrenamiento. La metrica es log-loss (menor es
mejor); el numero de partidos evaluados aparece en la primera columna numerica.
Esta evaluacion solo cubre el clasificador ML 1X2; no valida Dixon-Coles ni los
mercados especiales.

| Competencia | Partidos | API anterior | Helper ML | Baseline |
|---|---:|---:|---:|---:|
| Liga MX | 303 | 1.1683 | 1.1535 | 1.0847 |
| Liga MX Femenil | 294 | 0.8101 | 0.8192 | 1.0158 |
| La Liga | 328 | 1.0299 | 0.9889 | 1.0538 |
| Premier League | 327 | 1.1587 | 1.1332 | 1.1069 |
| Ligue 1 | 280 | 1.0582 | 1.0584 | 1.0695 |
| Bundesliga | 264 | 1.0725 | 1.0666 | 1.0644 |
| Serie A | 331 | 1.0657 | 1.0055 | 1.0742 |
| Europa League | 137 | 1.1254 | 1.1419 | 1.0432 |
| Conference League | 137 | 1.1371 | 1.0720 | 1.0292 |
| Champions League | 142 | 0.9912 | 1.0378 | 0.9900 |

El helper no mejora el log-loss en todas las competencias y el baseline supera
a ambos metodos en varias. Por tanto, esta correccion mejora la coherencia de
las variables de entrenamiento e inferencia, pero esta evaluacion no demuestra
una mejora general de precision. Es un unico corte y no debe usarse para
seleccionar parametros.

En un analisis separado de Champions, excluir las etiquetas de tiros ausentes
mejoro el MAE de tiros a puerta visitante (2.122 a 2.096) y tiros totales local
(4.678 a 4.548); en tiros a puerta local (2.458 a 2.475) y tiros totales
visitante (4.235 a 4.234) el cambio fue neutro o ligeramente peor. La correccion
preserva la semantica de los datos; tampoco garantiza por si sola una mejora
uniforme de metricas.

## Siguientes pasos para mejorar precision

1. Repetir la evaluacion con varios cortes de origen temporal y mantener un
   periodo final sin usar para ajustar parametros.
2. Medir log-loss, Brier y calibracion para probabilidades; MAE y una metrica de
   conteo apropiada para goles, corners, tarjetas y tiros.
3. Comparar cada modelo con baselines adecuados por competencia y mercado,
   incluyendo frecuencias 1X2 y promedios recientes.
4. Evaluar por separado la forma local/visitante, la ponderacion H2H, el peso
   multicompetencia y el supuesto fijo de siete dias de descanso.
5. No ajustar Dixon-Coles, pesos ni parametros XGBoost usando el mismo periodo
   que se presenta como evaluacion final.
