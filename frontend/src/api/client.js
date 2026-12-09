// frontend/src/api/client.js
/**
 * Único punto de contacto con el backend (partidas, informes, trabajos, registro,
 * banca y entrenamiento). El proxy de Vite encamina /api/* hacia FastAPI quitando el prefijo /api.
 *
 * Probabilidades, suertes, ventajas y errores llegan SIEMPRE como
 * fracción (0.031 = 3,1 puntos): el formato lo pone la UI.
 */
import { request } from './http';

/** @typedef {'rojo' | 'amarillo'} Seat */
/** @typedef {number | string} Position  1..68 · 'home' · 'R3' (pasillo; 8 = meta) */
/** @typedef {'ganadas' | 'perdidas' | 'incompletas'} GameResult */
/** @typedef {'elegido' | 'forzado' | 'medido' | 'hilos'} ProcessOrigin */

/**
 * @typedef {Object} PieceState
 * @property {string} id
 * @property {Position} position
 * @property {number | null} homeSlot
 */

/**
 * @typedef {Object} MoveOption
 * @property {number} indice          índice a enviar a /jugar
 * @property {string} ficha
 * @property {Position} origen
 * @property {Position} destino
 * @property {Position[]} camino      casillas recorridas (sin origen, con destino)
 * @property {number} pasos
 * @property {boolean} esBono
 * @property {string | null} captura
 * @property {number | null} probabilidad
 * @property {boolean} aproximada
 */

/**
 * @typedef {Object} Decision
 * @property {'move' | 'bonus'} tipo
 * @property {number | null} bono
 * @property {boolean} obligado
 * @property {MoveOption[]} opciones  en el orden de la IA (del motor mientras `pensando` o en el turno del rival)
 * @property {MoveOption[]} plan      pasos de la tirada recomendada (vacío mientras `pensando`)
 */

/**
 * @typedef {Object} DiceGroup
 * @property {'cara' | 'suma' | 'dobles' | 'tirada'} tipo
 * @property {number | null} valor
 * @property {number[][]} dados
 */

/**
 * @typedef {Object} DiceGuide
 * @property {number} media
 * @property {number} mediaConRotadas
 * @property {number} umbral
 * @property {number[]} umbrales      umbrales[k - 1] = umbral con k rotadas
 * @property {{numero: number, diferencia: number}} numero  la cara que más conviene buscar
 * @property {{accion: 'quedarse' | 'rotar', grupos: DiceGroup[]} | null} regla
 * @property {'tercer_doble' | 'bloqueo' | 'dobles' | null} evitarDobles
 * @property {{dados: number[], probabilidad: number, diferencia: number}[]} tiradas
 */

/**
 * @typedef {Object} JournalEntry
 * @property {'tirada' | 'jugada' | 'ajuste' | 'abandono'} tipo
 * @property {string} hora
 * @property {Seat} jugador
 * @property {boolean} esMio
 * @property {string[]} eventos
 * @property {number[]} [dados]
 * @property {number} [rotadas]
 * @property {string} [ficha]
 * @property {Position} [origen]
 * @property {Position} [destino]
 * @property {number} [pasos]
 * @property {boolean} [bono]
 * @property {string | null} [captura]
 * @property {Record<string, Position>} [fichas]   ajuste
 * @property {Seat} [turno]                        ajuste
 * @property {Seat} [ganador]                      abandono: quien se quedó en la mesa
 * @property {number} [probabilidadGanar]
 * @property {Record<string, number>} [fichasEnPeligro]
 * @property {boolean} [siguioIA]
 * @property {number | null} [iaProbabilidad]
 * @property {number | null} [iaMejorProbabilidad]
 */

/**
 * @typedef {Object} GameState
 * @property {string} id
 * @property {number} revision          cambia con cada cambio de la partida (no con la llegada del consejo)
 * @property {boolean} pensando         true: el consejo de la IA aún no llegó (plan, guía y medidor vacíos)
 * @property {Seat} jugadorActual
 * @property {Seat | null} ganador
 * @property {number | null} bote
 * @property {boolean} esperandoDados
 * @property {number[] | null} dados       solo con una tirada a medio jugar
 * @property {boolean[] | null} dadosUsados solo con una tirada a medio jugar
 * @property {number} doblesSeguidos
 * @property {string | null} ultimaMovida
 * @property {Record<Seat, PieceState[]>} fichas
 * @property {Decision | null} decision
 * @property {DiceGuide | null} guiaDados
 * @property {number} rotadasMax
 * @property {number} rotadasRestantes
 * @property {number | null} probabilidadGanar
 * @property {number[]} tendencia
 * @property {Record<Seat, number[] | null>} ultimosDados
 * @property {JournalEntry[]} historial     los 12 registros más recientes
 * @property {JournalEntry[]} porRehacer    del próximo al más lejano
 * @property {string[]} eventos             eventos del último registro
 * @property {boolean} puedeDeshacer
 */

