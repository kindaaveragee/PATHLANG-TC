# Arquitectura del Compilador PathLang
## Hito 3: Arquitectura Híbrida (Opción A) — Teoría de Compiladores 2026-2

---

### Resumen Ejecutivo
**PathLang** es un Lenguaje de Dominio Específico (DSL — *Domain-Specific Language*) diseñado para modelar redes de transporte topológicas, configurar heurísticas de búsqueda espacial, evaluar reglas operativas de tráfico y resolver consultas de optimización de rutas mediante el algoritmo **A\***.

Compilamos las heurísticas a LLVM IR con `llvmlite.ir.IRBuilder` y MCJIT las ejecuta en código máquina; el grafo, las reglas y A* se interpretan en Python (arquitectura híbrida, Opción A, aprobada por el docente):
1. **Generación de Código Intermedio con LLVM IR (`codegen_llvm.py`):** Las funciones heurísticas declaradas por el usuario se traducen a representaciones intermedias LLVM en forma SSA (*Static Single Assignment*) empleando la biblioteca estándar de clase `llvmlite.ir.IRBuilder`, garantizando tipado estricto en coma flotante de doble precisión (`double`), nombres canónicos de registros temporales SSA (`%".N"`), verificación sintáctico-estructural con `llvm.parse_assembly()` y `verify()`, y compatibilidad con intrínsecas matemáticas de bajo nivel (`@llvm.fabs.f64`, `@llvm.sqrt.f64`).
2. **Compilación JIT Nativa:** En tiempo de ejecución, el motor MCJIT (`llvmlite.binding`) compila dinámicamente las funciones heurísticas a código máquina nativo de la CPU anfitriona, invocándolas con punteros de función C (`CFUNCTYPE`) de alto rendimiento.
3. **Runtime de Dominio en Python:** La topología del grafo, la interpretación dinámica del AST de reglas temporales (bucles `para cada`, ventanas horarias con cruce de medianoche y mutaciones de costo) y el motor de búsqueda A* con cola de prioridad binaria (`heapq`) se ejecutan en el entorno de Python, garantizando aislamiento de estado y portabilidad multiplataforma.

---

## 1. Diagrama General de Fases del Compilador

El compilador desacopla sus responsabilidades en cinco etapas secuenciales con canales de diagnóstico y control de errores:

```mermaid
flowchart TD
    A[Código Fuente PathLang .txt] --> B[Fase 1: Analizador Léxico\nPathLangLexer - ANTLR4]
    B -->|Flujo de Tokens| C[Fase 2: Analizador Sintáctico\nPathLangParser - ANTLR4]
    B -.->|Errores Léxicos| ERR[Diagnóstico de Error\nExit Code = 1]
    C -->|Árbol ParseTree / CST| D[Fase 3: Analizador Semántico\nAnalizadorSemantico - Visitor]
    C -.->|Errores Sintácticos| ERR
    D <-->|Pila de Ámbitos y Validación E1-E13| E[Tabla de Símbolos\nTablaSimbolos]
    D -.->|Errores Semánticos E1-E13| ERR
    D -.->|Advertencias Semánticas W1-W3| WARN[Advertencias en Consola\nNo detienen compilación]
    D -->|Programa Semánticamente Válido| F[Fase 4: Generador LLVM IR\nGeneradorLLVM - llvmlite.ir.IRBuilder]
    F -->|Verificación Estructural| VF[Verificación LLVM\nllvm.parse_assembly + mod.verify]
    VF -.->|Error de Ensamblado IR| ERR
    VF -->|Módulo LLVM IR .ll\nsalida/archivo.ll| G[Ejecutor JIT Nativo\nEjecutorHeuristicaLLVM - MCJIT]
    G -->|Puntero Nativo de Función\ndouble fn lat1,lon1,lat2,lon2| H[Fase 5: Motor de Búsqueda A*\nMotorAStar - runtime_astar.py]
    E -->|Topología de Grafos y AST de Reglas| H
    H -->|Aislamiento de Pesos\ny Consulta Temporal| I[Intérprete de Reglas AST\nInterpreteReglas]
    I --> H
    H -.->|Advertencia Runtime R2| WARN_RT[Advertencia en Consola\nRegla sin efecto]
    H --> J[Reporte en Consola\nSolo rutas registradas en 'mostrar'\nExit Code = 0]
```

