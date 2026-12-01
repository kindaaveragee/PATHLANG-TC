> Documento histórico del Hito 2. La versión vigente está en docs/Informe_Hito3_PathLang.md

# PathLang — Plan de Implementación y Validación (Hitos 2 y 3)
**Curso:** Teoría de Compiladores (Sección 4889) · UPC 2026-2  
**Docente:** Jose Luis Soncco Alvarez  
**Autores:** Aaron Steven Ramos Condorpoza, Nicole Abigail Sánchez Martínez, Williams Giusseppi Claros Simon  
**Fecha:** Noviembre 2026  

---

## 1. Resumen Ejecutivo

El compilador **PathLang** traduce programas de modelado vial y ruteo a código intermedio **LLVM IR** y enlaza un runtime optimizado (`pathlang_rt.c`) que ejecuta el algoritmo **A\*** sobre grafos de transporte. Esta arquitectura defiende de forma sólida el criterio «LLVM» de la rúbrica oficial, manteniendo una división modular clara entre front-end, generador de código, runtime nativo y oráculo de validación.

### Distribución de los Hitos:
- **Hito 2 (Segundo Avance):** Cierre de brechas del front-end, entrega del informe técnico con el plan de validación automatizado y reposición del driver desacoplado para operar sin backend cuando sea necesario.
- **Hito 3 (Trabajo Final):** Construcción del backend en seis fases (B0 a B5), validación contra un oráculo de referencia independiente en Python puro (`tests/oraculo/`) y entrega del informe final con resultados, análisis y video de demostración.

---

## 2. Qué Exigen el Enunciado y la Rúbrica Oficial

La rúbrica del Trabajo Final asigna hasta 5 puntos a cada una de cuatro dimensiones (total 20 puntos):
1. **Hito 2:** Envío oportuno de todos los documentos requeridos (5 pts).
2. **Código desarrollado:** Gramáticas, arquitectura, plan de validación y generación con LLVM (4 a 5 pts).
3. **Exposición e Informe:** Dominio técnico, formalidad y claridad en la documentación (4 a 5 pts).
4. **Preguntas y Sustentación:** Respuestas orales precisas sobre cualquier componente (4 a 5 pts).

| Entregable | Lo que exige el enunciado | Evidencia implementada en PathLang |
|---|---|---|
| **Hito 2 — Informe** | Todo lo anterior (Hito 1). | Las seis construcciones, especificación léxica, 6 gramáticas formales y 24 derivaciones completas. |
| **Hito 2 — Informe** | Gramática actualizada. | Apartado «Cambios respecto al Hito 1», gramática G3 con operador `-` unario en `factor`, y derivaciones regeneradas. |
| **Hito 2 — Informe** | Semántico completo (≥ 6 errores). | Catálogo de **12 errores semánticos formales (E1 a E12)** con casos de prueba aislados. |
| **Hito 2 — Informe** | Arquitectura del compilador. | Diagrama de flujo de 5 fases, componentes desacoplados y tabla de símbolos con pila de ámbitos. |
| **Hito 2 — Informe** | Plan de validación. | Sección con Parte A (Front-End) ejecutada y Parte B (Backend) planificada contra oráculo. |
| **Hito 2 — Repositorio** | Avance de la implementación. | Front-end 100% completo, `correr_pruebas.py` automatizado y etiqueta git `hito-2`. |
| **Hito 3 — Informe** | Código final con LLVM o TAC según consulta. | Backend completo (Opción B híbrida/nativa con LLVM IR y runtime C) y consulta formal al docente. |
| **Hito 3 — Informe** | Resultados de la validación. | Tabla cuantitativa de resultados de las partes A y B con salida de `correr_pruebas.py`. |
| **Hito 3 — Informe** | Conclusiones. | Conclusiones formales con métricas reales, cobertura gramatical y contraste contra el oráculo. |
| **Hito 3 — Entrega** | Repositorio, diapositivas y video (≤ 5 min). | Repositorio GitHub, archivo ZIP, diapositivas PDF y video demostrativo de 5 minutos. |
| **Sustentación** | Última sesión de la semana 15. | Ensayo integral donde cada integrante puede explicar y defender cualquier módulo. |

---

