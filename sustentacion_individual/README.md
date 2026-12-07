# Sustentación individual: regla 1 en rondas y grafo

Integrante: Juan Alejandro Betancourth (código 40960), equipo de una persona.
Rama: `sustentacion_individual`, creada desde `main` (etiqueta `entrega-final`).

## Qué se cambió

Solo la función que elige el siguiente candidato en cada variante. No se agregó ningún
programa: se corre el mismo `main.py` con los mismos datos de la sustentación grupal
(`data-segunda-entrega/g2/variante_2.json` y `variante_3.json`).

| Variante | Función | Regla 1 |
|---|---|---|
| 2. Rondas con fallas | `src/rondas.py`: `_regla_1_rondas`, llamada en `ejecutar_politica` después de la selección voraz | En el subconjunto de la ronda se prueba sacar un nodo que no falló y meter otro que no falló. Si la utilidad de la ronda sube, se acepta. |
| 3. Grafo (competencia) | `src/vecinos.py`: `_regla_1_competencia`, llamada en `repartir_competencia` (H1) después del voraz unidad a unidad | Se prueba pasar una unidad de un nodo a un vecino. Si la utilidad total sube, se acepta. |

En las dos se prueban todos los cambios posibles, se aplica el que más sube la utilidad
(comparación exacta y `>` estricto, de modo que un empate lo gana el primero en orden) y
se repite hasta que ningún cambio mejora. Cada cambio aceptado queda en `traza.json`
(clave `regla_1`).

## Comandos

```
python main.py --input <datos>/g2/variante_2.json --output sustentacion_individual/variante_2 --verificar
python main.py --input <datos>/g2/variante_3.json --output sustentacion_individual/variante_3 --verificar
```

## Resultados (antes: `entrega-final`; después: esta rama)

| Variante | Antes | Después |
|---|---|---|
| Rondas, política uniforme | 3444 | 4021 |
| Rondas, política concentrada | 3082 | 3953 |
| Grafo competencia, H1 | V = 871.3929 | V = 887.75 (4 pasos de una unidad) |
| Grafo competencia, H2 (búsqueda local) | V = 887.75 | V = 887.75 (0 movimientos: H1 ya llega) |
| Grafo aditivo | 5797 (óptimo DP) | 5797 (sin cambio: el reparto aditivo es exacto) |

En rondas la regla 1 elige el subconjunto por la utilidad de la ronda y no por la
cobertura `f`. Por eso la cota `1 − 1/e`, que es del voraz sobre `f`, ya no se cumple
para el conjunto final ("seleccion 1-1/e cumple en 0/6" en la consola). El ejemplo
más claro es la ronda 1: el voraz elegía N01–N12, que tienen tope 1, y dejaba 9 unidades
sin usar. La regla los cambia por nodos que gastan las 21 unidades y la utilidad de la
ronda sube de 216 a 681.

En grafo la regla 1 hace pasos de una sola unidad. En el control de la guía
(`(2, 0)` con V = 7) pasar una unidad da `(1, 1)` = 5.5, así que la regla no acepta el
cambio y H1 queda en 7. Al óptimo `(0, 2)` = 9 sigue llegando la búsqueda local H2, que
mueve `m` unidades a la vez.

Las pruebas de la regla están en `tests/test_regla_1.py`.
