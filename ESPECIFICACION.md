# Especificación de entrada, salida y ejecución
**Proyecto Red — ADAG 2026-B — Grupo 2**
Reparto de presupuesto y selección de participantes · Entrega final (solución base, variantes y formato de variante)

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

**Un núcleo, dos entradas.** Cada variante se implementa una sola vez, como un algoritmo genérico sobre el modelo (`Caso`, utilidades y utilidad conjunta), que no sabe de dónde vinieron los datos. Sus datos se construyen de dos formas, y las dos funcionan:

- **(A) Desde un caso completo de la docente**, con `--variantes`: primero la selección de la solución base y luego la variante (sección 3.5).
- **(B) Desde un archivo de variante** (sección 2.8): un subproblema aislado, que el archivo mismo declara. Se resuelve sin `--variantes`.

---

## 2. Formato de entrada

Un caso = un archivo JSON (UTF-8). Se puede pasar un archivo o una carpeta con varios `.json`. En una carpeta se procesan solo los `.json` directos y las subcarpetas se ignoran, salvo con `--recursivo` (sección 5), que incluye los `.json` de todas las subcarpetas. Se acepta UTF-8 con o sin BOM.

Se aceptan tres formatos, y en una misma carpeta pueden mezclarse:

- **Formato propio** (secciones 2.1–2.6): utilidad conjunta por cobertura ponderada.
- **Formato de la docente** (sección 2.7): utilidad conjunta por influencia en un grafo.
- **Formato de variante** (sección 2.8): los archivos de prueba del monitor, cada uno con una variante aislada.

**Detección automática**, en este orden:

1. **Formato de variante:** la raíz es un objeto con `parametros.variante`, o tiene al menos una clave cuyo valor es un objeto con `parametros.variante` (los subcasos, sección 2.8).
2. **Formato de la docente:** la raíz es un objeto con el campo `parametros` o el campo `grafo`. Un archivo completo de la docente trae `parametros`, `grafo` y `nodos` con `coeficiente_utilidad`. Basta uno de los dos primeros campos para que un archivo incompleto de la docente reporte sus propios errores (`E11`, falta un campo) y no los del formato propio.
3. **Formato propio:** cualquier otro caso.

Ningún archivo de la primera entrega trae `parametros.variante`, así que su detección no cambia.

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

### 2.8 Formato de variante (archivos del monitor)

Es el formato de los archivos de prueba del monitor (`casos_ejemplo/variantes/variante_1.json`, `variante_2.json` y `variante_3.json`). Cada archivo plantea **una variante aislada como su propio subproblema**: no hay solución base previa, y el archivo dice qué variante es. En la sustentación se dará un archivo **similar, pero no idéntico**, así que el lector es **tolerante y claro**: acepta sinónimos, ignora lo que no conoce, nombra exactamente lo que falta y nunca termina en un error interno.

```json
{
  "caso": "variante_1",
  "parametros": {
    "variante": "costos_participacion",
    "numero_nodos": 10,
    "presupuesto_participacion_W": 12,
    "f": "cardinalidad de la unión de cubre"
  },
  "nodos": [
    { "id": "N01", "costo_participacion": 2, "cubre": ["e1", "e2", "e3"] },
    ...
  ]
}
```

#### 2.8.1 Subcasos y nombre

- **Un subcaso:** si la raíz tiene `parametros.variante`, el archivo es un solo subcaso, que es la raíz misma.
- **Varios subcasos:** si no, cada clave de la raíz cuyo valor es un objeto con `parametros.variante` es un subcaso, con el nombre de esa clave (en `variante_3.json`: `aditivo` y `competencia`). Se resuelven por separado, en el orden en que aparecen en el archivo. Las demás claves de la raíz se ignoran.
- **Nombre del caso:** el campo `caso` o su sinónimo `nombre`, de la raíz; si faltan o no son un string no vacío, el nombre del archivo sin `.json`, como en la sección 2.1.

#### 2.8.2 Nombres de campos y sinónimos

- Cada campo se busca primero por su **nombre canónico** y luego por sus **sinónimos**, en el orden de las tablas. Si aparecen dos nombres del mismo campo, se usa el primero de ese orden y se agrega un aviso (sección 4.6).
- Los nombres se comparan **normalizados**: sin distinguir mayúsculas, sin tildes y con espacios y guiones tratados como `_`. Así, `Presupuesto-Ruido B` es `presupuesto_ruido_b`.
- **Ubicación:** los campos de la tabla de parámetros se buscan primero en el objeto `parametros` del subcaso y luego en la raíz del subcaso; `nodos`, `grafo`, `fallas` y `h` se buscan primero en la raíz del subcaso y luego en `parametros`.
- **Campos desconocidos:** se ignoran sin error y no se validan, para tolerar variaciones del archivo.
- Los valores de los campos siguen las reglas de tipos de `E02` (sección 2.5): reales con valor entero exacto se aceptan como enteros, los booleanos se rechazan y los números no finitos dan `E09`.

**Valor de `parametros.variante`** (se normaliza igual que los nombres):

| Variante interna | Valores aceptados |
|---|---|
| `costos` | `costos_participacion`, `costos`, `costos_de_participacion`, `variante_1` |
| `rondas` | `rondas_con_fallas`, `rondas`, `rondas_fallas`, `variante_2` |
| `vecinos_aditivo` | `grafo_aditivo`, `vecinos_aditivo`, `aditivo`, `nodos_relacionados_aditivo` |
| `vecinos_competencia` | `grafo_competencia`, `vecinos_competencia`, `competencia`, `nodos_relacionados_competencia` |

Cualquier otro valor es `E22`, con un mensaje que lista los valores aceptados.

**Parámetros del subcaso:**

| Campo canónico | Sinónimos | Tipo | Restricción | Uso |
|---|---|---|---|---|
| `numero_nodos` | `N`, `num_nodos`, `cantidad_nodos` | entero | — | Informativo y opcional: siempre `N = len(nodos)`. Si está y no coincide con `len(nodos)`, o no es un entero, se ignora con un aviso que da los dos valores; nunca es error. |
| `presupuesto_participacion_W` | `presupuesto_participacion`, `presupuesto_costos_participacion_por_ronda`, `W`, `P` | número | `≥ 0` (`E19`) | Presupuesto de participación `P` (`costos`). |
| `presupuesto_ruido_B` | `presupuesto_ruido_por_ronda_B`, `presupuesto_ruido`, `B` | entero | `≥ 0` (`E12`) | Presupuesto de ruido `B`. En `rondas` es el **total** de las `T` rondas (sección 3.5.2); si el subcaso de `rondas` lo trae con el sinónimo `presupuesto_ruido_por_ronda_B`, el valor se toma por ronda y el total es `B × T`, con un aviso que da los dos valores, igual que en el camino A. |
| `cupo_participantes_por_ronda_k` | `cupo_participantes_k`, `cupo`, `k` | entero | `1 ≤ k ≤ N` (`E12`) | Cupo por ronda (`rondas`). |
| `numero_rondas` | `rondas`, `T` | entero | `≥ 1` (`E20`) | Número de rondas `T` (`rondas`). |
| `gamma` | `γ`, `gamma_aditivo`, `gamma_competencia` | número | en `[0, 1]` (`E21`) | `γ` de `vecinos_aditivo` o `vecinos_competencia`. |
| `politica` | `politica_gasto` | string | `uniforme`, `concentrada` o `todas` (`E21`) | Política de `rondas` (sección 3.5.2). |
| `modelo_rondas` | `modelo_utilidad_rondas` | string | `por_ronda` o `acumulada` (`E21`) | Modelo de utilidad entre rondas (sección 3.5.2). |
| `f` | `funcion_f`, `utilidad_conjunta` | string | — | Texto informativo que elige la utilidad conjunta (sección 2.8.4). |

**Campos de cada nodo** (`nodos`, sinónimo `participantes`):

| Campo canónico | Sinónimos | Tipo | Restricción | Uso |
|---|---|---|---|---|
| `id` | `nodo`, `nombre` | entero o string | único, comparado como texto (`E04`) | Identificador. |
| `costo_participacion` | `costo` | número | `> 0` (`E18`) | Costo de participación (`costos`). |
| `cubre` | `cobertura`, `elementos` | lista de enteros o strings | — | Elementos que cubre el nodo (sección 2.8.4). |
| `utilidad` | `utilidades`, `u` | lista de números u objeto `tabla`/`log` | creciente y cóncava (`E07`, `E08`) | `u_i(x)` (sección 2.8.3). |
| `coeficiente_utilidad` | `coeficiente`, `c` | número | `≥ 0` (`E16`) | Si falta `utilidad`: `u_i(x) = c_i · ln(1 + x)`, como en la sección 2.7. |
| `presupuesto_total_nodo` | `presupuesto_nodo`, `tope`, `T_i` | entero | `≥ 0` (`E17`) | Tope `T_i` del nodo; `u_i` se trunca en él. |

**Aristas** (`grafo`, sinónimos `aristas` y `vecinos`): cada arista es un objeto con `u` y `v` (sinónimos `origen`/`destino` y `desde`/`hasta`) o una lista de dos `id`, `["N01", "N02"]`. El campo `peso_influencia` (sinónimo `peso`) es opcional: lo usa solo la influencia (sección 2.8.4) y en `vecinos_*` se ignora.

#### 2.8.3 Esquemas por variante

"Obligatorio" quiere decir que, si falta, el subcaso es inválido con `E23` (sección 2.8.6). Un campo con valor por defecto, si falta, toma ese valor y se agrega un aviso.

| Variante | Obligatorios | Opcionales (por defecto) | Qué se resuelve |
|---|---|---|---|
| `costos` | `presupuesto_participacion_W`; `nodos` con `id`, `costo_participacion` y `cubre` (o los datos de la influencia, sección 2.8.4) | `numero_nodos`; `f`; `presupuesto_ruido_B` y `utilidad` (o `coeficiente_utilidad`) de cada nodo; `presupuesto_total_nodo` | Selección con costos (sección 3.5.1). Si vienen `B` y la utilidad de todos los nodos, también el reparto entre los seleccionados; si no viene `B`, `reparto` es `null` y las utilidades se ignoran. Si viene `B` y a algún nodo le falta su utilidad, es `E23`. |
| `rondas` | `numero_rondas`, `cupo_participantes_por_ronda_k`, `presupuesto_ruido_B`; `nodos` con `id`, `presupuesto_total_nodo`, `utilidad` (o `coeficiente_utilidad`) y `cubre` (o los datos de la influencia) | `numero_nodos`; `f`; `fallas` (sorteo con `--q` y `--semilla`); `politica` (`--politica`); `modelo_rondas` (`--modelo-rondas`) | `T` rondas con fallas (sección 3.5.2). |
| `vecinos_aditivo` | `presupuesto_ruido_B`; `grafo`; `nodos` con `id` y `utilidad` (o `coeficiente_utilidad`) | `numero_nodos`; `gamma` (`--gamma-aditivo`); `h` (`ln(1 + x)`); `presupuesto_total_nodo` (sin tope); `cupo_participantes_k` con los datos de `f` (`cubre`, o `peso_influencia` y `coeficiente_utilidad`) | Reparto con el efecto aditivo de los vecinos entre **todos** los nodos, o entre los `k` seleccionados si el archivo trae `k` y los datos de `f` (sección 3.5.3). |
| `vecinos_competencia` | Los mismos que `vecinos_aditivo` | Los mismos, salvo `h`, que no se usa; `gamma` por defecto de `--gamma-competencia` | Reparto con competencia entre **todos** los nodos, o entre los `k` seleccionados (igual que en `vecinos_aditivo`): H1, H2 y exacto (sección 3.5.4). |

