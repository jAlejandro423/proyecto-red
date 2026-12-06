# Especificación de entrada, salida y ejecución
**Proyecto Red — ADAG 2026-B — Grupo 2**
Reparto de presupuesto y selección de participantes · Entrega final (solución base y variantes)

> Este documento es la fuente de verdad para el código, el README y el manual técnico. Si algo cambia en el código, se cambia primero aquí.

---

## 1. Flujo general

Cada caso se resuelve como una ronda del sistema, en este orden:

1. **Parte 2 — Selección:** de los `N` nodos candidatos se eligen `k` con el voraz submodular, maximizando la utilidad conjunta `f(S)`.
2. **Parte 1 — Reparto:** el presupuesto `B` se reparte entre los `k` nodos seleccionados con el voraz por ganancia marginal (montículo), maximizando `Σ u_i(x_i)`.
3. **Verificación:** se comprueban las restricciones y, si se pide, se compara contra el óptimo exacto en casos pequeños.

```
caso.json → validar → Parte 2 (selección) → Parte 1 (reparto) → verificar → resultado.json + traza.json
```

A este flujo se le llama **solución base** (`base`). Con la opción `--variantes`, los casos del formato de la docente se resuelven además con las variantes de la sección 3.5: `costos`, `rondas`, `vecinos_aditivo` y `vecinos_competencia`. Sin `--variantes`, el programa se comporta como en la primera entrega.

---

## 2. Formato de entrada

Un caso = un archivo JSON (UTF-8). Se puede pasar un archivo o una carpeta con varios `.json`. En una carpeta se procesan solo los `.json` directos; las subcarpetas se ignoran. Se acepta UTF-8 con o sin BOM.

Se aceptan dos formatos, y en una misma carpeta pueden mezclarse:

- **Formato propio** (secciones 2.1–2.6): utilidad conjunta por cobertura ponderada.
- **Formato de la docente** (sección 2.7): utilidad conjunta por influencia en un grafo.

**Detección automática:** si la raíz es un objeto con el campo `parametros` o el campo `grafo`, el caso se lee en el formato de la docente; en otro caso, en el formato propio. Un archivo completo de la docente trae `parametros`, `grafo` y `nodos` con `coeficiente_utilidad`. Basta uno de los dos primeros campos para que un archivo incompleto de la docente reporte sus propios errores (`E11`, falta un campo) y no los del formato propio.

### 2.1 Campos globales

| Campo | Tipo | Obligatorio | Restricción | Significado |
|---|---|---|---|---|
| `nombre` | string | No | — | Nombre descriptivo del caso. Solo aparece en el campo `caso` de `resultado.json`. Si falta, se usa el nombre del archivo sin `.json`. |
| `N` | entero | Sí | `N ≥ 1` | Número de nodos candidatos. |
| `k` | entero | Sí | `1 ≤ k < N` | Nodos a seleccionar en la ronda. |
| `B` | entero | Sí | `B ≥ 0` | Presupuesto total en unidades enteras. |
| `universo` | entero | Sí | `≥ 0` | Tamaño `|U|`; los elementos son `0, 1, …, |U|−1`. |
| `pesos_universo` | lista de números | No | longitud `|U|`, valores `≥ 0` | Peso de cada elemento. Si falta, todos valen 1. |
| `nodos` | lista de objetos | Sí | longitud exactamente `N` | Descripción de cada nodo (ver 2.2). |

### 2.2 Campos de cada nodo

| Campo | Tipo | Obligatorio | Restricción | Significado |
|---|---|---|---|---|
| `id` | entero o string | Sí | único, comparado como texto | Identificador del nodo. |
| `cubre` | lista de enteros | Sí | valores en `[0, |U|)`, sin repetidos | Elementos del universo que aporta el nodo (Parte 2). |
| `utilidad` | objeto | Sí | ver 2.3 | Función `u_i(x)` del nodo (Parte 1). |

### 2.3 Representación de la utilidad `u_i(x)`

La Definición 3.2.1 exige `u_i` definida sobre enteros no negativos, **creciente y cóncava**. Se aceptan dos formas:

**a) Tabla (forma canónica)**
```json
{ "tipo": "tabla", "valores": [u(0), u(1), ..., u(L)] }
```
- Si `L < B`, para `x > L` se asume `u(x) = u(L)` (ganancia marginal 0). Esto conserva la monotonía y la concavidad.
- Ganancia marginal: `g(x) = u(x+1) − u(x)`.

**b) Logarítmica (para instancias grandes)**
```json
{ "tipo": "log", "a": 6.0, "b": 1.0 }
```
- `u(x) = a · ln(1 + b·x)`, con `a ≥ 0` y `b > 0`. Es creciente y cóncava por construcción.

En ambas formas se permite `u(0) ≠ 0`, porque la Definición 3.2.1 no lo restringe. Cualquier otro valor de `tipo` es un error `E10`.

### 2.4 Utilidad conjunta `f(S)` (Parte 2)

En el formato propio, cobertura ponderada (la del formato de la docente está en la sección 2.7):

```
f(S) = Σ  w_e      para todo e ∈ ⋃_{i∈S} cubre_i
```

Con pesos unitarios es exactamente `|⋃_{i∈S} cubre_i|`, la función de la reducción desde Cobertura Máxima. Es monótona y submodular por construcción.

### 2.5 Validaciones (antes de ejecutar cualquier algoritmo)

| Código | Condición que se verifica |
|---|---|
| `E01` | El archivo es JSON válido en UTF-8 y tiene todos los campos obligatorios, incluidos `tipo` y sus parámetros (`valores`, o `a` y `b`) dentro de `utilidad`. |
| `E02` | Tipos correctos en todos los campos (ver reglas de tipos abajo). |
| `E03` | `N ≥ 1`, `1 ≤ k < N`, `B ≥ 0`, `universo ≥ 0`. |
| `E04` | `len(nodos) == N` y los `id` son únicos al compararlos como texto: `1` y `"1"` son duplicados. |
| `E05` | Cada elemento de `cubre` está en `[0, |U|)` y no se repite dentro del nodo. |
| `E06` | `pesos_universo`, si existe, tiene longitud `|U|` y valores `≥ 0`. |
| `E07` | Utilidad creciente: `g(x) ≥ 0` para todo `x` (tolerancia de entrada `1e−9`, sección 3.3). |
| `E08` | Utilidad cóncava: `g(x+1) ≤ g(x)` para todo `x` (tolerancia de entrada `1e−9`, sección 3.3). |
| `E09` | Utilidad `log` con `a ≥ 0` y `b > 0`; todos los números de cualquier campo son finitos (sin `NaN` ni `Infinity`). |
| `E10` | El `tipo` de la utilidad es `tabla` o `log`; cualquier otro valor es un tipo desconocido. |

**Reglas de tipos (`E02`):**
- **Enteros:** `N`, `k`, `B`, `universo` y los elementos de `cubre`. `id` es entero o string.
- **Reales con valor entero exacto:** se aceptan como enteros y se normalizan (`10.0` → `10`). Si tienen parte decimal (`10.5`), dan `E02`.
- **Booleanos:** se rechazan en cualquier campo numérico o `id`.
- **Estructura:** `nombre` es string; `nodos`, `cubre`, `pesos_universo` y `valores` son listas; `valores` no puede estar vacía; `utilidad` y cada nodo son objetos; `valores`, `pesos_universo`, `a` y `b` contienen números.
- **Números no finitos:** se reportan solo como `E09`, no además como `E02`.
- **`id` real:** `1.0` se normaliza a `1`, así que es duplicado de `1` y de `"1"`.
- **Raíz:** un JSON cuya raíz no es un objeto da `E01`.
- **`nombre`:** un string vacío o solo con espacios no da error, pero se usa el nombre del archivo.
- **Campos adicionales:** los campos no definidos en esta especificación se ignoran y no se validan.
- **Utilidad `log` evaluable:** si `u(B+1)` desborda el rango de los reales, da `E09`.
- **`universo` enorme:** si los pesos por defecto de `|U|` elementos no caben en memoria, da `E03`.

