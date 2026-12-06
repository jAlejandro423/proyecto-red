# Resumen de la evidencia

Generado por `reproducir_evidencia.py`. Las cifras salen de los CSV de `experimentos/` y de los `resultado.json` de `casos/`.

## Entorno

- Commit del código: `2c95c6c68c335dff5e53032efe4ae2ccf94a4ef8` (cambios sin confirmar fuera de `evidencia/`: False)
- Python 3.12.6 (CPython), Windows-11-10.0.26200-SP0
- Semilla 2026, 5 repeticiones, matplotlib 3.11.2
- Fecha de la corrida: 2026-12-06

## Casos de control

Cada caso se ejecutó con el comando indicado (desde la raíz del repositorio). `casos/indice.csv` tiene lo mismo en CSV.

### `casos/ejemplo_01`: caso de la sección 2.6 (formato propio)

```
python main.py --input casos_ejemplo/ejemplo_01.json --output evidencia/casos/ejemplo_01 --verificar
```

Código de salida 0 (esperado 0).

- `ejemplo_01`: S = {0, 2}, f = 6, utilidad = 16.5917; f* = 6, reparto óptimo: sí

### `casos/invalido_01`: inválido a propósito (E08)

```
python main.py --input casos_ejemplo/invalido_01.json --output evidencia/casos/invalido_01
```

Código de salida 1 (esperado 1).

- `invalido_01`: invalido: E08

### `casos/docente`: caso de la docente, salida de la primera entrega

```
python main.py --input casos_ejemplo/entrada_G2_red_15_nodos.json --output evidencia/casos/docente --verificar
```

Código de salida 0 (esperado 0).

- `entrada_G2_red_15_nodos`: S = {N11, N14, N09, N15, N13}, f = 145.5795, utilidad = 88.5640; f* = 145.9072, reparto óptimo: sí

### `casos/docente_variantes`: caso de la docente con todas las variantes (camino A)

```
python main.py --input casos_ejemplo/entrada_G2_red_15_nodos.json --output evidencia/casos/docente_variantes --verificar --variantes todas
```

Código de salida 0 (esperado 0).

- `entrada_G2_red_15_nodos/base`: S = {N11, N14, N09, N15, N13}, f = 145.5795, utilidad = 88.5640; f* = 145.9072, reparto óptimo: sí
- `entrada_G2_red_15_nodos/costos`: S = {N05, N09, N14, N11, N15, N01}, f = 145.9911, costo = 21 / 24, utilidad = 95.9552; f* = 146.2714
- `entrada_G2_red_15_nodos/rondas`: modelo por_ronda: uniforme 272.0606, concentrada 263.9273; ganadora uniforme
- `entrada_G2_red_15_nodos/vecinos_aditivo`: x = {N11 = 5, N14 = 7, N09 = 7, N15 = 6, N13 = 5}, utilidad = 107.9406; óptimo 107.9406
- `entrada_G2_red_15_nodos/vecinos_competencia`: H1 {N11 = 4, N14 = 7, N09 = 7, N15 = 7, N13 = 5} V = 67.4397; H2 {N11 = 4, N14 = 7, N09 = 7, N15 = 7, N13 = 5} V = 67.4397 (0 iteraciones); óptimo 67.4397, H1/óptimo 1

### `casos/monitor_por_ronda`: archivos del monitor y control de competencia (camino B)

```
python main.py --input casos_ejemplo/variantes/ --output evidencia/casos/monitor_por_ronda --verificar
```

Código de salida 0 (esperado 0).

- `control_competencia`: H1 {A = 2} V = 7; H2 {B = 2} V = 9 (1 iteración); óptimo 9, H1/óptimo 0.7778
- `variante_1`: S = {N01, N08, N05, N02}, f = 12, costo = 12 / 12; f* = 12
- `variante_2`: modelo por_ronda: uniforme 344, concentrada 326; ganadora uniforme
- `variante_3/aditivo`: x = {N02 = 1, N03 = 1, N04 = 1, N05 = 2, N07 = 1, N08 = 1, N09 = 1}, utilidad = 118; óptimo 118
- `variante_3/competencia`: H1 {N10 = 2} V = 16; H2 {N09 = 2} V = 18 (1 iteración); óptimo 18, H1/óptimo 0.8889

### `casos/monitor_acumulada`: lo mismo, rondas en el modelo acumulada