**Generalizaciones del modelo** que usa este formato (los algoritmos son los mismos de la sección 3.5):

- **Utilidad como lista:** `"utilidad": [0, 27, 49, 64]` equivale a `{"tipo": "tabla", "valores": [0, 27, 49, 64]}`. También se aceptan los objetos `tabla` y `log` de la sección 2.3. Si el nodo trae `presupuesto_total_nodo`, la utilidad se trunca en él: `u_i(x) = u_i(min(x, T_i))`, que sigue siendo creciente y cóncava (sección 2.7).
- **`h` como tabla:** en `vecinos_aditivo`, `h` puede venir como lista (`[0, 3, 5, 6]`, plana después del final, igual que una tabla de la sección 2.3), como objeto `tabla` o `log`, o faltar, y entonces `h(x) = ln(1 + x)`. Se valida que sea creciente (`E07`) y cóncava (`E08`), con los mensajes nombrando el campo `h`.
- **Selección sin reparto:** en `costos`, si no viene `B`, solo se resuelve la selección.
- **Participantes en `vecinos_*`:**
  - **Sin `k`** (como en `variante_3.json`): **participan todos los nodos**: `A = V`, `N_A(i) = N(i)` y `d_A(i)` es el grado de `i` en el grafo.
  - **Con `k` y con los datos de `f`** (`cubre`, o grafo con `peso_influencia` y nodos con `coeficiente_utilidad`, sección 2.8.4): primero se selecciona con el voraz base de la sección 3.1 (cupo `k`, `f` de la sección 2.8.4) y luego se reparte entre los seleccionados `A`, como en el camino A: `N_A(i) = N(i) ∩ A` y `d_A(i) = |N_A(i)|`. Si `k` no está en `[1, N]`, es `E12`.
  - **Con `k` pero sin datos de `f`:** el `k` se ignora con un aviso y `A = V`.
- **Fallas fijadas:** sección 2.8.5.

#### 2.8.4 Utilidad conjunta `f` (selección)

`costos` y `rondas` seleccionan nodos, así que necesitan `f`; `vecinos_*` la usa solo si trae `k` (sección 2.8.3). Se elige así:

1. Si el texto de `f` (normalizado) menciona `cobertura`, `cubre`, `union` o `cardinalidad`, o si falta `f` y los nodos traen `cubre`: **cobertura con pesos 1**.
2. Si el texto menciona `influencia`, o si falta `f`, los nodos no traen `cubre` y hay `grafo` con `peso_influencia` y nodos con `coeficiente_utilidad`: **influencia**, construida como en la sección 2.7 (con `E13`–`E16`).
3. Si el texto no se reconoce: cobertura con pesos 1, si los nodos traen `cubre` (con un aviso que cita el texto), o influencia si traen sus datos; si no traen ni lo uno ni lo otro, `E23` nombrando `cubre`.

**Cobertura con etiquetas.** Los elementos de `cubre` pueden ser enteros o strings (`"e1"`) y se comparan como texto, igual que los `id`: `1` y `"1"` son el mismo elemento. El universo es la unión de todas las etiquetas, que se numeran `0, 1, …` en el orden en que aparecen por primera vez (recorriendo `nodos` y cada `cubre` en orden), con pesos 1. Una etiqueta repetida dentro de un nodo se cuenta una vez, con un aviso. Así `f(S) = |⋃_{i∈S} cubre_i|`, la cardinalidad de la unión, que es exactamente la cobertura de la sección 2.4.

#### 2.8.5 Fallas (`rondas`)

El campo `fallas` (sinónimo `fallos`) puede ser:

- **Fijadas:** `{"modo": "fijadas", "por_ronda": [[...], [...], ...]}`. `por_ronda` (sinónimos `fallan`, `nodos_por_ronda`) es una lista con exactamente `T` listas de `id`: la lista `t` son los nodos que fallan en la ronda `t`. **Reemplaza el sorteo**: `falla[t][i]` es verdadero si y solo si `id_i` está en la lista `t`. Una lista de listas directa (`"fallas": [[...], ...]`) equivale a este modo.
- **Sorteadas:** `{"modo": "aleatorias", "q": 0.1, "semilla": 42}`. La matriz se sortea como en la sección 3.5.2. `q` y `semilla` son opcionales y, si faltan, se toman de `--q` y `--semilla`.
- **Ausente:** sorteo con `--q` y `--semilla`, con un aviso.

Valores de `modo` (normalizados): `fijadas`, `fijas`, `fijo`, `dadas`, `manual` → fijadas; `aleatorias`, `aleatorio`, `sorteo`, `sorteadas`, `probabilidad` → sorteadas. Si falta `modo`, se deduce: con `por_ronda`, fijadas; con `q`, sorteadas.

Son `E24`: `por_ronda` con longitud distinta de `T`, un `id` que no existe, un `modo` desconocido (el mensaje lista los aceptados), `q` fuera de `[0, 1]` o una `semilla` que no es entera. Un `id` repetido en la misma ronda no es error.

#### 2.8.6 Validaciones

Se reutilizan los códigos existentes, con mensajes que nombran el subcaso y el **campo exacto** (por ejemplo, `nodos[3].costo_participacion`):

| Código | En el formato de variante |
|---|---|
| `E01` | JSON ilegible o raíz que no es objeto. |
| `E02` | Tipos (reglas de la sección 2.5). |
| `E04` | `id` repetidos comparados como texto. (Un `numero_nodos` que no coincide con `len(nodos)` no es error: se ignora con un aviso, sección 2.8.2.) |
| `E07`, `E08` | `utilidad` o `h` no creciente o no cóncava (con la tolerancia de entrada de la sección 3.3). |
| `E09` | Números no finitos, o utilidad `log` que desborda. |
| `E10` | Objeto de utilidad con `tipo` desconocido. |
| `E12` | `B < 0`, `k` fuera de `[1, N]`, o `nodos` vacío (`N = 0`). |
| `E13`, `E14` | Arista con un extremo que no es `id` de un nodo, o lazo (`u = v`). Una arista repetida, en cualquier dirección, no es error: la vecindad es un conjunto y se agrega un aviso. |
| `E15`, `E16`, `E17` | Peso de influencia fuera de `[0, 1]`, coeficiente negativo, tope negativo. |
| `E18`, `E19`, `E20` | Costo `≤ 0`, presupuesto de participación negativo, rondas `< 1`. |
| `E21` | `gamma` fuera de `[0, 1]`, o `politica` o `modelo_rondas` desconocidos. |

Y tres códigos nuevos:

| Código | Condición |
|---|---|
| `E22` | El valor de `variante` no es ninguno de los de la tabla de la sección 2.8.2. El mensaje lista los aceptados. |
| `E23` | Falta un campo obligatorio del esquema de la variante (sección 2.8.3). El mensaje nombra el campo canónico, su ubicación y sus sinónimos; por ejemplo: `falta parametros.presupuesto_participacion_W (sinónimos: presupuesto_participacion, presupuesto_costos_participacion_por_ronda, W, P)`. |
| `E24` | Fallas inconsistentes (sección 2.8.5). |

- Se reportan todos los errores del subcaso, no solo el primero, y las comprobaciones que dependen de un campo inválido se omiten (sección 2.5).
- Un subcaso inválido no impide resolver los demás subcasos del mismo archivo, ni los demás archivos del lote.
- **Nunca un error interno por la forma del archivo:** cualquier valor con un tipo inesperado se reporta como `E02` o `E23` con el campo exacto. El estado `error` con código `INTERNO` (sección 4.1) queda solo para fallas ajenas a la entrada, como la falta de memoria.

#### 2.8.7 Resultados esperados de los archivos del monitor

Calculados a mano y confirmados con un cálculo independiente; sirven como prueba (sección 7):

**`variante_1.json` (`costos`, `P = W = 12`, cobertura de 12 elementos con pesos 1).**
- Voraz por razón: agrega `N01` (razón 1.5) y `N08` (1.5, empate resuelto por el orden de `nodos`), luego `N05` (0.8) y `N02` (0.667); el gasto llega a 12 y descarta el resto. `f = 12`, costo 12.
- Mejor individual: `N05`, con `f = 4`. Gana el voraz por razón (`ganador: "razon"`).
- Óptimo exacto: `f = 12` con `{N01, N02, N05, N08}`, único; razón 1.0. Los 12 elementos quedan cubiertos.
- Sin `B`: `reparto` es `null`.

**`variante_2.json` (`rondas`, `T = 3`, `k = 4`, `B = 15` total, fallas fijadas, cobertura).** Asignado por ronda: `uniforme` `[5, 5, 5]`; `concentrada` `[7, 5, 3]` (`S = 6`, `⌊15·3/6⌋ = 7`, `⌊15·2/6⌋ = 5` y la última recibe `15 − 12 = 3`). Utilidad total por política:

| Modelo | `uniforme` | `concentrada` | Ganadora |
|---|---|---|---|
| `por_ronda` | **344** | 326 | `uniforme` |
| `acumulada` | 324 | **326** | `concentrada` |

Detalle con `por_ronda` (`disponible` es lo asignado más lo que sobró de la ronda anterior):
- `uniforme`: ronda 1, disponible 5, `{N01, N02, N03, N04}` con una unidad cada uno (su tope), utilidad 30, sobra 1; ronda 2, disponible 6, `{N05, N06, N07, N08}` con `N05 = 2, N06 = 2, N07 = 1, N08 = 1`, 143; ronda 3, disponible 5, `{N10, N05, N06, N07}` con `N10 = 3, N05 = 1, N06 = 1, N07 = 0`, 171.
- `concentrada`: ronda 1, disponible 7, `{N01, N02, N03, N04}` con una unidad cada uno, 30, sobran 3; ronda 2, disponible 8, `{N05, N06, N07, N08}` con dos unidades cada uno, 178; ronda 3, disponible 3, `{N10, N05, N06, N07}` con `N10 = 3` y 0 los demás, 118.

La selección de cada ronda es la del voraz de cobertura entre los disponibles (las coberturas no se solapan). Con `acumulada` las selecciones son las mismas; `concentrada` reparte igual (30, 178 y 118), y en la ronda 3 de `uniforme` la segunda y tercera unidad libres van a `N07` (`43 − 25 = 18`) y a `N05` (`64 − 49 = 15`), porque `N06` ya bajó por su curva (`59 − 45 = 14`): 151.

**`variante_3.json`, subcaso `aditivo` (`vecinos_aditivo`, `B = 8`, `γ = 1`, `h = [0, 3, 5, 6]`, `A = V`).**
- Grados: `N01 = 2, N02 = 3, N03 = 3, N04 = 3, N05 = 4, N06 = 3, N07 = 3, N08 = 3, N09 = 3, N10 = 1`.
- Voraz: `N02 = 1, N03 = 1, N04 = 1, N05 = 2, N07 = 1, N08 = 1, N09 = 1`, los demás 0; utilidad **118**, igual a la DP.

**`variante_3.json`, subcaso `competencia` (`vecinos_competencia`, `B = 2`, `γ = 1`, `A = V`).**
- H1: la primera unidad va a `N10` (`Δ = 12` frente a 11 de `N09`); la segunda también va a `N10` (`Δ = 4`), porque la de `N09`, vecino de `N10`, sería `11 · (1 − 1/2) − (1/2) · 12 = −0.5`. `H1 = 16`, con `N10 = 2`.
- Óptimo por enumeración: **18**, con `N09 = 2`. Razón de H1: `16 / 18 ≈ 0.8889`.
- **Es un contraejemplo del voraz** (sección 3.5.4) y se reporta como tal.
- H2: un movimiento, transferir 2 unidades de `N10` a `N09`; **`H2 = 18`**, igual al óptimo.