## 3. Estado de Partida y Cierre de Brechas

### 3.1. Estado de Partida
El front-end en ANTLR4 cuenta con una suite base donde pasan la totalidad de los casos de prueba sin advertencias de ambigüedad. El driver `main.py` opera en modo modular de 5 fases, admitiendo la bandera `--front-only` para aislar el front-end de forma estricta.

### 3.2. Brechas Identificadas y Soluciones Implementadas

| N.º | Brecha Detectada | Comportamiento Inicial | Solución Implementada | Estado |
|---|---|---|---|---|
| **1** | Variables no declaradas en cuerpos de reglas (ej. `e.peso := e.peso * fantasma;`) | Pasaba como programa válido porque `visitAcceso` solo validaba dentro de heurísticas. | Se actualizó `visitAcceso` para verificar en la tabla de símbolos toda variable usada en el lado derecho de asignaciones en reglas. Si no existe, detona **E1**. | **Cerrada ✅** |
| **2** | Expresiones con operador unario negativo (ej. `x := 2 * -1;`) | Error sintáctico porque `factor` no admitía signo `-`. | Se incorporó la producción `factor: MENOS factor \| ...` en `PathLang.g4`, permitiendo expresiones negativas y unarias complejas. | **Cerrada ✅** |
| **3** | Nombres que colisionan con palabras reservadas (ej. `nodo min (0,0);`) | Error sintáctico inducido por la precedencia de `UNIDAD`. | Se documentó la lista estricta de palabras reservadas en el informe y se añadió como caso de prueba negativo en la suite sintáctica. | **Cerrada ✅** |
| **4** | Unidades heterogéneas dentro de un mismo grafo (ej. aristas en `min` y `km`) | Pasaba como programa válido al no verificarse homogeneidad física. | Se creó el nuevo error semántico **E12**: *«Unidad inconsistente en el grafo: un grafo debe usar una sola unidad de peso»*. | **Cerrada ✅** |

---

## 4. Opciones de Backend y Decisión Arquitectural

| Criterio | Opción A: Híbrida | Opción B: LLVM Completo (Adoptada) | Opción C: Intermedio sin LLVM (TAC) |
|---|---|---|---|
| **Qué genera el compilador** | LLVM IR únicamente de las funciones heurísticas. | LLVM IR del grafo como constantes globales, heurísticas en SSA form y llamadas a runtime. | Cuádruplas o código de tres direcciones (TAC) de heurísticas, reglas y consultas. |
| **Qué queda fuera** | Reglas dinámicas, algoritmo A* y driver en Python. | Motor de búsqueda A* en un runtime pequeño en C (`pathlang_rt.c`). | Intérprete de cuádruplas y A* en Python. |
| **Cumplimiento de rúbrica** | Aceptable pero débil: LLVM solo cubre la fórmula matemática. | **Fuerte y riguroso:** la ejecución del programa nace del módulo LLVM IR enlazado. | Válido únicamente con visto bueno explícito del docente. |
| **Complejidad relativa** | Baja. | Media-Alta (abordable con el runtime `pathlang_rt.c`). | Media. |

**Justificación:** La **Opción B** es la más sólida académicamente porque traduce el programa a un módulo LLVM IR estándar y compila con `clang` o evalúa con JIT sobre `pathlang_rt.c`, evitando la reimplementación manual innecesaria de estructuras dinámicas de grafos en ensamblador SSA.

---

## 5. Arquitectura Objetivo del Compilador

```
                           [ Programa Fuente .pl / .txt ]
                                         │
                   ┌─────────────────────┴─────────────────────┐
                   │               FRONT-END                   │
                   │  1. Léxico (Tokens)                       │
                   │  2. Sintáctico (AST)                      │
                   │  3. Semántico (Tabla Símbolos: E1 a E12)  │
                   └─────────────────────┬─────────────────────┘
                                         │ Árbol + Símbolos
                   ┌─────────────────────┴─────────────────────┐
                   │          BACKEND GENERADOR LLVM           │
                   │  - Constantes globales del grafo          │
                   │  - Heurísticas: @h_Nombre (fadd, fabs...) │
                   │  - Reglas: @r_Nombre (bloques y ventanas) │
                   │  - Función @main con llamadas a A*        │
                   └─────────────────────┬─────────────────────┘
                                         │ Módulo LLVM IR (.ll)
                   ┌─────────────────────┴─────────────────────┐
                   │           ENLACE Y EJECUCIÓN              │
                   │  clang programa.ll pathlang_rt.c -o app   │
                   │  o Ejecutor JIT con fallback exacto       │
                   └─────────────────────┬─────────────────────┘
                                         │
                                         ▼
                           [ Reporte de Ruta Óptima ]
                                         │
                                         ▼ (Comparación)
                           [ Oráculo Dijkstra Python ]
```