/**
 * @typedef {Object} GameSummary
 * @property {string} id
 * @property {string} archivo
 * @property {GameResult} resultado
 * @property {string} inicio
 * @property {number | null} bote
 * @property {number} minutos
 * @property {number} tiradasMias
 * @property {number} tiradasRival
 * @property {number} comes
 * @property {number} teComen
 * @property {number} rotadas
 * @property {number | null} siguiendoIA
 * @property {number | null} dadosMios
 * @property {number | null} dadosRival
 * @property {number | null} medidorMin
 * @property {number | null} medidorMax
 * @property {number | null} inicioMedidor
 * @property {number | null} suerteMia
 * @property {number | null} suerteRival
 * @property {number | null} suerteNeta
 * @property {number | null} ventaja
 * @property {number | null} errorMio
 * @property {number | null} errorRival
 * @property {number | null} decisionesRival
 */

/** @typedef {{total: number, medidas: number}} MeasureCount */

/**
 * @typedef {Object} StatsSummary
 * @property {number} partidas
 * @property {number} ganadas
 * @property {number} perdidas
 * @property {number} incompletas
 * @property {number | null} victorias
 * @property {number[] | null} intervalo
 * @property {number[] | null} esperadas
 * @property {number | null} ventaja
 * @property {number | null} regalosRival
 * @property {number | null} suerteNeta
 * @property {number | null} suerteMargen
 * @property {number | null} tiradasPorPartida
 * @property {number | null} minutosPorPartida
 * @property {number | null} comesPorPartida
 * @property {number | null} teComenPorPartida
 * @property {number | null} siguiendoIA
 * @property {number} rotadas
 * @property {number | null} remontadas
 * @property {number | null} derrumbes
 */

/**
 * @typedef {Object} DiceEventStat
 * @property {'algun5' | 'dobles' | 'paraSalir'} evento
 * @property {number} porcentaje
 * @property {number} esperado
 * @property {number} z
 * @property {boolean} alerta
 */

/**
 * @typedef {Object} DiceSideStats
 * @property {number} tiradas
 * @property {number | null} media
 * @property {number} zMedia
 * @property {boolean} alertaMedia
 * @property {{cara: number, cuenta: number, porcentaje: number, z: number}[]} caras
 * @property {number} margenCara
 * @property {{suma: number, cuenta: number, porcentaje: number}[]} sumas
 * @property {number} chi2
 * @property {boolean} alertaChi2
 * @property {DiceEventStat[]} eventos
 * @property {{tiradas: number, eventos: DiceEventStat[]}} conFichasEnCasa
 * @property {{tiradas: number, eventos: DiceEventStat[]}} sinFichasEnCasa
 */

/**
 * @typedef {Object} DiceReport
 * @property {{
 *   cara: number,
 *   media: number,
 *   limiteChi2: number,
 *   sumas: {suma: number, porcentaje: number}[],
 *   algun5: number,
 *   dobles: number,
 *   paraSalir: number
 * }} justo
 * @property {number} rotadasExcluidas
 * @property {DiceSideStats} tu
 * @property {DiceSideStats} rivales
 * @property {DiceSideStats} ambos
 */

/**
 * @typedef {Object} ExposureReport
 * @property {number} exposiciones
 * @property {number} comidas
 * @property {number} esperadas
 * @property {number} z
 * @property {'mas' | 'menos' | null} alerta
 * @property {number} imprevistas
 * @property {{desde: number, hasta: number, exposiciones: number, previsto: number, real: number, bajo: number, alto: number}[]} tramos
 * @property {{bote: number, exposiciones: number, comidas: number, esperadas: number, z: number, alerta: 'mas' | 'menos' | null}[]} porBote
 */

/**
 * @typedef {Object} LuckBandCell
 * @property {number | null} media
 * @property {number} margen
 * @property {number} tiradas
 * @property {boolean} alerta
 */

/**
 * @typedef {Object} SideLuck
 * @property {number} total
 * @property {number} porPartida
 * @property {number} margen
 * @property {boolean} alerta
 * @property {number} pura
 * @property {number} puraMargen
 * @property {boolean} puraAlerta
 */

/**
 * @typedef {Object} LuckReport
 * @property {number} partidas
 * @property {{tu: SideLuck, rivales: SideLuck}} porLado
 * @property {{resultado: GameResult, media: number, margen: number, partidas: number}[]} porResultado
 * @property {number} ganadas
 * @property {number} ganadasConSuerteEnContra
 * @property {number} perdidas
 * @property {number} perdidasConSuerteAFavor
 * @property {{desde: number, hasta: number, tu: LuckBandCell, rivales: LuckBandCell}[]} porTramo
 * @property {{bote: number, partidas: number, pura: number, margen: number, alerta: boolean}[]} rivalPorBote
 */