**`control_competencia.json` (control de la guía; `vecinos_competencia`, `B = 2`, `γ = 1`, dos nodos unidos, `u_A = [0, 6, 7]`, `u_B = [0, 5, 9]`).** No es un archivo del monitor: lo escribimos con los datos de la guía.
- H1: la primera unidad va a `A` (`Δ = 6` frente a 5); la segunda también (`Δ_A = 1`, `Δ_B = 5 · (1 − 1/2) − (1/2) · 6 = −0.5`). **`H1 = 7`**, con `(2, 0)`.
- H2: transferir una sola unidad empeora (`(1, 1)` vale `6 · ½ + 5 · ½ = 5.5`), pero transferir las dos da `(0, 2)` con **`V = 9`**: por eso H2 prueba `m = 1, …, x_i`.
- Óptimo por enumeración: **9**, con `(0, 2)`. Razón de H1 `7 / 9 ≈ 0.7778`; razón de H2 1.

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

### 3.5 Variantes

Cada variante de la sección 3.4 del enunciado es un **algoritmo genérico** que recibe el modelo ya construido: los nodos con sus utilidades (truncadas en sus topes), la utilidad conjunta `f` cuando hay selección, los costos, el grafo y los parámetros. Sus datos llegan por dos caminos (sección 1):

- **(A) Formato de la docente con `--variantes`.** El caso trae costos, rondas, topes y grafo. En `costos` y `rondas` la variante hace su propia selección sobre todos los nodos; en `vecinos_*` reparte entre los `k` seleccionados por la solución base (`A` = la selección base). A un caso del formato propio solo se le aplica la solución base, y cada variante pedida se reporta con `"estado": "no_aplica"` y el motivo `"requiere el formato de la docente"`.
- **(B) Formato de variante** (sección 2.8). El archivo declara la variante y trae solo los datos de ese subproblema: en `costos` y `rondas`, `f` es la de la sección 2.8.4; en `vecinos_*` participan todos los nodos (`A = V`), salvo que el archivo traiga `k` y los datos de `f`: entonces se seleccionan `k` con el voraz base y se reparte entre ellos, como en el camino A (sección 2.8.3). `--variantes` no se aplica a estos archivos.

Las diferencias entre los dos caminos están solo en cómo se construyen los datos; las reglas de cada algoritmo, sus garantías y sus exactos son los mismos.

**Nombres.** Una sola forma, en `snake_case`, para la línea de comandos, las carpetas y `resumen.csv`: `base`, `costos`, `rondas`, `vecinos_aditivo`, `vecinos_competencia`.

**Reglas comunes:**
- Las comparaciones y los desempates son los de la sección 3.3: ganancias exactas, `>` estricto y empate por el orden de `nodos`.
- **Topes:** ningún nodo recibe más que su tope `T_i = presupuesto_total_nodo` en ninguna variante, ya sea truncando la utilidad completa o como restricción dura. `verificacion_restricciones` lo comprueba siempre.
- Toda aleatoriedad usa un `random.Random(semilla)` explícito.
- Los algoritmos no hacen E/S; la traza se pasa como parámetro opcional.
- **Exactos de referencia** (con `--verificar`): antes de ejecutar uno se estima su trabajo `ops` (cantidad de operaciones elementales) y solo se ejecuta si `ops ≤ --limite-trabajo` (por defecto `10⁷`). Si no, esa parte se omite con `{"omitida": true, "motivo": "..."}`, como en la sección 3.4.
- **Selección:** en el camino A, salvo en `costos` y `rondas`, es la de la solución base (sección 3.1). En el camino B, `vecinos_*` no seleccionan (`A = V`) salvo que traigan `k` y los datos de `f`, y entonces usan el voraz base con la `f` de la sección 2.8.4.

**Parámetros.** Los que el enunciado no fija se toman de la línea de comandos (sección 5) o del archivo, que **tiene prioridad** campo por campo: en el camino A, del objeto opcional `variantes`; en el camino B, de los campos del subcaso (sección 2.8.2).

| Campo de `variantes` | Opción | Por defecto | Restricción | Uso |
|---|---|---|---|---|
| `q` | `--q` | `0.1` | real en `[0, 1]` | Probabilidad de falla de cada nodo en cada ronda (`rondas`, fallas sorteadas). |
| `politica` | `--politica` | `todas` | `uniforme`, `concentrada` o `todas` | Política de gasto (`rondas`). Con `todas` se ejecutan las dos y se comparan. |
| `modelo_rondas` | `--modelo-rondas` | `por_ronda` | `por_ronda` o `acumulada` | Modelo de utilidad entre rondas (sección 3.5.2). |
| `fallas` | — | sorteo | objeto o lista de la sección 2.8.5 | Fallas fijadas en lugar del sorteo (`rondas`). |
| `gamma_aditivo` | `--gamma-aditivo` | `0.5` | real en `[0, 1]` | `γ` de `vecinos_aditivo`. |
| `gamma_competencia` | `--gamma-competencia` | `0.3` | real en `[0, 1]` | `γ` de `vecinos_competencia`. |
| `semilla` | `--semilla` | `42` | entero | Semilla de la matriz de fallas (`rondas`, fallas sorteadas). |

En el camino A, la función `h` de la variante 3 es `h(x) = ln(1 + x)`; en el camino B puede venir en el archivo (sección 2.8.3). Los campos de `variantes` que no están en esta tabla se ignoran.

#### 3.5.1 `costos` — selección con costos de participación

**Problema.** Cada nodo tiene un costo `costo_i = costo_participacion > 0`, y hay un presupuesto de participación `P` (`presupuesto_costos_participacion_por_ronda` en el camino A, `W` en el camino B). Se busca `A` que maximice `f(A)` con `Σ_{i∈A} costo_i ≤ P`, donde `f` es la utilidad conjunta del caso: influencia en el camino A; en el camino B, la de la sección 2.8.4 (en `variante_1.json`, cobertura por etiquetas). **El cupo `k` no se usa**, porque el enunciado pide el presupuesto "en lugar de" un cupo fijo; si el archivo trae un `k`, se ignora con un aviso.

**Algoritmo: voraz modificado** (Khuller, Moss y Naor, 1999).
1. **Voraz por razón:** `A = ∅`, `gastado = 0` y todos los nodos son candidatos. Mientras queden candidatos, se toma el de mayor `Δ(v | A) / costo_v` (exacta, `>` estricto, empate por índice) y se quita de los candidatos. Si `gastado + costo_v ≤ P`, se agrega a `A`; si no, **se descarta y se sigue**.
2. **Mejor individual:** el nodo de mayor `f({v})` con `costo_v ≤ P`, con empate por índice. Si ningún nodo cabe, no hay.
3. **Resultado:** el de mayor `f` entre los dos; si empatan, el del voraz por razón.

Si `P` no alcanza para ningún nodo, la selección queda vacía, `f = 0` y el reparto no asigna nada: todo `B` queda sin usar.

**Costo.** A lo sumo `N` iteraciones, y cada una evalúa `O(N)` ganancias de costo `τ`: `O(N² · τ)`. Con influencia en el grafo completo, `τ = O(N)` y queda `O(N³)`. El mejor individual cuesta `O(N · τ)`.

**Garantía** (`1/2(1-1/e)`). Khuller, Moss y Naor (1999) demuestran `½(1 − 1/e)` para el voraz modificado en cobertura máxima con presupuesto. La influencia es monótona y submodular pero no es una función de cobertura; para esa clase, la garantía `½(1 − 1/e)` del voraz modificado es de Krause y Guestrin (2005). La versión con enumeración parcial (Sviridenko, 2004), con garantía `1 − 1/e` y costo `O(N⁵ · τ)`, se documenta en el manual pero no se implementa.

**Reparto.** El de la Parte 1 entre los seleccionados, con el mismo `B` y los mismos topes. En el camino B es **opcional**: se hace solo si el archivo trae `B` y la utilidad de todos los nodos (sección 2.8.3); si no, `reparto` es `null`. `variante_1.json` no trae reparto.

**Exacto de referencia.** Fuerza bruta sobre los `2^N` subconjuntos, descartando los que superan `P`. Trabajo estimado `ops = 2^N · (N + m)`, donde `m` mide el costo de evaluar `f`: con influencia, el número total de entradas de las listas de adyacencia (una arista no dirigida cuenta dos veces); con cobertura, `Σ_i |cubre_i|`. Para el caso de la docente, `2¹⁵ · (15 + 210) ≈ 7.4 · 10⁶`, así que cabe; para `variante_1.json`, `2¹⁰ · (10 + 28) ≈ 3.9 · 10⁴`. Se reporta `f_optimo`, la razón y si cumple `½(1 − 1/e) ≈ 0.3161`. Los valores esperados de `variante_1.json` están en la sección 2.8.7.

#### 3.5.2 `rondas` — T rondas con fallas

**Modelo.** `T = numero_rondas`. `B` es el presupuesto de ruido **total** de las `T` rondas: en el camino A, `B = presupuesto_ruido_por_ronda_B × T` (el campo de la docente es por ronda); en el camino B, `presupuesto_ruido_B` ya es el total (sección 2.8.2). El presupuesto de cada nodo, `T_i = presupuesto_total_nodo`, también es total; lo que le queda es `R_i`, que empieza en `T_i`.
1. **Fallas.** La matriz `falla[t][i]`, con `t = 1, …, T` e `i` en el orden de `nodos`, se obtiene de una de dos formas:
   - **fijada:** si el archivo trae `fallas` (sección 2.8.5, o el campo `fallas` de `variantes` en el camino A), `falla[t][i]` es verdadero si el `id` de `i` está en la lista de la ronda `t`. No se usan `q` ni `semilla`;
   - **sorteada:** si no, antes de la primera ronda se sortea con un `random.Random(semilla)` nuevo: `falla[t][i] = rng.random() < q`, ronda por ronda y nodo por nodo. La matriz depende solo de `(semilla, q, T, N)`.

   En los dos casos la matriz se construye una sola vez, así que **todas las políticas ven las mismas fallas** (números aleatorios comunes).
2. **Asignado por ronda** `a_t` (tabla de políticas, abajo). Lo asignado suma exactamente `B`.
3. **Ronda `t`:**
   - presupuesto: `disponible_t = a_t + sobrante_{t−1}`, con `sobrante_0 = 0`. **Lo que no se gasta pasa a la ronda siguiente**;
   - candidatos: los nodos con `falla[t][i] = false` y `R_i > 0`;
   - selección: el voraz de la Parte 2 con la utilidad conjunta del caso, cuyos candidatos son solo esos, con cupo `min(k, |candidatos|)`;
   - reparto: el voraz de la Parte 1 reparte `disponible_t` entre los seleccionados, con la utilidad de ronda `w_{i,t}` del modelo elegido (abajo), truncada en `R_i`;
   - se descuenta `R_i ← R_i − x_{i,t}`, se acumula `X_i ← X_i + x_{i,t}` (con `X_i = 0` al empezar) y `sobrante_t = disponible_t − Σ_i x_{i,t}`.
4. **Utilidad total:** la suma de las utilidades de las rondas, según el modelo. Lo que sobra después de la ronda `T` se reporta como `presupuesto_sin_usar`.

**Modelos de utilidad entre rondas (`modelo_rondas`).** El enunciado no dice si la utilidad de un nodo se reinicia en cada ronda o se acumula. Se implementan los dos; el resultado declara cuál se usó.

