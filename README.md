# Parchís IA

Asistente para partidas reales de **parchís a dos jugadores** (rojo contra amarillo).
Registras los dados y las jugadas de la mesa, y una red neuronal entrenada por
autojuego te recomienda la mejor forma de jugar cada tirada, te dice cuándo
conviene **rotar dados con gemas** y lleva tus estadísticas y tu banca.

- **Backend:** Python 3.12 · FastAPI · PyTorch (CPU)
- **Frontend:** React 19 · Vite · pnpm (sin librerías de UI ni de gráficos)
- **Despliegue local:** Docker Compose

## Decisiones técnicas

En una partida real hay que elegir en segundos entre muchas jugadas. El proyecto convierte esa decisión en una recomendación con su probabilidad de ganar.

- **Motor de reglas puro e inmutable:** cada jugada produce un estado nuevo, así que deshacer es guardar el anterior y simular miles de partidas es barato.
- **IA por autojuego:** red de valor entrenada con TD(λ). Un candidato solo sustituye al campeón si lo supera por pares (mismos dados, colores cambiados) con margen al 95 %.
- **Búsqueda a dos tiradas:** agrupa posiciones idénticas, cachea los rasgos y reparte el trabajo en un pool de procesos persistente que se cancela si la partida cambia.
- **Rasgos exactos:** la probabilidad de que te coman cada ficha se calcula con el propio motor sobre las 36 combinaciones de dados, con poda por cotas de alcance.
- **API desacoplada:** FastAPI responde al instante y el consejo de la IA se pide aparte (`/consejo`), de modo que registrar una jugada nunca espera al modelo.
- **Frontend sin librerías de UI ni de gráficos:** React 19 con el tablero y las gráficas dibujados en SVG propio.
- **Estadística rigurosa:** intervalos de Wilson, z-scores y χ² para auditar los dados; ¼ de Kelly con prior Beta para el bote.
- **Pruebas:** las reglas del motor tienen pruebas con `pytest`, ejecutadas en el CI.

## Así se ve

**1. Nueva partida.** Eliges bote y gemas, y quién empieza. El tablero SVG se dibuja entero en pantalla y el aviso «Teclado listo» indica que se puede jugar solo con las teclas.

![Nueva partida](docs/img/01-nueva-partida.png)

**2. El consejo de la IA.** Con los dados de la tirada, la red neuronal propone el plan completo (aquí, dos movimientos), lo dibuja sobre el tablero con flechas y calcula tu probabilidad de ganar.

![Plan recomendado](docs/img/02-plan-recomendado.png)

**3. Cierre de la partida.** El plan lleva la última ficha a la meta. El medidor llega al 100 % y la curva de la derecha resume cómo evolucionó la partida.

![Final de partida](docs/img/03-final-de-partida.png)

## Qué incluye

La partida en vivo es el núcleo del proyecto. Las pestañas de estadísticas, banca y
entrenamiento completan el ciclo: medir cómo juegas, gestionar el bote y reentrenar la IA.

**Partida en vivo**
- Registro rápido con teclado (1–6, Enter, ←, R…) o táctil.
- Plan de la IA para tu tirada completa, con búsqueda a dos tiradas y
  procesos en paralelo. El consejo nunca bloquea el registro: se pide aparte y se cancela si la partida cambia.
- Guía de rotación de dados: qué tiradas rotar con tus gemas (parada óptima, precio calibrado con tus partidas).
- Medidor de probabilidad de ganar, deshacer/rehacer, ajuste manual del tablero y abandono.
- Riesgo exacto de que te coman cada ficha en el próximo turno del rival.

**Estadísticas**
- ¿Son justos los dados? Caras, sumas, dobles, deriva acumulada y χ².
- Suerte frente a juego: suerte neta, error por decisión tuyo y del rival, ventaja de juego.
- Fichas expuestas: lo que predijo la IA frente a lo que te comieron (detecta rivales que rotan con gemas).
- Repetición de cada partida paso a paso y análisis Monte Carlo de tus decisiones.

**Banca**
- Bote recomendado con ¼ de Kelly sobre tu probabilidad estimada (prior Beta).
- Disciplina: stop-loss, pausa tras racha, vetos por bote y mínimo diario.

**Entrenamiento (desde la web)**
- Autojuego con TD(λ), evaluación por pares (mismos dados, colores cambiados) y promoción de campeones.
- Gestión de modelos: aplicar, respaldar, comparar estilos y medir fuerza y rendimiento.

## Puesta en marcha (Docker)

Requisitos: Docker con Compose. Los comandos son para la shell **fish**.