/**
 * @typedef {Object} LevelReport
 * @property {number | null} mio
 * @property {number} rivalMedia
 * @property {number} rivalMediana
 * @property {number} rivalMejor
 * @property {number} rivalPeor
 * @property {number} minimoDecisiones
 * @property {{grupo: 'fuertes' | 'medios' | 'flojos', error: number, partidas: number, ganadas: number, ventaja: number}[]} porTercio
 */

/**
 * @typedef {Object} StakeStatsRow
 * @property {number | null} bote
 * @property {number} partidas
 * @property {number} ganadas
 * @property {number} victorias
 * @property {number[]} intervalo
 * @property {number[] | null} esperadas
 * @property {number | null} ventaja
 * @property {number | null} suerte
 * @property {number | null} suerteMargen
 * @property {number} balance
 * @property {number} balancePorPartida
 * @property {number[] | null} esperadoPorPartida
 * @property {number} faltan
 */

/**
 * @typedef {Object} CoherenceReport
 * @property {{grupo: string, tiradas: number, error: number | null, sesgo: number | null}[]} grupos
 * @property {{partida: string, hora: string, pasillo: number, desfase: number}[]} peores
 */

/** @typedef {{partidas: number, ganadas: number, porcentaje: number | null}} WinRate */

/**
 * Tu registro de la app frente a tus partidas con la IA (backend/app/estadisticas/registro.py).
 * @typedef {Object} AppRecord
 * @property {WinRate} conIA                 partidas terminadas aquí
 * @property {WinRate | null} app            lo escrito + lo terminado aquí después (null = sin escribir)
 * @property {WinRate | null} sinIA          lo escrito − lo registrado aquí entonces (null si no cuadra)
 * @property {{victorias: number | null} | null} igualar  victorias seguidas para igualar el % con IA (null = imposible)
 * @property {{partidas: number, porcentaje: number}[]} proyeccion  tu % de la app ganando al ritmo de la IA
 * @property {string | null} fecha
 */

/**
 * @typedef {Object} StatsReport
 * @property {boolean} modelo
 * @property {MeasureCount} medicion
 * @property {StatsSummary} resumen
 * @property {{partida: number, victorias: number, bajo: number, alto: number}[]} evolucion
 * @property {GameSummary[]} partidas
 * @property {DiceReport} dados
 * @property {Record<string, {esperado: number, tu: {tirada: number, valor: number, banda: number}[], rivales: {tirada: number, valor: number, banda: number}[]}>} deriva
 * @property {ExposureReport | null} exposicion
 * @property {LuckReport | null} suerte
 * @property {LevelReport | null} nivel
 * @property {{metrica: string, ganadas: number | null, perdidas: number | null}[]} ganadasVsPerdidas
 * @property {StakeStatsRow[]} botes
 * @property {number} partidasPorBote
 * @property {CoherenceReport | null} coherencia
 * @property {{partida: string, hora: string, mia: boolean, dados: number[], suerte: number}[]} tiradasClave
 * @property {AppRecord} registro
 */

/** @typedef {MeasureCount & {modelo: boolean}} MeasureProgress */

/**
 * @typedef {Object} AnalyzedStep
 * @property {string} ficha
 * @property {Position} origen
 * @property {Position} destino
 * @property {number} pasos
 * @property {boolean} esBono
 * @property {string | null} captura
 * @property {Position[]} camino
 */

/**
 * @typedef {Object} AnalyzedRoll
 * @property {number} numero
 * @property {string} hora
 * @property {number[]} dados
 * @property {{
 *   jugada: AnalyzedStep[],
 *   elegida: boolean,
 *   ia: number,
 *   simulado: number,
 *   margen: number,
 *   diferencia: number,
 *   margenDiferencia: number,
 *   mejor: boolean
 * }[]} opciones
 */

/**
 * @typedef {GameSummary & {
 *   medidor: number[],
 *   tiradas: {numero: number, hora: string, mia: boolean, dados: number[], rotadas: number,
 *             decidida: boolean, importante: boolean, antes: number | null, suerte: number | null,
 *             error: number | null, ventajaAcumulada: number | null}[],
 *   rival: {decisiones: number, minimo: number, error: number | null, erroresRegalados: number,
 *           mejorQue: number | null, categoria: string | null, otrosRivales: number} | null,
 *   analisis: AnalyzedRoll[] | null
 * }} GameReport
 */

/**
 * @typedef {JournalEntry & {
 *   numero: number,
 *   camino: Position[] | null,
 *   opciones: number,
 *   fichas: Record<Seat, PieceState[]>,
 *   jugadorActual: Seat
 * }} ReplayStep
 */

/**
 * @typedef {Object} GameReplay
 * @property {string} id
 * @property {Seat} yo
 * @property {Seat} empieza
 * @property {Seat | null} ganador
 * @property {string} inicio
 * @property {number | null} bote
 * @property {Record<Seat, PieceState[]>} inicial
 * @property {ReplayStep[]} pasos
 */