---

## 2. Descripción de Componentes y Responsabilidad de Cada Archivo

### 2.1. Driver y CLI (`main.py`)
Punto de entrada unificado del compilador. Coordina el paso ordenado por las fases y procesa los argumentos de línea de comandos:
- `--front-only`: Ejecuta Fases 1 a 3 (análisis léxico, sintáctico y semántico) y se detiene.
- `--emit-ir`: Ejecuta Fases 1 a 4, generando y guardando el código intermedio LLVM IR en `salida/<archivo>.ll`.
- `--run`: Ejecuta el flujo completo de compilación y búsqueda A* (Fases 1 a 5).
- Por defecto (sin flags): Ejecuta el flujo completo.
- Códigos de salida unificados: `exit 0` para ejecución exitosa (con o sin advertencias), `exit 1` ante errores léxicos, sintácticos, semánticos o de ejecución.

### 2.2. Front-End ANTLR4 (`PathLang.g4`, `gen/`)
- `PathLangLexer.py`: Reconoce tokens, palabras clave (`grafo`, `heuristica`, `regla`, `buscar`, etc.), operadores relacionales, aritméticos y de asignación (`:=`), unidades (`min`, `km`), horas (`HH:MM`) y comentarios.
- `PathLangParser.py`: Verifica la estructura gramatical LL(*), aplica precedencia estratificada (`expr` $\rightarrow$ `suma` $\rightarrow$ `termino` $\rightarrow$ `factor`) y soporte para el operador unario negativo (`MENOS factor`).

### 2.3. Tabla de Símbolos (`tabla_simbolos.py`)
Maneja una arquitectura híbrida de doble vía:
1. **Pila de Ámbitos Dinámica (`Ambito`):** Ámbitos locales anidados (`global`, `grafo:<id>`, `heuristica:<id>`, `regla:<id>`, `para:<var>`) para la detección estricta de redeclaraciones en el mismo nivel (**E2** y **E9**).
2. **Registro Global Plano:** Almacena todos los símbolos declarados permitiendo la resolución cruzada entre ámbitos léxicos independientes con desambiguación por grafo (**E1**, **E5**, **E10**, **E11**).
3. **Registro de ASTs:** Conserva los subárboles sintácticos de heurísticas y reglas para su compilación e interpretación en las fases posteriores.
4. **Registro de Advertencias y Filtro de Salida:** Acumula advertencias W1–W3 y gestiona `rutas_a_mostrar` para deduplicación selectiva de sentencias `mostrar`.

### 2.4. Analizador Semántico (`semantico.py`)
Visitor que recorre el ParseTree aplicando las reglas de validación contextual (Catálogo **E1 a E13**) y advertencias tempranas (**W1 a W3**):
- Validación de identificadores no declarados en asignaciones y expresiones de reglas y heurísticas (**E1**).
- Verificación de no-negatividad de pesos viales iniciales (**E3**).
- Validación de límites horarios formales $HH \le 23$ y $MM \le 59$ (**E4**).
- Pertenencia de nodos al grafo consultado (**E5**, **E11**).
- Existencia de funciones heurísticas (**E6**) y reglas asociadas.
- Inmutabilidad estricta de coordenadas geográficas (`lat`, `lon`) (**E7**).
- Coherencia de atributos permitidos (**E8**).
- Consistencia métrica de unidades por grafo (**E12**): prohíbe mezclar `min` y `km` en una misma red.
- Verificación de aridad en llamadas a funciones intrínsecas (**E13**).
- Advertencias: W1 (regla que itera sobre otro grafo), W2 (tipo de vía inexistente en el grafo), W3 (coordenadas geográficas fuera de rango [-90,90] / [-180,180]) y advertencia sobre regla con ventana horaria sin especificar hora de consulta.