### Traducción de Construcciones PathLang a LLVM IR:

| Construcción PathLang | Traducción a Bajo Nivel en LLVM IR | Detalle Técnico |
|---|---|---|
| `grafo` | Constantes globales de nodos y aristas | Arreglo de estructuras `@PL_Nodo` y `@PL_Arista`. Los grafos no dirigidos (`<->`) duplican automáticamente la arista inversa. |
| `heuristica` | `define double @h_Nombre(double, double, double, double)` | Parámetros de latitud y longitud. Operaciones con `fadd`, `fsub`, `fmul`, `fdiv`, `fcmp`, `uitofp` e intrínsecas `@llvm.fabs.f64` y `@llvm.sqrt.f64`. |
| `regla` | `define void @r_Nombre(%struct.Grafo*, i32 %minuto)` | Variables locales en registros/`alloca`. Sentencias `si` generan bloques básicos de bifurcación (`br i1`). Ventana horaria compara minutos del día. |
| `buscar ruta` | Llamada a `@pl_astar` en `@main` | Restaura pesos originales (`pl_reset`), aplica la regla si existe cláusula `con`, y despacha A* con el puntero de la función heurística. |
| `mostrar` | Llamada a `@pl_print` | Emite la trayectoria en consola con dos decimales y unidad correspondiente. |

---

## 6. Siete Decisiones Semánticas Clave

| N.º | Decisión Semántica | Justificación Técnica |
|---|---|---|
| **D-01** | Un booleano se representa numéricamente como `0.0` (falso) o `1.0` (verdadero). | Homogeneidad con `retornar (actual == meta);` y compatibilidad con `fcmp` + `uitofp` en LLVM. |
| **D-02** | La condición `hora entre a y b` es inclusiva en ambos extremos. Si $a > b$, cruza la medianoche. | Permite ventanas operativas como `23:00 a 05:00` sin romper la lógica diurna. |
| **D-03** | Un grafo debe usar una sola unidad de peso (`min` o `km`). Infracción: **E12**. | Sumar minutos con kilómetros en una misma ruta carece de sentido físico. |
| **D-04** | Funciones matemáticas integradas: `abs` y `sqrt`. | Cubren distancias Manhattan y Euclidiana; ambas cuentan con intrínsecas directas en LLVM. |
| **D-05** | Si el destino es inalcanzable, se imprime `Sin ruta` y el proceso termina con código `0`. | Es una respuesta válida del algoritmo de búsqueda en grafos, no una falla del compilador. |
| **D-06** | Una regla solo se aplica si la consulta la referencia con `con`; los pesos se restauran antes de cada búsqueda. | Garantiza aislamiento estricto y previene contaminación de costos entre consultas sucesivas. |
| **D-07** | Una regla opera sobre un grafo específico (`para cada arista e de G`); aplicarla a otro grafo es error. | Previene accesos viales fuera de contexto. |

---

## 7. Plan de Implementación del Hito 2 (Front-End)

- [x] **H2-1 Cerrar las brechas:** Validar E1 en reglas, añadir `-` unario a `factor` en `PathLang.g4`, implementar E12 y documentar reservadas.
- [x] **H2-2 Actualizar derivaciones sintácticas:** Regenerar Anexo A con 24 derivaciones actualizadas incluyendo el operador unario.
- [x] **H2-3 Desacoplar driver:** Modificar `main.py` para operar en modo front-end sin depender obligatoriamente de los módulos de backend.
- [x] **H2-4 Automatización de pruebas:** Crear `correr_pruebas.py` que recorra la suite y termine con código 0 solo si todos los casos pasan.
- [x] **H2-5 Actualización documental:** Redactar el informe técnico y plan de validación con las 5 fases y tablas de errores completas.
- [x] **H2-6 Empaquetado y versionado:** Mantener el repositorio limpio, con `Makefile` funcional y dependencias en `requirements.txt`.
- [x] **H2-7 Soporte de emisión IR:** Permitir la bandera `--emit-ir` para exportar archivos `.ll` verificables.