Las comprobaciones que dependen de un campo ya inválido se omiten para no reportar errores en cascada.

Si un caso es inválido, **no se ejecuta**, se reportan todos los errores encontrados (no solo el primero) y el programa **continúa con el siguiente caso**.

### 2.6 Ejemplo completo (`casos_ejemplo/ejemplo_01.json`)

```json
{
  "nombre": "ejemplo_01",
  "N": 4, "k": 2, "B": 5,
  "universo": 6,
  "nodos": [
    { "id": 0, "cubre": [0, 1, 2], "utilidad": { "tipo": "tabla", "valores": [0, 5, 8, 10, 11, 11] } },
    { "id": 1, "cubre": [2, 3],    "utilidad": { "tipo": "tabla", "valores": [0, 4, 7, 9, 10, 10] } },
    { "id": 2, "cubre": [3, 4, 5], "utilidad": { "tipo": "log", "a": 6.0, "b": 1.0 } },
    { "id": 3, "cubre": [0, 5],    "utilidad": { "tipo": "tabla", "valores": [0, 3, 5, 6] } }
  ]
}
```

**Resultado esperado (calculado a mano; sirve como prueba):**

*Selección:*
- Paso 1: ganancias `{0: 3, 1: 2, 2: 3, 3: 2}` → empate 0 y 2 → se elige **0** (desempate por índice).
- Paso 2: ganancias `{1: 1, 2: 3, 3: 1}` → se elige **2**. `f(S) = 6`.

*Reparto entre {0, 2}* (ganancias del nodo 2: 4.1589, 2.4328, 1.7261, …):

| Unidad | Ganancia nodo 0 | Ganancia nodo 2 | Asignada a |
|---|---|---|---|
| 1 | 5 | 4.1589 | 0 |
| 2 | 3 | 4.1589 | 2 |
| 3 | 3 | 2.4328 | 0 |
| 4 | 2 | 2.4328 | 2 |
| 5 | 2 | 1.7261 | 0 |

Reparto final `x_0 = 3, x_2 = 2`. Utilidad total `u_0(3) + u_2(2) = 10 + 6·ln 3 ≈ 16.5917`.

### 2.7 Formato de la docente

Es el formato de los casos de prueba de la docente (`casos_ejemplo/entrada_G2_red_15_nodos.json`):

```json
{
  "parametros": {
    "numero_nodos": 15,
    "numero_rondas": 3,
    "cupo_participantes_por_ronda_k": 5,
    "presupuesto_ruido_por_ronda_B": 30,
    "presupuesto_costos_participacion_por_ronda": 24
  },
  "grafo": [
    { "u": "N01", "v": "N02", "peso_influencia": 0.25 },
    ...
  ],
  "nodos": [
    { "id": "N01", "coeficiente_utilidad": 8.5, "presupuesto_total_nodo": 18, "costo_participacion": 3 },
    ...
  ]
}
```

**Campos y mapeo al modelo:**

| Campo | Tipo | Obligatorio | Restricción | Uso |
|---|---|---|---|---|
| `nombre` | string | No | — | Igual que en el formato propio. |
| `parametros` | objeto | Sí | — | Parámetros de la ronda. |
| `parametros.numero_nodos` | entero | Sí | `≥ 1` | `N`. |
| `parametros.cupo_participantes_por_ronda_k` | entero | Sí | `1 ≤ k ≤ N` | `k`. |
| `parametros.presupuesto_ruido_por_ronda_B` | entero | Sí | `≥ 0` | `B`. |
| `parametros.numero_rondas` | entero | No | `≥ 1` | `T`, número de rondas de la variante `rondas` (ver abajo). |
| `parametros.presupuesto_costos_participacion_por_ronda` | número | No | `≥ 0` | Presupuesto de participación `P` de la variante `costos`. |
| `grafo` | lista de objetos | Sí | puede ser vacía | Aristas de influencia (ver abajo cuándo son dirigidas). |
| `grafo[j].u`, `grafo[j].v` | entero o string | Sí | `id` existentes, `u ≠ v`, sin repetir el mismo par ordenado | Extremos de la arista: `u` influye sobre `v`. |
| `grafo[j].peso_influencia` | número | Sí | en `[0, 1]` | `p_uv`; también `p_vu` si el par aparece en una sola dirección. |
| `nodos` | lista de objetos | Sí | longitud exactamente `N` | Nodos candidatos. |
| `nodos[i].id` | entero o string | Sí | único, comparado como texto | Identificador. |
| `nodos[i].coeficiente_utilidad` | número | Sí | `≥ 0` | `c_i`. |
| `nodos[i].presupuesto_total_nodo` | entero | Sí | `≥ 0` | Tope `T_i` de unidades útiles del nodo. |
| `nodos[i].costo_participacion` | número | No | `> 0` | Costo de participación `costo_i` de la variante `costos`. |
| `variantes` | objeto | No | ver sección 3.5 | Parámetros de las variantes; tiene prioridad sobre la línea de comandos. |

En este formato se permite `k = N` (todos los nodos participan): un caso de la docente con `k = N` es legítimo y los algoritmos lo resuelven sin cambios. En el formato propio se mantiene `k < N`.

**Sentido de las aristas.** `{"u": u, "v": v, "peso_influencia": p}` significa "`u` influye sobre `v` con probabilidad `p`", es decir, `p_uv = p`.

- Si el par aparece en **una sola dirección**, la arista es no dirigida: `p_uv = p_vu = p`.
- Si aparece en **las dos direcciones**, `(u, v)` y `(v, u)`, cada una conserva su peso: `p_uv` y `p_vu` pueden ser distintos (influencia dirigida).
- Repetir la **misma dirección** (`(u, v)` dos veces) o un lazo (`u = v`) es `E14`.

Con pesos iguales en las dos direcciones el resultado es el mismo que con la arista escrita una sola vez.

**Utilidad de cada nodo (Parte 1):** la utilidad `log` existente con `a = c_i`, `b = 1`, truncada en el tope:

```
u_i(x) = c_i · ln(1 + min(x, T_i))
```

Para `x > T_i` vale `u_i(T_i)` (ganancia marginal 0), así que sigue siendo creciente y cóncava, igual que una tabla más corta que `B` (sección 2.3). Como el voraz se detiene en cada nodo cuando su ganancia es 0, ningún nodo recibe más de `T_i` unidades.

**Utilidad conjunta (Parte 2), influencia:**

```
f(A) = Σ_v c_v · [1 − Π_{u∈A} (1 − p_uv)]
```

con `p_vv = 1` y `p_uv = 0` si no hay arista de `u` hacia `v`. Es una cobertura probabilística ponderada: el nodo `v` queda cubierto por `A` con probabilidad `1 − Π (1 − p_uv)`, y estar en `A` lo cubre del todo. Es monótona y submodular porque cada término es `c_v ≥ 0` por una función de cobertura probabilística con `p_uv ∈ [0, 1]`; el argumento no usa la simetría, así que vale igual con `p_uv ≠ p_vu`. Con `p_uv ∈ {0, 1}` es una cobertura ponderada en la que cada nodo `u` cubre `{u} ∪ {v : p_uv = 1}`. La selección con esta función también es NP-difícil: la reducción desde Cobertura Máxima está en la sección 4.4 del informe.

**Campos de las variantes:** `numero_rondas`, `presupuesto_costos_participacion_por_ronda`, `costo_participacion` y el objeto `variantes` solo los usan las variantes (sección 3.5). La solución base no los usa: los copia tal cual a `resultado.json` bajo `campos_no_usados` (sección 4.1), y los que no vienen en la entrada se omiten. Sus validaciones (`E18`–`E21`, sección 3.5.5) solo se hacen cuando se pide una variante que los usa, y un error en ellos invalida solo esa variante: la solución base y las demás variantes se resuelven igual. Así, un archivo válido en la primera entrega sigue siendo válido.

