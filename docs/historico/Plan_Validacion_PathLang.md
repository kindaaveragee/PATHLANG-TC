> Documento histórico del Hito 2. La versión vigente está en docs/Informe_Hito3_PathLang.md

# Plan de Validación — PathLang (Hito 2)
**Compilador de PathLang · Teoría de Compiladores 2026-2 · UPC**
Versión 2.1 · 10 noviembre 2026

---

## 1. Alcance

Este plan cubre las **tres primeras fases del compilador** implementadas en el Hito 2:

| Fase | Módulo fuente | Responsabilidad |
|---|---|---|
| **Análisis Léxico** | `PathLang.g4` (reglas de tokens) + generado en `gen/` | Tokenización del fuente PathLang |
| **Análisis Sintáctico** | `PathLang.g4` (reglas de parser) + generado en `gen/` | Construcción del AST |
| **Análisis Semántico** | `semantico.py` + `tabla_simbolos.py` | Verificación de tipos, ámbitos y restricciones de dominio |
| **Orquestador** | `main.py` | Invoca las tres fases en cadena y reporta errores |

> [!NOTE]
> Las fases de **generación de código** (Hito 3) están **fuera del alcance** de este plan.
> Los archivos relacionados con el back-end no forman parte de los casos de prueba aquí definidos.

---

## 2. Entorno de Ejecución

```
Sistema Operativo : Ubuntu 22.04 LTS (VM)
Python            : 3.10+
ANTLR4            : 4.13.1  (antlr-4.13.1-complete.jar)
Java              : JDK 11+ (para invocar ANTLR)
antlr4-python3-runtime : 4.13.x  (pip)
```

### 2.1 Preparación (una sola vez por clon)

```bash
# 1. Generar el parser desde la gramática
make generate          # Ejecuta: java -jar antlr-4.13.1-complete.jar -Dlanguage=Python3 PathLang.g4 -o gen

# 2. Verificar que gen/ contiene al menos:
ls gen/                # PathLangLexer.py  PathLangParser.py  PathLangListener.py  PathLangVisitor.py

# 3. (Opcional) instalar dependencias Python
pip install antlr4-python3-runtime==4.13.1
```

### 2.2 Comando de prueba único

```bash
# Un caso:
python main.py tests/validos/test_valido_01.txt

# Batería completa:
make test-all
```

---

## 3. Criterios de Aceptación Generales

| Criterio | Regla |
|---|---|
| **Programa válido** | El compilador imprime `Análisis léxico: OK`, `Análisis sintáctico: OK`, `Análisis semántico: OK` y termina con código de salida 0. |
| **Error léxico** | Se imprime exactamente una línea `[Error Léxico, línea L:C] <mensaje>` y el proceso termina con código ≠ 0. |
| **Error sintáctico** | Se imprime exactamente una línea `[Error Sintáctico, línea L:C] <mensaje>` y el proceso termina con código ≠ 0. |
| **Error semántico** | Se imprime al menos una línea `[Error Semántico, línea L] <mensaje>` y el proceso termina con código ≠ 0. |
| **Sin falsos positivos** | Ningún programa del conjunto válido produce mensajes de error. |
| **Sin falsos negativos** | Ningún programa del conjunto de errores pasa sin mensaje de error. |

---

## 4. Tabla Maestra de Casos de Prueba

### 4.1 Programas Válidos (7 casos)

| ID | Archivo | Propósito | Salida esperada |
|---|---|---|---|
| **V-01** | `tests/validos/test_valido_01.txt` | Grafo mínimo con nodos y arista dirigida (`km`) | `Léxico OK · Sintáctico OK · Semántico OK` |
| **V-02** | `tests/validos/test_valido_02.txt` | Grafo no dirigido (`<->`) + heurística con `abs` y atributos `lat` | `Léxico OK · Sintáctico OK · Semántico OK` |
| **V-03** | `tests/validos/test_valido_03.txt` | Regla con `si…hora entre…entonces…sino` y asignación de variable local | `Léxico OK · Sintáctico OK · Semántico OK` |
| **V-04** | `tests/validos/test_valido_04.txt` | `si` anidado + `buscar…usando…a las` | `Léxico OK · Sintáctico OK · Semántico OK` |
| **V-05** | `tests/validos/test_valido_05.txt` | `para cada nodo` y `para cada arista` anidados, asignación `e.peso` | `Léxico OK · Sintáctico OK · Semántico OK` |
| **V-06** | `tests/validos/test_valido_06.txt` | `buscar … con … a las` + `mostrar` + expresión con `!=` y paréntesis | `Léxico OK · Sintáctico OK · Semántico OK` |
| **V-07** | `tests/validos/test_valido_07.txt` | Programa completo: grafo dirigido, heurística Manhattan, regla HoraPunta, `buscar`, `mostrar` | `Léxico OK · Sintáctico OK · Semántico OK` |