### 2.5. Generador de Código Intermedio LLVM IR (`codegen_llvm.py`)

El módulo `codegen_llvm.py` implementa la traducción del AST de las heurísticas de PathLang directamente a LLVM IR utilizando el paquete oficial de la cátedra: **`llvmlite.ir.IRBuilder`**.

#### Estructura y Clases de `llvmlite.ir` Empleadas
- `ir.Module(name)`: Contenedor del módulo LLVM donde se declaran intrínsecas y se definen funciones.
- `ir.DoubleType()`: Tipo base para todos los cómputos escalares de heurísticas (`double`).
- `ir.FunctionType(ret_type, [arg_types...])`: Firma de las funciones: `double (double, double, double, double)`.
- `ir.Function(module, fnty, name)`: Creación de la función LLVM con sus 4 argumentos formales: `actual_lat`, `actual_lon`, `meta_lat`, `meta_lon`.
- `ir.IRBuilder(entry_block)`: Cursor de emisión sobre el bloque básico inicial `entry`. Emite instrucciones SSA estándar:
  - `builder.fadd(izq, der)`, `builder.fsub(izq, der)`, `builder.fmul(izq, der)`, `builder.fdiv(izq, der)`
  - `builder.fcmp_ordered(op, izq, der)`: Comparaciones relacionales en coma flotante con predicados ordenados (`olt`, `ogt`, `ole`, `oge`, `oeq`, `one`), convertidas a `double` mediante `builder.uitofp(cmp, ir.DoubleType())`.
  - `builder.call(intrinsica, [arg])`: Llamadas a `@llvm.fabs.f64` y `@llvm.sqrt.f64`.
  - `builder.ret(valor)`: Retorno del valor escalar final de la heurística.
- **Nomenclatura de Registros SSA:** `llvmlite.ir.IRBuilder` genera nombres de registros temporales con formato canónico `%".N"` (por ejemplo `%".1"`, `%".2"`), concordante con las diapositivas de clase y las herramientas oficiales de LLVM.

#### Verificación Formal del Módulo
La validez sintáctica y estructural del IR se comprueba rigurosamente mediante el binding de LLVM:
```python
mod_parsed = llvm.parse_assembly(codigo_ir)
mod_parsed.verify()
```
Esto valida que no existan inconsistencias de tipado, bloques no terminados ni operandos no definidos antes de transferir el módulo a disco o a la memoria de ejecución.

#### Motor de Ejecución Dinámica JIT (`EjecutorHeuristicaLLVM`)
- Emplea `llvmlite.binding` (`llvm.create_mcjit_compiler`) para compilar el módulo verificado a código de máquina nativo.
- Resuelve la dirección de memoria de la función (`engine.get_function_address`) y la envuelve como puntero `ctypes.CFUNCTYPE(c_double, c_double, c_double, c_double, c_double)`.
- Dispone de un evaluador directo sobre el AST como mecanismo de respaldo (*fallback*) garantizando equivalencia matemática estricta.

### 2.6. Motor de Ejecución A* y Reglas Dinámicas (`runtime_astar.py`)
- `GrafoModelo`: Representación en memoria de nodos, coordenadas y aristas dirigidas/bidireccionales.
- `InterpreteReglas`: Intérprete del AST de las reglas de tráfico. Evalúa condiciones `si hora entre T1 y T2` (con soporte para cruce de medianoche, ej. 23:00 a 05:00), condicionales relacionales `si (condicion)` y reponderaciones iterativas `para cada arista e de G { e.peso := expr; }`.
- `MotorAStar`: Implementación del algoritmo A* con cola de prioridad binaria (`heapq`). Antes de cada consulta ejecuta el aislamiento de pesos (`reset_pesos`), asegurando que las modificaciones de una regla no contaminen consultas posteriores. Emite la advertencia R2 si una regla aplicada no produce mutación de costos en el grafo.
- Control de salida con `mostrar`: `main.py` imprime únicamente las rutas registradas en `TablaSimbolos.rutas_a_mostrar`, en orden de aparición y sin duplicados.

---