/**
 * @typedef {Object} BankrollSettings
 * @property {number} monedas
 * @property {number[]} botes
 * @property {boolean} gemas
 */

/** @typedef {'recomendado' | 'prueba' | 'asequible' | 'faltan' | 'sin_ventaja' | 'vetado'} StakeStatus */

/** @typedef {{tipo: 'pendiente' | 'perdida_sesion' | 'racha' | 'tope' | 'banca' | 'veto'} & Record<string, any>} DisciplineReason */

/**
 * @typedef {Object} DayPlan
 * @property {string} fecha
 * @property {'jugando' | 'cumplida'} estado
 * @property {number} bote
 * @property {number} p
 * @property {number} monedasInicio
 * @property {number} meta
 * @property {boolean} metaCumplida
 * @property {number} balanceHoy
 * @property {number} faltanMonedas
 * @property {number} faltanVictorias
 * @property {number} extra
 * @property {number} partidasMinimas
 * @property {boolean} partidasCumplidas
 * @property {number} partidasHoy
 * @property {number} faltanPartidas
 * @property {number} sinBoteHoy
 * @property {number} crecimiento
 * @property {number} probPositivo
 * @property {number} proyeccion
 * @property {number} proyeccionDias
 * @property {number} diasMedidos
 */

/**
 * @typedef {Object} Discipline
 * @property {'jugar' | 'subir' | 'bajar' | 'pausa' | 'parar_hoy' | 'no_jugar' | 'cerrar_pendiente'} estado
 * @property {number | null} bote
 * @property {number | null} anterior
 * @property {number | null} tope
 * @property {string | null} esperaHasta
 * @property {number | null} esperaMinutos
 * @property {DisciplineReason[]} motivos
 * @property {{partida: string, bote: number, ultima: string, enCurso: boolean}[]} pendientes
 * @property {{partidas: number, ganadas: number, perdidas: number, balance: number, racha: number,
 *             monedasInicio: number, caida: number} | null} sesion
 * @property {DayPlan | null} dia
 * @property {{racha: number, pausaMinutos: number, stopLoss: number, descansoHoras: number, sesionHoras: number,
 *             enCursoMinutos: number, vetoPartidas: number, vetoProbabilidad: number, vetoDias: number,
 *             diasHistorial: number}} reglas
 */

/**
 * @typedef {Object} BankrollPlan
 * @property {'jugar' | 'prueba' | 'faltan_monedas' | 'sin_ventaja' | 'vetado'} veredicto
 * @property {BankrollSettings} ajustes
 * @property {boolean} gemas
 * @property {number} excluidas
 * @property {{guardadas: number, fecha: string | null, balance: number, partidas: number, estimadas: number}} monedas
 * @property {Discipline} disciplina
 * @property {{kelly: number, previo: number, prueba: number}} metodo
 * @property {{ganadas: number, perdidas: number, intervalo: number[] | null, media: number}} global
 * @property {{partidas: number, caminos: number}} simulacion
 * @property {{bote: number, estado: StakeStatus, ganadas: number, perdidas: number, media: number,
 *             fraccion: number, banca: number | null, faltan: number | null, ruina: number,
 *             mediana: number, peor10: number}[]} botes
 * @property {number | null} recomendado
 * @property {number | null} prueba
 * @property {{bote: number, banca: number} | null} subir
 * @property {{bote: number | null, umbral: number} | null} bajar
 */

/**
 * Estado de un trabajo en segundo plano (backend/app/api/trabajos.py).
 * @template T
 * @typedef {Object} JobStatus
 * @property {string} clave
 * @property {'inactivo' | 'corriendo' | 'terminado' | 'error'} estado
 * @property {string | null} inicio
 * @property {string | null} fin
 * @property {T | null} resultado
 * @property {string} mensaje
 */

/**
 * @typedef {Object} AnalysisRequest
 * @property {number} [simulaciones]
 * @property {number[] | null} [tiradas]
 * @property {number} [lineas]
 * @property {0 | 1 | 2} [profundidad]
 * @property {number} [semilla]
 */

/**
 * @typedef {Object} AnalysisResult
 * @property {string} partida
 * @property {number} simulaciones
 * @property {number} cortadas
 * @property {AnalyzedRoll[]} tiradas
 */

/**
 * @typedef {Object} CalibrationRequest
 * @property {number} [simulaciones]
 * @property {number} [cada]
 * @property {number} [semilla]
 */

/**
 * @typedef {Object} CalibrationBucketStats
 * @property {number} posiciones
 * @property {number | null} medidor
 * @property {number | null} real
 * @property {number | null} sesgo
 * @property {number | null} errorMedio
 * @property {number | null} margen
 */