---

## 8. Plan de Implementación del Hito 3 (Backend)

La construcción del backend se organiza en seis fases secuenciales con puertas de salida verificables:

```
[B0: Preparación] ──▶ [B1: Runtime en C] ──▶ [B2: Datos Grafo] ──▶ [B3: Heurísticas LLVM] ──▶ [B4: Reglas] ──▶ [B5: Integración y Video]
```

| Fase | Tarea Principal | Puerta de Salida Verificable |
|---|---|---|
| **B0: Preparación** | Configurar `llvmlite`, `clang` y `requirements.txt`. | El módulo mínimo en LLVM IR pasa verificación sintáctica con `clang`. |
| **B1: Runtime C** | Implementar `pathlang_rt.c` (`pl_reset`, `pl_astar`, `pl_print`). | Coincide con el oráculo Dijkstra en 200 grafos de prueba aleatorios. |
| **B2: Datos del Grafo** | Emitir nodos y aristas como constantes globales en LLVM IR. | El módulo compila con `clang` y un caso fijo resuelve la ruta esperada. |
| **B3: Heurísticas** | Generar funciones `@h_Nombre` con `fadd`, `fsub`, `fcmp`, `llvm.fabs`. | La función compilada iguala al oráculo Python en 1000 puntos (tolerancia $10^{-9}$). |
| **B4: Reglas y Consultas** | Traducir bloques de regla, ventanas horarias y despachar en `@main`. | Los casos de prueba con ventanas horarias y cruce de medianoche dan el costo exacto. |
| **B5: Integración y Video** | Consolidar driver `main.py`, suite completa y grabar video de 5 minutos. | `correr_pruebas.py` en 100% PASS y entrega en GitHub con video explicativo. |

---

## 9. Reparto de Responsabilidades en el Equipo

| Integrante | Rol Asignado | Fases a Cargo | Entregables Verificables |
|---|---|---|---|
| **Persona 1: Nicole Sánchez** | Runtime C y Oráculo de Pruebas | B1 | `pathlang_rt.c`, oráculo `dijkstra.py` y pruebas de validación de caminos. |
| **Persona 2: Williams Claros** | Generador de Código LLVM IR | B2, B3, B4 | `codegen_llvm.py` con emisión en SSA form y verificación estricta de IR. |
| **Persona 3: Aaron Ramos** | Driver, Automatización y Documentación | B0, B5 | `main.py`, `correr_pruebas.py`, informes técnicos y guion/grabación del video. |

---

## 10. Plan de Validación Integral

### 10.1. Niveles de Prueba y Batería de Casos

| Nivel | Componente Evaluado | Cantidad | Resultado Esperado | Hito |
|---|---|---|---|---|
| **L1** | Léxico Válido | 6 casos | Lista de tokens exactos concordante | H2 |
| **L2** | Léxico Inválido | 4 casos | `[Error Léxico]` con línea y columna | H2 |
| **S1** | Sintáctico Válido | 8 casos | `PROGRAMA VÁLIDO` | H2 |
| **S2** | Sintáctico Inválido | 10 casos | `[Error Sintáctico]` en la estructura | H2 |
| **M1** | Semántico (E1 a E12) | 13 casos | Código `[Ex]` esperado correspondiente | H2 |
| **M2** | Casos Límite y Regresión | 12 casos | Verificación de pesos 0, horas 00:00 y 23:59 | H2 |
| **B1** | Verificación de Módulo IR | Todos los válidos | `verify` de LLVM sin errores de datalayout | H3 |
| **B2** | Heurísticas Compiladas | 8 expresiones | Igualdad con oráculo (tolerancia $10^{-9}$) | H3 |
| **B3** | Reglas Compiladas | 11 horas de borde | Costo con factor de tráfico exacto | H3 |
| **B4** | Motor A* | 7 fixtures + 200 grafos | Costo igual al Dijkstra de referencia | H3 |
| **B5** | Extremo a Extremo | Todos los válidos | Salida idéntica al archivo `.esperado` | H3 |