**Validaciones propias de este formato:**

| Código | Condición que se verifica |
|---|---|
| `E11` | Están todos los campos obligatorios de la tabla anterior. |
| `E12` | `numero_nodos ≥ 1`, `1 ≤ k ≤ N` y `B ≥ 0`. |
| `E13` | Los extremos `u` y `v` de cada arista son `id` de nodos existentes (comparados como texto). |
| `E14` | No hay lazos (`u = v`) ni aristas repetidas en la misma dirección (`(u, v)` dos veces). `(u, v)` y `(v, u)` juntas sí se permiten. |
| `E15` | `peso_influencia` está en `[0, 1]`. |
| `E16` | `coeficiente_utilidad ≥ 0`. |
| `E17` | `presupuesto_total_nodo ≥ 0`. |

Las condiciones que también existen en el formato propio conservan su código: `E01` (JSON ilegible o raíz que no es objeto), `E02` (tipos, con las mismas reglas de la sección 2.5), `E04` (`len(nodos) ≠ numero_nodos` o `id` repetidos) y `E09` (números no finitos, o `c_i · ln(1 + (B+1))` que desborda: la misma comprobación de la utilidad `log`, sin truncar en el tope). Las comprobaciones que dependen de un campo inválido se omiten, como en el formato propio.

**Resultado esperado de `entrada_G2_red_15_nodos.json`** (sirve como prueba):

- Selección voraz: `N11, N14, N09, N15, N13`, con `f ≈ 145.5795`.
- Óptimo por fuerza bruta: `{N09, N11, N12, N13, N15}`, con `f ≈ 145.9072`; razón `≈ 0.99775`.
- Reparto: `N11 = 5, N14 = 7, N09 = 7, N15 = 6, N13 = 5`, utilidad `≈ 88.564`, igual a la DP.

---

## 3. Reglas de los algoritmos

### 3.1 Parte 2 — Voraz submodular
- En cada uno de los `k` pasos se calcula la ganancia marginal de **todos** los nodos no seleccionados y se elige la mayor.
- Se implementa la versión directa (sin *lazy greedy*) para que el código coincida con el análisis `T(N, k) = O(N · k · τ)`.
- La utilidad conjunta es una **estrategia intercambiable** (`src/conjunta.py`): cobertura (formato propio) o influencia (formato de la docente). El voraz y la fuerza bruta usan la misma interfaz: estado inicial, ganancia marginal de un candidato, agregar un nodo, y valor `f(A)` de un subconjunto.
- **Cobertura:** se mantiene un arreglo booleano `cubierto[0..|U|−1]`, así la ganancia de un nodo cuesta `τ = O(|cubre_i|) ≤ O(|U|)`.
- **Influencia:** se mantiene `q[v] = Π_{u∈A} (1 − p_uv)` para cada nodo `v` (al inicio vale 1). La ganancia de un candidato `u` es `Σ_v c_v · q[v] · p_uv = c_u · q[u] + Σ_{(u,v)∈E} c_v · q[v] · p_uv`, recorriendo la lista de adyacencia de `u`, que guarda sus aristas **salientes** `(v, p_uv)` (una arista no dirigida aparece en las listas de sus dos extremos): `τ = O(1 + grado(u)) ≤ O(N)`. Al agregar `u`: `q[u] = 0` y `q[v] ← q[v] · (1 − p_uv)` para sus vecinos. Así `T(N, k) = O(N · k · N) = O(N² · k)` en el peor caso (grafo completo, como el de la docente).
- Un candidato reemplaza al mejor del paso solo si su ganancia exacta es **estrictamente mayor** (`>`); así, ante ganancias iguales, gana el primero de la lista (sección 3.3).
- Se eligen siempre exactamente `k` nodos, aunque las ganancias restantes sean 0.

### 3.2 Parte 1 — Voraz por ganancia marginal con montículo
- Montículo con clave `(−g, índice)`, donde `g` es la ganancia siguiente del nodo, exacta y sin redondear: en la cima queda la mayor ganancia y, si empatan, el primer nodo de la lista (sección 3.3). Construcción con `heapify` en `O(N)`.
- Cada unidad: extraer el máximo, asignar, recalcular su siguiente ganancia, reinsertar → `O(log N)`.
- **Parada:** se detiene al agotar `B` o cuando la ganancia del nodo en la cima cumple `g ≤ 0`. Lo no gastado se reporta como `presupuesto_sin_usar` (gastar presupuesto sin ganancia no mejora la utilidad).
- **Utilidad total:** `Σ u_i(x_i)` sobre los `k` seleccionados, incluido `u_i(0)` en los que reciben 0 unidades.
- Complejidad: `T(N, B) = O(N + B log N)`.

### 3.3 Desempates y tolerancias
- Las ganancias se comparan **exactas**, tal como las calcula la coma flotante y sin redondear, tanto en la selección como en el reparto. Solo hay empate cuando dos ganancias son exactamente iguales, y entonces gana el nodo que aparece primero en la lista `nodos`: en la selección por el `>` estricto y en el reparto por el índice de la clave `(−g, índice)`.
- Esto hace la salida **determinista**: la misma entrada siempre produce la misma salida y la misma traza.
- El redondeo a 4 decimales de la sección 4 se aplica solo al escribir la salida, nunca para comparar.
- **Tolerancia de entrada (`E07` y `E08`).** La validación acepta, con una tolerancia de `1e−9`, tablas levemente no crecientes o no cóncavas, para no rechazar utilidades con ruido de coma flotante. Esa tolerancia solo absorbe el ruido de la entrada: no interviene en los algoritmos ni en sus garantías. El teorema de optimalidad del voraz de la Parte 1 (argumento de intercambio) se demuestra para utilidades crecientes y cóncavas, y solo se afirma para ellas. Para una tabla aceptada gracias a la tolerancia no se afirma ninguna cota; si en ella el voraz no coincide con la DP, `--verificar` lo reporta con `voraz_es_optimo: false`.

### 3.4 Verificación contra el óptimo (`--verificar`)
- **Parte 2:** fuerza bruta sobre los `C(N, k)` subconjuntos si `C(N, k) ≤ 10⁶`, con la misma utilidad conjunta del caso (cobertura o influencia); se reporta `f_optimo`, la razón `f(S) / f_optimo` y si cumple `≥ 1 − 1/e ≈ 0.6321`. Si `f_optimo = 0`, la razón vale 1 y la cota se da por cumplida. Si el caso es demasiado grande, se omite y se indica el motivo.
- **Parte 1:** programación dinámica exacta `O(k · B²)` si `k · B² ≤ 10⁷`; se reporta si el voraz coincide con el óptimo: `|v − o| ≤ 1e−9 · max(1, |o|)`, con `v` la utilidad del voraz y `o` la de la DP.
- Ese margen es **solo el error de redondeo de la coma flotante**, no un margen del algoritmo: el voraz y la DP suman las mismas ganancias en otro orden, y la suma en coma flotante no es asociativa. Con utilidades crecientes y cóncavas el voraz es óptimo (sección 3.3). Si una tabla aceptada gracias a la tolerancia de `E08` hace que el voraz pierda, se reporta `voraz_es_optimo: false`.
- Las comprobaciones se hacen con precisión completa, antes de redondear la salida.
- Sin `--verificar`, `verificacion_optimo` es `null`. La sección `verificacion_restricciones` se calcula siempre. Si `parte1` o `parte2` se omite por tamaño, esa parte contiene `{"omitida": true, "motivo": "..."}`.

### 3.5 Variantes (formato de la docente)

Las variantes de la sección 3.4 del enunciado solo se aplican a casos del formato de la docente, que trae costos, rondas, topes y grafo. A un caso del formato propio solo se le aplica la solución base, y cada variante pedida se reporta con `"estado": "no_aplica"` y el motivo `"requiere el formato de la docente"`.