## 3. Catálogo de Errores Semánticos Implementados (E1 a E13)

| Código | Error Semántico | Regla Violada / Contexto |
|:---:|---|---|
| **E1** | Nombre no declarado | Referencia a símbolo o variable no registrada en el ámbito accesible. |
| **E2** | Redeclaración en mismo ámbito | Declaración duplicada con el mismo nombre y tipo en un mismo bloque. |
| **E3** | Peso negativo en arista | Arista con peso $< 0$, que invalidaría la admisibilidad y convergencia en A*. |
| **E4** | Hora inválida | Especificación horaria fuera del formato formal ($HH > 23$ o $MM > 59$). |
| **E5** | Nodo ajeno al grafo en búsqueda | Nodo origen o destino pertenece a un grafo diferente al consultado. |
| **E6** | Heurística inexistente | Invocación de una función heurística no declarada previamente. |
| **E7** | Modificación de atributo inmutable | Intento de reasignar coordenadas geográficas (`lat`, `lon`) de un nodo. |
| **E8** | Atributo inexistente | Acceso o escritura sobre atributos no soportados por la entidad. |
| **E9** | Colisión de nombre con distinto tipo | Redeclaración en el mismo ámbito de un identificador con diferente categoría. |
| **E10** | Categoría de símbolo incorrecta | Uso de un símbolo en un contexto reservado para otra categoría. |
| **E11** | Nodo ajeno al grafo en arista | Arista dentro del grafo $G$ referencia nodos declarados en un grafo $G' \ne G$. |
| **E12** | Inconsistencia de unidades en grafo | Mezcla de unidades temporales (`min`) y espaciales (`km`) dentro del mismo grafo. |
| **E13** | Aridad incorrecta en llamada | Invocación de funciones matemáticas (`abs`, `sqrt`) con número inválido de argumentos. |

---

## 3.1. Catálogo de Advertencias (W1 a W3 y R2)

Las advertencias informan al usuario sobre anomalías o inconsistencias que no invalidan la semántica fundamental del programa. Se imprimen por consola y no detienen la compilación (`exit 0`):

| Código | Categoría | Condición de Activación |
|:---:|:---|:---|
| **W1** | Semántica | Regla aplicada a otro grafo: la regla itera sobre un grafo distinto al usado en la búsqueda. |
| **W2** | Semántica | Tipo de vía inexistente: comparación `e.tipo == ID` donde `ID` no existe en el grafo activo. |
| **W3** | Semántica | Coordenadas geográficas fuera de rango en nodo ($\text{lat} \notin [-90,90]$ o $\text{lon} \notin [-180,180]$). |
| **R2** | Runtime A* | Regla sin efecto: la regla invocada en la búsqueda no modificó el peso de ninguna arista. |

---

## 4. Alternativas de Backend Evaluadas

Durante el desarrollo del compilador para el Hito 3 se analizaron formalmente tres opciones de diseño:

```text
+----------------------------------------------------------------------------------------------------+
|                                    ALTERNATIVAS DE BACKEND EVALUADAS                               |
+----------------------------------------------------------------------------------------------------+
| Opción A: Híbrida (SELECCIONADA)                                                                  |
|   - Heurísticas: Compiladas a LLVM IR con llvmlite.ir.IRBuilder y ejecutadas por MCJIT.           |
|   - Grafo, Reglas y A*: Modelados e interpretados en runtime de Python.                            |
|   - Justificación: Cumple rigurosamente el criterio de LLVM IR y JIT exigido en la rúbrica         |
|     académica de la guía del curso, manteniendo alta portabilidad y estabilidad.                   |
|   - Estado: Aprobada formalmente por el docente del curso e implementada al 100%.                 |
+----------------------------------------------------------------------------------------------------+
| Opción B: LLVM Completo con Runtime en C                                                           |
|   - Heurísticas, Grafo y Reglas: Traducidas en su totalidad a constantes globales y funciones IR. |
|   - Enlace y Ejecución: Enlazadas mediante clang con un runtime nativo en C (pathlang_rt.c).       |
|   - Justificación de descarte: Excesiva complejidad de portabilidad entre sistemas operativos     |
|     (requiere clang y toolchains nativas de C) sin aportar mayor valor a la rúbrica teórica.       |
+----------------------------------------------------------------------------------------------------+
| Opción C: Código de Tres Direcciones (TAC) con Máquina Virtual                                      |
|   - Heurísticas y Reglas: Traducidas a cuádruplas propias de tres direcciones (TAC).              |
|   - Ejecución: Intérprete de cuádruplas sobre máquina virtual basada en registros.                 |
|   - Justificación de descarte: No aprovecha la infraestructura estándar moderna LLVM IR exigida   |
|     en la evaluación del Hito 3.                                                                  |
+----------------------------------------------------------------------------------------------------+
```

