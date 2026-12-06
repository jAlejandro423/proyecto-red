# Proyecto Red

**Grupo 2 · Análisis y Diseño de Algoritmos (ADAG) 2026-B · Universidad de Caldas**

**Autor:** Juan Alejandro Betancourth · Código 40960 · Docente: Luz Enith Guerrero Mendieta

Reparto de presupuesto y selección de participantes en una red de nodos. Cada caso se resuelve en este orden:

1. **Parte 2, selección:** elige `k` de `N` nodos maximizando una utilidad conjunta monótona y submodular: cobertura ponderada (formato propio) o influencia en un grafo (formato de la docente). El problema es NP-difícil; se usa un voraz con garantía `≥ (1 − 1/e)` del óptimo. Complejidad: `O(N·k·τ)`, donde `τ` es el costo de calcular la ganancia de un nodo.
2. **Parte 1, reparto:** reparte el presupuesto entero `B` entre los nodos seleccionados, con utilidades cóncavas y crecientes. Se usa un voraz por ganancia marginal con montículo, que da el óptimo salvo la tolerancia descrita en la sección 3.4 de la especificación. Complejidad: `O(N + B log N)`, pseudo-polinomial, donde `N` es la cantidad de nodos que reciben el reparto.

En la entrega final se agregan las tres variantes de la sección 3.4 del enunciado, que se piden con `--variantes` sobre un caso de la docente (camino A) o llegan como archivos de variante del monitor (camino B):

| Variante | Qué resuelve | Algoritmo | Garantía |
|---|---|---|---|
| `costos` | Selección con costo de participación y presupuesto `P` | Voraz por razón ganancia/costo, comparado con el mejor nodo individual | `≥ ½(1 − 1/e)` del óptimo |
| `rondas` | `T` rondas con fallas aleatorias (probabilidad `q`), en los modelos `por_ronda` y `acumulada` | Selección y reparto por ronda con las políticas `uniforme` y `concentrada` | La de cada ronda |
| `vecinos_aditivo` | Nodos relacionados que se ayudan (`γ ≥ 0`) | Reparto voraz sobre la utilidad aditiva (sigue siendo cóncava) | Óptimo |
| `vecinos_competencia` | Nodos relacionados que compiten | H1 (voraz) y H2 (búsqueda local desde H1) | Heurística, comparada contra la enumeración |

La fuente de verdad de formatos y reglas es [ESPECIFICACION.md](ESPECIFICACION.md).

## Requisitos

- Python 3.10 o superior.
- El núcleo usa solo la librería estándar. `pytest` solo hace falta para las pruebas.
- `matplotlib` solo hace falta para las gráficas de `experimentos.py` (`requirements-experimentos.txt`); sin él, los experimentos escriben los CSV y avisan.
- Probado en Windows con Python 3.12.6 y pytest 9.2.0. El núcleo solo usa la librería estándar, así que debería funcionar igual en Linux y macOS con Python 3.10 o superior.

## Instalación

La versión entregada es la etiqueta `entrega-final` de la rama `main`. Para obtener exactamente esa versión: `git checkout entrega-final` después de clonar. La primera entrega sigue en la etiqueta `entrega-1`.

