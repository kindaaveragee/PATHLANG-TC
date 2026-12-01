# =============================================================================
#  tests/oraculo/referencia.py — Oráculo de Referencia Independiente para PathLang
#  Hito 3: Dijkstra Canónico, Heurísticas Matemáticas y Generador de Grafos
# =============================================================================

import heapq
import math
import random
from typing import Dict, List, Tuple, Optional, Any


# =============================================================================
# 1. Dijkstra Canónico en Python Puro (Sin ANTLR ni Dependencias)
# =============================================================================
class DijkstraOraculo:
    """
    Implementación canónica e independiente del algoritmo de Dijkstra.
    Se utiliza como oráculo formal para contrastar los resultados de A*
    y verificar que el costo mínimo encontrado por PathLang sea óptimo.
    """

    def __init__(self):
        self.nodos: Dict[str, Tuple[float, float]] = {}
        self.aristas: Dict[str, List[Tuple[str, float]]] = {}

    def agregar_nodo(self, nombre: str, lat: float = 0.0, lon: float = 0.0):
        self.nodos[nombre] = (lat, lon)
        if nombre not in self.aristas:
            self.aristas[nombre] = []

    def agregar_arista(self, u: str, v: str, peso: float, bidireccional: bool = False):
        if u not in self.aristas:
            self.aristas[u] = []
        if v not in self.aristas:
            self.aristas[v] = []

        self.aristas[u].append((v, float(peso)))
        if bidireccional:
            self.aristas[v].append((u, float(peso)))

    def resolver(self, origen: str, destino: str) -> Optional[Tuple[float, List[str]]]:
        if origen not in self.nodos or destino not in self.nodos:
            return None

        dist = {origen: 0.0}
        prev = {}
        pq = [(0.0, origen)]

        while pq:
            d_u, u = heapq.heappop(pq)
            if u == destino:
                break
            if d_u > dist.get(u, float('inf')):
                continue

            for v, peso in self.aristas.get(u, []):
                nuevo_d = d_u + peso
                if nuevo_d < dist.get(v, float('inf')):
                    dist[v] = nuevo_d
                    prev[v] = u
                    heapq.heappush(pq, (nuevo_d, v))

        if destino not in dist:
            return None

        # Reconstruir camino
        camino = []
        actual = destino
        while actual in prev:
            camino.append(actual)
            actual = prev[actual]
        camino.append(origen)
        camino.reverse()

        return dist[destino], camino


# =============================================================================
# 2. Evaluador de Expresiones Aritméticas de Referencia
# =============================================================================
def eval_manhattan(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Oráculo de distancia Manhattan."""
    return abs(lat1 - lat2) + abs(lon1 - lon2)


def eval_euclidiana(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Oráculo de distancia Euclidiana."""
    return math.sqrt((lat1 - lat2) ** 2 + (lon1 - lon2) ** 2)


def eval_expresion_compleja(lat1: float, lat2: float, factor: float) -> float:
    """Oráculo para expresiones aritméticas combinadas con abs y precedencia."""
    return abs(lat1 - lat2) * factor + 10.0


# =============================================================================
# 3. Generador de Grafos Aleatorios Conexos
# =============================================================================
class GrafoAleatorio:
    """Un grafo generado aleatoriamente para pruebas de oráculo."""

    def __init__(self, nombre: str, dirigido: bool):
        self.nombre = nombre
        self.dirigido = dirigido
        self.nodos: Dict[str, Tuple[float, float]] = {}       # id -> (lat, lon)
        self.aristas: List[Dict] = []                          # [{origen, destino, peso}]

    def nombres_nodos(self) -> List[str]:
        return list(self.nodos.keys())


def generar_grafo(rng: random.Random, idx: int, n_nodos: int,
                  densidad: float = 0.4, dirigido: bool = False) -> GrafoAleatorio:
    """Genera un grafo aleatorio conexo con n_nodos nodos."""
    g = GrafoAleatorio(f"G{idx}", dirigido)

    nombres = [f"N{j}" for j in range(n_nodos)]
    for nombre in nombres:
        lat = rng.uniform(-50.0, 50.0)
        lon = rng.uniform(-50.0, 50.0)
        g.nodos[nombre] = (lat, lon)

    def _dist(u: str, v: str) -> float:
        lat1, lon1 = g.nodos[u]
        lat2, lon2 = g.nodos[v]
        return math.sqrt((lat1 - lat2) ** 2 + (lon1 - lon2) ** 2)

    # Spanning tree aleatorio para garantizar conexidad
    orden = list(nombres)
    rng.shuffle(orden)
    for i in range(len(orden) - 1):
        u, v = orden[i], orden[i + 1]
        dist_geom = _dist(u, v)
        peso = round(dist_geom + rng.uniform(0.5, 10.0), 2)
        g.aristas.append({
            "origen": u,
            "destino": v,
            "peso": peso,
        })

    # Aristas adicionales según densidad
    for i in range(n_nodos):
        for j in range(i + 1, n_nodos):
            u, v = nombres[i], nombres[j]
            ya_existe = any(
                (a["origen"] == u and a["destino"] == v) or
                (a["origen"] == v and a["destino"] == u)
                for a in g.aristas
            )
            if not ya_existe and rng.random() < densidad:
                dist_geom = _dist(u, v)
                peso = round(dist_geom + rng.uniform(0.5, 10.0), 2)
                g.aristas.append({
                    "origen": u,
                    "destino": v,
                    "peso": peso,
                })

    return g


def generar_lote(seed: int = 42, cantidad: int = 200,
                 nodos_min: int = 3, nodos_max: int = 20) -> List[GrafoAleatorio]:
    """Genera un lote de grafos aleatorios reproducible."""
    rng = random.Random(seed)
    grafos = []
    for i in range(cantidad):
        n = rng.randint(nodos_min, nodos_max)
        densidad = rng.uniform(0.2, 0.6)
        dirigido = rng.choice([True, False])
        grafos.append(generar_grafo(rng, i, n, densidad, dirigido))
    return grafos