```
python main.py --input casos_ejemplo/variantes/ --output evidencia/casos/monitor_acumulada --verificar --modelo-rondas acumulada
```

Código de salida 0 (esperado 0).

- `control_competencia`: H1 {A = 2} V = 7; H2 {B = 2} V = 9 (1 iteración); óptimo 9, H1/óptimo 0.7778
- `variante_1`: S = {N01, N08, N05, N02}, f = 12, costo = 12 / 12; f* = 12
- `variante_2`: modelo acumulada: uniforme 324, concentrada 326; ganadora concentrada
- `variante_3/aditivo`: x = {N02 = 1, N03 = 1, N04 = 1, N05 = 2, N07 = 1, N08 = 1, N09 = 1}, utilidad = 118; óptimo 118
- `variante_3/competencia`: H1 {N10 = 2} V = 16; H2 {N09 = 2} V = 18 (1 iteración); óptimo 18, H1/óptimo 0.8889

## Experimentos

### Tiempo contra tamaño (ajuste t = a + b·g(n))

| Experimento | n | g(n) | tamaños | R² | pendiente log-log | esperada | gráfica | tabla |
|---|---|---|---|---|---|---|---|---|
| t_costos | N | N^3 | 6 | 0.9839 | 2.93 | 3 | `experimentos/t_costos.png`, `.pdf` | `tablas_manual/tiempos_t_costos.tex` |
| t_rondas | T | T | 6 | 1.0000 | 1.00 | 1 | `experimentos/t_rondas.png`, `.pdf` | `tablas_manual/tiempos_t_rondas.tex` |
| t_aditivo | B | B | 6 | 1.0000 | 0.91 | 1 | `experimentos/t_aditivo.png`, `.pdf` | `tablas_manual/tiempos_t_aditivo.tex` |
| t_h1 | B | unidades asignadas | 6 | 1.0000 | 0.99 | 1 | `experimentos/t_h1.png`, `.pdf` | `tablas_manual/tiempos_t_h1.tex` |
| t_h2 | B | (I+1)*B | 6 | 1.0000 | 1.01 | 1 | `experimentos/t_h2.png`, `.pdf` | `tablas_manual/tiempos_t_h2.tex` |
| e1_reparto | B | B*log(k) | 6 | 1.0000 | 1.00 | 1 | `experimentos/e1_reparto.png`, `.pdf` | `tablas_manual/tiempos_e1_reparto.tex` |
| e3_influencia | N | N^2 | 6 | 0.9938 | 1.99 | 2 | `experimentos/e3_influencia.png`, `.pdf` | `tablas_manual/tiempos_e3_influencia.tex` |

Todos los ajustes: `tablas_manual/ajustes.tex`.

### E5: razón contra el óptimo

| Algoritmo | instancias | media | mínimo | cota | cumplen |
|---|---|---|---|---|---|
| selección base | 200 | 0.9935 | 0.9415 | 0.6321 | 200/200 |
| costos | 200 | 0.9867 | 0.8337 | 0.3161 | 200/200 |

Tabla: `tablas_manual/e5_razon.tex`.

### E6: rondas contra q

| modelo | q | uniforme (media) | concentrada (media) | gana la uniforme | gana la concentrada | empates |
|---|---|---|---|---|---|---|
| por_ronda | 0.0 | 271.34 | 273.97 | 0/20 | 3/20 | 17/20 |
| por_ronda | 0.1 | 264.48 | 265.35 | 1/20 | 3/20 | 16/20 |
| por_ronda | 0.2 | 256.63 | 257.53 | 2/20 | 3/20 | 15/20 |
| por_ronda | 0.3 | 251.18 | 248.78 | 6/20 | 0/20 | 14/20 |
| por_ronda | 0.4 | 240.02 | 239.71 | 3/20 | 1/20 | 16/20 |
| por_ronda | 0.5 | 213.43 | 212.81 | 1/20 | 0/20 | 19/20 |
| acumulada | 0.0 | 269.57 | 273.97 | 0/20 | 3/20 | 17/20 |
| acumulada | 0.1 | 262.46 | 265.35 | 0/20 | 3/20 | 17/20 |
| acumulada | 0.2 | 254.53 | 257.53 | 1/20 | 3/20 | 16/20 |
| acumulada | 0.3 | 248.48 | 248.78 | 3/20 | 2/20 | 15/20 |
| acumulada | 0.4 | 237.62 | 239.71 | 1/20 | 2/20 | 17/20 |
| acumulada | 0.5 | 212.81 | 212.81 | 0/20 | 0/20 | 20/20 |

