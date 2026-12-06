"""Clases Caso, Nodo, Utilidad (tabla, log con tope, truncada, desplazada y agrupada)."""

import math
from dataclasses import dataclass, field

from src.conjunta import Cobertura, Influencia


class Utilidad:
    """Función u_i(x) sobre enteros no negativos, creciente y cóncava."""

    def valor(self, x: int) -> float:
        raise NotImplementedError

    def ganancia(self, x: int) -> float:
        """Ganancia marginal g(x) = u(x+1) − u(x)."""
        return self.valor(x + 1) - self.valor(x)


@dataclass(frozen=True)
class UtilidadTabla(Utilidad):
    """u(x) = valores[x]; para x mayor que el último índice vale el último valor."""

    valores: tuple[float, ...]

    def valor(self, x: int) -> float:
        return self.valores[min(x, len(self.valores) - 1)]


@dataclass(frozen=True)
class UtilidadLog(Utilidad):
    """u(x) = a · ln(1 + b·x); con `tope`, u(x) = u(tope) para x > tope."""

    a: float
    b: float
    tope: int | None = None

    def valor(self, x: int) -> float:
        if self.tope is not None:
            x = min(x, self.tope)
        return self.a * math.log1p(self.b * x)


@dataclass(frozen=True)
class UtilidadTruncada(Utilidad):
    """u(min(x, tope)): creciente y cóncava si `base` lo es; no gana nada pasado el tope."""

    base: Utilidad
    tope: int

    def valor(self, x: int) -> float:
        return self.base.valor(min(x, self.tope))

    def ganancia(self, x: int) -> float:
        return 0.0 if x >= self.tope else self.base.ganancia(x)


@dataclass(frozen=True)
class UtilidadDesplazada(Utilidad):
    """w(x) = u(desde + x) − u(desde): la utilidad de una ronda en el modelo `acumulada`.

    Es creciente y cóncava en x si `u` lo es, y w(0) = 0. La ganancia se toma de `u`
    directamente para que sea exactamente la misma que u(desde + x + 1) − u(desde + x).
    """

    base: Utilidad
    desde: int

    def valor(self, x: int) -> float:
        return self.base.valor(self.desde + x) - self.base.valor(self.desde)

    def ganancia(self, x: int) -> float:
        return self.base.ganancia(self.desde + x)


@dataclass(frozen=True)
class UtilidadAgrupada(Utilidad):
    """U(x) = u(min(x, T)) + coeficiente · h(min(x, T)) (vecinos_aditivo, sección 3.5.3).

    Con `coeficiente = γ · d_A(j) ≥ 0` es suma de funciones crecientes y cóncavas, así
    que el voraz de la Parte 1 sigue siendo óptimo. Sin `tope`, no se trunca.
    """

    u: Utilidad
    h: Utilidad
    coeficiente: float
    tope: int | None = None

    def valor(self, x: int) -> float:
        if self.tope is not None:
            x = min(x, self.tope)
        return self.u.valor(x) + self.coeficiente * self.h.valor(x)

    def ganancia(self, x: int) -> float:
        if self.tope is not None and x >= self.tope:
            return 0.0
        return self.u.ganancia(x) + self.coeficiente * self.h.ganancia(x)


H_POR_DEFECTO = UtilidadLog(1.0, 1.0)
"""h(x) = ln(1 + x), la de la variante 3 cuando no viene en el archivo."""


@dataclass(frozen=True)
class Nodo:
    id: int | str
    cubre: tuple[int, ...]
    utilidad: Utilidad


@dataclass(frozen=True)
class Caso:
    nombre: str
    N: int
    k: int
    B: int
    universo: int
    pesos_universo: tuple[float, ...]
    nodos: tuple[Nodo, ...]
    # Utilidad conjunta f(S) de la Parte 2: cobertura (formato propio) o influencia (docente).
    conjunta: Cobertura | Influencia = field(default_factory=Cobertura)
