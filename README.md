# PathLang — Compilador DSL para Búsqueda y Optimización de Rutas (A*)

![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![ANTLR](https://img.shields.io/badge/ANTLR-4.13.1-red.svg)
![LLVM](https://img.shields.io/badge/LLVM%20IR-llvmlite.ir.IRBuilder%20%2B%20MCJIT-orange.svg)
![Status](https://img.shields.io/badge/Hito%203-Completado%20(106%2F106)-success.svg)

**PathLang** es un Lenguaje de Dominio Específico (*Domain-Specific Language* — DSL) para la modelación declarativa de redes de transporte topológicas, funciones heurísticas espaciales, reglas dinámicas de tráfico temporal y consultas de ruta óptima resueltas mediante el algoritmo **A\***.

Compilamos las heurísticas a LLVM IR con `llvmlite.ir.IRBuilder` y MCJIT las ejecuta en código máquina; el grafo, las reglas y A* se interpretan en Python (arquitectura híbrida, Opción A, aprobada por el docente).

---

## 🚀 Arquitectura y Flujo de Compilación (Opción A: Híbrida)

El flujo de procesamiento del compilador se estructura en cinco etapas secuenciales con verificación rigurosa y reporte en consola:

```mermaid
flowchart TD
    A[Código Fuente PathLang .txt] --> B[Fase 1: Analizador Léxico\nPathLangLexer - ANTLR4]
    B -->|Flujo de Tokens| C[Fase 2: Analizador Sintáctico\nPathLangParser - ANTLR4]
    B -.->|Errores Léxicos| ERR[Diagnóstico de Error\nExit Code = 1]
    C -->|ParseTree AST| D[Fase 3: Analizador Semántico\nAnalizadorSemantico - Visitor]
    C -.->|Errores Sintácticos| ERR
    D <-->|Pila de Ámbitos y Validación E1-E13| E[Tabla de Símbolos\nTablaSimbolos]
    D -.->|Errores Semánticos E1-E13| ERR
    D -.->|Advertencias Semánticas W1-W3| WARN[Registro de Advertencias W1-W3]
    D -->|Programa Semánticamente Válido| F[Fase 4: Generador LLVM IR\nGeneradorLLVM - llvmlite.ir.IRBuilder]
    F -->|Módulo LLVM IR .ll\nsalida/archivo.ll| VF[Verificación de Módulo\nllvm.parse_assembly + mod.verify]
    VF -.->|Error Estructural LLVM| ERR
    VF -->|Módulo Válido| G[Compilador JIT Nativo\nEjecutorHeuristicaLLVM - MCJIT]
    G -->|Puntero a Función Nativa\ndouble fn lat1,lon1,lat2,lon2| H[Fase 5: Motor de Búsqueda A*\nMotorAStar - runtime_astar.py]
    E -->|Topología y Reglas AST| H
    H -->|Aislamiento de Pesos\n+ Evaluación de Reglas| I[Intérprete de Reglas AST\nInterpreteReglas]
    I --> H
    H -.->|Advertencia Runtime R2| WARN_RT[Registro de Advertencias R2]
    H --> J[Reporte en Consola\nSolo rutas registradas en 'mostrar']
```

---

## 📁 Responsabilidad de Cada Archivo

> **Nota sobre `gen/`**: La carpeta `gen/` (código fuente Python generado por ANTLR4) se incluye explícitamente en el repositorio para permitir la ejecución directa e inmediata del compilador en entornos sin Java instalado. Si se modifica `PathLang.g4`, puede regenerarse con `make generate`.

```text
PathLang/
│── PathLang.g4               # Gramática formal ANTLR4 (Lexer + Parser, precedencia y - unario)
│── antlr-4.13.1-complete.jar # Herramienta de generación de código ANTLR4
│── Makefile                  # Automatización de tareas de compilación y testing
│── main.py                   # Driver CLI del compilador (--front-only, --emit-ir, --run, --out-dir)
│── semantico.py              # Analizador Semántico (Visitor pattern, detección E1 a E13, advertencias W1 a W3)
│── tabla_simbolos.py         # Tabla de Símbolos, pila de ámbitos, resolución y registro de AST
│── codegen_llvm.py           # Generador de LLVM IR (llvmlite.ir.IRBuilder) y Ejecutor JIT (MCJIT + fallback AST)
│── runtime_astar.py          # Motor A* con priority queue (heapq), Intérprete de Reglas AST y advertencia R2
│── correr_pruebas.py         # Suite automatizada completa (106 pruebas: Front-End, Advertencias y Backend)
│── lexer_test.py             # Script de inspección y prueba de tokens léxicos
│── requirements.txt          # Dependencias fijadas (antlr4-python3-runtime, llvmlite)
│── README.md                 # Guía general de uso y documentación de arquitectura
│── .gitignore                # Exclusiones de Git (salida/, binarios y cachés)
│
├── salida/                   # Destino de archivos intermedios emitidos (.ll para tests válidos)
├── gen/                      # Código generado por ANTLR4 (make generate)
├── docs/                     # Documentación técnica e informes académicos formales
│   ├── Informe_Hito3_PathLang.md            # Informe consolidado final del Hito 3
│   ├── Arquitectura_Compilador_PathLang.md  # Arquitectura detallada y especificación
│   ├── Teoria_de_Compiladores_Trabajo_Parcial_y_Final.pdf # Enunciado oficial
│   └── historico/                           # Documentos archivados de hitos previos (Hito 2)
│
└── tests/                    # Banco exhaustivo de pruebas (106 casos)
    ├── MATRIZ_TRAZABILIDAD.md# Matriz formal de trazabilidad requisito -> test -> regla gramatical
    ├── validos/              # Pruebas de integración válidas (test_valido_01 a 24)
    ├── advertencias/         # Pruebas de advertencias (w01, w02, w03 y r01: 7 casos)
    ├── errores/
    │   ├── lexicos/          # Errores léxicos (test_error_01 a 06)
    │   ├── sintacticos/      # Errores sintácticos (test_error_01 a 14)
    │   └── semanticos/       # Errores semánticos E1 a E13 (test_error_01 a 20)
    └── oraculo/              # Oráculo independiente de referencia
        ├── referencia.py     # Dijkstra canónico, heurísticas matemáticas y generador de grafos
        └── validar_oraculo.py# Validación exhaustiva: JIT vs AST (1000 pts), A* vs Dijkstra (500 grafos), exit codes y verify()
```

---

## ⚖️ Alternativas de Backend Evaluadas

Durante el diseño del compilador para el Hito 3 se analizaron tres alternativas arquitecturales:

| Criterio | Opción A: Híbrida (Seleccionada) | Opción B: LLVM Completo + Runtime C | Opción C: Tres Direcciones (TAC) + VM |
|---|---|---|---|
| **Generación LLVM IR** | Heurísticas matemáticas espaciales con `llvmlite.ir.IRBuilder` (como en la guía de clase). | Grafo completo como constantes globales, reglas traducidas a funciones y `@main`. | No usa LLVM; genera cuádruplas intermedias de tres direcciones. |
| **Ejecución del Backend** | JIT nativo de LLVM (MCJIT) para heurísticas; grafo, reglas y A* en Python. | Enlace estático mediante `clang` con un runtime nativo en C (`pathlang_rt.c`). | Intérprete propio de cuádruplas y máquina virtual en Python. |
| **Complejidad y Riesgo** | **Equilibrada:** Cumple con la exigencia de LLVM IR y JIT de la rúbrica sin fragilidad multiplataforma. | **Muy alta:** Depende de toolchains nativas externas (`clang`, SDK de Windows/Linux) y enlace C. | **Media:** No cumple cabalmente con el criterio preferente de LLVM de la rúbrica del curso. |
| **Decisión** | **Seleccionada:** Arquitectura recomendada y confirmada por el docente de teoría. | Descartada por complejidad y dependencia de herramientas externas. | Descartada por no explotar la infraestructura LLVM del curso. |

---

## ⚠️ Limitaciones del Compilador

En estricta conformidad con la **Opción A (Híbrida)** aprobada:
1. **Contenido del módulo LLVM IR:** El archivo intermedio emitido (`salida/<archivo>.ll`) contiene exclusivamente las declaraciones e instrucciones SSA de las funciones heurísticas definidas por el usuario (ej. `@Manhattan`, `@Euclidiana`, `@Negativa`), junto con las intrínsecas matemáticas (`@llvm.fabs.f64`, `@llvm.sqrt.f64`).
2. **Lo que NO reside en LLVM IR:**
   - La topología del grafo (nodos y aristas) reside en memoria como estructuras del modelo de datos (`GrafoModelo` / `TablaSimbolos`).
   - Las reglas de tráfico dinámico (`para cada`, `si hora entre ...`, reponderaciones) son evaluadas por el intérprete AST de Python (`InterpreteReglas`).
   - No se emite función `@main` en LLVM IR; el punto de entrada es el driver de Python (`main.py`).
3. **Control selectivo con `mostrar`:** `main.py` imprime los reportes de ruta únicamente para las rutas solicitadas explícitamente mediante `mostrar <ruta>;`, en orden de aparición y deduplicando repeticiones (`mostrar r; mostrar r;` imprime una sola vez).

---

## 🔮 Trabajo Futuro

Como extensión y evolución futura de PathLang, se contempla:
1. **Compilación Nativa Integral (Opción B):** Traducir el grafo completo a constantes globales en LLVM IR, compilar las reglas de tráfico como funciones nativas `void @r_Regla(%Grafo*, i32 minuto)` y generar una función `@main` que invoque un runtime nativo en C/C++ optimizado con colas binarias en memoria contigua.
2. **Visualización Gráfica Geoespacial:** Exportar la trayectoria calculada a formatos geoespaciales estándar (GeoJSON, KML) para renderizado sobre mapas interactivos (OpenStreetMap / Leaflet).
3. **Optimización con Passes de LLVM:** Incorporar pases de optimización (`llvm.create_pass_manager_builder()`) para vectorización y simplificación algebraica de heurísticas complejas.

---

## 🛠️ Requisitos Previos e Instalación

- **Python:** 3.10 o superior (compatible con Windows, Linux y macOS).
- **Java JDK:** 11 o superior (necesario únicamente para regenerar el parser con ANTLR).
- **Instalación de librerías:**
  ```bash
  pip install -r requirements.txt
  ```
  *(Instala `antlr4-python3-runtime==4.13.1` y `llvmlite`)*

---

## ⚙️ Instrucciones de Ejecución

### 1. Compilación de la Gramática ANTLR4
```bash
make generate
```

### 2. Ejecutar la Batería Completa de Pruebas (106 Tests Automatizados)
```bash
python correr_pruebas.py
```
*(o mediante `make correr-pruebas`)*

### 3. Ejecutar Pruebas por Categoría
```bash
# Solo pruebas del Front-End (71 tests: 24 válidos, 6 léxicos, 14 sintácticos, 20 semánticos y 7 advertencias)
python correr_pruebas.py --front-only

# Solo pruebas del Back-End y Oráculo (35 tests: verify, Dijkstra, medianoche, JIT vs AST, A* vs Dijkstra 500 grafos, exit codes)
python correr_pruebas.py --solo-backend
```

### 4. Compilar y Ejecutar un Programa PathLang con el Driver
```bash
# Ejecución completa por defecto (Fases 1 a 5)
python main.py tests/validos/test_valido_07.txt

# Ejecución explícita del pipeline completo
python main.py tests/validos/test_valido_07.txt --run

# Solo generar código intermedio LLVM IR (salida/test_valido_07.ll)
python main.py tests/validos/test_valido_07.txt --emit-ir

# Solo validación léxica, sintáctica y semántica (Fases 1 a 3)
python main.py tests/validos/test_valido_07.txt --front-only
```

---

## ⚠️ Códigos de Salida del Compilador (`exit codes`)

El compilador `main.py` garantiza códigos de salida limpios sin tracebacks crudos:
- **`0`**: Programa válido y ejecución exitosa de todas las fases solicitadas (con o sin advertencias).
- **`1`**: Error de lenguaje (léxico, sintáctico o semántico E1-E13), archivo no encontrado o peso negativo en runtime.

---

## 🔍 Catálogo de Advertencias (W1 a W3 y R2)

Las advertencias informan al usuario sobre situaciones contextuales anómalas sin detener la compilación ni alterar el código de salida (`exit 0`):

| Código | Categoría | Descripción / Regla |
|:---:|:---|:---|
| **W1** | Semántica | Regla aplicada a otro grafo: la regla itera sobre un grafo distinto al usado en la búsqueda (`buscar ... con Regla`). |
| **W2** | Semántica | Tipo de vía inexistente: comparación `e.tipo == ID` dentro de una regla donde `ID` no existe como tipo de arista en dicho grafo. |
| **W3** | Semántica | Coordenadas fuera de rango geográfico en nodo: latitud $\notin [-90, 90]$ o longitud $\notin [-180, 180]$. |
| **R2** | Runtime A* | Regla sin efecto: la regla invocada en la consulta no modificó el peso de ninguna arista en la búsqueda activa. |

---

## 🔍 Catálogo de Errores Semánticos (E1 a E13)

| Código | Error | Descripción |
|:---:|:---|:---|
| **E1** | Nombre no declarado | Referencia a identificador, variable o entidad no declarada en el ámbito. |
| **E2** | Redeclaración en mismo ámbito | Declaración duplicada de una entidad en el mismo ámbito léxico. |
| **E3** | Peso negativo | Costo de arista negativo ($< 0$), que invalidaría la admisibilidad del algoritmo A*. |
| **E4** | Hora inválida | Formato de hora fuera del rango formal ($HH > 23$ o $MM > 59$). |
| **E5** | Nodo ajeno al grafo en búsqueda | Nodo origen o destino pertenece a un grafo diferente al consultado. |
| **E6** | Heurística inexistente | Invocación en `usando` de una función heurística no registrada. |
| **E7** | Atributo inmutable | Intento de alterar coordenadas geográficas (`lat`, `lon`) de nodos. |
| **E8** | Atributo inexistente | Acceso o modificación de atributos no definidos en la entidad. |
| **E9** | Colisión con distinto tipo | Redeclaración de un identificador existente con diferente categoría. |
| **E10** | Categoría incorrecta | Uso de un símbolo en un contexto reservado para otra categoría. |
| **E11** | Nodo ajeno al grafo en arista | Arista dentro de un grafo intenta conectar nodos de grafos distintos. |
| **E12** | Inconsistencia de unidades | Declaración de aristas con unidades mixtas (`min` y `km`) dentro del mismo grafo. |
| **E13** | Aridad incorrecta en llamada | Invocación de función matemática (`abs`, `sqrt`) con número incorrecto de argumentos. |

---

## 🎓 Temas de Clase vs. Extensiones del Proyecto

Para transparencia académica y facilitar la evaluación docente, se desglosa el alcance conceptual del compilador:

### Conceptos Fundamentales Vistos en Clase
- **Análisis Léxico y Sintáctico formal con ANTLR4:** Especificación de gramáticas libres de contexto (.g4), manejo de precedencia estratificada y resolución de ambigüedades.
- **Árbol de Análisis y Patrón Visitor:** Recorrido dirigido por la sintaxis mediante visitors para análisis semántico y generación de código.
- **Tabla de Símbolos y Gestión de Ámbitos:** Implementación de pila de ámbitos (*scope stack*), comprobación de tipos, detección de variables no declaradas y colisiones léxicas.
- **Generación de Código con `llvmlite.ir.IRBuilder`:** Fundamentos de Asignación Única Estática (SSA Form), tipos flotantes de 64 bits (`double`), instrucciones `fadd`, `fsub`, `fmul`, `fdiv`, `fcmp_ordered`, `uitofp` y enlace a intrínsecas (`@llvm.fabs.f64`, `@llvm.sqrt.f64`).
- **Compilación JIT con MCJIT:** Inicialización de `TargetMachine`, parseo con `llvm.parse_assembly()`, verificación de módulo con `mod.verify()`, compilación Just-In-Time a código máquina ejecutable en la CPU y punteros de función C vía `ctypes`.

### Extensiones del Proyecto PathLang
- **Advertencias Semánticas Contextuales (W1 a W3):** Detección no bloqueante de reglas aplicadas a grafos ajenos, tipos de vía inexistentes y coordenadas fuera de rango geográfico.
- **Aislamiento Dinámico de Pesos y Cruce de Medianoche:** Intérprete semántico de reglas temporales con soporte formal para ventanas horarias con cruce de medianoche (ej. `23:00 a 05:00`) y aislamiento estricto entre consultas (`reset_pesos`).
- **Advertencia Runtime R2:** Aviso no bloqueante cuando una regla de tráfico no altera ninguna arista en la consulta activa.
- **Oráculo Cruzado con Dijkstra (500 grafos conexos):** Validación formal de optimalidad contra una implementación independiente de Dijkstra sobre 500 grafos sintéticos aleatorios conexos.
- **Matriz de Trazabilidad:** Documento formal [tests/MATRIZ_TRAZABILIDAD.md](tests/MATRIZ_TRAZABILIDAD.md) que vincula cada característica del lenguaje con su regla gramatical y caso de prueba representativo.

---

## 👥 Equipo de Desarrollo y Curso
- **Curso:** Teoría de Compiladores (2026-2) — Sección 4889.
- **Docente:** Jose Luis Soncco Alvarez.
- **Entrega:** Hito 3 — Trabajo Final.