### 4.2 Errores Léxicos (4 casos)

Numeración continúa a partir de 7 para evitar colisión con los válidos.

| ID | Archivo | Carácter/token inválido | Error esperado |
|---|---|---|---|
| **L-07** | `tests/errores/lexicos/test_error_07_lexico.txt` | `@` — símbolo fuera del alfabeto PathLang | `[Error Léxico, línea 3:…] token recognition error at: '@'` |
| **L-08** | `tests/errores/lexicos/test_error_08_lexico.txt` | `#` — operador inexistente | `[Error Léxico, línea 2:…] token recognition error at: '#'` |
| **L-09** | `tests/errores/lexicos/test_error_09_lexico.txt` | `"ruta"` — cadena de texto (PathLang no tiene tipo `string`) | `[Error Léxico, línea 1:…] token recognition error at: '"'` |
| **L-10** | `tests/errores/lexicos/test_error_10_lexico.txt` | `!` aislado (solo válido como parte de `!=`) | `[Error Léxico, línea 2:…] token recognition error at: '!'` |

### 4.3 Errores Sintácticos (10 casos)

| ID | Archivo | Construcción inválida | Error esperado |
|---|---|---|---|
| **S-08** | `tests/errores/sintacticos/test_error_08_sintactico.txt` | Falta `;` al final de la declaración de nodo | `[Error Sintáctico, línea 1:…]` mismatched input `'}'` |
| **S-09** | `tests/errores/sintacticos/test_error_09_sintactico.txt` | Falta `}` de cierre del bloque `grafo` | `[Error Sintáctico, línea …]` missing `'}'` at EOF |
| **S-10** | `tests/errores/sintacticos/test_error_10_sintactico.txt` | Arista sin unidad de peso (`km` / `min` obligatorio) | `[Error Sintáctico, línea 1:…]` mismatched input `';'` |
| **S-11** | `tests/errores/sintacticos/test_error_11_sintactico.txt` | Heurística sin `retornar` en el cuerpo | `[Error Sintáctico, línea 1:…]` missing `'retornar'` |
| **S-12** | `tests/errores/sintacticos/test_error_12_sintactico.txt` | `si` sin `entonces` | `[Error Sintáctico, línea 1:…]` missing `'entonces'` |
| **S-13** | `tests/errores/sintacticos/test_error_13_sintactico.txt` | Expresión incompleta: `3 +` sin operando derecho | `[Error Sintáctico, línea 1:…]` mismatched input `';'` |
| **S-14** | `tests/errores/sintacticos/test_error_14_sintactico.txt` | `sino` sin `si` previo | `[Error Sintáctico, línea 1:…]` mismatched input `'sino'` |
| **S-15** | `tests/errores/sintacticos/test_error_15_sintactico.txt` | `buscar` sin cláusula `usando` | `[Error Sintáctico, línea 1:…]` missing `'usando'` |
| **S-16** | `tests/errores/sintacticos/test_error_16_sintactico.txt` | Asignación con `=` en lugar de `:=` | `[Error Sintáctico, línea 1:…]` mismatched input `'='` |
| **S-17** | `tests/errores/sintacticos/test_error_17_sintactico.txt` | `para cada ruta` — tipo de elemento inválido en `para` | `[Error Sintáctico, línea 1:…]` mismatched input `'ruta'` |

### 4.4 Errores Semánticos (11 casos)

Los errores están codificados como **E1 – E11** según la especificación del informe.