| Modelo | Utilidad de ronda `w_{i,t}(x)` | Utilidad de la ronda `t` | Utilidad total |
|---|---|---|---|
| `por_ronda` (por defecto) | `u_i(x)` | `Σ_{i∈A_t} u_i(x_{i,t})` | `Σ_t Σ_{i∈A_t} u_i(x_{i,t})` |
| `acumulada` | `u_i(X_i + x) − u_i(X_i)`, con `X_i` lo acumulado antes de la ronda `t` | `Σ_{i∈A_t} [u_i(X_i + x_{i,t}) − u_i(X_i)]`, más `u_i(0)` de cada `i ∈ A_t` seleccionado por primera vez | `Σ_{i∈P} u_i(X_i^{final})`, con `P` los nodos seleccionados en alguna ronda |

- `por_ronda` es la Parte 1 repetida en cada ronda, como la define el enunciado.
- `acumulada`: cada nodo aporta una sola vez `u_i` de su gasto total. La utilidad desplazada `u_i(X_i + x) − u_i(X_i)` es creciente y cóncava en `x`, así que el voraz de la Parte 1 sigue siendo óptimo en cada ronda (la constante `u_i(0)` no cambia las ganancias marginales). Se trunca igual en `R_i`, de modo que `X_i ≤ T_i`. Como se permite `u_i(0) ≠ 0` (sección 2.3), `u_i(0)` se cuenta una sola vez, en la primera ronda en que `i` es seleccionado; así la suma de las rondas es exactamente la utilidad total.
- La selección de cada ronda no cambia entre modelos: depende de `f` y de los candidatos. Lo que cambia es el reparto y, por lo que deja en `R_i` y en el sobrante, las rondas siguientes.

**Políticas.** Deciden cuánto del presupuesto total se asigna a cada ronda. Si se fija una política (`--politica` o el archivo), se ejecuta solo esa. Con `todas` (el valor por defecto), se ejecutan las dos con la misma matriz de fallas y se reporta la comparación: la `ganadora` es la de mayor utilidad total, con comparación exacta; si empatan, gana `uniforme` (la primera en el orden `uniforme`, `concentrada`) y las dos se listan en `empate`.

| Política | Asignado a la ronda `t`, `a_t` (`t < T`) | Ronda `T` |
|---|---|---|
| `uniforme` | `⌊B / T⌋` | `B − Σ_{t<T} a_t` |
| `concentrada` | `⌊B · (T − t + 1) / S⌋`, con `S = T(T + 1)/2` | `B − Σ_{t<T} a_t` |

- Que la última ronda reciba el resto es una decisión nuestra sobre el redondeo: así lo asignado suma exactamente `B`. Como cada `a_t` con `t < T` es un piso de una fracción de `B` y esas fracciones suman a lo sumo `B`, el resto nunca es negativo.
- `concentrada` da más a las primeras rondas, en proporción `T, T − 1, …, 1`.
- Ningún nodo gasta más de `T_i` en el total de las rondas, porque cada ronda trunca en `R_i`, y el gasto total no pasa de `B`, porque cada ronda gasta a lo sumo su `disponible_t` y los disponibles se encadenan con el sobrante.
- Las políticas por tope de nodo de versiones anteriores (incluida `decreciente`) se eliminaron: `decreciente` es ahora una política desconocida (`E21`).

**Costo.** Lo asignado cuesta `O(T)`. Por ronda: `O(N)` para los candidatos y `O(N · k · τ)` para la selección. El reparto de la ronda `t` cuesta `O(k + x_t log k)`, donde `x_t ≤ disponible_t` son las unidades que gasta (el voraz se detiene al agotar el disponible o cuando `g ≤ 0`); como `Σ_t x_t ≤ B`, todos los repartos juntos cuestan `O(T · k + B log k)`. En total, `O(T · (N + N·k·τ) + B log k) ⊆ O(T · N·k·τ + B log N)`. El sorteo, o la lectura de las fallas fijadas, cuesta `O(T · N)` y queda absorbido. Los dos modelos tienen el mismo costo. Con `todas`, el costo se multiplica por 2.

**Garantía.** En cada ronda, la selección cumple `1 − 1/e` y el reparto es óptimo **dados su disponible y los `R_i`** (y, en `acumulada`, dado lo acumulado), en los dos modelos. La utilidad total de una política no tiene garantía frente al óptimo conjunto de las `T` rondas. No hay exacto de referencia de las `T` rondas; con `--verificar`, cada ronda se compara contra la fuerza bruta y la DP de la sección 3.4, con sus mismos límites, con presupuesto `disponible_t` y con la utilidad de ronda `w_{i,t}` truncada.

**Ejemplo.** En `variante_2.json` (`B = 15`, `T = 3`) las políticas sí se distinguen, y la ganadora cambia con el modelo (sección 2.8.7): `uniforme` en `por_ronda` y `concentrada` en `acumulada`. En el camino A, con los datos de la docente, `B = 30 × 3 = 90`. La comparación sistemática de políticas se hace con instancias generadas (experimento E6).

#### 3.5.3 `vecinos_aditivo` — nodos relacionados, caso aditivo

**Vecindad.** `N(i)` son los nodos unidos a `i` por una arista del grafo, en cualquier dirección y sin pesos; una arista repetida cuenta una vez. Solo cuentan los participantes: `A` es la selección de la solución base en el camino A; en el camino B es la selección del voraz base si el archivo trae `k` y los datos de `f`, y si no, todos los nodos (`A = V`, `k = N`). `N_A(i) = N(i) ∩ A` y `d_A(j) = |N_A(j)|`.

**Enunciado:** `utilidad_i = u_i(x_i) + γ · Σ_{j∈N_A(i)} h(x_j)`, con `h(x) = ln(1 + x)` en el camino A; en el camino B, `h` puede venir como tabla (sección 2.8.3), creciente y cóncava.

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

**Garantía** (`optimo` en el reparto). Exacto de referencia: la DP de la sección 3.4 con las `U_j`, con trabajo `ops = k · B²` (`N · B²` en el camino B con `A = V`, `10 · 8² = 640` en `variante_3.json`).

En el grafo completo de la docente, `d_A(j) = k − 1` para todos los seleccionados. En el subcaso `aditivo` de `variante_3.json`, el voraz da 118, igual a la DP (sección 2.8.7).

#### 3.5.4 `vecinos_competencia` — nodos relacionados, caso de competencia

**Enunciado:** `utilidad_i = u_i(x_i) · (1 − γ · Σ_{j∈N_A(i)} x_j / B)`. Con `γ ∈ [0, 1]` y `Σ x_j ≤ B`, el factor está en `[1 − γ, 1]` y nunca es negativo. Si `B = 0`, nadie recibe unidades y el factor vale 1.

Con `S_i = Σ_{j∈N_A(i)} x_j`, la utilidad total es

```
V(x) = Σ_{i∈A} u_i(x_i) · (1 − γ · S_i / B)
```

con la restricción dura `x_i ≤ T_i`.

**El voraz deja de ser óptimo.** `V` no es separable: el factor de `i` depende de los `x_j` de sus vecinos, así que el argumento de intercambio no aplica. Hay dos contraejemplos fijos: el control de la guía, `control_competencia.json` (H1 = 7, óptimo 9), y el subcaso `competencia` de `variante_3.json` (`B = 2`, `γ = 1`): H1 da las dos unidades a `N10` con `V = 16`, y el óptimo, `N09 = 2`, vale `18` (sección 2.8.7). En los dos, H2 llega al óptimo. Quedan como prueba en `tests/` y se reportan en el manual.

**Heurística H1: voraz de ganancia real.** En cada unidad se calcula, para cada `j ∈ A` con `x_j < T_j`, la ganancia real

```
Δ_j = V(x + e_j) − V(x) = [u_j(x_j + 1) − u_j(x_j)] · (1 − γ · S_j / B) − (γ / B) · Σ_{i∈N_A(j)} u_i(x_i)
```

La unidad se asigna al de mayor `Δ_j` (exacta, `>` estricto, empate por índice). Se para cuando ninguna ganancia es positiva (`Δ ≤ 0`), cuando todos están en su tope o al agotar `B`. Manteniendo los `S_i` y los `u_i(x_i)`, cada unidad cuesta `O(k + |E_A|)`, donde `|E_A|` es el número de aristas entre seleccionados: `O(B · (k + |E_A|))`.

**Heurística H2: H1 seguida de búsqueda local.** Parte del reparto `x` de H1. En cada iteración se evalúan todos los movimientos que respetan los topes y el presupuesto, con `L = B − Σ_j x_j` las unidades libres:
- **agregar** `m = 1, …, min(L, T_j − x_j)` unidades libres a `j`;
- **transferir** `m = 1, …, min(x_i, T_j − x_j)` unidades de `i` a `j`, con `i ≠ j`.

Se aplica el movimiento con mayor `V` si es **estrictamente mayor** que el `V` actual; si ninguno mejora, se para. Los empates se resuelven por el orden de evaluación: primero las adiciones (`j` en el orden de `A`, `m` creciente) y luego las transferencias (`i`, después `j`, en el orden de `A`, y `m` creciente); con `>` estricto queda el primero. Transferir varias unidades a la vez es necesario: en el control de la sección 2.8.7, mover una sola unidad empeora y mover las dos lleva al óptimo.

- **Costo por iteración.** Hay a lo sumo `k · L ≤ k · B` adiciones y `Σ_i x_i · (k − 1) ≤ B · (k − 1)` transferencias, y cada una se evalúa calculando `V` en `O(k + |E_A|)`: `O(k · B · (k + |E_A|))`.
- **Número de iteraciones `I`.** Cada iteración aumenta `V` estrictamente, así que ningún reparto se repite y `I` es a lo sumo el número de repartos factibles, `C(B + k, k)`. No se demuestra una cota polinomial de `I`; se reporta el `I` medido.
- **Total:** `O(B · (k + |E_A|) + I · k · B · (k + |E_A|))`.
- **Garantía:** ninguna; H2 es una heurística. Como solo acepta mejoras, `V(x_H2) ≥ V(x_H1)`. El resultado final de la variante es el de H2; el de H1 se reporta también, para medir la mejora.

**Garantía** (`heuristica` en el reparto). Exacto de referencia: enumeración de todos los repartos con `x_i ≤ T_i` y `Σ x_i ≤ B` (con `≤`, porque más unidades pueden bajar `V`). Trabajo estimado `ops = C(B + k, k) · (k + |E_A|)` (con `k = N` y `E_A = E` en el camino B cuando `A = V`); en el caso de la docente, `C(35, 5) · 25 ≈ 8.1 · 10⁶`, así que cabe; en `variante_3.json`, `C(12, 10) · (10 + 14) = 1584`. Se reporta la utilidad óptima y las razones `V(x_H1) / V(x*)` y `V(x_H2) / V(x*)`, que valen 1 si `V(x*) = 0`. En `variante_3.json`, H1 = 16, H2 = 18 y el óptimo 18; en `control_competencia.json`, H1 = 7, H2 = 9 y el óptimo 9 (sección 2.8.7).

#### 3.5.5 Validaciones de las variantes

Esta sección es la del camino A. Los archivos de variante (camino B) se validan con la sección 2.8.6, que reutiliza estos códigos y agrega `E22`–`E24`.

Se hacen solo para las variantes pedidas, y cada error invalida solo las variantes que usan ese campo:

| Código | Condición que se verifica | Variante |
|---|---|---|
| `E18` | `costo_participacion > 0` en todos los nodos. | `costos` |
| `E19` | `presupuesto_costos_participacion_por_ronda ≥ 0`. | `costos` |
| `E20` | `numero_rondas ≥ 1`. | `rondas` |
| `E21` | Los parámetros del objeto `variantes` cumplen la tabla de la sección 3.5: `q`, `gamma_aditivo` y `gamma_competencia` en `[0, 1]`, `politica` y `modelo_rondas` conocidos y `semilla` entera. Si `variantes` no es un objeto, afecta a todas. Las fallas fijadas de `variantes.fallas` se validan con `E24` (sección 2.8.6). | la que usa el parámetro |