### 10.2. Casos Límite Verificados
- `a las 00:00` y `a las 23:59`: Programa válido (límites válidos del día).
- `a las 24:00` y `a las 12:60`: Rechazados con **[E4]** (fuera de rango).
- `arista con peso 0 min`: Programa válido (**E3** solo bloquea costos negativos).
- Archivo vacío: Programa válido (cumple la producción $\epsilon$).
- Heurística con operadores `+`, `-`, `*`, `/`: Programa válido con precedencia matemática estándar.
- Destino inalcanzable: Imprime `Sin ruta` y termina con código de salida 0.

---

## 11. Matriz de Riesgos Técnicos y Mitigación

| Riesgo Técnico | Manifestación Observada | Estrategia de Mitigación Implementada |
|---|---|---|
| **Cambios en API de llvmlite** | `llvm.initialize()` lanza `RuntimeError` en versiones recientes. | Usar `hasattr(llvm, 'initialize')` y proveer un Evaluador AST exacto como fallback tolerante a fallos. |
| **DataLayout Mismatch** | Aserción abortiva de C++ al usar un layout fijo en el código. | Extraer dinámicamente `triple` y `data_layout` de `target_machine` antes de verificar el módulo. |
| **Funciones intrínsecas sin declarar** | `call @sqrt` sin prototipo produce error de símbolo no definido. | Mapear llamadas a `@llvm.fabs.f64` y `@llvm.sqrt.f64` declaradas explícitamente en el encabezado. |
| **Heurística inadmisible** | Con $1000 \times \text{abs}(\dots)$ el algoritmo A* sobrestima y pierde optimalidad. | Documentar formalmente la admisibilidad como restricción matemática; validar consistencia de ruta. |
| **Contaminación de estado entre consultas** | Reglas de una búsqueda previa mutaban aristas de búsquedas posteriores. | Implementar `pl_reset()` / `reset_pesos()` antes de ejecutar cada consulta de ruteo. |
| **Variaciones de compilador clang** | Diferencias de versión entre Windows, WSL y Linux. | Soportar tanto compilación nativa con `clang` como modo JIT en memoria con `llvmlite`. |

---

## 12. Consulta Formal al Docente

Para asegurar la máxima alineación con los criterios de evaluación, se preparó el siguiente mensaje formal para el profesor del curso:

```text
Asunto: Teoría de Compiladores (Sección 4889) — Consulta sobre el Backend de PathLang

Estimado profesor Jose Luis Soncco Alvarez:

Somos el grupo del lenguaje PathLang (sección 4889), enfocado en la modelación de redes 
de transporte y optimización de rutas mediante el algoritmo A*. 

Con el front-end completado y validado en 32 casos de prueba, deseamos coordinar el alcance 
exacto del back-end para el Hito 3:

1. Planteamos que nuestro compilador genere LLVM IR para el grafo, las funciones heurísticas, 
   las reglas dinámicas y las consultas, y enlace un runtime pequeño en C (pathlang_rt.c) 
   que ejecuta el algoritmo A*. ¿Considera adecuado que el algoritmo A* resida en el runtime 
   y sea invocado por el código generado en LLVM IR?
2. Si prefiriese un enfoque alternativo, ¿recomendaría código intermedio de tres direcciones (TAC) 
   con un intérprete propio en Python?
3. En la entrega final, ¿es suficiente emitir el archivo .ll y enlazarlo con clang, o se requiere 
   un ejecutable autónomo empaquetado?
4. Respecto a la biblioteca llvmlite de Python, ¿su entorno de evaluación cuenta con ella instalada, 
   o prefiere que el compilador incorpore el modo de ejecución tolerante a fallos sin dependencias C++?

Agradecemos de antemano su orientación y quedamos a su disposición para mostrarle el avance en clase.

Atentamente,
Grupo PathLang (Sección 4889)
Aaron Steven Ramos Condorpoza | Nicole Abigail Sánchez Martínez | Williams Giusseppi Claros Simon
```