| ID | Archivo | Código | Descripción del error semántico | Error esperado en consola |
|---|---|---|---|---|
| **SE-01** | `tests/errores/semanticos/test_error_01_semantico.txt` | **E1** | Uso de símbolo no declarado (`nodo Z` referenciado en arista sin declarar) | `[Error Semántico, línea 4] E1: símbolo 'Z' no declarado` |
| **SE-02** | `tests/errores/semanticos/test_error_02_semantico.txt` | **E3** | Peso negativo en arista (`-4 min`) | `[Error Semántico, línea 5] E3: el peso de la arista no puede ser negativo` |
| **SE-03** | `tests/errores/semanticos/test_error_03_semantico.txt` | **E4** | Hora inválida en cláusula `hora entre` (`25:70`) | `[Error Semántico, línea 4] E4: hora '25:70' fuera del rango válido` |
| **SE-04** | `tests/errores/semanticos/test_error_04_semantico.txt` | **E5** | Nodo de otro grafo usado en la búsqueda (nodo de Lima en búsqueda sobre Cusco) | `[Error Semántico, línea …] E5: el nodo no pertenece al grafo indicado` |
| **SE-05** | `tests/errores/semanticos/test_error_05_semantico.txt` | **E6** | Heurística invocada en `buscar…usando` sin haber sido declarada | `[Error Semántico, línea …] E6: heurística 'X' no declarada` |
| **SE-06** | `tests/errores/semanticos/test_error_06_semantico.txt` | **E7** | Asignación a atributo inmutable `n.lat` (nodo) | `[Error Semántico, línea …] E7: el atributo 'lat' de nodo es inmutable` |
| **SE-07** | `tests/errores/semanticos/test_error_07_semantico.txt` | **E2** | Redeclaración de símbolo en el mismo ámbito (`nodo A` declarado dos veces) | `[Error Semántico, línea 4] E2: símbolo 'A' ya declarado en este ámbito` |
| **SE-08** | `tests/errores/semanticos/test_error_08_semantico.txt` | **E8** | Acceso a atributo inexistente de arista (`e.velocidad`) | `[Error Semántico, línea …] E8: 'arista' no tiene atributo 'velocidad'` |
| **SE-09** | `tests/errores/semanticos/test_error_09_semantico.txt` | **E9** | Redeclaración de símbolo con categoría distinta (declarado como nodo, reutilizado como regla) | `[Error Semántico, línea …] E9: 'X' ya fue declarado como 'nodo'` |
| **SE-10** | `tests/errores/semanticos/test_error_10_semantico.txt` | **E10** | Grafo referenciado en `para cada … de Grafo` no declarado | `[Error Semántico, línea …] E10: grafo 'NoExiste' no declarado` |
| **SE-11** | `tests/errores/semanticos/test_error_11_semantico.txt` | **E11** | Grafo referenciado en `buscar … en Grafo` no declarado | `[Error Semántico, línea …] E11: grafo 'Fantasma' no declarado en buscar` |

---

## 5. Matriz de Cobertura

| Fase | Casos válidos | Casos con error | Total |
|---|---|---|---|
| Léxica | V-01 … V-07 (compartidos) | L-07 … L-10 | 11 |
| Sintáctica | V-01 … V-07 (compartidos) | S-08 … S-17 | 17 |
| Semántica | V-01 … V-07 (compartidos) | SE-01 … SE-11 | 18 |
| **Total casos únicos** | **7** | **25** | **32** |

> [!TIP]
> Los 7 programas válidos ejercen las tres fases simultáneamente: un mismo `test_valido_07.txt` verifica tokens, árbol y semántica en un único paso. Esto reduce el número de archivos manteniendo la cobertura plena.

---

## 6. Procedimiento de Ejecución

### 6.1 Ejecución manual de un caso

```bash
python main.py tests/validos/test_valido_07.txt
```

**Salida esperada:**
```
=== Análisis Léxico ===
Análisis léxico: OK

=== Análisis Sintáctico ===
Análisis sintáctico: OK

=== Análisis Semántico ===
Análisis semántico: OK
```

### 6.2 Ejecución manual de un error semántico

```bash
python main.py tests/errores/semanticos/test_error_01_semantico.txt
```

**Salida esperada:**
```
=== Análisis Léxico ===
Análisis léxico: OK

=== Análisis Sintáctico ===
Análisis sintáctico: OK

=== Análisis Semántico ===
[Error Semántico, línea 4] E1: símbolo 'Z' no declarado
```

### 6.3 Batería automatizada (Makefile)

```bash
make test-all        # Ejecuta los 32 casos y muestra PASS/FAIL por archivo
make test-validos    # Solo los 7 programas válidos
make test-lexicos    # Solo los 4 errores léxicos
make test-sintacticos # Solo los 10 errores sintácticos
make test-semanticos # Solo los 11 errores semánticos
```