- Los tipos de estos campos siguen las reglas de `E02` (sección 2.5): `numero_rondas` y `semilla` son enteros, los demás son números, `politica` es un string y los booleanos se rechazan. Los números no finitos dan `E09`.
- Si falta un campo que una variante necesita (por ejemplo, `numero_rondas`, o el `costo_participacion` de algún nodo), esa variante se reporta como `no_aplica`, con un motivo que nombra el campo.
- Una variante con errores tiene `"estado": "invalido"` y su lista de `errores`, igual que un caso inválido (sección 4.1).

### 3.6 [EXTRA] Presupuesto continuo (nivelación, *water-filling*)

La cota `T(N, B) = O(N + B log N)` es pseudo-polinomial porque depende del valor de `B`. Si el presupuesto es continuo, el problema `max Σ u_i(x_i)` con `Σ x_i ≤ B` y `0 ≤ x_i ≤ T_i`, con `x_i` real, es cóncavo. Por las condiciones de KKT, `u_i'(x_i) = λ` para todo `0 < x_i < T_i`.

Para utilidades `log`, `u_i(x) = a_i · ln(1 + b_i · x)` con tope `T_i` (que puede ser infinito). Despejando la condición:

```
x_i(λ) = min(T_i, max(0, a_i/λ − 1/b_i))
```

que es no creciente en `λ`.
- Si `Σ T_i ≤ B`, la solución es `x_i = T_i`.
- Si no, `λ` se busca por bisección. Con `λ ≥ max a_i · b_i`, todos los `x_i` valen 0. Se parte de `λ_alto = max a_i · b_i` y de un `λ_bajo` que se divide entre 2 hasta que `Σ x_i(λ_bajo) ≥ B`. Se biseca hasta `λ_alto − λ_bajo ≤ ε · λ_alto`, con `ε = 1e−12`, y se devuelve `x(λ_alto)`, que es factible (`Σ x_i ≤ B`).
- **Costo:** `O(N)` por evaluación y `O(log(1/ε))` iteraciones: `O(N · log(1/ε))`, sin depender del valor de `B`.
- El óptimo continuo es una cota superior del óptimo entero, porque relaja la integralidad. La comparación con la DP usa el margen de coma flotante de la sección 3.4.
- **Recortado en la entrega final** por tiempo: `src/nivelacion.py` y el experimento E8 no se implementan. La nivelación se discute solo en el manual, con la deducción de arriba, como respuesta a la pregunta de la cota pseudo-polinomial.

### 3.7 Campo `garantia`

Con `--variantes`, y en todo archivo de variante, cada `resultado.json` lleva `"garantia": {"seleccion": "...", "reparto": "..."}`, con los valores `"optimo"`, `"1-1/e"`, `"1/2(1-1/e)"` o `"heuristica"`, o `null` cuando esa parte no existe: `reparto` en `costos` sin `B` (camino B) y `seleccion` en `vecinos_*` del camino B con `A = V` (no hay selección). Si un `vecinos_*` del camino B trae `k` y selecciona, `seleccion` es `"1-1/e"`, como en la solución base. Una garantía solo se declara si se cumplen sus hipótesis; la fuente de cada una está en la sección correspondiente.

| Variante | `seleccion` | `reparto` | Hipótesis |
|---|---|---|---|
| `base` | `1-1/e` | `optimo` | `f` monótona y submodular con cupo `k` (Nemhauser, Wolsey y Fisher, 1978); utilidades crecientes y cóncavas. |
| `costos` | `1/2(1-1/e)` | `optimo` | `f` monótona y submodular con presupuesto (sección 3.5.1). |
| `rondas` | `1-1/e` | `optimo` | Por ronda, dados su disponible y los `R_i`, en los dos modelos. Además lleva `"total": "heuristica"`: la utilidad de las `T` rondas no tiene garantía. |
| `vecinos_aditivo` | `1-1/e` | `optimo` | Utilidad agrupada separable, creciente y cóncava (sección 3.5.3). |
| `vecinos_competencia` | `1-1/e` | `heuristica` | `V` no es separable; H1 y H2 son heurísticas (sección 3.5.4). |

---

## 4. Formato de salida

Por cada caso se crea `<salida>/<carpeta>/`, donde `<salida>` es el argumento `--output` y `<carpeta>` es el nombre del archivo de entrada sin `.json`, sanitizado:

- Los caracteres `< > : " / \ | ? *` y los de control se reemplazan por `_`.
- Se eliminan los espacios y puntos finales.
- Los nombres reservados de Windows (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`) llevan el prefijo `_`.
- Si el resultado queda vacío, se usa `caso`.
- Si dos carpetas coinciden sin distinguir mayúsculas, se añade `_2`, `_3`, etc. Los archivos se procesan en orden alfabético, así que el sufijo es determinista.
- **Con `--recursivo`**, `<carpeta>` es la ruta relativa del archivo dentro de `--input`, sin `.json`, con cada componente sanitizado por separado con las reglas anteriores y unidos con `/` (por ejemplo, `variantes/variante_1`). Los archivos se recorren en orden alfabético de su ruta relativa, y las colisiones se resuelven sobre la ruta completa.
- **Subcasos** (formato de variante, sección 2.8.1): si un archivo tiene un solo subcaso, sus archivos van directamente en `<salida>/<carpeta>/`; si tiene varios, cada uno va en `<salida>/<carpeta>/<subcaso>/`, con `<subcaso>` la clave del subcaso sanitizada (por ejemplo, `variante_3/aditivo/` y `variante_3/competencia/`).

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
- `parametros` agrega los de la variante: `presupuesto_participacion` (`costos`); `T`, `q`, `politica` y `semilla` (`rondas`, donde `B` es el total y, en el camino A, se agrega `B_por_ronda`); `gamma` (`vecinos_aditivo` y `vecinos_competencia`).
- **`costos`:** `seleccion` agrega `costo_total` y `ganador` (`"razon"` o `"individual"`); `verificacion_restricciones` cambia `seleccion_tiene_k_nodos` por `costo_menor_igual_presupuesto`; `verificacion_optimo.parte2` reporta `cumple_cota_mitad_1_menos_1_e`.
- **`rondas`:** `parametros` agrega `modelo_rondas` y `fallas` (`"fijadas"` o `"sorteadas"`); `q` y `semilla` valen `null` con fallas fijadas. En lugar de `seleccion` y `reparto` lleva `politicas`, una lista con un objeto por política ejecutada (una sola si se fijó, las dos en el orden `uniforme`, `concentrada` con `todas`):
  - `politica`, `asignado` (la lista `a_1, …, a_T`), `utilidad_total` (la suma de las rondas, según el modelo), `presupuesto_sin_usar` (el sobrante de la ronda `T`) y `rondas`, una lista con un objeto por ronda: `ronda`, `asignado` (`a_t`), `disponible` (`disponible_t`), `fallan` (los `id` que fallan), `candidatos`, `seleccion`, `topes` (`R_i` de los seleccionados al empezar la ronda), `reparto` (asignación, presupuesto usado y utilidad de la ronda), `sobrante` (`sobrante_t`), `acumulado` (`X_i` al terminar la ronda, solo en `acumulada`) y `presupuesto_restante` (`R_i` al terminar la ronda);
  - `verificacion_restricciones` con `gasto_ronda_menor_igual_disponible`, `gasto_total_menor_igual_B`, `gasto_total_menor_igual_tope` y `seleccion_solo_candidatos`, y con `--verificar` `verificacion_optimo` con una entrada por ronda.

  Después de `politicas` van `comparacion` (`{"uniforme": 344.0, "concentrada": 326.0}`, la utilidad total de cada política ejecutada), `ganadora` y, solo si hay empate en el máximo, `empate` (la lista de las empatadas). Con una sola política, `ganadora` es esa y no hay `empate`.
- **`vecinos_aditivo`:** `reparto` agrega `grados` (`d_A(j)` de cada seleccionado).
- **`vecinos_competencia`:** `reparto` es el de H2 (asignación, `utilidad_total`, `presupuesto_usado` y `presupuesto_sin_usar`) y agrega `h1` (asignación y `utilidad_total` de H1) y `busqueda_local` (`iteraciones` y la lista de `movimientos`, cada uno con `tipo` `"agregar"` o `"transferir"`, `de` (`null` al agregar), `a`, `m` y el `V` resultante). `verificacion_optimo.parte1` reporta `utilidad_optima`, `razon_h1` y `razon` (la de H2), en lugar de `voraz_es_optimo`. `tiempos_ms` separa `reparto` (H1) y `busqueda_local` (H2 sin H1).
- En todas, `verificacion_restricciones` incluye `asignacion_respeta_topes`.

**Variante que no aplica:** `resultado.json` contiene solo `caso`, `"estado": "no_aplica"`, `variante` y `motivo`, y no se genera `traza.json`. **Variante inválida** (sección 3.5.5): `caso`, `"estado": "invalido"`, `variante` y `errores`, sin `traza.json`.

**`traza.json` de una variante.** `costos`: cada paso del voraz por razón (las razones de los candidatos, el elegido y si se agregó o se descartó), el mejor individual y el ganador. `rondas`: por política y por ronda, las fallas, los disponibles, los topes y las trazas de selección y reparto con el formato de la sección 4.2 (en `acumulada`, las ganancias del reparto son las de la utilidad desplazada). `vecinos_aditivo`: la selección y el reparto, como en la sección 4.2. `vecinos_competencia`: la selección; por unidad, las ganancias reales `Δ_j` de los candidatos (H1), y por iteración de H2 el mejor movimiento, su `V`, y cuántos movimientos se evaluaron. `rondas` agrega, por ronda, lo asignado, el disponible y el sobrante.

**`resumen.csv`.** Con `--variantes` el encabezado es:
```
caso,variante,estado,N,k,B,universo,f_S,utilidad_total,presupuesto_usado,t_seleccion_ms,t_reparto_ms,t_total_ms,razon_seleccion,razon_reparto
```
- Hay una fila por caso y variante; `estado` puede valer `no_aplica`. En `rondas` hay una fila por política ejecutada, con `variante` = `rondas:<politica>` (por ejemplo, `rondas:uniforme`), y `f_S` y `utilidad_total` son sumas sobre las rondas.
- `razon_optimo` se reemplaza por dos columnas, que se llenan solo con `--verificar` y cuando el exacto correspondiente se ejecutó (no se omitió por tamaño, sección 3.4, ni por `--limite-trabajo`, sección 3.5):
  - `razon_seleccion`: `f(S_voraz) / f(S*)` contra la fuerza bruta, en `base`, `costos` (con el óptimo bajo el presupuesto `P`), `vecinos_aditivo` y `vecinos_competencia`.
  - `razon_reparto`: `utilidad_voraz / utilidad_optima` contra el exacto del reparto: la DP en `base` y `vecinos_aditivo`, y la enumeración (`V(x_H2) / V(x*)`, la del resultado final) en `vecinos_competencia`. En `costos` es la de la DP sobre la selección de la variante.
  - Las dos valen `1.0` si el óptimo es `0`, como en la sección 3.4.
  - En `rondas` quedan vacías: no hay exacto de las `T` rondas, y la comparación de cada ronda está en `resultado.json`. También quedan vacías en las filas `no_aplica` e `invalido`.
- El encabezado con `variante` se usa si se pasa `--variantes` **o** si el lote contiene algún archivo de variante (sección 4.6). Si no, el CSV es exactamente el de la sección 4.3, con `razon_optimo`. En un lote mixto, los casos sin variante llevan `variante` = `base`.

**Códigos de salida.** Una variante `no_aplica` no cuenta como error; una variante inválida o con error interno sí (código `1`), igual que un caso.

### 4.6 Salida del formato de variante

Cada subcaso de un archivo de variante (sección 2.8) se escribe en su carpeta (sección 4, subcasos) con su `resultado.json` y su `traza.json`. No hay solución `base` ni subcarpeta por variante: el archivo ya dice qué variante es.

**`resultado.json`.** Tiene la forma de la sección 4.5 para su variante, con estos cambios:
- Después de `estado` van `"formato": "variante"`, `"variante": "<nombre interno>"` (`costos`, `rondas`, `vecinos_aditivo` o `vecinos_competencia`) y `"subcaso": "<clave>"` (`null` si el subcaso es la raíz). `caso` es el nombre de la sección 2.8.1.
- `avisos`: lista de textos con los valores por defecto usados, los sinónimos repetidos, el `numero_nodos` que no coincide con `len(nodos)`, las aristas repetidas, el `k` ignorado (en `costos`, o en `vecinos_*` sin datos de `f`), etc. (sección 2.8). Solo aparece si hay avisos.
- `parametros` lleva todos los de la variante, con `null` en los que no existen: por ejemplo, en `variante_1.json`, `{"N": 10, "k": null, "B": null, "W": 12, "universo": 12, "f": "cobertura"}`.
- **`costos` sin `B`:** `reparto` es `null`, `garantia.reparto` es `null` y no hay `verificacion_optimo.parte1` ni `tiempos_ms.reparto`.
- **`vecinos_*`:**
  - Con `A = V`: `seleccion` es `{"nodos": [todos los id], "utilidad_conjunta": null, "nota": "A = V: participan todos los nodos"}` y `garantia.seleccion` es `null`.
  - Con `k` y datos de `f`: `seleccion` es la del voraz base (sección 4.2, con su exacto si cabe) y `garantia.seleccion` es `"1-1/e"`.
  - En los dos casos, `reparto` lleva `grados` (`d_A(j)` de los participantes).
- **Inválido:** `caso`, `"estado": "invalido"`, `"formato": "variante"`, `variante` (si se reconoció), `subcaso` y `errores`, sin `traza.json`. Un subcaso inválido no impide los demás.
- **Verificación:** en los archivos de variante los exactos de referencia se ejecutan **siempre**, sin necesidad de `--verificar`, mientras su trabajo estimado quepa en `--limite-trabajo` (si no, se reportan `omitida` con su `motivo`). Son subproblemas pequeños y la comparación contra el óptimo es parte de lo que se sustenta. Los exactos no entran en los tiempos (sección 4.4).

**`resumen.csv`.** Usa el encabezado de la sección 4.5. La columna `caso` vale `<carpeta>` o, si hay varios subcasos, `<carpeta>/<subcaso>` (por ejemplo, `variante_3/aditivo`). Las columnas que no existen en el subcaso quedan vacías (por ejemplo, `k` y `B` en `variante_1`). `razon_seleccion` y `razon_reparto` se llenan cuando el exacto correspondiente se ejecutó, con o sin `--verificar`.

### 4.7 Consola

Para los casos del formato propio y de la docente **sin** `--variantes`, la consola no cambia: `"{carpeta}: {estado}"`, los errores de los inválidos y la línea final `"{n} casos, {r} resueltos. Resultados en ..."`.

Con `--variantes` y para los archivos de variante, cada subcaso o variante imprime además un bloque legible, pensado para correrlo en vivo:

```
variante_1 [costos] ok
  Seleccion: N01, N08, N05, N02   costo 12 / W 12   f = 12.0
  Optimo (fuerza bruta): 12.0   razon 1.0000   garantia 1/2(1-1/e): cumple
variante_2 [rondas, modelo por_ronda] ok
  Politica      Utilidad total
  uniforme             344.0  <- ganadora
  concentrada          326.0
variante_3/competencia [vecinos_competencia] ok
  Reparto H1: N10 = 2   V = 16.0
  Reparto H2: N09 = 2   V = 18.0   (1 movimiento)
  Optimo (enumeracion): N09 = 2   V = 18.0   razon H1 0.8889   razon H2 1.0000   garantia heuristica
```

- Por subcaso: la selección (en orden de elección) o el reparto (solo los nodos con `x > 0`), su utilidad, el óptimo y la razón cuando el exacto se ejecutó, y la garantía. Si hay avisos, se imprime su número y se remite a `resultado.json`.
- En `rondas`, la tabla de políticas con su utilidad total y la ganadora (o el empate).
- El óptimo se imprime cuando el exacto se ejecutó: con `--verificar` en el camino A, y siempre en los archivos de variante (sección 4.6). Si se omitió por trabajo, se imprime `optimo omitido (trabajo estimado > limite)`; sin `--verificar` en el camino A, la línea del óptimo no aparece.
- La consola usa los mismos redondeos que la salida (4 decimales) y no afecta los archivos.
- **Solo ASCII**, para que se lea bien en la consola de Windows durante la sustentación: sin tildes en los textos fijos, `cumple` o `no cumple` junto a la garantía (si la razón medida respeta la cota, o `optimo` cuando el exacto coincide), y `<- ganadora` (o `<- empate`) en la tabla de políticas. Los `id` y nombres que vienen en los datos se imprimen tal como vienen; si la consola no puede representar algún carácter, se reemplaza por `?` en lugar de fallar. Los archivos (`resultado.json`, `traza.json`, `resumen.csv`) siguen en UTF-8.

---

## 5. Ejecución

```bash
# Resolver un caso o una carpeta de casos
python main.py --input casos/ --output resultados/ [--verificar] [--traza completa|resumen|ninguna] [--repeticiones 5]

# Solución base y todas las variantes aplicables
python main.py --input casos_ejemplo/ --output resultados/ --verificar --variantes todas

# Variantes sueltas y sus parámetros
python main.py --input caso.json --output r/ --variantes costos,rondas,vecinos_aditivo,vecinos_competencia \
               --q 0.1 --politica todas --modelo-rondas por_ronda --gamma-aditivo 0.5 \
               --gamma-competencia 0.3 --semilla 42 --limite-trabajo 10000000

# Archivos de variante del monitor: se detectan solos, sin --variantes
python main.py --input casos_ejemplo/variantes/ --output resultados/
python main.py --input casos_ejemplo/variantes/variante_2.json --output resultados/ --modelo-rondas acumulada

# Todo casos_ejemplo/, incluida la subcarpeta variantes/
python main.py --input casos_ejemplo/ --output resultados/ --recursivo --verificar --variantes todas

# Generar instancias sintéticas reproducibles
python generar.py --N 50 --k 10 --B 200 --universo 100 --semilla 42 --salida casos/
python generar.py --formato docente --N 30 --k 5 --B 30 --densidad 0.5 --T 4 --semilla 42 --salida casos/

# Experimentos (requiere requirements-experimentos.txt) y evidencia
python experimentos.py --salida evidencia/experimentos --semilla 2026
python reproducir_evidencia.py --salida evidencia/
```

- **Obligatorios:** `--input` y `--output`.
- **Valores por defecto:** sin `--verificar` (no se compara contra el óptimo), `--traza completa`, `--repeticiones 5`.
- `--traza resumen`: en la Parte 2 guarda solo el elegido por paso (sin las ganancias de todos los candidatos); útil para casos grandes.
- `--traza ninguna`: no se genera `traza.json`.
- `--variantes`: `todas` o una lista separada por comas de `costos`, `rondas`, `vecinos_aditivo` y `vecinos_competencia`; `base` se puede nombrar, pero siempre se ejecuta. Sin esta opción solo se ejecuta la solución base, con la salida de la primera entrega. Se aplica a los casos del formato de la docente (camino A); a los del formato propio les da `no_aplica`, y **a los archivos de variante no se aplica**: esos se resuelven solos, con o sin `--variantes`.
- **Parámetros de las variantes:** `--q`, `--politica` (`uniforme`, `concentrada` o `todas`, por defecto `todas`), `--modelo-rondas` (`por_ronda` o `acumulada`, por defecto `por_ronda`), `--gamma-aditivo`, `--gamma-competencia` y `--semilla`, con los valores por defecto y las restricciones de la sección 3.5. **Los valores del archivo tienen prioridad** sobre ellos: el objeto `variantes` en el camino A y los campos del subcaso en el camino B (sección 2.8.2). En los archivos de variante, `--gamma-aditivo` y `--gamma-competencia` solo se usan si el subcaso no trae `gamma`. Sin `--variantes` y sin archivos de variante se aceptan, pero no tienen efecto.
- `--recursivo`: si `--input` es una carpeta, recorre también sus subcarpetas (por ejemplo, `casos_ejemplo/variantes/`), con las carpetas de salida de la sección 4. Sin esta opción se mantiene la regla de la primera entrega: solo los `.json` directos de la carpeta, y las subcarpetas se ignoran.
- `--limite-trabajo`: entero `≥ 0`, por defecto `10000000`; límite de operaciones de los exactos de referencia de las variantes (sección 3.5).
- Un nombre de variante desconocido, una política o un modelo de rondas desconocidos, o un `q`, `γ` o límite fuera de rango son argumentos inválidos (código `2`).
- Código de salida: `0` si todos los casos válidos terminaron, `1` si hubo algún caso inválido o con error (igual se procesan todos), `2` si los argumentos de la línea de comandos son inválidos, si el argumento de entrada no existe o es una carpeta sin archivos `.json`, o si no se puede escribir en `--output` (con un mensaje que lo explica).

**Generador (`generar.py`):**
- **Obligatorios:** todos sus argumentos (`--N`, `--k`, `--B`, `--universo`, `--semilla`, `--salida`). Los valores deben cumplir `E03`.
- **Archivo:** crea la carpeta `--salida` si hace falta y escribe `gen_N<N>_k<k>_B<B>_U<universo>_s<semilla>.json`, con ese mismo texto en `nombre`. Los mismos argumentos producen un archivo idéntico.
- **Contenido:** pesos reales aleatorios; cada nodo cubre entre 0 y `⌊universo/2⌋` elementos, y su utilidad es tabla (con a lo sumo 50 ganancias, y que puede ser más corta que `B`) o `log`, con la misma probabilidad.
- **Código de salida:** `0` si escribe el archivo; `2` si los argumentos son inválidos o no se puede escribir en `--salida` (con un mensaje que lo explica).
- **Formato de la docente (`--formato docente`):** genera casos de la sección 2.7 para los experimentos. `--formato propio` es el valor por defecto y es el generador de arriba, sin cambios.
  - **Obligatorios:** `--N`, `--k`, `--B` (por ronda), `--semilla` y `--salida`; `--universo` no se usa y no se acepta.
  - **Opcionales, con su valor por defecto:** `--densidad 1.0` (probabilidad de cada arista; `1.0` es el grafo completo), `--T 3`, `--tope-min 18` y `--tope-max 18` (los `presupuesto_total_nodo`), `--costo-min 2` y `--costo-max 7` (los `costo_participacion`), y `--P` (por defecto `⌊k · (costo_min + costo_max) / 2⌋`). Con `--formato propio` no se aceptan.
  - **Restricciones (código 2):** `N ≥ 1`, `1 ≤ k ≤ N` (como E12), `B ≥ 0`, `0 ≤ densidad ≤ 1`, `T ≥ 1`, `0 ≤ tope_min ≤ tope_max`, `1 ≤ costo_min ≤ costo_max` y `P ≥ 0`. Así todo caso generado pasa E11–E21.
  - **Valores aleatorios** (`random.Random(semilla)`, en este orden): para cada nodo, `coeficiente_utilidad` real uniforme en `[7.5, 12.5]` redondeado a 2 decimales, `presupuesto_total_nodo` entero uniforme en `[tope_min, tope_max]` y `costo_participacion` entero uniforme en `[costo_min, costo_max]`; después, para cada par `i < j` en orden, la arista existe si un real uniforme es menor que `densidad`, y su `peso_influencia` es un múltiplo de `0.05` uniforme en `[0.20, 0.80]`. Los rangos imitan el caso de la docente (coeficientes 7.6–12.4, topes 18, costos 2–7, pesos 0.20–0.80).
  - **Identificadores:** `N01`, `N02`, … con ceros a la izquierda hasta `max(2, cifras de N)`. Cada arista se escribe una sola vez (`u < v`), así que el grafo es simétrico (sección 2.7). No se genera el objeto `variantes`: sus parámetros salen de la línea de comandos.
  - **Archivo:** `doc_N<N>_k<k>_B<B>_T<T>_d<densidad>_s<semilla>.json`, con ese texto en `nombre`; un nodo y una arista por línea. Los topes, los costos y `P` no van en el nombre: dos llamadas que solo difieren en ellos escriben el mismo archivo. Los mismos argumentos producen un archivo idéntico.

**Experimentos (`experimentos.py`, fase 14).** Mide con semillas fijas el tiempo de cada variante en al menos 5 tamaños contra su `T(n)`, la calidad de H1 y H2 y los experimentos de la solución base (E8, de la nivelación, quedó recortado con ella). Es el único script que usa `matplotlib`, declarado en `requirements-experimentos.txt`; sin `matplotlib` escribe los CSV y avisa que omite las gráficas.

- **Argumentos:** `--salida` (por defecto `evidencia/experimentos`), `--semilla` (por defecto `2026`), `--repeticiones` (por defecto `5`) y `--rapido` (tamaños reducidos y una repetición; solo para las pruebas, no para la evidencia).
- **Instancias:** salen de `generar_caso_docente` (el generador de arriba, en memoria) y se leen con el lector y el armado del camino A, como un caso real; la semilla de cada instancia se deriva de `--semilla` y del tamaño.
- **Tiempo:** como en la sección 4.4, mediana de `--repeticiones` ejecuciones con `time.perf_counter()`, sin traza, sin contar la lectura ni el armado. Cada experimento de tiempo ajusta por mínimos cuadrados `t = a + b · g(n)`, con `g` el término dominante de su `T(n)`, y reporta `a`, `b`, `R²` y la pendiente log-log de `t` contra `n` (la esperada es el grado de `g`).

| Exp. | Qué mide | Tamaños | `g(n)` |
|---|---|---|---|
| T-costos | `costos` contra `N`, grafo completo, `k = 5`, `B = 30` | `N` ∈ {20, 40, 60, 80, 120, 160} | `N³` (`O(N² · τ)` con `τ = O(N)`) |
| T-rondas | `rondas` contra `T`, `N = 30`, `k = 5`, `B = 30` por ronda, `q = 0.1`, topes `30 · T` (no limitan) | `T` ∈ {5, 10, 20, 40, 80, 160} | `T` |
| T-aditivo | `vecinos_aditivo` contra `B`, `N = 30`, `k = 10`, topes iguales a `B` | `B` ∈ {1000, 2000, 4000, 8000, 16000, 32000} | `B` (`k` fijo) |
| T-H1 | H1 contra `B`, `N = 20`, `k = 5`, grafo completo, `γ = 0.05`, topes iguales a `B` (con `γ` pequeño H1 asigna todo `B`, el peor caso de su `T(n)`; con `γ = 0.3` se detiene cerca de 120 unidades) | `B` ∈ {50, 100, 200, 400, 800, 1600} | unidades asignadas (`≤ B`) |
| T-H2 | H2 (la búsqueda local, desde la salida de H1) contra `B`, las mismas instancias de T-H1 | `B` ∈ {50, 100, 200, 400, 800, 1600} | `(I + 1) · B`, con `I` las iteraciones medidas |
| E1 | reparto base contra `B`, `k = 10` | `B` ∈ {500, 1000, 2000, 4000, 8000, 16000} | `B · log k` |
| E3 | selección por influencia contra `N`, grafo completo, `k = 5` | `N` ∈ {20, 40, 60, 80, 120, 160} | `N²` |

- **Calidad de la competencia (E7):** instancias pequeñas, `N = 8`, `k ∈ {3, 4}`, `B ∈ {4, …, 10}`, topes en `[1, B]`, densidad ∈ {0.3, 0.6, 1.0} y `γ` ∈ {0.3, 0.6, 1.0}; 30 instancias por combinación de densidad y `γ`. `A` es la selección del voraz base, como en el camino A. Solo entran las instancias cuya enumeración cabe en el límite de trabajo por defecto (`trabajo_enumeracion ≤ 10⁷`, sección 3.5). Por grupo (densidad, `γ`) y en total se reportan: instancias, en cuántas `V(H2) > V(H1)`, en cuántas H1 y H2 alcanzan el óptimo, promedio y mínimo de `H1/óptimo` y de `H2/óptimo`, y promedio y máximo de las iteraciones `I` de la búsqueda local. Si el óptimo vale 0, las razones valen 1.
- **E5 (razón contra el óptimo):** 200 instancias pequeñas de la docente (`N` ∈ {6, …, 10}, `k` ∈ {2, 3, 4}, `B = 10`, densidad ∈ {0.3, 0.6, 1.0} por turnos): `f_voraz / f_óptimo` de la selección base por influencia y de `costos`, con el mínimo y el promedio, contra sus cotas `1 − 1/e` y `½(1 − 1/e)`.
- **E6 (rondas contra `q`):** `q` ∈ {0, 0.1, 0.2, 0.3, 0.4, 0.5}, `N = 15`, `k = 5`, `T = 3`, `B = 30` por ronda y topes en `[3, 8]` (para que limiten); la utilidad total de cada política, en los dos modelos, con la misma matriz de fallas, promediada sobre 20 semillas, y en cuántas instancias gana estrictamente cada política (`ganadas`) y en cuántas empatan (`empates`, comparación exacta).
- **Archivos en `--salida`:** un CSV por experimento (`t_costos.csv`, `t_rondas.csv`, `t_aditivo.csv`, `t_h1.csv`, `t_h2.csv`, `e1_reparto.csv`, `e3_influencia.csv`, cada uno de tiempo con la columna `g_n`, el valor de `g(n)` usado en el ajuste; `e5_razon.csv`, `e6_rondas.csv`, `e7_competencia.csv` con una fila por instancia y `e7_resumen.csv` por grupo), `ajustes.csv` con el ajuste de cada experimento de tiempo, `entorno.json` y cada gráfica en dos formatos, PNG (120 dpi) y PDF vectorial con las fuentes incrustadas: una por experimento de tiempo, más `e6_rondas` y `e7_competencia`. Los tiempos dependen de la máquina; los demás valores, solo de la semilla.
- **`entorno.json`:** versión e implementación de Python, sistema, procesador, semilla, repeticiones, `rapido`, versión de `matplotlib` (o `null`), duración, y el **commit del código**: `commit` (salida de `git rev-parse HEAD`) y `codigo_modificado` (`true` si `git status --porcelain` muestra cambios fuera de `evidencia/`). Si `git` no está disponible o la carpeta no es un repositorio, los dos valen `null`; no es un error.

**Evidencia (`reproducir_evidencia.py`, fase 15).** Regenera la evidencia completa sin editar código: los casos de control, los experimentos, las tablas para el manual y un resumen. Usa solo la librería estándar (más `matplotlib`, opcional, a través de `experimentos.py`).

```bash
python reproducir_evidencia.py                      # en una carpeta temporal (la ruta se imprime)
python reproducir_evidencia.py --salida evidencia/  # la versión oficial, versionada
```

- **Argumentos:** `--salida` (por defecto una carpeta temporal nueva, fuera del repositorio), `--semilla` (por defecto `2026`), `--repeticiones` (por defecto `5`, para los experimentos) y `--rapido` (se pasa a `experimentos.py`; solo para las pruebas). `--repeticiones < 1` es un argumento inválido (código `2`).
- **Limpieza:** antes de escribir borra, dentro de `--salida`, solo lo que el propio script genera (`casos/`, `experimentos/`, `tablas_manual/`, `entorno.json` y `RESUMEN.md`), para que no queden archivos de una corrida anterior. Nada más se toca.
- **`entorno.json`:** el de `experimentos.py` (Python, sistema, procesador, `commit`, `codigo_modificado`) más la semilla, las repeticiones y la fecha de la corrida. La evidencia oficial se genera con el código ya confirmado (`codigo_modificado: false`), y se versiona en un commit aparte, posterior al del código que registra.
- **`casos/`:** cada caso de control se ejecuta con `main.py` en un proceso aparte, con el mismo comando que documenta el README, y su carpeta guarda la salida de `main.py` (resultados, trazas y `resumen.csv`) más `consola.txt` con la salida de consola. `casos/indice.csv` registra por caso el comando, el código de salida obtenido y el esperado.

| Carpeta | Entrada y opciones | Código esperado |
|---|---|---|
| `ejemplo_01` | `casos_ejemplo/ejemplo_01.json --verificar` | `0` |
| `invalido_01` | `casos_ejemplo/invalido_01.json` | `1` (inválido a propósito) |
| `docente` | `casos_ejemplo/entrada_G2_red_15_nodos.json --verificar` (salida de la primera entrega) | `0` |
| `docente_variantes` | `casos_ejemplo/entrada_G2_red_15_nodos.json --verificar --variantes todas` (camino A) | `0` |
| `monitor_por_ronda` | `casos_ejemplo/variantes/ --verificar` (los tres archivos del monitor y `control_competencia.json`, camino B) | `0` |
| `monitor_acumulada` | `casos_ejemplo/variantes/ --verificar --modelo-rondas acumulada` | `0` |

- **`experimentos/`:** `experimentos.py` con la semilla y las repeticiones dadas.
- **`tablas_manual/`:** fragmentos LaTeX (`tabular` con `booktabs`, sin entorno `table`, para incluir con `\input`), generados desde los CSV de `experimentos/` y desde las trazas de `casos/`; cada uno empieza con un comentario que nombra su fuente. Los números se escriben con punto decimal: tiempos con 4 decimales, razones con 4 y utilidades con 4.
  - `tiempos_<experimento>.tex` (los 7 experimentos de tiempo): tamaño, tiempo mediano (ms) y `g(n)`, y al pie `a`, `b`, `R²` y la pendiente log-log con su valor esperado; `ajustes.tex` reúne los 7 ajustes.
  - `e5_razon.tex`: por algoritmo (selección base y costos), instancias, media y mínimo de la razón, la cota y en cuántas se cumple.
  - `e6_rondas.tex`: por `q`, la utilidad media de cada política y, en los dos modelos, las instancias en que gana estrictamente la uniforme, la concentrada o empatan (columna `U/C/E`).
  - `e7_global.tex` (la fila total) y `e7_grupos.tex` (una fila por densidad y `γ`), con las columnas de E7.
  - Trazas (corrección R5): `traza_docente_seleccion.tex` y `traza_docente_reparto.tex` (paso, elegido o unidad, ganancia y acumulado); `traza_variante_1.tex` (paso, elegido, razón, costo, agregado, gastado, `f` acumulada); `traza_variante_2_<modelo>.tex` (por política y ronda: asignado, disponible, nodos que fallan, seleccionados, unidades repartidas, utilidad de la ronda y sobrante); `traza_variante_3_aditivo.tex` (unidad, nodo, ganancia, `x` nuevo, acumulado); `traza_variante_3_competencia.tex` y `traza_control_competencia.tex` (el reparto de H1 por unidad y los movimientos de la búsqueda local con su `V`).
- **`RESUMEN.md`:** el entorno (commit incluido), la tabla de casos de control (comando, código y valores clave leídos de cada `resultado.json`), los números clave de cada experimento (ajustes, E5, E6 y E7 global) y la ruta de cada gráfica (PNG y PDF) y de cada tabla.
- **Código de salida:** `0` si todo se generó y cada caso de control dio su código esperado; `1` si algún caso dio otro código (igual se escribe todo y `RESUMEN.md` lo marca); `2` si los argumentos son inválidos o no se puede escribir en `--salida`.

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
├── experimentos.py           # validación experimental (E1–E7)
├── reproducir_evidencia.py   # regenera evidencia/
├── src/
│   ├── modelo.py             # clases Caso, Nodo, Utilidad (tabla, log con tope, UtilidadAgrupada)
│   ├── conjunta.py           # utilidad conjunta intercambiable: cobertura e influencia
│   ├── lector.py             # lectura JSON → modelo, detecta el formato (variante, docente, propio)
│   ├── formato_variante.py   # camino B: sinónimos, subcasos, esquemas y E22–E24
│   ├── validacion.py         # E01–E10 (propio), E11–E17 (docente) y E18–E21 (variantes)
│   ├── seleccion.py          # Parte 2: voraz submodular (+ traza opcional)
│   ├── reparto.py            # Parte 1: voraz con heapq (+ traza opcional)
│   ├── exactos.py            # fuerza bruta Parte 2 y DP Parte 1 (verificación)
│   ├── costos.py             # variante costos: voraz modificado y exacto limitado
│   ├── rondas.py             # variante rondas: presupuesto total con arrastre, fallas, políticas y modelos
│   ├── vecinos.py            # variantes vecinos_aditivo y vecinos_competencia (H1, H2 y exacto)
│   ├── variantes.py          # camino A: parámetros de las variantes y su ejecución por caso
│   ├── salida.py             # escritura de resultado.json, traza.json, resumen.csv y consola
│   └── salida_variantes.py   # resultado, consola y filas de resumen.csv de cada variante (secciones 4.5–4.7)
├── casos_ejemplo/
│   ├── ejemplo_01.json       # el caso de la sección 2.6
│   ├── invalido_01.json      # utilidad no cóncava, para mostrar validación
│   ├── entrada_G2_red_15_nodos.json  # caso de la docente (sección 2.7)
│   └── variantes/            # archivos del monitor (sección 2.8), sin modificar, y el control de la guía
│       ├── variante_1.json   # costos
│       ├── variante_2.json   # rondas con fallas fijadas
│       ├── variante_3.json   # vecinos: subcasos aditivo y competencia
│       └── control_competencia.json  # control de la guía: H1 = 7, H2 = 9 = óptimo
├── evidencia/                # versionada: entorno.json, RESUMEN.md, casos/, experimentos/, tablas_manual/
└── tests/
    ├── test_validacion.py
    ├── test_conjunta.py
    ├── test_formato_docente.py
    ├── test_seleccion.py
    ├── test_reparto.py
    ├── test_contra_exactos.py
    ├── test_cli.py
    ├── test_generar.py
    ├── test_experimentos.py
    ├── test_reproducir_evidencia.py
    ├── test_bordes.py
    ├── test_costos.py
    ├── test_rondas.py
    ├── test_vecinos.py
    ├── test_variantes_cli.py
    ├── test_formato_variante.py
    └── test_referencias_monitor.py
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
11. **`rondas`:** la misma semilla da la misma matriz de fallas y la misma salida; todas las políticas usan la misma matriz; lo asignado suma exactamente `B` (incluidos `B < T` y `B = 0`) y coincide con las fórmulas de la sección 3.5.2; lo no gastado pasa a la ronda siguiente; cada ronda gasta a lo sumo su disponible, el total a lo sumo `B` y cada nodo a lo sumo `T_i`; un nodo con `R_i = 0` no es candidato ni ocupa un cupo; en el camino A, `B = presupuesto_ruido_por_ronda_B × T`; `decreciente` da `E21`; `E20` tiene un caso que lo dispara.
12. **`vecinos_aditivo`:** el voraz con `UtilidadAgrupada` coincide con la DP y respeta los topes.
13. **`vecinos_competencia`:** los dos contraejemplos fijos (`control_competencia.json` y `variante_3.json`) muestran que el voraz no es óptimo y que H2 llega al óptimo; H1 y H2 respetan los topes y el presupuesto; en instancias aleatorias pequeñas `V(x_H1) ≤ V(x_H2) ≤ V(x*)`; su brecha contra el exacto se mide.
14. **Variantes en la línea de comandos:** `--variantes todas` sobre `casos_ejemplo/` corre sin errores; el formato propio reporta `no_aplica`; sin `--variantes` la salida es la de la primera entrega; `E21` y los argumentos inválidos se detectan.
15. ~~**[EXTRA] Nivelación**~~: recortada con su implementación (sección 3.6).
16. **Formato de variante:** los tres archivos del monitor se detectan solos y no se confunden con los otros formatos; los archivos de la primera entrega y el de la docente se siguen detectando como antes; los sinónimos de la sección 2.8.2 (incluidos mayúsculas, tildes y guiones) dan el mismo resultado que los nombres canónicos; los campos desconocidos se ignoran; un `numero_nodos` distinto de `len(nodos)` da un aviso y no un error; cada error `E22`–`E24` tiene un caso que lo dispara, y el mensaje de `E23` nombra el campo y sus sinónimos; versiones alteradas de los tres archivos (un campo renombrado por un sinónimo, un campo quitado, un tipo cambiado, un subcaso inválido junto a uno válido) nunca terminan en `INTERNO`. Un subcaso `vecinos_*` con `k` y `cubre` selecciona primero con el voraz base (cupo `k`) y reparte solo entre los seleccionados, con los grados `d_A` restringidos a ellos, igual que el camino A con la misma selección; el mismo subcaso sin `k` reparte entre todos (`A = V`), y con `k` pero sin datos de `f` ignora el `k` con un aviso.
17. **Valores de referencia:** los tres archivos del monitor producen exactamente los resultados de la sección 2.8.7: la secuencia del voraz por razón, `f`, el ganador y el óptimo de `variante_1`; las utilidades totales y la ganadora de cada política de `variante_2` en los dos modelos de rondas, con el detalle por ronda; los grados, el reparto y la utilidad 118 de `aditivo` (igual a la DP); H1 = 16, H2 = 18 y el óptimo 18 en `competencia`; H1 = 7, H2 = 9 y el óptimo 9 en `control_competencia.json`. Si una prueba de referencia no coincide, no se ajusta: se investiga cuál de los dos está mal.
18. **Línea de comandos nueva:** `--recursivo` recorre `casos_ejemplo/variantes/` con las carpetas de la sección 4 y sin él la subcarpeta se ignora; con `--politica todas` se ejecutan las dos políticas sobre la misma matriz de fallas y se reporta la ganadora, y con una política fija solo esa; `--modelo-rondas` cambia la utilidad como en la sección 3.5.2; los valores del archivo tienen prioridad sobre la CLI; el formato propio y el de la docente **sin** `--variantes` producen archivos idénticos a los de antes de la entrega final (excepto tiempos) y la misma consola.
19. **Generador y experimentos:** `generar.py --formato docente` produce casos que pasan E11–E21 con todas las variantes, respetan los rangos de la sección 5 y son idénticos con los mismos argumentos; sus argumentos inválidos dan código `2`; sin `--formato` el generador produce los mismos archivos de antes. `experimentos.py --rapido` corre sin `matplotlib` y escribe los CSV con sus columnas; en E7, `V(H1) ≤ V(H2) ≤ V(x*)` en todas las instancias; con `matplotlib`, cada gráfica sale en PNG y en PDF; `entorno.json` tiene `commit` y `codigo_modificado`.
20. **Evidencia:** `reproducir_evidencia.py --rapido` en una carpeta temporal da código `0`; cada caso de control da su código esperado; existen todas las tablas de la sección 5, cada una con su comentario de fuente y un `tabular` cerrado; `RESUMEN.md` nombra cada gráfica y cada tabla, y todas esas rutas existen; una segunda corrida borra los archivos que dejó la primera y que ya no genera.

---

## 8. Limitaciones conocidas (para el manual)

- La verificación contra el óptimo solo es posible en casos pequeños (`C(N, k) ≤ 10⁶`, `k·B² ≤ 10⁷`).
- `T(N, B) = O(N + B log N)` es pseudo-polinomial: depende del valor de `B`, no de su tamaño en bits.
- Hay dos utilidades conjuntas: cobertura ponderada e influencia. Otra función submodular requiere una nueva estrategia en `src/conjunta.py`, sin tocar el voraz ni la fuerza bruta.
- Con influencia, el voraz cuesta `O(N² · k)` en un grafo completo; la DP de verificación no cambia.
- El grafo de la docente se lee con un **modelo mixto**: un par escrito una vez es simétrico y un par escrito en las dos direcciones es dirigido. Si la docente quisiera un grafo totalmente dirigido escribiendo cada arista una sola vez, este programa la estaría simetrizando. Conviene confirmar con ella cómo escribe las aristas su generador.
- Las variantes se aplican al formato de la docente (camino A) y a los archivos de variante (camino B); el formato propio no trae costos, rondas, topes ni grafo.
- **Modelo de utilidad entre rondas:** el enunciado no dice si la utilidad de un nodo se reinicia en cada ronda. Se implementan `por_ronda` (por defecto, la lectura literal) y `acumulada`; con los datos del monitor la política ganadora cambia (`uniforme` contra `concentrada`, sección 2.8.7), así que la conclusión sobre políticas depende del modelo.
- **Elección de `f` en el formato de variante:** se deduce del texto del campo `f` por palabras clave (sección 2.8.4). Un texto que no las contenga cae en cobertura si hay `cubre`, con un aviso; una descripción con otro sentido (por ejemplo, cobertura ponderada con otros pesos) no se interpretaría.
- El lector del formato de variante es tolerante solo con los sinónimos de la sección 2.8.2: un nombre de campo que no esté en sus tablas se ignora como desconocido, y si era obligatorio se reporta `E23` nombrando el canónico y sus sinónimos.
- `costos`: la garantía implementada es `½(1 − 1/e)`; la de `1 − 1/e` exige enumeración parcial, de costo `O(N⁵ · τ)`, que no se implementa.
- `rondas`: cada ronda tiene su garantía dados su disponible y los `R_i`, pero la utilidad de las `T` rondas no tiene garantía frente al óptimo conjunto. Que la última ronda reciba el resto del redondeo es una decisión nuestra (sección 3.5.2).
- `vecinos_competencia`: H1 y H2 son heurísticas sin garantía; H2 puede quedar en un óptimo local, y no se demuestra una cota polinomial de su número de iteraciones (sección 3.5.4). El exacto de referencia solo cabe en instancias pequeñas.
- Los exactos de referencia de las variantes se limitan por trabajo estimado (`--limite-trabajo`); en casos grandes se omiten.
- La tolerancia de entrada de `E07` y `E08` acepta tablas levemente no cóncavas; para ellas no se afirma la optimalidad del reparto (sección 3.3).
