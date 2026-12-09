#!/usr/bin/env bash
# Junta la estructura y el código del proyecto Parchís (Frontend y Backend) en un solo .txt
# pensado para pasárselo a una IA o revisarlo de corrido.
#
# Uso: ./unir_proyecto.sh [-o salida.txt] [-m KB_max] [-l] [-h] [alcance]
#   alcance: todo | backend | frontend      (por defecto: todo, incluye la raíz)
#   -o  archivo de salida                     (por defecto: codigo_<alcance>.txt)
#   -m  tamaño máximo en KB antes de truncar  (por defecto: 150)
#   -l  solo lista qué se incluiría, sin generar nada (dry-run)
#   -h  ayuda
set -euo pipefail
cd "$(dirname "$0")"

# ───────────────────────── CONFIGURACIÓN ─────────────────────────
SALIDA=""             # si queda vacío, se define según el alcance
MAX_KB=150            # archivos más grandes se truncan (muestra el inicio)
LINEAS_TRUNCADO=60    # líneas que se muestran de un archivo truncado
SOLO_LISTAR=0

# Carpetas que se ignoran por completo (ni árbol ni contenido)
DIRS_EXCLUIDOS=(.git node_modules dist build coverage public __pycache__ venv .venv .pytest_cache .mypy_cache .idea .vscode)

# Carpetas que aparecen en el árbol, pero sin listar ni leer lo de adentro
DIRS_SOLO_ARBOL=(partidas partidas_modelo_anterior)

# Archivos ignorados por nombre (admite comodines)
NOMBRES_EXCLUIDOS=(package-lock.json yarn.lock pnpm-lock.yaml poetry.lock Pipfile.lock
                   '*.min.js' '*.min.css' '*.map' '*.log'
                   eslint.config.js vite.config.js)

# Rutas concretas ignoradas (relativas a la raíz del proyecto)
# AQUÍ SE AGREGÓ: backend/models/gemas.json
RUTAS_EXCLUIDAS=(backend/models/gemas.json backend/models/gemas_antes_reglas.json backend/models/v2/gemas.json)

# ───────────────────────── ARGUMENTOS ─────────────────────────
while getopts "o:m:lh" opt; do
  case "$opt" in
    o) SALIDA="$OPTARG" ;;
    m) MAX_KB="$OPTARG" ;;
    l) SOLO_LISTAR=1 ;;
    h) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) exit 1 ;;
  esac
done
shift $((OPTIND - 1))

ALCANCE="${1:-todo}"
case "$ALCANCE" in
  todo|backend|frontend) ;;
  *) echo "Alcance inválido: '$ALCANCE' (usa: todo | backend | frontend)" >&2; exit 1 ;;
esac

if [[ "$ALCANCE" != "todo" && ! -d "$ALCANCE" ]]; then
  echo "No existe la carpeta '$ALCANCE/' en $(pwd)" >&2; exit 1
fi

[[ -n "$SALIDA" ]] || SALIDA="codigo_${ALCANCE}.txt"

SCRIPT_NAME="$(basename "$0")"
MAX_BYTES=$((MAX_KB * 1024))
TMP_CUERPO="$(mktemp)"
trap 'rm -f "$TMP_CUERPO"' EXIT

# ───────────────────────── FUNCIONES ─────────────────────────
# Lista archivos: respeta .gitignore si hay repo git; si no, usa find con poda.
listar() {
  if git rev-parse --is-inside-work-tree &>/dev/null; then
    git ls-files -z --cached --others --exclude-standard
  else
    local args=() d
    for d in "${DIRS_EXCLUIDOS[@]}"; do args+=(-name "$d" -o); done
    unset 'args[-1]'
    find . \( "${args[@]}" \) -type d -prune -o -type f -print0 | sed -z 's|^\./||'
  fi
}