---

## 5. Limitaciones del Compilador

En estricta conformidad con la arquitectura híbrida (Opción A):
1. **Alcance del módulo LLVM IR:** El código LLVM generado (`salida/<archivo>.ll`) contiene exclusivamente las funciones heurísticas espaciales y las intrínsecas matemáticas (`llvm.fabs.f64`, `llvm.sqrt.f64`).
2. **Entidades fuera de LLVM IR:**
   - La topología del grafo (nodos y aristas) se representa y gestiona en estructuras en memoria de Python (`GrafoModelo`).
   - Las reglas dinámicas de tráfico con ventanas horarias se interpretan dinámicamente en el AST de Python.
   - No se emite función `@main` en el archivo `.ll`; el flujo principal de ejecución es orquestado por `main.py`.

---

## 6. Trabajo Futuro

Como líneas de evolución para versiones posteriores de PathLang:
1. **Transición a Compilación Nativa Completa (Opción B):** Traducir las estructuras de grafos a arreglos globales en LLVM IR, compilar las sentencias de reglas a funciones nativas con bucles y bifurcaciones condicionales (`br`, `icmp`), y enlazar con un ejecutable binario autónomo mediante `clang`.
2. **Visualización Geoespacial Dinámica:** Mapear la salida de rutas óptimas a formatos GIS estándar (GeoJSON / TopoJSON) con renderizado interactivo en navegadores web.
3. **Pases de Optimización de LLVM:** Incorporar `PassManagerBuilder` para ejecutar optimizaciones estándar (`-O2`, `-O3`), eliminación de subexpresiones comunes y simplificación de expresiones algebraicas complejas en heurísticas.

---

## 7. Plan de Validación y Resultados del Oráculo

El compilador cuenta con una suite automatizada de **106 pruebas** ejecutadas mediante `python correr_pruebas.py` con una tasa de éxito del **100%**:
- **Parte A: Front-End y Advertencias (71 casos):**
  - 24 programas de integración válidos (`tests/validos/test_valido_01.txt` a `test_valido_24.txt`).
  - 6 pruebas de error léxico (`tests/errores/lexicos/`).
  - 14 pruebas de error sintáctico (`tests/errores/sintacticos/`).
  - 20 pruebas de error semántico exacto E1 a E13 (`tests/errores/semanticos/`).
  - 7 pruebas de advertencias semánticas y de runtime (W1 a W3 y R2).
- **Parte B: Backend y Oráculo Independiente (35 casos):**
  - Verificación formal de LLVM IR con `llvm.parse_assembly` + `verify()` sobre los 24 programas válidos generados.
  - Oráculo Dijkstra canónico básico.
  - Tolerancia de heurística matemática Manhattan.
  - Contraste formal JIT vs Evaluador AST en **1000 puntos aleatorios** ($\text{error} < 10^{-9}$).
  - Contraste de optimalidad A* vs Dijkstra canónico en **500 grafos aleatorios** con semilla fija ($\text{error} < 10^{-6}$).
  - Control de selección con `mostrar` y aislamiento de pesos (`reset_pesos`).
  - Validación de paridad estricta en casos borde (`NaN` en `sqrt(<0)` e `Inf` en `/0`).
  - Validación formal de códigos de salida (`exit 0` para éxitos y advertencias, `exit 1` para errores).