---

## 7. Criterios de Éxito del Hito 2

Para considerar el Hito 2 **aprobado**, se deben cumplir **todos** los criterios siguientes:

| # | Criterio | Verificación |
|---|---|---|
| C1 | Los 7 programas válidos pasan sin mensajes de error | `make test-validos` → 7/7 PASS |
| C2 | Los 4 errores léxicos producen exactamente un `[Error Léxico…]` | `make test-lexicos` → 4/4 PASS |
| C3 | Los 10 errores sintácticos producen exactamente un `[Error Sintáctico…]` | `make test-sintacticos` → 10/10 PASS |
| C4 | Los 11 errores semánticos producen exactamente un `[Error Semántico…]` con el código correcto (E1–E11) | `make test-semanticos` → 11/11 PASS |
| C5 | No hay errores falsos en ningún programa válido | Ningún FAIL en `test-validos` |
| C6 | El formato del mensaje de error es exactamente `[Error Fase, línea L] …` | Revisión visual de cada salida |
| C7 | La generación del parser con `make generate` termina sin warnings de ambigüedad | `make generate 2>&1 \| grep -i warning` → vacío |

---

## 8. Registro de Pruebas (Plantilla)

Completar tras cada ejecución en la VM Ubuntu:

| ID | Resultado | Salida obtenida | Fecha | Observaciones |
|---|---|---|---|---|
| V-01 | ⬜ PASS / FAIL | | | |
| V-02 | ⬜ PASS / FAIL | | | |
| V-03 | ⬜ PASS / FAIL | | | |
| V-04 | ⬜ PASS / FAIL | | | |
| V-05 | ⬜ PASS / FAIL | | | |
| V-06 | ⬜ PASS / FAIL | | | |
| V-07 | ⬜ PASS / FAIL | | | |
| L-07 | ⬜ PASS / FAIL | | | |
| L-08 | ⬜ PASS / FAIL | | | |
| L-09 | ⬜ PASS / FAIL | | | |
| L-10 | ⬜ PASS / FAIL | | | |
| S-08 | ⬜ PASS / FAIL | | | |
| S-09 | ⬜ PASS / FAIL | | | |
| S-10 | ⬜ PASS / FAIL | | | |
| S-11 | ⬜ PASS / FAIL | | | |
| S-12 | ⬜ PASS / FAIL | | | |
| S-13 | ⬜ PASS / FAIL | | | |
| S-14 | ⬜ PASS / FAIL | | | |
| S-15 | ⬜ PASS / FAIL | | | |
| S-16 | ⬜ PASS / FAIL | | | |
| S-17 | ⬜ PASS / FAIL | | | |
| SE-01 | ⬜ PASS / FAIL | | | |
| SE-02 | ⬜ PASS / FAIL | | | |
| SE-03 | ⬜ PASS / FAIL | | | |
| SE-04 | ⬜ PASS / FAIL | | | |
| SE-05 | ⬜ PASS / FAIL | | | |
| SE-06 | ⬜ PASS / FAIL | | | |
| SE-07 | ⬜ PASS / FAIL | | | |
| SE-08 | ⬜ PASS / FAIL | | | |
| SE-09 | ⬜ PASS / FAIL | | | |
| SE-10 | ⬜ PASS / FAIL | | | |
| SE-11 | ⬜ PASS / FAIL | | | |

---

## 9. Referencias Cruzadas

| Documento | Ubicación |
|---|---|
| Gramática PathLang | [`PathLang.g4`](../PathLang.g4) |
| Analizador semántico | [`semantico.py`](../semantico.py) |
| Tabla de símbolos | [`tabla_simbolos.py`](../tabla_simbolos.py) |
| Orquestador principal | [`main.py`](../main.py) |
| Arquitectura del compilador | [`docs/Arquitectura_Compilador_PathLang.md`](Arquitectura_Compilador_PathLang.md) |
| Informe Hito 2 | [`docs/Informe_Hito2_PathLang.md`](Informe_Hito2_PathLang.md) |
| Rubrica del trabajo | [`docs/Teoria_de_Compiladores_Trabajo_Parcial_y_Final.pdf`](Teoria_de_Compiladores_Trabajo_Parcial_y_Final.pdf) |