```bash
git clone https://github.com/jAlejandro423/proyecto-red.git
cd proyecto-red
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Para los experimentos con gráficas, además:

```bash
python -m pip install -r requirements-experimentos.txt
```

**En Windows:** usa `py -m venv .venv` si `python` no funciona, y activa el entorno con `.venv\Scripts\activate`. Con el entorno activo, `python` ya funciona en todos los comandos de este documento.

**En Linux o Mac:** usa `python3 -m venv .venv` si `python` no existe.

## Uso rápido

Desde la carpeta del repositorio:

```bash
python main.py --input casos_ejemplo/ --output resultados/ --verificar
```

Para tus propios casos, cambia `--input` por tu archivo o carpeta. La verificación contra el óptimo se omite sola en los casos grandes e indica el motivo en `resultado.json`.

Este comando termina con código `1` a propósito: `casos_ejemplo/invalido_01.json` es inválido para mostrar que un caso inválido no detiene el lote (ver [Salida esperada](#salida-esperada)).

## Casos de control

Cada caso de control se corre con un solo comando, desde la carpeta del repositorio y sin editar código. Son los mismos comandos que ejecuta [`reproducir_evidencia.py`](#evidencia), y su salida queda versionada en `evidencia/casos/<carpeta>/` (con `consola.txt`).

| Carpeta en `evidencia/casos/` | Comando | Código | Valores clave |
|---|---|---|---|
| `ejemplo_01` | `python main.py --input casos_ejemplo/ejemplo_01.json --output resultados/ejemplo_01 --verificar` | `0` | `S = {0, 2}`, `f = 6`, utilidad `16.5917` |
| `invalido_01` | `python main.py --input casos_ejemplo/invalido_01.json --output resultados/invalido_01` | `1` | `E08`, inválido a propósito |
| `docente` | `python main.py --input casos_ejemplo/entrada_G2_red_15_nodos.json --output resultados/docente --verificar` | `0` | `f = 145.5795`, utilidad `88.564` (salida de la primera entrega) |
| `docente_variantes` | `python main.py --input casos_ejemplo/entrada_G2_red_15_nodos.json --output resultados/docente_variantes --verificar --variantes todas` | `0` | Camino A, la base y las cuatro variantes |
| `monitor_por_ronda` | `python main.py --input casos_ejemplo/variantes/ --output resultados/monitor --verificar` | `0` | Camino B, los cuatro archivos de la carpeta |
| `monitor_acumulada` | `python main.py --input casos_ejemplo/variantes/ --output resultados/monitor_acumulada --verificar --modelo-rondas acumulada` | `0` | `variante_2` en el modelo acumulada |

**Cada archivo del monitor por separado** (camino B: el archivo dice su variante, así que no lleva `--variantes`; los exactos de referencia se ejecutan siempre):

```bash
python main.py --input casos_ejemplo/variantes/variante_1.json --output resultados/v1
python main.py --input casos_ejemplo/variantes/variante_2.json --output resultados/v2
python main.py --input casos_ejemplo/variantes/variante_2.json --output resultados/v2_acumulada --modelo-rondas acumulada
python main.py --input casos_ejemplo/variantes/variante_3.json --output resultados/v3
python main.py --input casos_ejemplo/variantes/control_competencia.json --output resultados/control
```

| Archivo | Resultado esperado |
|---|---|
| `variante_1.json` (`costos`) | Selección `N01, N08, N05, N02`, costo `12 / W 12`, `f = 12` = óptimo |
| `variante_2.json` (`rondas`) | `por_ronda`: uniforme `344` (ganadora), concentrada `326`. `acumulada`: uniforme `324`, concentrada `326` (ganadora) |
| `variante_3.json` (`vecinos`) | `aditivo`: utilidad `118` = óptimo de la DP. `competencia`: H1 `V = 16`, H2 `V = 18` = óptimo (1 movimiento) |
| `control_competencia.json` | H1 `V = 7`, H2 `V = 9` = óptimo: la búsqueda local corrige a H1 |

Consola de `python main.py --input casos_ejemplo/variantes/ --output resultados/monitor --verificar` (la última línea muestra la ruta de salida):

```text
control_competencia: ok
control_competencia [vecinos_competencia] ok
  Participan todos los nodos (A = V)
  Reparto H1: A = 2   V = 7.0
  Reparto H2: B = 2   V = 9.0   (1 movimiento)
  Optimo (enumeracion): B = 2   V = 9.0   razon H1 0.7778   razon H2 1.0000   garantia heuristica
variante_1: ok
variante_1 [costos] ok
  Seleccion: N01, N08, N05, N02   costo 12 / W 12   f = 12.0
  Optimo (fuerza bruta): 12.0   razon 1.0000   garantia 1/2(1-1/e): cumple
variante_2: ok
variante_2 [rondas, modelo por_ronda] ok
  Politica      Utilidad total
  uniforme             344.0  <- ganadora
  concentrada          326.0
  Rondas de uniforme: seleccion 1-1/e cumple en 3/3, reparto optimo en 3/3
  Rondas de concentrada: seleccion 1-1/e cumple en 3/3, reparto optimo en 3/3
  2 avisos: ver resultado.json
variante_3: ok
variante_3/aditivo [vecinos_aditivo] ok
  Participan todos los nodos (A = V)
  Reparto: N02 = 1, N03 = 1, N04 = 1, N05 = 2, N07 = 1, N08 = 1, N09 = 1   utilidad = 118.0
  Optimo (DP): 118.0   garantia optimo: cumple
variante_3/competencia [vecinos_competencia] ok
  Participan todos los nodos (A = V)
  Reparto H1: N10 = 2   V = 16.0
  Reparto H2: N09 = 2   V = 18.0   (1 movimiento)
  Optimo (enumeracion): N09 = 2   V = 18.0   razon H1 0.8889   razon H2 1.0000   garantia heuristica