**Nombres.** Una sola forma, en `snake_case`, para la línea de comandos, las carpetas y `resumen.csv`: `base`, `costos`, `rondas`, `vecinos_aditivo`, `vecinos_competencia`.

**Reglas comunes:**
- Las comparaciones y los desempates son los de la sección 3.3: ganancias exactas, `>` estricto y empate por el orden de `nodos`.
- **Topes:** ningún nodo recibe más que su tope `T_i = presupuesto_total_nodo` en ninguna variante, ya sea truncando la utilidad completa o como restricción dura. `verificacion_restricciones` lo comprueba siempre.
- Toda aleatoriedad usa un `random.Random(semilla)` explícito.
- Los algoritmos no hacen E/S; la traza se pasa como parámetro opcional.
- **Exactos de referencia** (con `--verificar`): antes de ejecutar uno se estima su trabajo `ops` (cantidad de operaciones elementales) y solo se ejecuta si `ops ≤ --limite-trabajo` (por defecto `10⁷`). Si no, esa parte se omite con `{"omitida": true, "motivo": "..."}`, como en la sección 3.4.
- **Selección:** salvo en `costos`, es la de la solución base (sección 3.1).

**Parámetros.** Los que el enunciado no fija se toman de la línea de comandos (sección 5) o del objeto opcional `variantes` del JSON, que tiene prioridad campo por campo:

| Campo de `variantes` | Opción | Por defecto | Restricción | Uso |
|---|---|---|---|---|
| `q` | `--q` | `0.1` | real en `[0, 1]` | Probabilidad de falla de cada nodo en cada ronda (`rondas`). |
| `politica` | `--politica` | `uniforme` | `uniforme`, `concentrada` o `decreciente` | Política de gasto (`rondas`). |
| `gamma_aditivo` | `--gamma-aditivo` | `0.5` | real en `[0, 1]` | `γ` de `vecinos_aditivo`. |
| `gamma_competencia` | `--gamma-competencia` | `0.3` | real en `[0, 1]` | `γ` de `vecinos_competencia`. |
| `semilla` | `--semilla` | `42` | entero | Semilla de la matriz de fallas (`rondas`). |

La función `h` de la variante 3 es fija: `h(x) = ln(1 + x)`. Los campos de `variantes` que no están en esta tabla se ignoran.

#### 3.5.1 `costos` — selección con costos de participación

**Problema.** Cada nodo tiene un costo `costo_i = costo_participacion > 0`, y hay un presupuesto de participación `P = presupuesto_costos_participacion_por_ronda`. Se busca `A` que maximice `f(A)` con `Σ_{i∈A} costo_i ≤ P`, donde `f` es la utilidad conjunta del caso (influencia). **El cupo `k` no se usa**, porque el enunciado pide el presupuesto "en lugar de" un cupo fijo.

**Algoritmo: voraz modificado** (Khuller, Moss y Naor, 1999).
1. **Voraz por razón:** `A = ∅`, `gastado = 0` y todos los nodos son candidatos. Mientras queden candidatos, se toma el de mayor `Δ(v | A) / costo_v` (exacta, `>` estricto, empate por índice) y se quita de los candidatos. Si `gastado + costo_v ≤ P`, se agrega a `A`; si no, **se descarta y se sigue**.
2. **Mejor individual:** el nodo de mayor `f({v})` con `costo_v ≤ P`, con empate por índice. Si ningún nodo cabe, no hay.
3. **Resultado:** el de mayor `f` entre los dos; si empatan, el del voraz por razón.

Si `P` no alcanza para ningún nodo, la selección queda vacía, `f = 0` y el reparto no asigna nada: todo `B` queda sin usar.

**Costo.** A lo sumo `N` iteraciones, y cada una evalúa `O(N)` ganancias de costo `τ`: `O(N² · τ)`. Con influencia en el grafo completo, `τ = O(N)` y queda `O(N³)`. El mejor individual cuesta `O(N · τ)`.

**Garantía** (`1/2(1-1/e)`). Khuller, Moss y Naor (1999) demuestran `½(1 − 1/e)` para el voraz modificado en cobertura máxima con presupuesto. La influencia es monótona y submodular pero no es una función de cobertura; para esa clase, la garantía `½(1 − 1/e)` del voraz modificado es de Krause y Guestrin (2005). La versión con enumeración parcial (Sviridenko, 2004), con garantía `1 − 1/e` y costo `O(N⁵ · τ)`, se documenta en el manual pero no se implementa.

**Reparto.** El de la Parte 1 entre los seleccionados, con el mismo `B` y los mismos topes.

**Exacto de referencia.** Fuerza bruta sobre los `2^N` subconjuntos, descartando los que superan `P`. Trabajo estimado `ops = 2^N · (N + m)`, donde `m` es el número total de entradas de las listas de adyacencia (una arista no dirigida cuenta dos veces). Para el caso de la docente, `2¹⁵ · (15 + 210) ≈ 7.4 · 10⁶`, así que cabe. Se reporta `f_optimo`, la razón y si cumple `½(1 − 1/e) ≈ 0.3161`.

#### 3.5.2 `rondas` — T rondas con fallas

**Modelo.** `T = numero_rondas`. El presupuesto de cada nodo, `T_i`, es total para las `T` rondas. El estado es lo que le queda, `R_i`, que empieza en `T_i`.
1. **Fallas.** Antes de la primera ronda se sortea la matriz `falla[t][i]`, con `t = 1, …, T` e `i` en el orden de `nodos`, usando un `random.Random(semilla)` nuevo: `falla[t][i] = rng.random() < q`, ronda por ronda y nodo por nodo. La matriz depende solo de `(semilla, q, T, N)`, así que **todas las políticas ven las mismas fallas** (números aleatorios comunes).
2. **Ronda `t`:**
   - topes: se calcula `cap_{i,t}` (tabla de abajo) para cada nodo que no falla;
   - disponibles: los nodos con `falla[t][i] = false` y `cap_{i,t} > 0`;
   - selección: el voraz de la Parte 2 con la utilidad conjunta del caso, cuyos candidatos son solo los disponibles, con cupo `min(k, |disponibles|)`;
   - reparto: el voraz de la Parte 1 reparte el presupuesto de la ronda, `B`, entre los seleccionados, con cada `u_i` truncada en su tope `cap_{i,t}`;
   - se descuenta `R_i ← R_i − x_{i,t}`. Lo que no se gasta de `B` en una ronda se pierde.
3. **Utilidad total:** `Σ_t Σ_{i∈A_t} u_i(x_{i,t})`.

| Política | Tope en la ronda `t`, `cap_{i,t}` |
|---|---|
| `uniforme` | `⌊R_i / (T − t + 1)⌋` |
| `concentrada` | `R_i` |
| `decreciente` [EXTRA] | `⌈R_i / 2⌉` |

Como `cap_{i,t} ≤ R_i`, ningún nodo gasta más de `T_i` en el total de las rondas. Un nodo con `cap_{i,t} = 0` no es candidato en esa ronda, aunque le quede presupuesto (`R_i > 0`, posible en la política `uniforme`): si lo fuera, ocuparía uno de los `k` cupos sin poder recibir nada. Como `cap_{i,t} > 0` implica `R_i > 0`, un nodo sin presupuesto tampoco es candidato.

**Costo.** Por ronda: `O(N)` para los topes y los disponibles, `O(N · k · τ)` para la selección y `O(k + B log k)` para el reparto. En total, `O(T · (N + N·k·τ + k + B log k)) ⊆ O(T · (N·k·τ + N + B log N))`. El sorteo cuesta `O(T · N)` y queda absorbido.

**Garantía.** En cada ronda, la selección cumple `1 − 1/e` y el reparto es óptimo **dados sus topes**. La utilidad acumulada de una política no tiene garantía frente al óptimo conjunto de las `T` rondas. No hay exacto de referencia de las `T` rondas; con `--verificar`, cada ronda se compara contra la fuerza bruta y la DP de la sección 3.4, con sus mismos límites.