# ¿El archivo cae dentro del alcance pedido?
en_alcance() {
  [[ "$ALCANCE" == "todo" ]] && return 0
  [[ "$1" == "$ALCANCE"/* ]]
}

# ¿La ruta pasa por alguna de estas carpetas? (por nombre de componente)
tiene_dir() {
  local ruta="/$1/" d; shift
  for d in "$@"; do [[ "$ruta" == *"/$d/"* ]] && return 0; done
  return 1
}

# Si la ruta cuelga de una carpeta "solo árbol", imprime esa carpeta y devuelve 0
colapsar() {
  local p="/$1" d
  for d in "${DIRS_SOLO_ARBOL[@]}"; do
    if [[ "$p/" == *"/$d/"* ]]; then
      local pre="${p%%/$d/*}/$d"
      echo "${pre#/}"
      return 0
    fi
  done
  return 1
}

nombre_excluido() {
  local base="$1" pat
  for pat in "${NOMBRES_EXCLUIDOS[@]}"; do
    # shellcheck disable=SC2053
    [[ "$base" == $pat ]] && return 0
  done
  [[ "$base" == "$SCRIPT_NAME" || "$base" == "$(basename "$SALIDA")" ]]
}

ruta_excluida() {
  local r
  for r in "${RUTAS_EXCLUIDAS[@]}"; do [[ "$1" == "$r" ]] && return 0; done
  return 1
}

es_codigo() {
  case "$(basename "$1")" in
    *.js|*.jsx|*.ts|*.tsx|*.py|*.html|*.css|*.md|*.json|*.yml|*.yaml|*.sh|*.toml|*.sql) return 0 ;;
    Dockerfile|.dockerignore|requirements.txt|Pipfile|Makefile) return 0 ;;
  esac
  return 1
}

# ───────────────────────── RECOLECCIÓN ─────────────────────────
mapfile -d '' -t TODOS < <(listar)

declare -A COLAPSADAS=()
RUTAS_ARBOL=()
ARCHIVOS=()
OMITIDOS=()

for f in "${TODOS[@]}"; do
  [[ -f "$f" ]] || continue                          # tracked pero borrado
  en_alcance "$f" || continue
  tiene_dir "$f" "${DIRS_EXCLUIDOS[@]}" && continue

  if pre="$(colapsar "$f")"; then
    if [[ -z "${COLAPSADAS[$pre]:-}" ]]; then
      COLAPSADAS[$pre]=1
      RUTAS_ARBOL+=("$pre/")
    fi
    continue
  fi

  base="$(basename "$f")"
  [[ "$base" == "$SCRIPT_NAME" || "$f" == "$SALIDA" ]] && continue
  RUTAS_ARBOL+=("$f")

  es_codigo "$f" || continue
  if nombre_excluido "$base" || ruta_excluida "$f"; then
    OMITIDOS+=("$f  [excluido por configuración]"); continue
  fi
  if [[ ! -s "$f" ]]; then
    OMITIDOS+=("$f  [vacío]"); continue
  fi
  if ! grep -qI . "$f"; then
    OMITIDOS+=("$f  [binario]"); continue
  fi
  ARCHIVOS+=("$f")
done

if (( ${#ARCHIVOS[@]} == 0 )); then
  echo "No hay archivos para incluir con alcance '$ALCANCE'." >&2; exit 1
fi

mapfile -t ARCHIVOS < <(printf '%s\n' "${ARCHIVOS[@]}" | LC_ALL=C sort)

# ───────────────────────── DRY-RUN ─────────────────────────
if (( SOLO_LISTAR )); then
  echo "Alcance: $ALCANCE"
  echo "Se incluirían ${#ARCHIVOS[@]} archivos:"
  printf '  %s\n' "${ARCHIVOS[@]}"
  if (( ${#OMITIDOS[@]} )); then
    echo; echo "Omitidos:"; printf '  %s\n' "${OMITIDOS[@]}"
  fi
  exit 0
fi

# ───────────────────────── CUERPO ─────────────────────────
TOTAL_LINEAS=0; TOTAL_BYTES=0; TRUNCADOS=()

for f in "${ARCHIVOS[@]}"; do
  bytes=$(wc -c < "$f" | tr -d ' ')
  lineas=$(wc -l < "$f" | tr -d ' ')
  {
    echo
    echo "========================================"
    echo " ARCHIVO: ${f}  (${lineas} líneas)"
    echo "========================================"
    echo
    if (( bytes > MAX_BYTES )); then
      # primeras N líneas, con tope de bytes por si hay líneas gigantes (JSON minificado)
      { head -n "$LINEAS_TRUNCADO" "$f" | head -c 8192; } || true
      echo
      echo "[... TRUNCADO: archivo de $((bytes / 1024)) KB, solo se muestran las primeras ${LINEAS_TRUNCADO} líneas ...]"
    else
      cat "$f"
      if [[ -n "$(tail -c1 "$f")" ]]; then echo; fi   # asegura salto de línea final
    fi
  } >> "$TMP_CUERPO"

  if (( bytes > MAX_BYTES )); then
    TRUNCADOS+=("$f ($((bytes / 1024)) KB)")
  else
    TOTAL_BYTES=$((TOTAL_BYTES + bytes))
    TOTAL_LINEAS=$((TOTAL_LINEAS + lineas))
  fi
done

# ───────────────────────── ÁRBOL ─────────────────────────
ARBOL="$(printf '%s\n' "${RUTAS_ARBOL[@]}" | LC_ALL=C sort | tree --fromfile . --noreport 2>/dev/null)" \
  || ARBOL="$(printf '%s\n' "${RUTAS_ARBOL[@]}" | LC_ALL=C sort)"

# ───────────────────────── ENSAMBLADO ─────────────────────────
TOKENS=$((TOTAL_BYTES / 4))   # estimación aproximada: ~4 caracteres por token

{
  echo "========================================"
  echo " RESUMEN"
  echo "========================================"
  echo " Generado:        $(date '+%Y-%m-%d %H:%M:%S')"
  echo " Alcance:         ${ALCANCE}"
  echo " Archivos:        ${#ARCHIVOS[@]}"
  echo " Líneas (aprox.): ${TOTAL_LINEAS}"
  echo " Tamaño:          $((TOTAL_BYTES / 1024)) KB"
  echo " Tokens (aprox.): ${TOKENS}"
  if (( ${#TRUNCADOS[@]} )); then
    echo " Truncados (> ${MAX_KB} KB):"; printf '   - %s\n' "${TRUNCADOS[@]}"
  fi
  if (( ${#OMITIDOS[@]} )); then
    echo " Omitidos:"; printf '   - %s\n' "${OMITIDOS[@]}"
  fi
  echo
  echo "========================================"
  echo " ESTRUCTURA DEL PROYECTO PARCHÍS (${ALCANCE})"
  echo "========================================"
  echo
  echo "$ARBOL"
  cat "$TMP_CUERPO"
} > "$SALIDA"

echo "Listo: $SALIDA  [${ALCANCE}] (${#ARCHIVOS[@]} archivos, ~${TOKENS} tokens, $(( $(wc -c < "$SALIDA") / 1024 )) KB)"