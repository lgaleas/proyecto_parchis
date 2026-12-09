"""
Constantes puras del tablero de Parchís. Solo se porta lo que la
lógica de reglas necesita: coordenadas x/y del tablero (usadas por
el frontend para dibujar) se quedan fuera, el motor no dibuja nada.

Por ahora solo 'rojo' y 'amarillo', igual que el frontend actual.
"""

PLAYERS = ("rojo", "amarillo")

PLAYER_PREFIX = {"rojo": "R", "amarillo": "Y"}
PREFIX_PLAYER = {v: k for k, v in PLAYER_PREFIX.items()}

# Casillas seguras del camino principal (no se puede capturar ahí)
SAFE_CELLS = {1, 8, 13, 18, 25, 30, 35, 42, 47, 52, 59, 64}

# Casilla de entrada al camino final (home run) de cada jugador
HOME_ENTRIES = {
    "rojo": 64,
    "amarillo": 30,
}

# Casilla de salida del nido para cada jugador
START_POSITIONS = {
    "rojo": 1,
    "amarillo": 35,
}

# El camino principal tiene 68 casillas (1..68)
MAIN_PATH_LENGTH = 68

# Cantidad de fichas por jugador
PIECES_PER_PLAYER = 4

# Casillas del camino final antes de la meta (1..8, la 8 es la meta)
HOME_RUN_LENGTH = 8


def path_cells(player: str) -> int:
    """Casillas del camino principal que recorre un jugador (de su salida a su entrada al pasillo): 64."""
    return (HOME_ENTRIES[player] - START_POSITIONS[player]) % MAIN_PATH_LENGTH + 1