/**
 * @typedef {Object} CalibrationResult
 * @property {number} posiciones
 * @property {number} partidas
 * @property {number} simulaciones
 * @property {number} cortadas
 * @property {CalibrationBucketStats} total
 * @property {(CalibrationBucketStats & {grupo: string})[]} porPasillo
 * @property {(CalibrationBucketStats & {desde: number, hasta: number})[]} porTramo
 * @property {{partida: string, numero: number, hora: string, pasillo: number, medidor: number, real: number, margen: number}[]} peores
 */

/**
 * @typedef {Object} GemsCalibrationResult
 * @property {number} posiciones
 * @property {number} partidas
 * @property {{archivo: string, motivo: string}[]} saltadas
 * @property {number} avancePorTirada
 * @property {{tiradasQueQuedan: number, umbralUnaGema: number, umbralDosGemas: number}[]} ejemplos
 */

/**
 * @typedef {Object} ComparisonRequest
 * @property {string} nuevo
 * @property {string | null} [viejo]
 * @property {string | null} [juez]
 * @property {boolean} [incompletas]
 * @property {number} [ejemplos]
 * @property {number} [simulaciones]
 * @property {number} [maximo]
 * @property {number} [semilla]
 */

/**
 * @typedef {Object} ComparisonResult
 * @property {string} nuevo
 * @property {string} viejo
 * @property {number} partidas
 * @property {number} tiradas
 * @property {number} discrepancias
 * @property {{rasgo: string, mas: number, menos: number, media: number}[]} estilo
 * @property {{partida: string, hora: string, mia: boolean, dados: number[], ventaja: number, nuevo: AnalyzedStep[], viejo: AnalyzedStep[], rasgos: Record<string, number>}[]} ejemplos
 * @property {{
 *   discrepancias: number,
 *   simulaciones: number,
 *   cortadas: number,
 *   juez: string,
 *   ventajaMedia: number,
 *   margen: number,
 *   claramenteNuevo: number,
 *   claramenteViejo: number,
 *   porRasgo: {rasgo: string, mas: {media: number, margen: number, discrepancias: number} | null, menos: {media: number, margen: number, discrepancias: number} | null}[]
 * } | null} simulacion
 */

/**
 * @typedef {Object} StrengthRequest
 * @property {string | null} [modelo]
 * @property {string | null} [rival]
 * @property {0 | 1 | 2} [profundidad]
 * @property {0 | 1 | 2 | null} [profundidadRival]
 * @property {number} [partidas]
 * @property {boolean} [azar]
 * @property {number} [semilla]
 */

/**
 * @typedef {Object} StrengthResult
 * @property {{modelo: string, profundidad: number}} candidato
 * @property {number} semilla
 * @property {number} procesos
 * @property {{rival: string, modelo: string | null, profundidad: number | null, victorias: number, margen: number, pares: number, veredicto: 'candidato' | 'rival' | 'empate'}[]} rivales
 */

/**
 * @typedef {Object} PerformanceRequest
 * @property {'autojuego' | 'barrido' | 'consejo'} [prueba]
 * @property {string | null} [modelo]
 * @property {number | null} [procesos]
 * @property {number[] | null} [puntos]
 * @property {number} [partidasPorProceso]
 * @property {boolean} [guardar]
 * @property {number} [semilla]
 */

/**
 * @typedef {Object} PerformanceResult
 * @property {'autojuego' | 'barrido' | 'consejo'} prueba
 * @property {string} modelo
 * @property {{hilos: number, nucleosFisicos: number, procesos: number, origenProcesos: ProcessOrigin}} sistema
 * @property {number} [partidasPorProceso]
 * @property {{procesos: number, partidasPorSegundo: number, porProceso: number, decisionesPorSegundo: number, segundos: number, torchUnHilo: boolean, respondieron: number}[]} [puntos]
 * @property {number} [masRapido]
 * @property {number} [elegido]
 * @property {number} [tolerancia]
 * @property {string | null} [guardado]
 * @property {string | null} [partida]
 * @property {number} [profundidad]
 * @property {number} [gemas]
 * @property {number} [procesos]
 * @property {{caso: string, segundosSerie: number, segundosPool: number, aceleracion: number | null, mismoConsejo: boolean, diferenciaMax: number}[]} [casos]
 */

/**
 * @typedef {Object} ModelInfo
 * @property {string} ruta
 * @property {string} modificado
 * @property {boolean} enUso
 * @property {'en_uso' | 'candidato' | 'respaldo' | 'trabajo' | 'otro'} tipo
 * @property {boolean} compatible
 * @property {string} motivo
 * @property {number | null} oculta
 * @property {string | null} huella   dos modelos con la misma huella tienen los mismos pesos
 */

/**
 * @typedef {Object} SystemInfo
 * @property {number} nucleosLogicos
 * @property {number} nucleosFisicos
 * @property {number} procesos
 * @property {ProcessOrigin} origenProcesos
 * @property {number} rendimientoSMT
 * @property {number | null} memoriaTotalGB
 * @property {number | null} memoriaLibreGB
 * @property {boolean} gpu
 * @property {number} procesosMax                 hilos que ve el contenedor
 * @property {number | null} procesosElegidos     lo elegido en la web (null = automático)
 * @property {number} respaldos
 */