5 casos, 5 resueltos. Resultados en resultados\monitor
```

Los dos avisos de `variante_2` son valores por defecto que se usaron; el detalle está en su `resultado.json`.

**Todo `casos_ejemplo/` de una vez**, incluida la subcarpeta `variantes/`:

```bash
python main.py --input casos_ejemplo/ --output resultados/todo --recursivo --verificar --variantes todas
```

**Termina con código `1`, y es lo esperado:** `invalido_01.json` es inválido a propósito (`E08`). Los demás se resuelven y la consola cierra con `8 casos, 7 resueltos`. En `ejemplo_01` (formato propio) las variantes salen `no_aplica`, porque el formato propio no trae los datos que necesitan; `no_aplica` no cuenta como error.

## Opciones de `main.py`

| Opción | Obligatoria | Por defecto | Descripción |
|---|---|---|---|
| `--input RUTA` | Sí | — | Archivo `.json` o carpeta con casos. En una carpeta se leen solo los `.json` directos; las subcarpetas se ignoran. |
| `--output CARPETA` | Sí | — | Carpeta de resultados; se crea si no existe. |
| `--verificar` | No | Desactivada | Compara contra los algoritmos exactos: fuerza bruta en la Parte 2 si `C(N, k) ≤ 10⁶` y programación dinámica en la Parte 1 si `k·B² ≤ 10⁷`. |
| `--traza {completa,resumen,ninguna}` | No | `completa` | `resumen` guarda en la Parte 2 solo el elegido por paso; `ninguna` no genera `traza.json`. |
| `--repeticiones R` | No | `5` | Veces que se mide cada caso, entero positivo. Se reporta la mediana. |
| `--variantes LISTA` | No | Solo la base | `todas` o una lista separada por comas de `costos`, `rondas`, `vecinos_aditivo` y `vecinos_competencia`. Se aplica a los casos de la docente (camino A); a los del formato propio les da `no_aplica`. Los archivos de variante no la necesitan. |
| `--q Q` | No | `0.1` | Probabilidad de falla por nodo y ronda (`rondas`), en `[0, 1]`. |
| `--politica {uniforme,concentrada,todas}` | No | `todas` | Política de `rondas`. Con `todas` se comparan y se reporta la ganadora. |
| `--modelo-rondas {por_ronda,acumulada}` | No | `por_ronda` | Modelo de utilidad de `rondas`. |
| `--gamma-aditivo G` | No | `0.5` | `γ` de `vecinos_aditivo`, en `[0, 1]`. |
| `--gamma-competencia G` | No | `0.3` | `γ` de `vecinos_competencia`, en `[0, 1]`. |
| `--semilla S` | No | `42` | Semilla de las fallas sorteadas de `rondas`. |
| `--limite-trabajo L` | No | `10000000` | Límite de operaciones de los exactos de referencia de las variantes. Si se supera, el exacto se omite y se dice por qué. |
| `--recursivo` | No | Desactivada | Recorre también las subcarpetas de `--input` (por ejemplo, `casos_ejemplo/variantes/`). |

Los valores del archivo tienen prioridad sobre las opciones: el objeto `variantes` en un caso de la docente y los campos del subcaso en un archivo de variante. El detalle está en la [sección 5 de la especificación](ESPECIFICACION.md#5-ejecución).

## Formato de entrada

Cada caso es un archivo JSON en UTF-8. El programa acepta tres formatos y **detecta solo cuál es**: si `parametros.variante` existe, es el [formato de variante](#formato-de-variante); si no, y la raíz trae `parametros` o `grafo`, es el [formato de la docente](#formato-de-la-docente); si no, el formato propio. Una misma carpeta puede mezclar casos de los tres.

### Formato propio

Este es `casos_ejemplo/ejemplo_01.json`:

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

| Campo | Tipo | Obligatorio | Restricción | Significado |
|---|---|---|---|---|
| `nombre` | string | No | — | Nombre del caso; si falta, se usa el del archivo. |
| `N` | entero | Sí | `N ≥ 1` | Número de nodos candidatos. |
| `k` | entero | Sí | `1 ≤ k < N` | Nodos a seleccionar. |
| `B` | entero | Sí | `B ≥ 0` | Presupuesto total. |
| `universo` | entero | Sí | `≥ 0` | Tamaño `\|U\|`; los elementos son `0, …, \|U\|−1`. |
| `pesos_universo` | lista de números | No | Longitud `\|U\|`, valores `≥ 0` | Peso de cada elemento; si falta, todos valen 1. |
| `nodos` | lista de objetos | Sí | Longitud `N` | Nodos candidatos. |
| `nodos[].id` | entero o string | Sí | Único al compararlo como texto | Identificador del nodo. |
| `nodos[].cubre` | lista de enteros | Sí | En `[0, \|U\|)`, sin repetidos | Elementos que aporta el nodo (Parte 2). |
| `nodos[].utilidad` | objeto | Sí | Creciente y cóncava | Función `u(x)` del nodo (Parte 1). |

La utilidad tiene una de estas dos formas:

- **Tabla:** `{ "tipo": "tabla", "valores": [u(0), u(1), ..., u(L)] }`. Si `L < B`, para `x > L` se asume `u(x) = u(L)`.
- **Logarítmica:** `{ "tipo": "log", "a": 6.0, "b": 1.0 }`, es decir, `u(x) = a · ln(1 + b·x)`, con `a ≥ 0` y `b > 0`.

### Formato de la docente

Es el formato de los casos de prueba de la docente. Este es un extracto de `casos_ejemplo/entrada_G2_red_15_nodos.json` (15 nodos, grafo completo de 105 aristas):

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

| Campo | Tipo | Obligatorio | Restricción | Uso |
|---|---|---|---|---|
| `nombre` | string | No | — | Nombre del caso; si falta, se usa el del archivo. |
| `parametros.numero_nodos` | entero | Sí | `≥ 1` | `N`. |
| `parametros.cupo_participantes_por_ronda_k` | entero | Sí | `1 ≤ k ≤ N` | `k` (aquí sí se permite `k = N`). |
| `parametros.presupuesto_ruido_por_ronda_B` | entero | Sí | `≥ 0` | `B`. |
| `grafo` | lista de objetos | Sí | Puede ser vacía | Aristas de influencia. |
| `grafo[].u`, `grafo[].v` | entero o string | Sí | `id` existentes, sin lazos ni el mismo par `(u, v)` repetido | `u` influye sobre `v`. |
| `grafo[].peso_influencia` | número | Sí | En `[0, 1]` | `p_uv`; también `p_vu` si el par viene en una sola dirección. |
| `nodos` | lista de objetos | Sí | Longitud `N` | Nodos candidatos. |
| `nodos[].id` | entero o string | Sí | Único al compararlo como texto | Identificador. |
| `nodos[].coeficiente_utilidad` | número | Sí | `≥ 0` | `c_i`. |
| `nodos[].presupuesto_total_nodo` | entero | Sí | `≥ 0` | Tope `T_i` de unidades útiles del nodo. |
| `numero_rondas`, `presupuesto_costos_participacion_por_ronda`, `costo_participacion` | entero | No | — | Los usan las variantes `rondas` y `costos` con `--variantes`; la solución base no los usa. |
| `variantes` | objeto | No | — | Parámetros de las variantes (`q`, `politica`, `modelo_rondas`, `gamma_aditivo`, `gamma_competencia`, `semilla`, `fallas`); tienen prioridad sobre las opciones de la línea de comandos. |

Cómo se interpreta:

- **Reparto (Parte 1):** cada nodo usa `u_i(x) = c_i · ln(1 + min(x, T_i))`, la utilidad logarítmica con `b = 1` truncada en su tope. Ningún nodo recibe más de `T_i` unidades; si todos los topes se llenan, sobra presupuesto.
- **Aristas:** un par escrito en una sola dirección es no dirigido (`p_uv = p_vu`). Si vienen `(u, v)` y `(v, u)`, cada dirección conserva su peso (influencia dirigida). Repetir la misma dirección es `E14`.
- **Selección (Parte 2):** la utilidad conjunta es la influencia `f(A) = Σ_v c_v · [1 − Π_{u∈A} (1 − p_uv)]`, con `p_vv = 1` y `p = 0` sin arista. Es monótona y submodular, así que el voraz conserva la garantía `≥ (1 − 1/e)`. Cada ganancia cuesta `O(N)`, y la selección queda en `O(N²·k)`.
- **Campos no usados:** se copian a `resultado.json` bajo `campos_no_usados`, con la nota `"variantes, entregas posteriores"`.

El detalle completo está en la [sección 2.7 de la especificación](ESPECIFICACION.md#27-formato-de-la-docente).

### Formato de variante

Es el formato de los archivos del monitor (`casos_ejemplo/variantes/`). Cada archivo describe una sola variante en `parametros.variante` (`costos`, `rondas` o `vecinos`, con sus sinónimos) y se resuelve solo, sin `--variantes`. Un archivo puede traer varios subcasos (por ejemplo, `aditivo` y `competencia` en `variante_3.json`), y cada uno se resuelve y se reporta por separado.

El lector es tolerante: acepta sinónimos de los campos, ignora los desconocidos, usa valores por defecto donde la especificación lo permite y los reporta como `avisos` en `resultado.json`. Si falta un campo obligatorio, el error `E23` nombra el campo exacto, dónde va y sus sinónimos. Los esquemas, los sinónimos y los resultados esperados de los archivos del monitor están en la [sección 2.8 de la especificación](ESPECIFICACION.md#28-formato-de-variante-archivos-del-monitor).

### Códigos de error

Un caso inválido no se ejecuta: se reportan todos sus errores y el lote sigue con el siguiente caso.

| Código | Qué indica |
|---|---|
| `E01` | JSON ilegible o que no está en UTF-8, raíz que no es un objeto, o falta un campo obligatorio (formato propio). |
| `E02` | Tipo incorrecto en un campo. Por ejemplo, `10.5` o `true` donde va un entero (`10.0` sí se acepta). |
| `E03` | No se cumple `N ≥ 1`, `1 ≤ k < N`, `B ≥ 0` o `universo ≥ 0`. |
| `E04` | `nodos` no tiene `N` elementos, o hay `id` repetidos (`1` y `"1"` cuentan como repetidos). |
| `E05` | Un valor de `cubre` está fuera de `[0, \|U\|)` o se repite dentro del nodo. |
| `E06` | `pesos_universo` no tiene longitud `\|U\|` o tiene valores negativos. |
| `E07` | La utilidad no es creciente. |
| `E08` | La utilidad no es cóncava. |
| `E09` | Utilidad `log` con `a < 0` o `b ≤ 0`, algún número no finito (`NaN`, `Infinity`), o una utilidad que desborda al evaluarla. |
| `E10` | Tipo de utilidad desconocido: no es `tabla` ni `log`. |
| `E11` | Formato de la docente: falta un campo obligatorio. |
| `E12` | Formato de la docente: no se cumple `numero_nodos ≥ 1`, `1 ≤ k ≤ N` o `B ≥ 0`. |
| `E13` | Formato de la docente: un extremo de arista no es el `id` de ningún nodo. |
| `E14` | Formato de la docente: lazo (`u = v`) o la misma arista `(u, v)` repetida en la misma dirección (`(u, v)` y `(v, u)` juntas sí se aceptan). |
| `E15` | Formato de la docente: `peso_influencia` fuera de `[0, 1]`. |
| `E16` | Formato de la docente: `coeficiente_utilidad` negativo. |
| `E17` | Formato de la docente: `presupuesto_total_nodo` negativo. |
| `E18` | Variante `costos`: `costo_participacion ≤ 0` en algún nodo. |
| `E19` | Variante `costos`: presupuesto de participación negativo. |
| `E20` | Variante `rondas`: `numero_rondas < 1`. |
| `E21` | Variantes: `q` o `γ` fuera de `[0, 1]`, `politica` o `modelo_rondas` desconocidos, o `semilla` que no es entera. |
| `E22` | Formato de variante: el valor de `variante` no es ninguno de los aceptados (el mensaje los lista). |
| `E23` | Formato de variante: falta un campo obligatorio (el mensaje nombra el campo, su ubicación y sus sinónimos). |
| `E24` | Fallas fijadas inconsistentes en `rondas`. |
| `INTERNO` | Error inesperado al procesar un caso válido, como falta de memoria o un valor que desborda. No es de validación: el caso queda con estado `error`. |

En el formato de la docente, `E02` (tipos), `E04` (cantidad de nodos o `id` repetidos) y `E09` (números no finitos o desborde) significan lo mismo que en el propio.

Las reglas completas de tipos y validación están en la [sección 2 de la especificación](ESPECIFICACION.md#2-formato-de-entrada).

## Salidas

Por cada caso se crea `<output>/<carpeta>/`, y en `<output>/` queda el resumen del lote:

| Archivo | Contenido |
|---|---|
| `resultado.json` | Parámetros, nodos seleccionados, utilidad conjunta, reparto, verificación de restricciones, verificación contra el óptimo (`null` sin `--verificar`) y tiempos en milisegundos. En los casos de la docente agrega `"formato": "docente"`, la restricción `asignacion_respeta_topes` y `campos_no_usados`; `universo` vale `null`. |
| `traza.json` | Paso a paso de ambos algoritmos: ganancias y nodo elegido en la selección; candidatos y destino de cada unidad en el reparto. |
| `resumen.csv` | Una fila por caso: `caso,estado,N,k,B,universo,f_S,utilidad_total,presupuesto_usado,t_seleccion_ms,t_reparto_ms,t_total_ms,razon_optimo`. Los valores no disponibles quedan vacíos. |

**Estados de un caso:**

| Estado | Significado | `resultado.json` | `traza.json` |
|---|---|---|---|
| `ok` | Se resolvió. | Completo | Sí, salvo con `--traza ninguna` |
| `invalido` | No pasó la validación. | `caso`, `estado` y `errores` | No |
| `error` | Falló de forma inesperada (`INTERNO`). | `caso`, `estado` y `errores` | No |

**Nombre de la carpeta de cada caso:** es el nombre del archivo de entrada sin `.json`, con estos ajustes para que sea válido en cualquier sistema:

- Los caracteres `< > : " / \ | ? *` y los de control se reemplazan por `_`.
- Se eliminan los espacios y puntos finales.
- Los nombres reservados de Windows (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`) llevan el prefijo `_`.
- Si el nombre queda vacío, se usa `caso`.
- Si dos carpetas coinciden sin distinguir mayúsculas, se añade `_2`, `_3`, etc., en orden alfabético de los archivos.

**Con variantes.** Con `--variantes`, cada caso tiene una subcarpeta por variante (`<output>/<carpeta>/<variante>/`, con su `resultado.json` y su `traza.json`); `base` se genera siempre. Un archivo de variante escribe un `resultado.json` por subcaso, sin solución `base`. En los dos casos `resumen.csv` agrega la columna `variante` y separa `razon_optimo` en `razon_seleccion` y `razon_reparto`; en `rondas` hay una fila por política (`rondas:uniforme`, `rondas:concentrada`). La consola imprime además un bloque legible por variante, solo en ASCII, como el de [Casos de control](#casos-de-control). Una variante que no aplica a un caso queda con estado `no_aplica` y no cuenta como error. Los campos de cada variante están en las [secciones 4.5 y 4.6 de la especificación](ESPECIFICACION.md#45-salida-con---variantes).

## Salida esperada

El comando de [Uso rápido](#uso-rápido) muestra esto en consola:

```text
ejemplo_01: ok
entrada_G2_red_15_nodos: ok
invalido_01: invalido
  E08: nodos[1].utilidad no es cóncava: g(1) = 3.0 > g(0) = 1.0 (2 en total)
3 casos, 2 resueltos. Resultados en resultados
```

Y `resultados/resumen.csv` queda así (los tiempos varían):

```text
caso,estado,N,k,B,universo,f_S,utilidad_total,presupuesto_usado,t_seleccion_ms,t_reparto_ms,t_total_ms,razon_optimo
ejemplo_01,ok,4,2,5,6,6.0,16.5917,5,0.0181,0.0206,0.0387,1.0
entrada_G2_red_15_nodos,ok,15,5,30,,145.5795,88.564,30,0.1752,0.0976,0.2781,0.9978
invalido_01,invalido,3,2,4,4,,,,,,,
```

Termina con **código de salida 1, y eso es lo esperado:** `invalido_01` está en la carpeta a propósito para mostrar que un caso inválido se rechaza sin detener el lote.

### Caso propio

Extracto de `resultados/ejemplo_01/resultado.json`:

```json
{
  "caso": "ejemplo_01",
  "estado": "ok",
  "seleccion": {
    "nodos": [
      0,
      2
    ],
    "utilidad_conjunta": 6.0
  },
  "reparto": {
    "asignacion": {
      "0": 3,
      "2": 2
    },
    "utilidad_total": 16.5917,
    "presupuesto_usado": 5,
    "presupuesto_sin_usar": 0
  },
  "verificacion_optimo": {
    "parte2": {
      "f_optimo": 6.0,
      "razon": 1.0,
      "cumple_cota_1_menos_1_e": true
    },
    "parte1": {
      "utilidad_optima": 16.5917,
      "voraz_es_optimo": true
    }
  },
  "tiempos_ms": {
    "seleccion": 0.0165,
    "reparto": 0.0211,
    "total": 0.0376,
    "repeticiones": 5,
    "estadistico": "mediana"
  }
}
```

Es decir: selecciona `{0, 2}` con `f = 6`, reparte `x0 = 3` y `x2 = 2`, obtiene una utilidad de `16.5917` y la razón contra el óptimo es `1.0`. **Los tiempos dependen de la máquina;** todo lo demás debe coincidir.

### Caso de la docente

Extracto de `resultados/entrada_G2_red_15_nodos/resultado.json` (se omiten 13 de los 15 costos):

```json
{
  "caso": "entrada_G2_red_15_nodos",
  "estado": "ok",
  "formato": "docente",
  "parametros": { "N": 15, "k": 5, "B": 30, "universo": null },
  "seleccion": {
    "nodos": ["N11", "N14", "N09", "N15", "N13"],
    "utilidad_conjunta": 145.5795
  },
  "reparto": {
    "asignacion": { "N11": 5, "N14": 7, "N09": 7, "N15": 6, "N13": 5 },
    "utilidad_total": 88.564,
    "presupuesto_usado": 30,
    "presupuesto_sin_usar": 0
  },
  "verificacion_restricciones": {
    "seleccion_tiene_k_nodos": true,
    "seleccion_sin_repetidos": true,
    "suma_asignacion_menor_igual_B": true,
    "asignacion_solo_a_seleccionados": true,
    "asignaciones_no_negativas": true,
    "asignacion_respeta_topes": true
  },
  "verificacion_optimo": {
    "parte2": { "f_optimo": 145.9072, "razon": 0.9978, "cumple_cota_1_menos_1_e": true },
    "parte1": { "utilidad_optima": 88.564, "voraz_es_optimo": true }
  },
  "campos_no_usados": {
    "nota": "variantes, entregas posteriores",
    "numero_rondas": 3,
    "presupuesto_costos_participacion_por_ronda": 24,
    "costo_participacion": { "N01": 3, "N02": 5, "...": "..." }
  },
  "tiempos_ms": { "seleccion": 0.1759, "reparto": 0.0997, "total": 0.2779, "repeticiones": 5, "estadistico": "mediana" }
}
```

Es decir: el voraz elige `N11, N14, N09, N15, N13` con `f ≈ 145.5795`; el óptimo por fuerza bruta (`{N09, N11, N12, N13, N15}`) vale `145.9072`, así que la razón es `0.9978`, por encima de `1 − 1/e ≈ 0.632`. El reparto da `N11 = 5, N14 = 7, N09 = 7, N15 = 6, N13 = 5`, con utilidad `88.564`, igual a la de la programación dinámica. En `traza.json`, el primer paso de la selección lista las ganancias de los 15 nodos (la mayor es la de `N11`, `103.49`) y el reparto tiene 30 registros, uno por unidad.

### Caso inválido

`resultados/invalido_01/resultado.json` contiene un único error, `E08`, porque las ganancias del nodo 1 aumentan en lugar de disminuir:

```json
{
  "caso": "invalido_01",
  "estado": "invalido",
  "errores": [
    {
      "codigo": "E08",
      "detalle": "nodos[1].utilidad no es cóncava: g(1) = 3.0 > g(0) = 1.0 (2 en total)"
    }
  ]
}
```

## Códigos de salida

### `main.py`

| Código | Significado |
|---|---|
| `0` | Todos los casos se resolvieron. |
| `1` | Hubo algún caso inválido o con error; igual se procesaron todos. |
| `2` | Argumentos de la línea de comandos inválidos; `--input` no existe o es una carpeta sin archivos `.json`; o no se puede escribir en `--output`. Se muestra un mensaje que lo explica. |

### `generar.py`

| Código | Significado |
|---|---|
| `0` | Escribió el archivo. |
| `2` | Argumentos inválidos o no se puede escribir en `--salida`. Se muestra un mensaje que lo explica. |

### `experimentos.py` y `reproducir_evidencia.py`

| Código | Significado |
|---|---|
| `0` | Todo se generó (en `reproducir_evidencia.py`, además, cada caso de control dio su código esperado). |
| `1` | Solo `reproducir_evidencia.py`: algún caso de control dio otro código. Igual se escribe todo y `RESUMEN.md` lo marca. |
| `2` | Argumentos inválidos (por ejemplo, `--repeticiones 0`) o no se puede escribir en `--salida`. |

## Generador de instancias

`generar.py` crea casos sintéticos válidos. Todos sus argumentos son obligatorios, y los mismos argumentos producen siempre el mismo archivo:

```bash
python generar.py --N 50 --k 10 --B 200 --universo 100 --semilla 42 --salida casos/
python main.py --input casos/ --output resultados/gen/ --verificar
```

Salida real en Windows (en Linux y Mac, las rutas se muestran con `/`):

```text
Caso escrito en casos\gen_N50_k10_B200_U100_s42.json
gen_N50_k10_B200_U100_s42: ok
1 casos, 1 resueltos. Resultados en resultados\gen
```

El caso se resuelve con `f = 244.9889` y utilidad `713.196`, usando las 200 unidades. También muestra la omisión por tamaño: la Parte 2 no se compara contra el óptimo porque `C(50, 10)` es demasiado grande, y `resultado.json` lo indica así:

```json
"verificacion_optimo": {
  "parte2": {
    "omitida": true,
    "motivo": "C(N, k) supera 10^6 subconjuntos"
  },
  "parte1": {
    "utilidad_optima": 713.196,
    "voraz_es_optimo": true
  }
}
```

**Formato de la docente.** Con `--formato docente`, el generador escribe casos como el de la docente, con todos los campos de las variantes:

```bash
python generar.py --formato docente --N 30 --k 5 --B 30 --densidad 0.5 --T 4 --semilla 42 --salida casos/
python main.py --input casos/doc_N30_k5_B30_T4_d0.5_s42.json --output resultados/gen_doc/ --variantes todas
```

Sus opciones (`--densidad`, `--T`, `--tope-min`, `--tope-max`, `--costo-min`, `--costo-max`, `--P`) y los rangos de los valores aleatorios están en la [sección 5 de la especificación](ESPECIFICACION.md#5-ejecución).

## Experimentos

`experimentos.py` mide, con semillas fijas, el tiempo de cada variante en al menos 5 tamaños contra su `T(n)` y la calidad de los algoritmos contra el óptimo. Necesita `requirements-experimentos.txt` para las gráficas:

```bash
python experimentos.py --salida resultados/experimentos --semilla 2026
```

| Experimento | Qué mide | `g(n)` del ajuste |
|---|---|---|
| T-costos | `costos` contra `N` | `N³` |
| T-rondas | `rondas` contra `T` | `T` |
| T-aditivo | `vecinos_aditivo` contra `B` | `B` |
| T-H1, T-H2 | H1 y H2 de `vecinos_competencia` contra `B` | unidades asignadas; `(I + 1)·B` |
| E1, E3 | Reparto base contra `B`; selección por influencia contra `N` | `B·log k`; `N²` |
| E5 | Razón contra el óptimo de la selección base y de `costos` (200 instancias) | — |
| E6 | Utilidad de cada política de `rondas` contra `q`, en los dos modelos | — |
| E7 | H1 y H2 contra la enumeración en instancias pequeñas (270 instancias) | — |

Cada experimento de tiempo ajusta `t = a + b·g(n)` y reporta `R²` y la pendiente log-log. Escribe un CSV por experimento, `ajustes.csv`, `entorno.json` (con el commit del código) y cada gráfica en PNG y en PDF vectorial. Tarda unos segundos. `--rapido` reduce los tamaños y es solo para las pruebas.

## Evidencia

`reproducir_evidencia.py` regenera toda la evidencia sin editar código: corre los [casos de control](#casos-de-control), los experimentos, las tablas LaTeX para el manual y un resumen.

```bash
python reproducir_evidencia.py --salida evidencia/
```

Sin `--salida` escribe en una carpeta temporal e imprime su ruta. Antes de escribir borra solo lo que el propio script genera. La evidencia versionada en `evidencia/` se generó así, con el código ya confirmado:

| Ruta | Contenido |
|---|---|
| `evidencia/RESUMEN.md` | Los números clave de cada caso y experimento, y la ruta de cada gráfica y tabla. **Empieza por aquí.** |
| `evidencia/entorno.json` | Python, sistema, semilla, fecha y el commit del código que generó la evidencia. |
| `evidencia/casos/` | Un caso de control por carpeta: `resultado.json`, `traza.json`, `resumen.csv` y `consola.txt`; `indice.csv` tiene el comando y el código de cada uno. |
| `evidencia/experimentos/` | Los CSV y las gráficas (PNG y PDF). |
| `evidencia/tablas_manual/` | Tablas `booktabs` para `\input` en el manual: tiempos por experimento, ajustes, E5, E6, E7 y las trazas del caso de la docente y de los archivos del monitor. |

Los tiempos dependen de la máquina; los demás valores, solo de la semilla.

## Pruebas

Con el entorno activo, desde la carpeta del repositorio:

```bash
python -m pytest
```

También funciona `pytest` a secas. Hay **1096 pruebas** en esta versión y tardan alrededor de un minuto. `tests/test_experimentos.py` y `tests/test_reproducir_evidencia.py` corren los scripts en modo `--rapido`; sin `matplotlib`, la prueba de las gráficas se omite.