**Advertencia.** Con los datos de la docente (`T = 3`, `B = 30`, `k = 5`, `T_i = 18`) las políticas casi no se distinguen: la uniforme da un tope de 6 por ronda, y `5 × 6 = 30 = B`. La comparación de políticas se hace con instancias generadas en las que los topes sí limitan (experimento E6).

#### 3.5.3 `vecinos_aditivo` — nodos relacionados, caso aditivo

**Vecindad.** `N(i)` son los nodos unidos a `i` por una arista del grafo, en cualquier dirección y sin pesos. Solo cuentan los seleccionados: con `A` la selección de la solución base, `N_A(i) = N(i) ∩ A` y `d_A(j) = |N_A(j)|`.

**Enunciado:** `utilidad_i = u_i(x_i) + γ · Σ_{j∈N_A(i)} h(x_j)`, con `h(x) = ln(1 + x)`.

**Separabilidad.** Como la vecindad es simétrica, al sumar sobre `i ∈ A` e intercambiar el orden, `Σ_{i∈A} Σ_{j∈N_A(i)} h(x_j) = Σ_{j∈A} d_A(j) · h(x_j)`. Entonces

```
U(x) = Σ_{j∈A} [ u_j(x_j) + γ · d_A(j) · h(x_j) ]
```

es una suma de funciones de una sola variable, cada una creciente y cóncava, por ser suma de funciones crecientes y cóncavas con coeficientes `γ · d_A(j) ≥ 0`. Por eso **el voraz de la Parte 1 sigue siendo óptimo**.

**Topes.** El término `γ · d · h(x)` sigue creciendo después de `T_j`, así que se trunca la utilidad agrupada completa:

```
U_j(x) = u_j(min(x, T_j)) + γ · d_A(j) · h(min(x, T_j))
```

Sigue siendo creciente y cóncava, y ningún nodo recibe más de `T_j`. Se implementa como `UtilidadAgrupada` en `src/modelo.py`; el voraz no cambia.

**Costo.** Calcular los `d_A(j)` cuesta `O(Σ_{j∈A} grado(j)) ⊆ O(k · N)`, y el reparto `O(k + B log k)`. Con la selección: `O(N·k·τ + k·N + B log k)`.

**Garantía** (`optimo` en el reparto). Exacto de referencia: la DP de la sección 3.4 con las `U_j`, con trabajo `ops = k · B²`.

En el grafo completo de la docente, `d_A(j) = k − 1` para todos los seleccionados.

#### 3.5.4 `vecinos_competencia` — nodos relacionados, caso de competencia

**Enunciado:** `utilidad_i = u_i(x_i) · (1 − γ · Σ_{j∈N_A(i)} x_j / B)`. Con `γ ∈ [0, 1]` y `Σ x_j ≤ B`, el factor está en `[1 − γ, 1]` y nunca es negativo. Si `B = 0`, nadie recibe unidades y el factor vale 1.

Con `S_i = Σ_{j∈N_A(i)} x_j`, la utilidad total es

```
V(x) = Σ_{i∈A} u_i(x_i) · (1 − γ · S_i / B)
```

con la restricción dura `x_i ≤ T_i`.

**El voraz deja de ser óptimo.** `V` no es separable: el factor de `i` depende de los `x_j` de sus vecinos, así que el argumento de intercambio no aplica. Un contraejemplo concreto, encontrado por búsqueda exhaustiva sobre instancias pequeñas, queda fijo como prueba en `tests/` y se reporta en el manual.

**Heurística H1: voraz de ganancia real.** En cada unidad se calcula, para cada `j ∈ A` con `x_j < T_j`, la ganancia real

```
Δ_j = V(x + e_j) − V(x) = [u_j(x_j + 1) − u_j(x_j)] · (1 − γ · S_j / B) − (γ / B) · Σ_{i∈N_A(j)} u_i(x_i)
```

La unidad se asigna al de mayor `Δ_j` (exacta, `>` estricto, empate por índice). Se para cuando ninguna ganancia es positiva (`Δ ≤ 0`), cuando todos están en su tope o al agotar `B`. Manteniendo los `S_i` y los `u_i(x_i)`, cada unidad cuesta `O(k + |E_A|)`, donde `|E_A|` es el número de aristas entre seleccionados: `O(B · (k + |E_A|))`. La búsqueda local (H2) se documenta como mejora posible, pero no se implementa.

**Garantía** (`heuristica` en el reparto). Exacto de referencia: enumeración de todos los repartos con `x_i ≤ T_i` y `Σ x_i ≤ B` (con `≤`, porque más unidades pueden bajar `V`). Trabajo estimado `ops = C(B + k, k) · (k + |E_A|)`; en el caso de la docente, `C(35, 5) · 25 ≈ 8.1 · 10⁶`, así que cabe. Se reporta la utilidad óptima y la razón `V(x_H1) / V(x*)`, que vale 1 si `V(x*) = 0`.

#### 3.5.5 Validaciones de las variantes

Se hacen solo para las variantes pedidas, y cada error invalida solo las variantes que usan ese campo:

| Código | Condición que se verifica | Variante |
|---|---|---|
| `E18` | `costo_participacion > 0` en todos los nodos. | `costos` |
| `E19` | `presupuesto_costos_participacion_por_ronda ≥ 0`. | `costos` |
| `E20` | `numero_rondas ≥ 1`. | `rondas` |
| `E21` | Los parámetros del objeto `variantes` cumplen la tabla de la sección 3.5: `q`, `gamma_aditivo` y `gamma_competencia` en `[0, 1]`, `politica` conocida y `semilla` entera. Si `variantes` no es un objeto, afecta a todas. | la que usa el parámetro |

- Los tipos de estos campos siguen las reglas de `E02` (sección 2.5): `numero_rondas` y `semilla` son enteros, los demás son números, `politica` es un string y los booleanos se rechazan. Los números no finitos dan `E09`.
- Si falta un campo que una variante necesita (por ejemplo, `numero_rondas`, o el `costo_participacion` de algún nodo), esa variante se reporta como `no_aplica`, con un motivo que nombra el campo.
- Una variante con errores tiene `"estado": "invalido"` y su lista de `errores`, igual que un caso inválido (sección 4.1).

### 3.6 [EXTRA] Presupuesto continuo (nivelación, *water-filling*)

La cota `T(N, B) = O(N + B log N)` es pseudo-polinomial porque depende del valor de `B`. Si el presupuesto es continuo, el problema `max Σ u_i(x_i)` con `Σ x_i ≤ B` y `0 ≤ x_i ≤ T_i`, con `x_i` real, es cóncavo. Por las condiciones de KKT, `u_i'(x_i) = λ` para todo `0 < x_i < T_i`.

`src/nivelacion.py` lo resuelve para utilidades `log`, `u_i(x) = a_i · ln(1 + b_i · x)` con tope `T_i` (que puede ser infinito). Despejando la condición:

```
x_i(λ) = min(T_i, max(0, a_i/λ − 1/b_i))
```

que es no creciente en `λ`.
- Si `Σ T_i ≤ B`, la solución es `x_i = T_i`.
- Si no, `λ` se busca por bisección. Con `λ ≥ max a_i · b_i`, todos los `x_i` valen 0. Se parte de `λ_alto = max a_i · b_i` y de un `λ_bajo` que se divide entre 2 hasta que `Σ x_i(λ_bajo) ≥ B`. Se biseca hasta `λ_alto − λ_bajo ≤ ε · λ_alto`, con `ε = 1e−12`, y se devuelve `x(λ_alto)`, que es factible (`Σ x_i ≤ B`).
- **Costo:** `O(N)` por evaluación y `O(log(1/ε))` iteraciones: `O(N · log(1/ε))`, sin depender del valor de `B`.
- El óptimo continuo es una cota superior del óptimo entero, porque relaja la integralidad. La comparación con la DP usa el margen de coma flotante de la sección 3.4.
- No se expone en la línea de comandos: la usa el experimento E8.

### 3.7 Campo `garantia`