Gráfica: `experimentos/e6_rondas.png`, `.pdf`. Tabla: `tablas_manual/e6_rondas.tex`.

### E7: calidad de la competencia (H1 y H2 contra el óptimo por enumeración)

- Instancias: 270 (0 excluidas por el límite de trabajo).
- H2 mejora a H1 en 42; alcanzan el óptimo H1 en 218 y H2 en 255.
- H1/óptimo: media 0.9882, mínimo 0.7623.
- H2/óptimo: media 0.9972, mínimo 0.8959.
- Iteraciones de la búsqueda local: media 0.24, máximo 4.

| densidad | γ | instancias | H2 > H1 | H1/ópt. mín. | H2/ópt. mín. |
|---|---|---|---|---|---|
| 0.3 | 0.3 | 30 | 0 | 1 | 1 |
| 0.3 | 0.6 | 30 | 3 | 0.9181 | 1 |
| 0.3 | 1.0 | 30 | 0 | 1 | 1 |
| 0.6 | 0.3 | 30 | 1 | 0.9986 | 1 |
| 0.6 | 0.6 | 30 | 7 | 0.9330 | 1 |
| 0.6 | 1.0 | 30 | 6 | 0.8191 | 0.9718 |
| 1.0 | 0.3 | 30 | 0 | 1 | 1 |
| 1.0 | 0.6 | 30 | 11 | 0.9520 | 1 |
| 1.0 | 1.0 | 30 | 14 | 0.7623 | 0.8959 |

Gráfica: `experimentos/e7_competencia.png`, `.pdf`. Tablas: `tablas_manual/e7_global.tex`, `tablas_manual/e7_grupos.tex`.

## Archivos

### Gráficas

- `experimentos/e1_reparto.pdf`
- `experimentos/e1_reparto.png`
- `experimentos/e3_influencia.pdf`
- `experimentos/e3_influencia.png`
- `experimentos/e6_rondas.pdf`
- `experimentos/e6_rondas.png`
- `experimentos/e7_competencia.pdf`
- `experimentos/e7_competencia.png`
- `experimentos/t_aditivo.pdf`
- `experimentos/t_aditivo.png`
- `experimentos/t_costos.pdf`
- `experimentos/t_costos.png`
- `experimentos/t_h1.pdf`
- `experimentos/t_h1.png`
- `experimentos/t_h2.pdf`
- `experimentos/t_h2.png`
- `experimentos/t_rondas.pdf`
- `experimentos/t_rondas.png`

### Tablas LaTeX (`booktabs`, para `\input`)

- `tablas_manual/tiempos_t_costos.tex`
- `tablas_manual/tiempos_t_rondas.tex`
- `tablas_manual/tiempos_t_aditivo.tex`
- `tablas_manual/tiempos_t_h1.tex`
- `tablas_manual/tiempos_t_h2.tex`
- `tablas_manual/tiempos_e1_reparto.tex`
- `tablas_manual/tiempos_e3_influencia.tex`
- `tablas_manual/ajustes.tex`
- `tablas_manual/e5_razon.tex`
- `tablas_manual/e6_rondas.tex`
- `tablas_manual/e7_global.tex`
- `tablas_manual/e7_grupos.tex`
- `tablas_manual/traza_docente_seleccion.tex`
- `tablas_manual/traza_docente_reparto.tex`
- `tablas_manual/traza_variante_1.tex`
- `tablas_manual/traza_variante_2_por_ronda.tex`
- `tablas_manual/traza_variante_2_acumulada.tex`
- `tablas_manual/traza_variante_3_aditivo.tex`
- `tablas_manual/traza_variante_3_competencia.tex`
- `tablas_manual/traza_control_competencia.tex`

### Datos

- `experimentos/ajustes.csv`
- `experimentos/e1_reparto.csv`
- `experimentos/e3_influencia.csv`
- `experimentos/e5_razon.csv`
- `experimentos/e6_rondas.csv`
- `experimentos/e7_competencia.csv`
- `experimentos/e7_resumen.csv`
- `experimentos/t_aditivo.csv`
- `experimentos/t_costos.csv`
- `experimentos/t_h1.csv`
- `experimentos/t_h2.csv`
- `experimentos/t_rondas.csv`
- `casos/indice.csv`
