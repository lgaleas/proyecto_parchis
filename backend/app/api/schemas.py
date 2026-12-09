# backend/app/api/schemas.py
from typing import Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field, PositiveInt, model_validator

Seat = Literal["rojo", "amarillo"]


class NewGameRequest(BaseModel):
    primero: Seat = "rojo"
    yo: Seat = "rojo"
    bote: Optional[int] = Field(default=None, gt=0)  # sin bote = None; un bote de 0 no tiene sentido
    rotadasMax: int = Field(default=0, ge=0)


class RollDiceRequest(BaseModel):
    dice1: Optional[int] = Field(default=None, ge=1, le=6)
    dice2: Optional[int] = Field(default=None, ge=1, le=6)
    rotadas: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _both_or_none(self) -> "RollDiceRequest":
        if (self.dice1 is None) != (self.dice2 is None):
            raise ValueError("Envía ambos dados o ninguno")
        return self


class PlayRequest(BaseModel):
    indice: int = Field(ge=0)


class StepsRequest(BaseModel):
    pasos: int = Field(default=1, ge=1)


class RotationsRequest(BaseModel):
    rotadasMax: int = Field(ge=0)


class AdjustRequest(BaseModel):
    fichas: Dict[str, Union[int, str]]
    turno: Seat


class AbandonRequest(BaseModel):
    ganador: Seat  # quien se quedó en la mesa


class BankrollRequest(BaseModel):
    monedas: int = Field(ge=0)
    botes: List[PositiveInt] = Field(min_length=1)
    gemas: bool = True


class RecordRequest(BaseModel):
    """Tu registro de la app: lo que marca el juego ahora mismo."""
    partidas: int = Field(ge=1)
    ganadas: int = Field(ge=0)

    @model_validator(mode="after")
    def _wins_fit(self) -> "RecordRequest":
        if self.ganadas > self.partidas:
            raise ValueError("No puedes haber ganado más partidas de las que jugaste")
        return self


class CalibrationRequest(BaseModel):
    simulaciones: int = Field(default=150, ge=1)  # partidas simuladas por posición
    cada: int = Field(default=3, ge=1)            # una posición de cada N tiradas
    semilla: int = 0


class ComparisonRequest(BaseModel):
    nuevo: str                                    # modelo nuevo (dentro de models/)
    viejo: Optional[str] = None                   # por defecto, el modelo en uso
    juez: Optional[str] = None                    # por defecto, el nuevo
    incompletas: bool = False
    ejemplos: int = Field(default=10, ge=0)
    simulaciones: int = Field(default=0, ge=0)    # 0 = solo ver dónde difieren
    maximo: int = Field(default=100, ge=1)
    semilla: int = 0


class StrengthRequest(BaseModel):
    modelo: Optional[str] = None                  # candidato; por defecto, el modelo en uso
    rival: Optional[str] = None                   # modelo rival; sin él y sin profundidadRival, la heurística
    profundidad: Literal[0, 1, 2] = 0             # tiradas que mira el candidato
    profundidadRival: Optional[Literal[0, 1, 2]] = None
    partidas: int = Field(default=2000, ge=2)     # en total (se juegan en pares)
    azar: bool = False                            # medir también contra el jugador al azar
    semilla: int = 12345


class PerformanceRequest(BaseModel):
    prueba: Literal["autojuego", "barrido", "consejo"] = "barrido"
    modelo: Optional[str] = None                  # por defecto, el modelo en uso
    procesos: Optional[int] = Field(default=None, ge=1, le=128)  # autojuego y consejo; None = lo que decide paralelo.py
    puntos: Optional[List[PositiveInt]] = Field(default=None, max_length=16)  # barrido; None = según la CPU
    partidasPorProceso: int = Field(default=6, ge=1, le=64)
    guardar: bool = False                         # solo el barrido: lo deja como número de procesos por defecto
    semilla: int = 0

    @model_validator(mode="after")
    def _save_only_sweep(self) -> "PerformanceRequest":
        if self.guardar and self.prueba != "barrido":
            raise ValueError("Solo el barrido se puede guardar como número de procesos por defecto")
        return self


class AnalysisRequest(BaseModel):
    simulaciones: int = Field(default=500, ge=1)  # partidas simuladas por línea
    tiradas: Optional[List[int]] = None           # solo estas tiradas (None = todas)
    lineas: int = Field(default=6, ge=1)          # mejores líneas que se simulan por tirada
    profundidad: Literal[0, 1, 2] = 2
    semilla: int = 0


class TrainingRequest(BaseModel):
    """
    Todo lo que llegue como None NO se envía a train.py: los valores por
    defecto viven en un único sitio (app/training/train.py).
    """
    modelo: str = "models/candidatos/nuevo.pt"   # destino del campeón (nunca el modelo en uso)
    desde: Optional[str] = None                  # modelo de partida (se copia; el original no se toca)
    continuar: bool = False                      # atajo de desde = modelo
    partidas: Optional[int] = Field(default=None, ge=1)
    oculta: Optional[int] = Field(default=None, ge=8, le=2048)
    lr: Optional[float] = Field(default=None, gt=0)
    lrFinal: Optional[float] = Field(default=None, gt=0)
    calentamiento: Optional[int] = Field(default=None, ge=0)
    lambdaTD: Optional[float] = Field(default=None, ge=0, le=1)
    perdida: Optional[Literal["mse", "bce"]] = None
    decaimiento: Optional[float] = Field(default=None, ge=0)
    recorteGrad: Optional[float] = Field(default=None, ge=0)
    paciencia: Optional[int] = Field(default=None, ge=0)
    epsilon: Optional[float] = Field(default=None, ge=0, le=1)
    epsilonFinal: Optional[float] = Field(default=None, ge=0, le=1)
    ventana: Optional[float] = Field(default=None, gt=0)
    lote: Optional[int] = Field(default=None, ge=8, le=8192)
    informe: Optional[int] = Field(default=None, ge=1)
    evaluarCada: Optional[int] = Field(default=None, ge=1)
    partidasEval: Optional[int] = Field(default=None, ge=2)
    profundidad: Optional[Literal[0, 1, 2]] = None
    procesos: Optional[int] = Field(default=None, ge=1, le=128)  # None = lo que decida app/paralelo.py
    partidasPorTarea: Optional[int] = Field(default=None, ge=1)
    semilla: Optional[int] = None
    dispositivo: Optional[Literal["cpu", "cuda", "auto"]] = None


class StopTrainingRequest(BaseModel):
    forzar: bool = False


class ApplyModelRequest(BaseModel):
    modelo: str