/**
 * @typedef {Object} TrainingRequest
 * @property {string} [modelo]
 * @property {string | null} [desde]
 * @property {boolean} [continuar]
 * @property {number | null} [partidas]
 * @property {number | null} [oculta]
 * @property {number | null} [lr]
 * @property {number | null} [lrFinal]
 * @property {number | null} [calentamiento]
 * @property {number | null} [lambdaTD]
 * @property {'mse' | 'bce' | null} [perdida]
 * @property {number | null} [decaimiento]
 * @property {number | null} [recorteGrad]
 * @property {number | null} [paciencia]
 * @property {number | null} [epsilon]
 * @property {number | null} [epsilonFinal]
 * @property {number | null} [ventana]
 * @property {number | null} [lote]
 * @property {number | null} [informe]
 * @property {number | null} [evaluarCada]
 * @property {number | null} [partidasEval]
 * @property {0 | 1 | 2 | null} [profundidad]
 * @property {number | null} [procesos]
 * @property {number | null} [partidasPorTarea]
 * @property {number | null} [semilla]
 * @property {'cpu' | 'cuda' | 'auto' | null} [dispositivo]
 */

/**
 * @typedef {Object} TrainingStatus
 * @property {'inactivo' | 'iniciando' | 'entrenando' | 'evaluando' | 'terminado' | 'detenido' | 'interrumpido' | 'error'} estado
 * @property {'autojuego' | 'evaluacion' | 'prueba_final' | 'publicando' | null} [fase]
 * @property {string} mensaje
 * @property {boolean} corriendo
 * @property {number} [pid]
 * @property {string} [inicio]
 * @property {string} [actualizado]
 * @property {Record<string, any>} [args]
 * @property {number} [partidas]
 * @property {number} [total]
 * @property {number | null} [lr]
 * @property {number | null} [epsilon]
 * @property {number} [campeones]
 * @property {number} [sin_mejora]
 * @property {number} [minutos]
 * @property {number | null} [partidas_por_s]
 * @property {number | null} [ritmo_autojuego]
 * @property {number | null} [ritmo_por_proceso]
 * @property {number} [segundos_autojuego]
 * @property {number} [segundos_evaluacion]
 * @property {number | null} [ultima_evaluacion_segundos]
 * @property {number} [evaluaciones_hechas]
 * @property {number | null} [evaluaciones_total]
 * @property {number | null} [eval_hechos]
 * @property {number | null} [eval_total]
 * @property {string | null} [eval_etiqueta]
 * @property {number | null} [eta_segundos]
 * @property {string | null} [eta_fin]
 * @property {Record<string, any>[]} ventanas
 * @property {Record<string, any>[]} evaluaciones
 * @property {string[]} consola
 */

const GAMES = '/api/partidas';
const REPORTS = '/api/informes';
const TRAINING = '/api/entrenamiento';

const gameUrl = (id, suffix = '') => `${GAMES}/${encodeURIComponent(id)}${suffix}`;
const reportGameUrl = (id, suffix = '') => `${REPORTS}/partidas/${encodeURIComponent(id)}${suffix}`;

/** @returns {Promise<GameState>} */
const postGame = (id, suffix, body = {}) => request(gameUrl(id, suffix), { method: 'POST', body });

/**
 * @param {boolean} incomplete
 * @param {boolean} measure
 * @param {AbortSignal} [signal]
 * @returns {Promise<StatsReport>}
 */
const stats = (incomplete, measure, signal) => request(`${REPORTS}/estadisticas`, {
    params: { incompletas: incomplete, medir: measure },
    signal,
});