```fish
git clone https://github.com/lgaleas/proyecto_parchis.git
cd proyecto_parchis

# UID/GID de tu usuario (fish no exporta $UID)
printf "UID=%s\nGID=%s\nPARCHIS_PROCESOS=\n" (id -u) (id -g) > .env

docker compose up --build
```

- Web: <http://localhost:5173>
- API: <http://localhost:8000> (documentación interactiva en `/docs`)

### Primer modelo

El repositorio **no incluye pesos entrenados**. Sin `backend/models/parchis.pt`
la web funciona (registro, estadísticas sin medir, banca), pero sin consejo de la IA.

Para entrenar el primero:

1. En la pestaña **Entrenamiento → Nueva corrida**, elige el perfil «Prueba rápida» o «Estándar» y pulsa **Entrenar**.
2. Cuando termine, ve a **Modelos** y pulsa **Aplicar** en el candidato.

También desde la terminal:

```fish
docker compose exec backend python -m app.training.train --partidas 100000 --modelo models/candidatos/v1.pt
```

El entrenamiento nunca escribe sobre `models/parchis.pt`: solo «Aplicar» lo cambia,
con una copia atómica y un respaldo del anterior.

## Sin Docker

```fish
# Backend
cd backend
python3.12 -m venv .venv
source .venv/bin/activate.fish
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
uvicorn main:app --reload --reload-dir app --port 8000

# Frontend (otra terminal)
cd frontend
corepack enable
pnpm install
set -x API_TARGET http://localhost:8000
pnpm dev
```

## Pruebas

Las reglas del motor (salidas, capturas, bloqueos, dobles, pasillo y meta) tienen pruebas con `pytest`:

```fish
cd backend
pip install -r requirements-dev.txt
python -m pytest -q
```

## Estructura

```
backend/
  main.py            arranque de FastAPI (calienta el pool de búsqueda)
  app/engine/        reglas puras del parchís (estados inmutables)
  app/ai/            red de valor, rasgos, búsqueda, amenazas, gemas, pool paralelo
  app/api/           endpoints (partidas, informes, trabajos lentos, banca, entrenamiento)
  app/estadisticas/  métricas, banca (Kelly) y disciplina
  app/training/      autojuego TD(λ), evaluación, rendimiento
  tests/             pruebas del motor, sesión y cálculos puros
frontend/
  src/components/    tablero SVG, partida, informes, entrenamiento
  src/hooks/         estado de la partida, informes, trabajos
  src/utils/         formato y lógica de presentación (sin reglas del juego)
```

## Datos locales (fuera del repositorio)

Se crean solos en `backend/` y están en `.gitignore`:

| Carpeta | Contenido |
|---|---|
| `partidas/` | Una partida por JSON, en `ganadas/`, `perdidas/` o `incompletas/` |
| `ajustes/` | Banca, registro de la app, procesos y respaldos |
| `informes/` | Caché de medidas y métricas del entrenamiento |
| `models/` | `parchis.pt` (en uso), `candidatos/`, `respaldos/`, `_trabajo/`, `gemas.json` |

Para hacer una copia de seguridad, guarda esas cuatro carpetas.

## Variables de entorno

| Variable | Por defecto | Para qué |
|---|---|---|
| `PARCHIS_PROCESOS` | automático | Procesos para todo el sistema |
| `PARCHIS_PROFUNDIDAD` | `2` | Tiradas que mira el consejo de la web (0, 1 o 2) |
| `PARCHIS_MODEL` | `models/parchis.pt` | Modelo que usa la web |
| `PARCHIS_CACHE_RASGOS` | `50000` | Posiciones en la caché de rasgos |
| `PARCHIS_PARTIDAS` | `partidas` | Carpeta de partidas |
| `PARCHIS_GEMAS`, `PARCHIS_BANCA`, `PARCHIS_REGISTRO`, `PARCHIS_SISTEMA`, `PARCHIS_PARALELO` | ver código | Rutas de calibración y ajustes |

## Reglas implementadas

Dos jugadores, 68 casillas y 12 seguros. Se sale con un 5 o con dados que sumen 5.
Comer da 20 casillas de bono y llegar a la meta da 10. Dos fichas forman un bloqueo,
y con dobles es obligatorio abrirlo. El tercer doble seguido devuelve a casa la última
ficha movida. En el pasillo final hace falta tiro exacto.

## Licencia

Licencia [PolyForm Noncommercial 1.0.0](LICENSE): puedes verlo, estudiarlo y usarlo con fines personales o educativos. El uso comercial requiere mi autorización.