Con `--variantes`, cada `resultado.json` lleva `"garantia": {"seleccion": "...", "reparto": "..."}`, con los valores `"optimo"`, `"1-1/e"`, `"1/2(1-1/e)"` o `"heuristica"`. Una garantía solo se declara si se cumplen sus hipótesis; la fuente de cada una está en la sección correspondiente.

| Variante | `seleccion` | `reparto` | Hipótesis |
|---|---|---|---|
| `base` | `1-1/e` | `optimo` | `f` monótona y submodular con cupo `k` (Nemhauser, Wolsey y Fisher, 1978); utilidades crecientes y cóncavas. |
| `costos` | `1/2(1-1/e)` | `optimo` | `f` monótona y submodular con presupuesto (sección 3.5.1). |
| `rondas` | `1-1/e` | `optimo` | Por ronda y dados sus topes. Además lleva `"total": "heuristica"`: la utilidad de las `T` rondas no tiene garantía. |
| `vecinos_aditivo` | `1-1/e` | `optimo` | Utilidad agrupada separable, creciente y cóncava (sección 3.5.3). |
| `vecinos_competencia` | `1-1/e` | `heuristica` | `V` no es separable (sección 3.5.4). |

---

## 4. Formato de salida

Por cada caso se crea `<salida>/<carpeta>/`, donde `<salida>` es el argumento `--output` y `<carpeta>` es el nombre del archivo de entrada sin `.json`, sanitizado:

- Los caracteres `< > : " / \ | ? *` y los de control se reemplazan por `_`.
- Se eliminan los espacios y puntos finales.
- Los nombres reservados de Windows (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`) llevan el prefijo `_`.
- Si el resultado queda vacío, se usa `caso`.
- Si dos carpetas coinciden sin distinguir mayúsculas, se añade `_2`, `_3`, etc. Los archivos se procesan en orden alfabético, así que el sufijo es determinista.

**Reglas numéricas de toda la salida (JSON y CSV):**

- Se calcula con precisión completa y se escribe redondeado.
- Utilidades, ganancias y razones: 4 decimales, escritas siempre como número real (`3.0`, no `3`).
- Tiempos en milisegundos: 6 decimales.

Los `id` de nodo conservan su tipo como valores y se escriben como texto cuando son claves de un objeto JSON.

### 4.1 `resultado.json`
```json
{
  "caso": "ejemplo_01",
  "estado": "ok",
  "parametros": { "N": 4, "k": 2, "B": 5, "universo": 6 },
  "seleccion": { "nodos": [0, 2], "utilidad_conjunta": 6.0 },
  "reparto": {
    "asignacion": { "0": 3, "2": 2 },
    "utilidad_total": 16.5917,
    "presupuesto_usado": 5,
    "presupuesto_sin_usar": 0
  },
  "verificacion_restricciones": {
    "seleccion_tiene_k_nodos": true,
    "seleccion_sin_repetidos": true,
    "suma_asignacion_menor_igual_B": true,
    "asignacion_solo_a_seleccionados": true,
    "asignaciones_no_negativas": true
  },
  "verificacion_optimo": {
    "parte2": { "f_optimo": 6.0, "razon": 1.0, "cumple_cota_1_menos_1_e": true },
    "parte1": { "utilidad_optima": 16.5917, "voraz_es_optimo": true }
  },
  "tiempos_ms": { "seleccion": 0.012, "reparto": 0.008, "total": 0.020, "repeticiones": 5, "estadistico": "mediana" }
}
```
- `caso` contiene el campo `nombre` de la entrada o, si falta o no es un string válido, el nombre del archivo sin `.json`.
- `asignacion` incluye a los `k` seleccionados, también a los que reciben 0 unidades.
- `tiempos_ms.total` es la mediana de los totales por repetición, así que puede diferir de la suma de las medianas de `seleccion` y `reparto`.
- Si el caso es inválido, `resultado.json` contiene solo `caso`, `"estado": "invalido"` y `"errores": [{"codigo": "E08", "detalle": "..."}]`, y no se genera `traza.json`.
- **Formato de la docente:** `resultado.json` agrega `"formato": "docente"` después de `estado`; `parametros.universo` vale `null` (no hay universo); `verificacion_restricciones` agrega `"asignacion_respeta_topes"` (`x_i ≤ presupuesto_total_nodo` para cada seleccionado), y antes de `tiempos_ms` va:
  ```json
  "campos_no_usados": {
    "nota": "los usan las variantes (--variantes)",
    "numero_rondas": 3,
    "presupuesto_costos_participacion_por_ronda": 24,
    "costo_participacion": { "N01": 3, "N02": 5, "...": "..." }
  }
  ```
  En el formato propio la salida no cambia. En `resumen.csv` la columna `universo` queda vacía para los casos de la docente.
- Si ocurre un error inesperado al procesar un caso (por ejemplo, falta de memoria o un valor que desborda), `resultado.json` tiene la misma forma con `"estado": "error"` y `"codigo": "INTERNO"`, tampoco se genera `traza.json` y el lote continúa.

### 4.2 `traza.json`
```json
{
  "seleccion": [
    { "paso": 1,
      "ganancias": { "0": 3.0, "1": 2.0, "2": 3.0, "3": 2.0 },
      "elegido": 0, "ganancia": 3.0, "utilidad_acumulada": 3.0 }
  ],
  "reparto": [
    { "unidad": 1,
      "candidatos": { "0": 5.0, "2": 4.1589 },
      "asignada_a": 0, "ganancia": 5.0, "x_nuevo": 1, "utilidad_acumulada": 5.0 }
  ]
}
```

### 4.3 `<salida>/resumen.csv` (todos los casos)
```
caso,estado,N,k,B,universo,f_S,utilidad_total,presupuesto_usado,t_seleccion_ms,t_reparto_ms,t_total_ms,razon_optimo
```
- `caso` es el nombre de `<carpeta>`, para que cada fila identifique su caso sin ambigüedad.
- Los valores no disponibles quedan vacíos: `razon_optimo` sin `--verificar` o si se omitió la Parte 2 por tamaño, y los datos que no se pudieron obtener de un caso inválido.

### 4.4 Medición de tiempos
- `time.perf_counter()`, sin incluir lectura de archivos ni escritura de resultados.
- Los tiempos se miden **con la traza desactivada**, para no contaminar la medición. Se repite `r` veces (por defecto 5) y se reporta la mediana. Después se hace una ejecución adicional con traza para generar `traza.json`.
- Con `--variantes`, cada variante se mide igual, por separado. Los exactos de referencia no entran en los tiempos.

### 4.5 Salida con `--variantes`

**Carpetas.** Cada caso tiene una subcarpeta por variante: `<salida>/<carpeta>/<variante>/`, con su `resultado.json` y su `traza.json`. `base` se genera siempre; las demás, las pedidas. Sin `--variantes`, los archivos quedan directamente en `<salida>/<carpeta>/`, como en la primera entrega.

**`resultado.json` de una variante.** Tiene la forma de la sección 4.1, con estos cambios:
- `"variante": "<nombre>"` después de `estado`, y `garantia` (sección 3.7) antes de `tiempos_ms`. La solución `base` también los lleva cuando se usa `--variantes`.
- `parametros` agrega los de la variante: `presupuesto_participacion` (`costos`); `T`, `q`, `politica` y `semilla` (`rondas`); `gamma` (`vecinos_aditivo` y `vecinos_competencia`).
- **`costos`:** `seleccion` agrega `costo_total` y `ganador` (`"razon"` o `"individual"`); `verificacion_restricciones` cambia `seleccion_tiene_k_nodos` por `costo_menor_igual_presupuesto`; `verificacion_optimo.parte2` reporta `cumple_cota_mitad_1_menos_1_e`.
- **`rondas`:** en lugar de `seleccion` y `reparto` lleva `rondas`, una lista con un objeto por ronda: `ronda`, `fallan` (los `id` que fallan), `disponibles`, `seleccion`, `topes` (`cap_{i,t}` de los seleccionados), `reparto` y `presupuesto_restante` (`R_i` al terminar la ronda). Agrega `utilidad_total` (la suma de las rondas). `verificacion_restricciones` agrega `topes_por_ronda_respetados` y `gasto_total_menor_igual_tope`, y con `--verificar` `verificacion_optimo` tiene una entrada por ronda.
- **`vecinos_aditivo`:** `reparto` agrega `grados` (`d_A(j)` de cada seleccionado).
- **`vecinos_competencia`:** `verificacion_optimo.parte1` reporta `utilidad_optima` y `razon`, en lugar de `voraz_es_optimo`.
- En todas, `verificacion_restricciones` incluye `asignacion_respeta_topes`.

**Variante que no aplica:** `resultado.json` contiene solo `caso`, `"estado": "no_aplica"`, `variante` y `motivo`, y no se genera `traza.json`. **Variante inválida** (sección 3.5.5): `caso`, `"estado": "invalido"`, `variante` y `errores`, sin `traza.json`.

**`traza.json` de una variante.** `costos`: cada paso del voraz por razón (las razones de los candidatos, el elegido y si se agregó o se descartó), el mejor individual y el ganador. `rondas`: por ronda, las fallas, los disponibles, los topes y las trazas de selección y reparto con el formato de la sección 4.2. `vecinos_aditivo`: la selección y el reparto, como en la sección 4.2. `vecinos_competencia`: la selección y, por unidad, las ganancias reales `Δ_j` de los candidatos.

**`resumen.csv`.** Con `--variantes` el encabezado es:
```
caso,variante,estado,N,k,B,universo,f_S,utilidad_total,presupuesto_usado,t_seleccion_ms,t_reparto_ms,t_total_ms,razon_seleccion,razon_reparto
```
- Hay una fila por caso y variante; `estado` puede valer `no_aplica`. En `rondas`, `f_S` y `utilidad_total` son sumas sobre las rondas.
- `razon_optimo` se reemplaza por dos columnas, que se llenan solo con `--verificar` y cuando el exacto correspondiente se ejecutó (no se omitió por tamaño, sección 3.4, ni por `--limite-trabajo`, sección 3.5):
  - `razon_seleccion`: `f(S_voraz) / f(S*)` contra la fuerza bruta, en `base`, `costos` (con el óptimo bajo el presupuesto `P`), `vecinos_aditivo` y `vecinos_competencia`.
  - `razon_reparto`: `utilidad_voraz / utilidad_optima` contra el exacto del reparto: la DP en `base` y `vecinos_aditivo`, y la enumeración (`V(x_H1) / V(x*)`) en `vecinos_competencia`. En `costos` es la de la DP sobre la selección de la variante.
  - Las dos valen `1.0` si el óptimo es `0`, como en la sección 3.4.
  - En `rondas` quedan vacías: no hay exacto de las `T` rondas, y la comparación de cada ronda está en `resultado.json`. También quedan vacías en las filas `no_aplica` e `invalido`.
- Sin `--variantes`, el CSV es exactamente el de la sección 4.3, con `razon_optimo`.

**Códigos de salida.** Una variante `no_aplica` no cuenta como error; una variante inválida o con error interno sí (código `1`), igual que un caso.

---

## 5. Ejecución

```bash
# Resolver un caso o una carpeta de casos
python main.py --input casos/ --output resultados/ [--verificar] [--traza completa|resumen|ninguna] [--repeticiones 5]

# Solución base y todas las variantes aplicables
python main.py --input casos_ejemplo/ --output resultados/ --verificar --variantes todas

# Variantes sueltas y sus parámetros
python main.py --input caso.json --output r/ --variantes costos,rondas,vecinos_aditivo,vecinos_competencia \
               --q 0.1 --politica uniforme --gamma-aditivo 0.5 --gamma-competencia 0.3 --semilla 42 \
               --limite-trabajo 10000000

# Generar instancias sintéticas reproducibles
python generar.py --N 50 --k 10 --B 200 --universo 100 --semilla 42 --salida casos/

# Experimentos (requiere requirements-experimentos.txt) y evidencia
python experimentos.py --salida evidencia/experimentos --semilla 2026
python reproducir_evidencia.py --salida evidencia/
```

- **Obligatorios:** `--input` y `--output`.
- **Valores por defecto:** sin `--verificar` (no se compara contra el óptimo), `--traza completa`, `--repeticiones 5`.
- `--traza resumen`: en la Parte 2 guarda solo el elegido por paso (sin las ganancias de todos los candidatos); útil para casos grandes.
- `--traza ninguna`: no se genera `traza.json`.
- `--variantes`: `todas` o una lista separada por comas de `costos`, `rondas`, `vecinos_aditivo` y `vecinos_competencia`; `base` se puede nombrar, pero siempre se ejecuta. Sin esta opción solo se ejecuta la solución base, con la salida de la primera entrega.
- **Parámetros de las variantes:** `--q`, `--politica`, `--gamma-aditivo`, `--gamma-competencia` y `--semilla`, con los valores por defecto y las restricciones de la sección 3.5. El objeto `variantes` del JSON tiene prioridad sobre ellos. Sin `--variantes` se aceptan, pero no tienen efecto.
- `--limite-trabajo`: entero `≥ 0`, por defecto `10000000`; límite de operaciones de los exactos de referencia de las variantes (sección 3.5).
- Un nombre de variante desconocido, una política desconocida o un `q`, `γ` o límite fuera de rango son argumentos inválidos (código `2`).
- Código de salida: `0` si todos los casos válidos terminaron, `1` si hubo algún caso inválido o con error (igual se procesan todos), `2` si los argumentos de la línea de comandos son inválidos, si el argumento de entrada no existe o es una carpeta sin archivos `.json`, o si no se puede escribir en `--output` (con un mensaje que lo explica).

**Generador (`generar.py`):**
- **Obligatorios:** todos sus argumentos (`--N`, `--k`, `--B`, `--universo`, `--semilla`, `--salida`). Los valores deben cumplir `E03`.
- **Archivo:** crea la carpeta `--salida` si hace falta y escribe `gen_N<N>_k<k>_B<B>_U<universo>_s<semilla>.json`, con ese mismo texto en `nombre`. Los mismos argumentos producen un archivo idéntico.
- **Contenido:** pesos reales aleatorios; cada nodo cubre entre 0 y `⌊universo/2⌋` elementos, y su utilidad es tabla (con a lo sumo 50 ganancias, y que puede ser más corta que `B`) o `log`, con la misma probabilidad.
- **Código de salida:** `0` si escribe el archivo; `2` si los argumentos son inválidos o no se puede escribir en `--salida` (con un mensaje que lo explica).
- **Formato de la docente (`--formato docente`):** genera casos de la sección 2.7 a partir de `N`, la densidad del grafo, `k`, `B`, `T`, los topes, los costos y la semilla, para los experimentos E3, E6 y E7. Sus argumentos y los rangos de los valores aleatorios se fijan en la fase 14 y se escriben aquí antes de implementarlos. Sin `--formato`, el generador es el del formato propio, sin cambios.

**Experimentos y evidencia.** `experimentos.py` (fase 15) mide E1–E8 con semillas fijas y escribe CSV y gráficas; es el único script que usa `matplotlib`, declarado en `requirements-experimentos.txt`. `reproducir_evidencia.py --salida <carpeta>` (fase 16) regenera la evidencia completa; por defecto escribe en una carpeta temporal fuera del repositorio, y la versión oficial se genera con `--salida evidencia/`. Sus detalles se escriben en esta sección en sus fases.

---

## 6. Estructura del repositorio

```
proyecto-red/
├── README.md
├── ESPECIFICACION.md
├── requirements.txt          # núcleo: solo librería estándar; pytest para pruebas
├── requirements-experimentos.txt  # matplotlib, solo para experimentos.py
├── pytest.ini                # permite ejecutar pytest desde la raíz
├── main.py                   # CLI: recorre casos, ejecuta, escribe salidas
├── generar.py                # generador de instancias con semilla (formato propio y de la docente)
├── experimentos.py           # validación experimental E1–E8
├── reproducir_evidencia.py   # regenera evidencia/
├── src/
│   ├── modelo.py             # clases Caso, Nodo, Utilidad (tabla, log con tope, UtilidadAgrupada)
│   ├── conjunta.py           # utilidad conjunta intercambiable: cobertura e influencia
│   ├── lector.py             # lectura JSON → modelo, detecta el formato
│   ├── validacion.py         # E01–E10 (propio), E11–E17 (docente) y E18–E21 (variantes)
│   ├── seleccion.py          # Parte 2: voraz submodular (+ traza opcional)
│   ├── reparto.py            # Parte 1: voraz con heapq (+ traza opcional)
│   ├── exactos.py            # fuerza bruta Parte 2 y DP Parte 1 (verificación)
│   ├── costos.py             # variante costos: voraz modificado y exacto limitado
│   ├── rondas.py             # variante rondas: matriz de fallas y políticas
│   ├── vecinos.py            # variantes vecinos_aditivo y vecinos_competencia (H1 y exacto)
│   ├── variantes.py          # parámetros de las variantes y su ejecución por caso
│   ├── nivelacion.py         # [EXTRA] reparto continuo por nivelación
│   └── salida.py             # escritura de resultado.json, traza.json, resumen.csv
├── casos_ejemplo/
│   ├── ejemplo_01.json       # el caso de la sección 2.6
│   ├── invalido_01.json      # utilidad no cóncava, para mostrar validación
│   └── entrada_G2_red_15_nodos.json  # caso de la docente (sección 2.7)
├── evidencia/                # versionada: entorno.json, casos/, experimentos/, tablas_manual/
└── tests/
    ├── test_validacion.py
    ├── test_conjunta.py
    ├── test_formato_docente.py
    ├── test_seleccion.py
    ├── test_reparto.py
    ├── test_contra_exactos.py
    ├── test_cli.py
    ├── test_generar.py
    ├── test_bordes.py
    ├── test_costos.py
    ├── test_rondas.py
    ├── test_vecinos.py
    ├── test_variantes_cli.py
    └── test_nivelacion.py
```

Python 3.10+. El núcleo usa solo la librería estándar (`json`, `heapq`, `math`, `itertools`, `time`, `statistics`, `random`, `argparse`, `csv`). `pytest` se instala en un `.venv/` local dentro del repositorio, que no se versiona. `matplotlib` solo lo usa `experimentos.py`. `resultados/` sigue en `.gitignore`; `evidencia/` se versiona.

---

## 7. Pruebas mínimas

1. `ejemplo_01.json` produce exactamente el resultado de la sección 2.6.
2. Cada error `E01–E10` tiene al menos un caso que lo dispara.
3. **Parte 1:** en 200 instancias aleatorias pequeñas con utilidades cóncavas, el voraz coincide con la DP exacta con el margen de coma flotante de la sección 3.4, `|v − o| ≤ 1e−9 · max(1, |o|)`, también con ganancias que difieren en menos de `1e−9`. Las comparaciones son exactas: dos ganancias distintas por menos de `1e−9` no empatan, y el voraz no para con una ganancia positiva, por pequeña que sea.
4. **Parte 2:** en 200 instancias aleatorias pequeñas, `f(S_voraz) ≥ (1 − 1/e) · f_optimo`.
5. Determinismo: ejecutar dos veces el mismo caso produce archivos idénticos (excepto tiempos).
6. Bordes: `B = 0`, `universo = 0`, nodos con `cubre` vacío, tabla de utilidad más corta que `B`, `f_optimo = 0`, nodo seleccionado con 0 unidades.
7. Tipos: `10.0` se acepta como entero, `10.5` da `E02` y los booleanos se rechazan; `1` y `"1"` como `id` dan `E04`.
8. Salida: la carpeta usa el nombre sanitizado del archivo y las colisiones reciben sufijo; las subcarpetas de `--input` se ignoran; una parte omitida por tamaño reporta `omitida` y `motivo`; los valores por defecto de la CLI y los códigos de salida se cumplen.
9. **Formato de la docente:** se detecta solo; `entrada_G2_red_15_nodos.json` produce los valores de la sección 2.7; la `f` de influencia es monótona y submodular en instancias aleatorias, simétricas y dirigidas; un par en las dos direcciones se acepta con pesos distintos; el voraz y la fuerza bruta funcionan con las dos estrategias; cada error `E11–E17` tiene al menos un caso que lo dispara.
10. **`costos`:** en instancias aleatorias pequeñas, el voraz modificado respeta `P` y cumple `f ≥ ½(1 − 1/e) · f_optimo` contra la fuerza bruta; el caso de la docente se resuelve; cada error `E18–E19` tiene un caso que lo dispara.
11. **`rondas`:** la misma semilla da la misma matriz de fallas y la misma salida; todas las políticas usan la misma matriz; los topes por ronda y el tope total de cada nodo se respetan en todas las rondas; un nodo que no falla pero tiene `cap_{i,t} = 0` (con `R_i > 0` en la política `uniforme`) no está entre los disponibles ni ocupa un cupo, y ningún seleccionado tiene tope 0; `E20` tiene un caso que lo dispara.
12. **`vecinos_aditivo`:** el voraz con `UtilidadAgrupada` coincide con la DP y respeta los topes.
13. **`vecinos_competencia`:** un contraejemplo fijo muestra que el voraz no es óptimo; H1 respeta los topes y su brecha contra el exacto se mide.
14. **Variantes en la línea de comandos:** `--variantes todas` sobre `casos_ejemplo/` corre sin errores; el formato propio reporta `no_aplica`; sin `--variantes` la salida es la de la primera entrega; `E21` y los argumentos inválidos se detectan.
15. **[EXTRA] Nivelación:** el óptimo continuo es `≥` el óptimo entero de la DP en instancias aleatorias, con el margen de la sección 3.4, y la solución respeta `B` y los topes.

---

## 8. Limitaciones conocidas (para el manual)

- La verificación contra el óptimo solo es posible en casos pequeños (`C(N, k) ≤ 10⁶`, `k·B² ≤ 10⁷`).
- `T(N, B) = O(N + B log N)` es pseudo-polinomial: depende del valor de `B`, no de su tamaño en bits.
- Hay dos utilidades conjuntas: cobertura ponderada e influencia. Otra función submodular requiere una nueva estrategia en `src/conjunta.py`, sin tocar el voraz ni la fuerza bruta.
- Con influencia, el voraz cuesta `O(N² · k)` en un grafo completo; la DP de verificación no cambia.
- El grafo de la docente se lee con un **modelo mixto**: un par escrito una vez es simétrico y un par escrito en las dos direcciones es dirigido. Si la docente quisiera un grafo totalmente dirigido escribiendo cada arista una sola vez, este programa la estaría simetrizando. Conviene confirmar con ella cómo escribe las aristas su generador.
- Las variantes solo se aplican al formato de la docente; el formato propio no trae costos, rondas, topes ni grafo.
- `costos`: la garantía implementada es `½(1 − 1/e)`; la de `1 − 1/e` exige enumeración parcial, de costo `O(N⁵ · τ)`, que no se implementa.
- `rondas`: cada ronda tiene su garantía dados sus topes, pero la utilidad de las `T` rondas no tiene garantía frente al óptimo conjunto. Con los datos de la docente las políticas casi coinciden (sección 3.5.2).
- `vecinos_competencia`: H1 es una heurística sin garantía; el exacto de referencia solo cabe en instancias pequeñas. La búsqueda local (H2) no se implementa.
- Los exactos de referencia de las variantes se limitan por trabajo estimado (`--limite-trabajo`); en casos grandes se omiten.
- La tolerancia de entrada de `E07` y `E08` acepta tablas levemente no cóncavas; para ellas no se afirma la optimalidad del reparto (sección 3.3).
