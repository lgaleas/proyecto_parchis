# backend/app/modelos.py
"""
La carpeta models/ y sus reglas de seguridad.

    models/parchis.pt      el modelo que usa la web (solo lo cambia «Aplicar»)
    models/gemas.json      calibración de las gemas
    models/dados.pt        lector de dados (visión: no se toca)
    models/candidatos/     modelos compatibles: se pueden aplicar o continuar
    models/respaldos/      copias automáticas antes de aplicar o sobrescribir
                           (se guardan las más recientes: ajustes.load().backups)
    models/_trabajo/       corridas de entrenamiento (copias temporales; sus
                           campeon.pt y ultimo.pt se pueden continuar o aplicar)

Reglas:
- El entrenamiento nunca escribe en el modelo en uso, ni en respaldos/ ni
  en _trabajo/ como destino final (validate_destination).
- Toda copia es atómica (temporal + os.replace): un corte a mitad nunca
  deja un .pt roto.
- Dos modelos son el mismo si tienen los mismos pesos (huella), aunque se
  llamen distinto. Un respaldo no se duplica si esos pesos ya están en otro
  archivo (backup).

La limpieza se hace desde la web: borrar un modelo (DELETE /entrenamiento/modelos)
o una corrida con sus copias de trabajo (DELETE /entrenamiento).
"""

import hashlib
import os
import shutil
import tempfile
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from . import ajustes
from .ai.agent import DEFAULT_MODEL_PATH
from .ai.model import load_model
from .horas import now

MODELS_DIR = "models"
CANDIDATES_DIR = os.path.join(MODELS_DIR, "candidatos")
BACKUPS_DIR = os.path.join(MODELS_DIR, "respaldos")
WORK_DIR = os.path.join(MODELS_DIR, "_trabajo")
VISION_MODEL = "dados.pt"
MODEL_EXT = ".pt"
WORK_MODELS = ("campeon.pt", "ultimo.pt")  # los que deja train.py en cada corrida (origen.pt es solo la copia de partida)
FILE_MODE = 0o644

IN_USE, CANDIDATE, BACKUP, WORK, OTHER = "en_uso", "candidato", "respaldo", "trabajo", "otro"


# --- Rutas ---

def same_path(a: str, b: str) -> bool:
    return os.path.abspath(a) == os.path.abspath(b)


def inside(path: str, folder: str) -> bool:
    root = os.path.abspath(folder)
    return os.path.commonpath([root, os.path.abspath(path)]) == root


def in_use(path: str) -> bool:
    return same_path(path, DEFAULT_MODEL_PATH)


def kind_of(path: str) -> str:
    if in_use(path):
        return IN_USE
    if inside(path, CANDIDATES_DIR):
        return CANDIDATE
    if inside(path, BACKUPS_DIR):
        return BACKUP
    if inside(path, WORK_DIR):
        return WORK
    return OTHER


def validate_destination(path: str) -> Optional[str]:
    """Por qué no se puede entrenar hacia `path`; None si se puede."""
    if not path.endswith(MODEL_EXT):
        return "El modelo debe ser un archivo .pt"
    if not inside(path, MODELS_DIR):
        return "El modelo debe estar dentro de models/"
    if os.path.basename(path) == VISION_MODEL:
        return "dados.pt es el lector de dados: elige otro nombre"
    if in_use(path):
        return f"{path} es el modelo que usa la web: entrena con otro nombre y luego pulsa «Aplicar»"
    if inside(path, BACKUPS_DIR) or inside(path, WORK_DIR):
        return "No se puede entrenar hacia respaldos/ ni hacia _trabajo/"
    return None


# --- Copias seguras ---

def atomic_copy(source: str, target: str) -> None:
    """Copia a un temporal en la carpeta de destino y lo renombra: nunca deja un archivo a medias."""
    folder = os.path.dirname(target) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
    os.close(fd)
    try:
        shutil.copyfile(source, tmp)
        os.chmod(tmp, FILE_MODE)
        os.replace(tmp, target)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def prune_backups(keep: Optional[int] = None) -> List[str]:
    """Borra los respaldos .pt más antiguos y deja los `keep` más recientes (por defecto, el ajuste de la web)."""
    keep = ajustes.load().backups if keep is None else keep
    if not os.path.isdir(BACKUPS_DIR):
        return []
    files = [os.path.join(BACKUPS_DIR, n) for n in os.listdir(BACKUPS_DIR) if n.endswith(MODEL_EXT)]
    files.sort(key=os.path.getmtime, reverse=True)
    removed = files[keep:]
    for path in removed:
        os.remove(path)
    return removed


def backup(path: str) -> str:
    """
    Garantiza que los pesos de `path` quedan en otro archivo antes de
    sobrescribirlo y devuelve dónde. Si ya están en uno (un candidato, otro
    respaldo...), no se copia nada; si no, copia a respaldos/ con la hora en
    el nombre y poda los antiguos.
    """
    existing = same_weights(path)
    if existing is not None:
        return existing
    stem, ext = os.path.splitext(os.path.basename(path))
    target = os.path.join(BACKUPS_DIR, f"{stem}_antes_{now().replace(':', '-')}{ext}")
    atomic_copy(path, target)
    prune_backups()
    return target


# --- Inspección ---

@dataclass(frozen=True)
class ModelInfo:
    path: str
    compatible: bool
    reason: str               # por qué no sirve (vacío si sirve)
    digest: Optional[str]     # huella de los pesos
    hidden: Optional[int]


_INFO: Dict[str, Tuple[float, ModelInfo]] = {}


def inspect(path: str) -> ModelInfo:
    """¿Lo puede cargar el código actual? Huella de sus pesos (recordada por fecha del archivo)."""
    key = os.path.abspath(path)
    mtime = os.path.getmtime(path)
    cached = _INFO.get(key)
    if cached is not None and cached[0] == mtime:
        return cached[1]
    try:
        model = load_model(path)
    except ValueError as exc:
        info = ModelInfo(path, False, str(exc), None, None)
    except Exception as exc:  # archivo roto o de otro formato
        info = ModelInfo(path, False, f"no se puede leer ({type(exc).__name__})", None, None)
    else:
        digest = hashlib.sha256()
        for name, tensor in sorted(model.state_dict().items()):
            digest.update(name.encode())
            digest.update(tensor.detach().cpu().numpy().tobytes())
        info = ModelInfo(path, True, "", digest.hexdigest()[:16], model.hidden)
    _INFO[key] = (mtime, info)
    return info


def model_files() -> List[str]:
    """Todos los .pt de models/ salvo el lector de dados y las corridas en _trabajo/."""
    found = []
    for root, dirs, files in os.walk(MODELS_DIR):
        dirs[:] = [d for d in dirs if not inside(os.path.join(root, d), WORK_DIR)]
        for name in files:
            if name.endswith(MODEL_EXT) and name != VISION_MODEL:
                found.append(os.path.join(root, name))
    return found


def work_files() -> List[str]:
    """Los modelos que dejan las corridas en _trabajo/ (campeón y último): se pueden continuar o aplicar."""
    found = []
    for root, _, files in os.walk(WORK_DIR):
        found += [os.path.join(root, name) for name in files if name in WORK_MODELS]
    return found


def same_weights(path: str) -> Optional[str]:
    """Otro modelo de models/ (sin contar _trabajo/) con los mismos pesos que `path`; None si no hay."""
    digest = inspect(path).digest
    if digest is None:
        return None
    for other in model_files():
        if not same_path(other, path) and inspect(other).digest == digest:
            return other
    return None