export const api = {
    /**
     * Crea una partida (`POST /partidas`).
     * @param {Seat} firstPlayer
     * @param {Seat} me
     * @param {number | null} [stake]
     * @param {number} [maxRotations]
     * @returns {Promise<GameState>}
     */
    create: (firstPlayer, me, stake = null, maxRotations = 0) => request(GAMES, {
        method: 'POST',
        body: { primero: firstPlayer, yo: me, bote: stake, rotadasMax: maxRotations },
    }),
    /**
     * Recupera una partida existente en memoria o reconstruida desde su archivo en disco.
     * @param {string} id
     * @param {AbortSignal} [signal]
     * @returns {Promise<GameState>}
     */
    get: (id, signal) => request(gameUrl(id), { signal }),
    /**
     * Registra una tirada (`POST /partidas/{id}/tirar`). Sin `dice` el backend tira al azar.
     * @param {string} id
     * @param {number[] | null} [dice]
     * @param {number} [rotations]
     * @returns {Promise<GameState>}
     */
    roll: (id, dice, rotations = 0) => postGame(id, '/tirar', {
        ...(dice ? { dice1: dice[0], dice2: dice[1] } : {}),
        rotadas: rotations,
    }),
    /**
     * Aplica una jugada legal por su índice (`POST /partidas/{id}/jugar`).
     * @param {string} id
     * @param {number} index
     * @returns {Promise<GameState>}
     */
    play: (id, index) => postGame(id, '/jugar', { indice: index }),
    /**
     * Ejecuta de forma atómica todo el plan recomendado por la IA (`POST /partidas/{id}/seguir`).
     * @param {string} id
     * @returns {Promise<GameState>}
     */
    follow: (id) => postGame(id, '/seguir'),
    /**
     * Cambia el máximo de rotadas a mitad de partida (`POST /partidas/{id}/rotadas`).
     * @param {string} id
     * @param {number} maximum
     * @returns {Promise<GameState>}
     */
    setMaxRotations: (id, maximum) => postGame(id, '/rotadas', { rotadasMax: maximum }),
    /**
     * Coloca las fichas manualmente y define de quién es el turno (`POST /partidas/{id}/ajustar`).
     * @param {string} id
     * @param {Record<string, Position>} positions
     * @param {Seat} turn
     * @returns {Promise<GameState>}
     */
    adjust: (id, positions, turn) => postGame(id, '/ajustar', { fichas: positions, turno: turn }),
    /**
     * Cierra la partida por abandono (`POST /partidas/{id}/abandonar`). Gana `winner`.
     * @param {string} id
     * @param {Seat} winner
     * @returns {Promise<GameState>}
     */
    abandon: (id, winner) => postGame(id, '/abandonar', { ganador: winner }),
    /**
     * Deshace los `steps` últimos registros (`POST /partidas/{id}/deshacer`).
     * @param {string} id
     * @param {number} [steps]
     * @returns {Promise<GameState>}
     */
    undo: (id, steps = 1) => postGame(id, '/deshacer', { pasos: steps }),
    /**
     * Rehace los `steps` registros deshechos más recientes (`POST /partidas/{id}/rehacer`).
     * @param {string} id
     * @param {number} [steps]
     * @returns {Promise<GameState>}
     */
    redo: (id, steps = 1) => postGame(id, '/rehacer', { pasos: steps }),
    /**
     * El consejo de la IA para el estado actual (`GET /partidas/{id}/consejo`).
     * Devuelve el `GameState` con `pensando: false`, o `{}` (204) si la partida cambió mientras se calculaba.
     * @param {string} id
     * @param {AbortSignal} [signal]
     * @returns {Promise<GameState | {}>}
     */
    advice: (id, signal) => request(gameUrl(id, '/consejo'), { signal }),
    reports: {
        /**
         * Estadísticas inmediatas sin invocar la red neuronal (`medir=false`).
         * @param {boolean} [incomplete]
         * @param {AbortSignal} [signal]
         * @returns {Promise<StatsReport>}
         */
        quick: (incomplete = false, signal) => stats(incomplete, false, signal),
        /**
         * Mide con la red las partidas pendientes y devuelve el reporte completo (`medir=true`).
         * @param {boolean} [incomplete]
         * @param {AbortSignal} [signal]
         * @returns {Promise<StatsReport>}
         */
        measured: (incomplete = false, signal) => stats(incomplete, true, signal),
        /**
         * Progreso de medición de partidas (`GET /informes/progreso`).
         * @param {boolean} [incomplete]
         * @param {AbortSignal} [signal]
         * @returns {Promise<MeasureProgress>}
         */
        progress: (incomplete = false, signal) => request(`${REPORTS}/progreso`, {
            params: { incompletas: incomplete },
            signal,
        }),
        /**
         * Guarda tus partidas y victorias de la app (`PUT /informes/registro`).
         * @param {number} games
         * @param {number} wins
         * @returns {Promise<AppRecord>}
         */
        saveRecord: (games, wins) => request(`${REPORTS}/registro`, {
            method: 'PUT',
            body: { partidas: games, ganadas: wins },
        }),
        /**
         * Borra tu registro de la app (`DELETE /informes/registro`).
         * @returns {Promise<AppRecord>}
         */
        clearRecord: () => request(`${REPORTS}/registro`, { method: 'DELETE' }),
        /**
         * Suerte, errores y análisis de una partida (`GET /informes/partidas/{id}`).
         * @param {string} id
         * @param {AbortSignal} [signal]
         * @returns {Promise<GameReport>}
         */
        game: (id, signal) => request(reportGameUrl(id), { signal }),
        /**
         * Repetición paso a paso de una partida (`GET /informes/partidas/{id}/repeticion`).
         * @param {string} id
         * @param {AbortSignal} [signal]
         * @returns {Promise<GameReplay>}
         */
        replay: (id, signal) => request(reportGameUrl(id, '/repeticion'), { signal }),
        /**
         * Plan de banca y disciplina con los ajustes guardados (`GET /informes/banca`).
         * @param {AbortSignal} [signal]
         * @returns {Promise<BankrollPlan>}
         */
        bankroll: (signal) => request(`${REPORTS}/banca`, { signal }),
        /**
         * Guarda tus monedas, botes y modo de gemas y devuelve el plan actualizado (`PUT /informes/banca/ajustes`).
         * @param {BankrollSettings} settings
         * @returns {Promise<BankrollPlan>}
         */
        saveBankroll: (settings) => request(`${REPORTS}/banca/ajustes`, { method: 'PUT', body: settings }),
        /** Informes lentos en segundo plano (`backend/app/api/trabajos.py`). */
        jobs: {
            /** @param {string} id @returns {Promise<JobStatus<AnalysisResult>>} */
            analysis: (id) => request(reportGameUrl(id, '/analisis')),
            /** @param {string} id @param {AnalysisRequest} [body] @returns {Promise<JobStatus<AnalysisResult>>} */
            runAnalysis: (id, body = {}) => request(reportGameUrl(id, '/analisis'), { method: 'POST', body }),
            /** @returns {Promise<JobStatus<CalibrationResult>>} */
            calibration: () => request(`${REPORTS}/calibracion`),
            /** @param {CalibrationRequest} [body] @returns {Promise<JobStatus<CalibrationResult>>} */
            runCalibration: (body = {}) => request(`${REPORTS}/calibracion`, { method: 'POST', body }),
            /** @returns {Promise<JobStatus<GemsCalibrationResult>>} */
            gems: () => request(`${REPORTS}/gemas`),
            /** @returns {Promise<JobStatus<GemsCalibrationResult>>} */
            runGems: () => request(`${REPORTS}/gemas`, { method: 'POST' }),
            /** @returns {Promise<JobStatus<ComparisonResult>>} */
            comparison: () => request(`${REPORTS}/comparacion`),
            /** @param {ComparisonRequest} body @returns {Promise<JobStatus<ComparisonResult>>} */
            runComparison: (body) => request(`${REPORTS}/comparacion`, { method: 'POST', body }),
            /** @returns {Promise<JobStatus<StrengthResult>>} */
            strength: () => request(`${REPORTS}/fuerza`),
            /** @param {StrengthRequest} [body] @returns {Promise<JobStatus<StrengthResult>>} */
            runStrength: (body = {}) => request(`${REPORTS}/fuerza`, { method: 'POST', body }),
            /** @returns {Promise<JobStatus<PerformanceResult>>} */
            performance: () => request(`${REPORTS}/rendimiento`),
            /** @param {PerformanceRequest} [body] @returns {Promise<JobStatus<PerformanceResult>>} */
            runPerformance: (body = {}) => request(`${REPORTS}/rendimiento`, { method: 'POST', body }),
        },
    },
    training: {
        /** @param {AbortSignal} [signal] @returns {Promise<TrainingStatus>} */
        status: (signal) => request(TRAINING, { signal }),
        /** @param {AbortSignal} [signal] @returns {Promise<ModelInfo[]>} */
        models: (signal) => request(`${TRAINING}/modelos`, { signal }),
        /**
         * Borra un modelo de models/ (nunca el que usa la web). Devuelve el listado actualizado.
         * @param {string} path
         * @returns {Promise<ModelInfo[]>}
         */
        removeModel: (path) => request(`${TRAINING}/modelos`, { method: 'DELETE', params: { ruta: path } }),
        /** @param {AbortSignal} [signal] @returns {Promise<SystemInfo>} */
        system: (signal) => request(`${TRAINING}/sistema`, { signal }),
        /**
         * Guarda los procesos de TODO el sistema (null = automático) y los respaldos que se conservan.
         * @param {{procesos: number | null, respaldos: number}} settings
         * @returns {Promise<SystemInfo>}
         */
        saveSystem: (settings) => request(`${TRAINING}/sistema`, { method: 'PUT', body: settings }),
        /** @param {TrainingRequest} settings @returns {Promise<TrainingStatus>} */
        start: (settings) => request(TRAINING, { method: 'POST', body: settings }),
        /** @param {boolean} [force] @returns {Promise<TrainingStatus>} */
        stop: (force = false) => request(`${TRAINING}/detener`, { method: 'POST', body: { forzar: force } }),
        /**
         * Pone un modelo en uso por la web. `respaldo` = dónde quedó el anterior; `sinCambios` = ya tenía esos pesos.
         * @param {string} model
         * @returns {Promise<{modelo: string, respaldo: string | null, sinCambios: boolean}>}
         */
        apply: (model) => request(`${TRAINING}/aplicar`, { method: 'POST', body: { modelo: model } }),
        /** Borra la corrida que ya no corre (estado, gráficos, consola y copias de trabajo). @returns {Promise<TrainingStatus>} */
        remove: () => request(TRAINING, { method: 'DELETE' }),
    },
};