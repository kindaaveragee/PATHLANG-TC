# INFORME DEL TRABAJO FINAL (HITO 3)
## Compilador PathLang: Lenguaje de Dominio Específico para Modelado de Grafos de Transporte, Optimización Heurística y Generación de Código con LLVM

---

**Universidad:** Universidad Peruana de Ciencias Aplicadas (UPC)  
**Facultad:** Ingeniería  
**Carrera:** Ciencias de la Computación  
**Curso:** Teoría de Compiladores  
**Sección:** 4889  
**Docente:** Jose Luis Soncco Alvarez  
**Ciclo Académico:** 2026-2  

**Integrantes del Equipo de Trabajo:**
- **Ramos Condorpoza, Aaron Steven** — Código: `u20231g696`
- **Sánchez Martínez, Nicole Abigail** — Código: `u202419766`
- **Claros Simon, Williams Giusseppi** — Código: `u202312907`

**Repositorio GitHub:** [https://github.com/Aaron2040/PathLang](https://github.com/Aaron2040/PathLang)  
**Video de Demostración del Compilador:** [https://youtu.be/_2tjbTFqUmE](https://youtu.be/_2tjbTFqUmE)  

---

## Contenido

1. **Problemática y motivación**
2. **Objetivos del proyecto**
3. **Construcción del lenguaje**
   - 3.1. Declaración del grafo
   - 3.2. Declaración de heurísticas
   - 3.3. Asignación y expresiones
   - 3.4. Reglas y sentencias selectivas
   - 3.5. Sentencias iterativas
   - 3.6. Consultas de ruteo y salida
4. **Analizador Léxico**
5. **Analizador Sintáctico**
6. **Analizador Semántico y Catálogo de Errores (E1 a E13)**
7. **Arquitectura del compilador**
   - 7.1. Componentes del sistema
   - 7.2. Flujo completo de compilación y ejecución (5 fases)
   - 7.3. Tabla de símbolos con pila de ámbitos y registro de AST
8. **Plan de validación del compilador**
   - 8.1. Niveles de prueba y matriz de 106 casos
   - 8.2. Procedimiento automatizado de validación (`correr_pruebas.py` y `Makefile`)
   - 8.3. Criterios de aceptación
9. **Generación de código intermedio (LLVM IR) y ejecución del backend**
   - 9.1. Naturaleza del proyecto y justificación del diseño híbrido
   - 9.2. Generador de código LLVM IR con `llvmlite.ir.IRBuilder` (`codegen_llvm.py`)
   - 9.3. Compilación JIT nativa y mecanismo tolerante a fallos (Fallback AST)
   - 9.4. Intérprete AST de reglas dinámicas de tráfico (`runtime_astar.py`)
   - 9.5. Motor de búsqueda A* nativo y reporte de optimización
10. **Resultados de la validación del compilador**
    - 10.1. Resumen cuantitativo de resultados (106 casos de prueba)
    - 10.2. Evidencias del front-end (pruebas léxicas, sintácticas y semánticas)
    - 10.3. Evidencias de generación de código LLVM IR con IRBuilder (`salida/`)
    - 10.4. Resultados del oráculo independiente (Dijkstra, A* y tolerancia JIT vs AST)
    - 10.5. Evidencias de ejecución del motor A* y resolución de rutas
11. **Conclusiones**
12. **Anexos**
    - 12.1. Anexo A: Derivaciones más a la izquierda (24 derivaciones)
    - 12.2. Anexo B: Pruebas del analizador y registros de consola
13. **Referencias bibliográficas**

---

## 1. Problemática y motivación

La implementación convencional de algoritmos de optimización de rutas espaciales —como el algoritmo de búsqueda heurística **A\***— sobre redes de transporte reales exige a los ingenieros de software una constante y propensa a errores manipulación de bajo nivel. En los lenguajes de propósito general (C, C++, Java, Python), la lógica matemática pura del ruteo queda dispersa entre la gestión manual de colas de prioridad (min-heaps), arreglos de adyacencia de grafos, transformaciones de coordenadas de latitud y longitud, y la inyección condicional de costos variables dependientes del tiempo (tales como la congestión en horas punta o restricciones de velocidad por tipo de vía).

Esta sobrecarga técnica no solo oscurece el modelo matemático y ralentiza la innovación en sistemas de transporte inteligente, sino que introduce vulnerabilidades críticas: aristas con pesos negativos no controlados que invalidan la propiedad de admisibilidad del algoritmo A*, colisiones de nombres entre redes de transporte disjuntas, desajustes en el formato de ventanas temporales y alteraciones accidentales de las coordenadas geográficas de los nodos de la red.

Para resolver de manera definitiva esta limitación, se diseñó e implementó **PathLang**, un Lenguaje de Dominio Específico (*Domain-Specific Language* — DSL) declarativo de alto nivel, equipado con un compilador formal de cinco fases. PathLang eleva la teoría de grafos, la definición de funciones heurísticas admisibles, las reglas dinámicas de tráfico temporal y las consultas de búsqueda a construcciones sintácticas nativas de primer nivel. De este modo, los desarrolladores se concentran exclusivamente en la lógica matemática y las condiciones de la red vial, mientras que el compilador se encarga de la verificación semántica rigurosa, la generación de código intermedio optimizado con **LLVM IR** para las funciones matemáticas heurísticas y la ejecución eficiente de las consultas espaciales sobre un motor A* nativo.

---

## 2. Objetivos del proyecto

### 2.1. Objetivo General
Construir un compilador de extremo a extremo para el lenguaje **PathLang**, capaz de procesar programas fuente orientados a redes de transporte, validar estricta y contextualmente sus restricciones semánticas, generar código intermedio estándar en formato **LLVM IR** para las funciones heurísticas, e interpretar dinámicamente las reglas temporales para resolver rutas óptimas mediante el algoritmo **A\***.

### 2.2. Objetivos Específicos
1. **Front-End Formal:** Implementar con ANTLR4 las fases de análisis léxico y sintáctico mediante gramáticas independientes del contexto libres de ambigüedad, aplicando notación estratificada para precedencias y llaves obligatorias para eliminar conflictos gramaticales.
2. **Análisis Semántico Contextual:** Desarrollar un evaluador semántico basado en el patrón *Visitor* y una tabla de símbolos con pila de ámbitos (*scope stack*), capaz de detectar y reportar formalmente **13 errores semánticos contextuales (E1 a E13)**, cubriendo el catálogo completo de restricciones del lenguaje.
3. **Generación de Código con LLVM IR y Arquitectura Híbrida:** Diseñar un generador de código intermedio mediante `llvmlite.ir.IRBuilder` (`codegen_llvm.py`) que traduzca las funciones heurísticas matemáticas a instrucciones LLVM en formato de Asignación Única Estática (SSA Form: `fsub`, `fadd`, `fmul`, `fdiv`, `fcmp`, `uitofp`) y enlaces a funciones intrínsecas (`@llvm.fabs.f64`, `@llvm.sqrt.f64`), verificado con `llvm.parse_assembly()` y `verify()`. La adopción de esta arquitectura híbrida (heurísticas en LLVM IR + JIT, y topología/reglas/A* en Python) fue formalmente indicada y aprobada por el docente [ANEXAR constancia].
4. **Backend de Ejecución Dinámico:** Implementar un motor de búsqueda A* con cola de prioridades nativa acoplado a un intérprete AST para las reglas de tráfico dinámico, soportando ventanas horarias (`hora entre T1 y T2`), operadores relacionales, cruces de medianoche y mutaciones controladas de pesos viales.
5. **Aseguramiento de Calidad:** Validar el compilador mediante una suite automatizada de **106 casos de prueba exhaustivos** (24 programas válidos completos, 6 errores léxicos, 14 sintácticos, 20 semánticos exactos, 7 pruebas de advertencias W1-W3/R2 y 35 pruebas de oráculo backend independiente con 500 grafos, contraste JIT vs AST en 1000 puntos y verificación formal de LLVM IR), orquestados con `correr_pruebas.py` y `Makefile`.

---

## 3. Construcción del lenguaje

PathLang introduce construcciones sintácticas limpias y orientadas al dominio de las redes espaciales y el ruteo dependiente del tiempo.

### 3.1. Declaración del grafo
Define redes de transporte compuestas por nodos geográficos inmutables y aristas ponderadas. Se admite la declaración de grafos dirigidos (`dirigido`) o no dirigidos por defecto.

| N.º | Ejemplo de Código PathLang | Descripción |
|---|---|---|
| 1 | `grafo Lima dirigido { }` | Estructura de grafo dirigido vacío. |
| 2 | `nodo A (-12.043, -77.028);` | Declaración de nodo con latitud y longitud. |
| 3 | `arista A -> B : 15 min tipo avenida;` | Arista dirigida con peso temporal y tipo de vía. |
| 4 | `arista Centro <-> Norte : 5.5 km;` | Arista bidireccional ponderada en distancia. |
| 5 | `grafo Cusco { nodo A (0, 0); nodo B (1, 1); arista A -> B : 3 km; }` | Grafo completo no dirigido con nodos y aristas. |

### 3.2. Declaración de heurísticas
Una heurística es una función matemática con dos parámetros formales (`actual` y `meta`) que estima el costo restante hacia el destino.

| N.º | Ejemplo de Código PathLang | Descripción |
|---|---|---|
| 1 | `heuristica Cero(actual, meta) { retornar 0; }` | Heurística nula (transforma A* en el algoritmo de Dijkstra). |
| 2 | `heuristica Manhattan(actual, meta) { retornar abs(actual.lat - meta.lat); }` | Distancia Manhattan con llamada intrínseca `abs`. |
| 3 | `heuristica Ponderada(g, h) { retornar g + h * 2; }` | Expresión aritmética con precedencia de operadores. |
| 4 | `heuristica Escala(actual, meta) { retornar (actual.lat - meta.lat) * 2; }` | Diferencia entre paréntesis escalada por factor constante. |
| 5 | `heuristica EsMeta(actual, meta) { retornar (actual == meta); }` | Expresión relacional booleana mapeada a valor numérico. |

### 3.3. Asignación y expresiones
Permiten calcular valores intermedios y actualizar atributos dinámicos utilizando el operador de asignación `:=`.

| N.º | Ejemplo de Código PathLang | Descripción |
|---|---|---|
| 1 | `costo_g := 0;` | Asignación numérica simple a variable local. |
| 2 | `e.peso := 20;` | Asignación directa al atributo mutable de una arista. |
| 3 | `f_score := costo_g + estimacion_h * 2;` | Evaluación con precedencia (`*` antes que `+`). |
| 4 | `es_meta := (nodo_actual == nodo_destino);` | Asignación de resultado relacional entre paréntesis. |
| 5 | `h := abs(actual.lat - meta.lat);` | Asignación del valor devuelto por función matemática. |

### 3.4. Reglas y sentencias selectivas
Las reglas agrupan sentencias condicionadas a factores de tráfico o ventanas temporales nativas (`hora entre ... y ...`).

| N.º | Ejemplo de Código PathLang | Descripción |
|---|---|---|
| 1 | `regla Tarde { si hora entre 17:00 y 19:00 entonces { factor := 2; } sino { factor := 1; } }` | Condicional doble con ventana de tiempo. |
| 2 | `regla Buscar { si (nodo_actual == destino) entonces { encontrado := 1; } }` | Condicional simple con igualdad relacional. |
| 3 | `regla Costo { si (costo_tentativo < costo_g) entonces { costo_g := costo_tentativo; } }` | Actualización selectiva de costo mínimo. |
| 4 | `regla Nocturna { si hora entre 23:00 y 05:00 entonces { factor := 3; } }` | Ventana horaria que cruza la medianoche. |
| 5 | `regla Prioridad { si (es_meta == 1) entonces { si (costo_g < limite) entonces { f_score := costo_g; } } sino { f_score := 0; } }` | Condicionales anidados con resolución inequívoca de `sino`. |

### 3.5. Sentencias iterativas
Permiten explorar exhaustivamente los elementos de una red vial mediante bloques `para cada`.

| N.º | Ejemplo de Código PathLang | Descripción |
|---|---|---|
| 1 | `para cada arista e de Lima { e.peso := e.peso * 2; }` | Itera sobre todas las aristas duplicando su peso. |
| 2 | `para cada nodo n de Lima { visitado := 1; }` | Itera sobre todos los nodos del grafo objetivo. |
| 3 | `para cada arista e de Lima { si (e.tipo == avenida) entonces { e.peso := e.peso * 1.5; } }` | Iterador con filtro selectivo por tipo de vía. |
| 4 | `para cada arista e de Lima { si hora entre 18:00 y 20:00 entonces { e.peso := e.peso + 10; } }` | Sobrecarga de peso durante ventana horaria. |
| 5 | `para cada nodo n de Lima { para cada arista e de Lima { e.peso := e.peso * 1.1; } }` | Bucles anidados de exploración y ajuste. |

### 3.6. Consultas de ruteo y salida
Instruyen la búsqueda formal del camino óptimo mediante la directiva `buscar ruta`, permitiendo modificadores de tráfico y horas de consulta.

| N.º | Ejemplo de Código PathLang | Descripción |
|---|---|---|
| 1 | `buscar ruta r desde Inicio hasta Fin en Lima usando Manhattan a las 18:00;` | Búsqueda A* con hora específica de salida. |
| 2 | `buscar ruta r desde A hasta B en Lima usando Euclideana con trafico;` | Búsqueda aplicando una regla de tráfico. |
| 3 | `buscar ruta r desde A hasta B en Lima usando Manhattan con trafico a las 08:30;` | Búsqueda con regla y hora simultáneamente. |
| 4 | `buscar ruta r desde A hasta B en Lima usando Cero;` | Búsqueda mínima sin modificadores (Dijkstra). |
| 5 | `mostrar r;` | Imprime el reporte formateado de la ruta encontrada. |

---

## 4. Analizador Léxico

El analizador léxico fue implementado en `PathLang.g4` aprovechando la potencia del motor de autómatas de **ANTLR4** (Parr, 2013). La especificación léxica sigue una rigurosa ordenación de patrones para evitar ambigüedades:
1. **Precedencia de Palabras Reservadas:** Las palabras clave del lenguaje (`grafo`, `nodo`, `heuristica`, `buscar`, etc.) se declaran antes que el token de identificador general `ID`. Debido a la regla de *máxima coincidencia* (*longest match*) y prioridad de orden de ANTLR4, el lexema `nodo` se clasifica como palabra reservada `NODO`, mientras que `nodos` se reconoce correctamente como `ID`.
2. **Literales Numéricos sin Signo:** El token `NUM` reconoce secuencias enteras o decimales positivas (`[0-9]+ ('.' [0-9]+)?`). El signo negativo `-` se tokeniza como un operador independiente `MENOS`. Esto permite que una expresión como `e.peso - 1` sea interpretada inequívocamente como una resta binaria y no como una yuxtaposición inválida con un número con signo.
3. **Formato Nativo de Hora:** El token `HORA` captura el patrón exacto `[0-9][0-9] ':' [0-9][0-9]`. De este modo, cadenas como `17:00` constituyen un único token atómico en lugar de tres tokens independientes (`17`, `:` y `00`).
4. **Operadores Compuestos:** Los operadores de asignación `:=`, flechas `->`, `<->`, y comparadores relacionales `==`, `!=`, `<=`, `>=` preceden a sus contrapartes simples `:`, `<`, `>`, garantizando que no se fragmenten en caracteres individuales.

### Tabla 1: Especificación de Tokens y Expresiones Regulares de PathLang

| Token | Expresión Regular (ANTLR4) | Ejemplos de Lexemas |
|---|---|---|
| `GRAFO`, `DIRIGIDO`, `NODO`, `ARISTA`, `TIPO` | `'grafo'`, `'dirigido'`, `'nodo'`, `'arista'`, `'tipo'` | `grafo`, `dirigido`, `nodo`, `arista`, `tipo` |
| `HEURISTICA`, `RETORNAR`, `REGLA`, `SI`, `ENTONCES`, `SINO` | `'heuristica'`, `'retornar'`, `'regla'`, `'si'`, `'entonces'`, `'sino'` | `heuristica`, `retornar`, `regla`, `si`, `entonces`, `sino` |
| `HORA_KW`, `ENTRE`, `Y`, `PARA`, `CADA`, `DE` | `'hora'`, `'entre'`, `'y'`, `'para'`, `'cada'`, `'de'` | `hora`, `entre`, `y`, `para`, `cada`, `de` |
| `BUSCAR`, `RUTA`, `DESDE`, `HASTA`, `EN`, `USANDO`, `CON`, `MOSTRAR` | `'buscar'`, `'ruta'`, `'desde'`, `'hasta'`, `'en'`, `'usando'`, `'con'`, `'mostrar'` | `buscar`, `ruta`, `desde`, `hasta`, `en`, `usando`, `con`, `mostrar` |
| `A_LAS` | `'a' [ \t]+ 'las'` | `a las` |
| `UNIDAD` | `'min' \| 'km'` | `min`, `km` |
| `HORA` | `[0-9][0-9] ':' [0-9][0-9]` | `17:00`, `08:30`, `23:59` |
| `NUM` | `[0-9]+ ('.' [0-9]+)?` | `4`, `2.5`, `12.046` |
| `FLECHA` | `'->' \| '<->'` | `->`, `<->` |
| `ASIGNA` | `':='` | `:=` |
| `OPREL` | `'==' \| '!=' \| '<=' \| '>=' \| '<' \| '>'` | `==`, `!=`, `<=`, `>=`, `<`, `>` |
| `MAS`, `MENOS`, `POR`, `DIV` | `'+'`, `'-'`, `'*'`, `'/'` | `+`, `-`, `*`, `/` |
| `DOSP`, `PUNTOYCOMA`, `COMA`, `PUNTO` | `':'`, `';'`, `','`, `'.'` | `:`, `;`, `,`, `.` |
| `PAR_A`, `PAR_C`, `LLAVE_A`, `LLAVE_C` | `'('`, `')'`, `'{'`, `'}'` | `(`, `)`, `{`, `}` |
| `ID` | `[a-zA-Z_][a-zA-Z_0-9]*` | `Lima`, `A`, `Manhattan`, `HoraPunta`, `e` |
| `COMENTARIO` | `'//' ~[\r\n]* -> skip` | Comentarios descartados |
| `WS` | `[ \t\r\n]+ -> skip` | Espacios y saltos omitidos |

---

## 5. Analizador Sintáctico

La gramática libre de contexto de PathLang está estructurada en seis módulos sintácticos diseñados para garantizar derivaciones deterministas y ausencia total de ambigüedades (Aho et al., 2006).

### Decisiones de Diseño Gramatical:
1. **Eliminación de la Ambigüedad del *Dangling-Else*:** Todas las sentencias compuestas (`grafo`, `heuristica`, `regla`, `si`, `sino`, `para cada`) exigen obligatoriamente delimitadores de bloque entre llaves `{ ... }`. De este modo, cada cláusula `sino` se vincula inequívocamente con el bloque `si` inmediato anterior, erradicando conflictos clásicos de emparejamiento.
2. **Estratificación por Precedencia de Operadores:** Las expresiones aritméticas y relacionales se estructuran en no terminales ordenados jerárquicamente:
   $$\text{expr (comparación)} \to \text{suma (+, -)} \to \text{termino (*, /)} \to \text{factor (unidades básicas)}$$
   La recursión por la izquierda dentro de cada nivel asegura la asociatividad por la izquierda estándar de las matemáticas sin recurrir a reglas ambiguas como $E \to E + E \mid E * E$.
3. **Manejo Explícito de Opciones Vacías ($\epsilon$):** Las partes opcionales (`dirigidoOpt`, `tipoOpt`, `sinoOpt`, `conOpt`, `horaOpt`) se definen formalmente con alternativas vacías $\epsilon$, permitiendo que el árbol sintáctico generado por ANTLR4 mapee fielmente las derivaciones teóricas de clase.

```
programa → sentencias
sentencias → sentencia sentencias | ε
sentencia → declGrafo | declHeuristica | declRegla | busqueda | mostrar

Gramática 1: Declaraciones del Grafo
declGrafo → grafo id dirigidoOpt { elementos }
dirigidoOpt → dirigido | ε
elementos → elemento elementos | ε
elemento → declNodo | declArista
declNodo → nodo id ( coord , coord ) ;
coord → - num | num
declArista → arista id flecha id : peso unidad tipoOpt ;
peso → - num | num
tipoOpt → tipo id | ε

Gramática 2: Heurísticas
declHeuristica → heuristica id ( id , id ) { retornar expr ; }

Gramática 3: Asignación y Expresiones
asignacion → acceso := expr ;
expr → expr oprel suma | suma
suma → suma + termino | suma - termino | termino
termino → termino * factor | termino / factor | factor
factor → num | llamada | acceso | ( expr )
llamada → id ( argumentos )
argumentos → expr masArgumentos | ε
masArgumentos → , expr masArgumentos | ε
acceso → id atributoOpt
atributoOpt → . atributo | ε
atributo → id | tipo

Gramática 4: Reglas y Sentencias Selectivas
declRegla → regla id bloque
bloque → { instrucciones }
instrucciones → instruccion instrucciones | ε
instruccion → siInstr | paraInstr | asignacion
siInstr → si condicion entonces bloque sinoOpt
sinoOpt → sino bloque | ε
condicion → hora entre tiempo y tiempo | expr

Gramática 5: Sentencias Iterativas
paraInstr → para cada tipoElemento id de id bloque
tipoElemento → arista | nodo

Gramática 6: Consultas de Ruteo y Salida
busqueda → buscar ruta id desde id hasta id en id usando id conOpt horaOpt ;
conOpt → con id | ε
horaOpt → A_LAS tiempo | ε
mostrar → mostrar id ;
```

---

## 6. Analizador Semántico y Catálogo de Errores (E1 a E13)

El analizador semántico (`semantico.py`) se implementa siguiendo el patrón de diseño **Visitor** sobre la clase base generada `PathLangVisitor`. Su responsabilidad es verificar la consistencia del programa respecto a las reglas del dominio de transporte y la admisibilidad del algoritmo A*, poblando la **Tabla de Símbolos** con información de tipos y ámbitos.

A diferencia del Hito 2 donde se contaba con una verificación preliminar, el compilador actual implementa y valida de forma automatizada **13 reglas de consistencia semántica contextual (E1 a E13)**:

### Tabla 2: Catálogo Completo de Errores Semánticos de PathLang

| Código | Denominación del Error | Condición de Infracción | Mensaje Estándar Emitido |
|---|---|---|---|
| **E1** | Símbolo no declarado | Se utiliza un identificador (nodo, grafo, heurística, variable) que no existe en ningún ámbito accesible. | `[Error Semántico, línea L] E1: símbolo 'X' no declarado` |
| **E2** | Redeclaración en el mismo ámbito | Se intenta registrar dos veces un símbolo con el mismo nombre y categoría dentro del mismo bloque `{}`. | `[Error Semántico, línea L] E2: símbolo 'X' ya declarado en este ámbito` |
| **E3** | Peso negativo en arista | Una arista declara un peso menor a cero. El algoritmo A* exige pesos no negativos ($w \ge 0$) para garantizar optimalidad. | `[Error Semántico, línea L] E3: el peso de la arista no puede ser negativo` |
| **E4** | Formato de hora inválido | Un literal de hora especifica horas $\ge 24$ o minutos $\ge 60$ (ej. `25:70`). | `[Error Semántico, línea L] E4: hora 'HH:MM' fuera del rango válido` |
| **E5** | Nodo ajeno al grafo en búsqueda | En `buscar ruta ... en G`, el nodo origen o destino pertenece formalmente a otro grafo $G' \ne G$. | `[Error Semántico, línea L] E5: el nodo 'X' no pertenece al grafo 'G'` |
| **E6** | Heurística inexistente | La cláusula `usando H` de una búsqueda referencia una función heurística que nunca fue declarada. | `[Error Semántico, línea L] E6: heurística 'H' no declarada` |
| **E7** | Atributo de nodo inmutable | Se intenta asignar un valor a `n.lat` o `n.lon`. Las coordenadas espaciales son propiedades estáticas inalterables. | `[Error Semántico, línea L] E7: el atributo 'lat'/'lon' de nodo es inmutable` |
| **E8** | Atributo inexistente en arista | Se accede o asigna una propiedad no definida en la arista (ej. `e.velocidad`). Las aristas solo admiten `peso`, `tipo`, `origen`, `destino`. | `[Error Semántico, línea L] E8: 'arista' no tiene atributo 'attr'` |
| **E9** | Redeclaración con distinta categoría | Se reutiliza un nombre con una categoría diferente en el mismo ámbito (ej. declarar `A` como nodo y luego como regla). | `[Error Semántico, línea L] E9: 'X' ya fue declarado como 'categoría'` |
| **E10** | Grafo no declarado en iterador | En `para cada ... de G`, el grafo objetivo `G` no existe en la tabla de símbolos. | `[Error Semántico, línea L] E10: grafo 'G' no declarado` |
| **E11** | Grafo no declarado en búsqueda | En `buscar ruta ... en G`, la red vial `G` no ha sido definida previamente. | `[Error Semántico, línea L] E11: grafo 'G' no declarado en buscar` |
| **E12** | Inconsistencia de unidades en grafo | Se declaran aristas con unidades mixtas (`min` y `km`) dentro de un mismo grafo. | `[Error Semántico, línea L] E12: grafo 'G' mezcla unidades incompatibles` |
| **E13** | Aridad incorrecta en llamada | Se invoca una función intrínseca (`abs`, `sqrt`) con un número de argumentos distinto del requerido. | `[Error Semántico, línea L] E13: función 'F' esperaba N argumento(s)` |

---

## 7. Arquitectura del compilador

El compilador de PathLang adopta la arquitectura clásica de pipeline en fases desacopladas (Aho et al., 2006), integrando un **Front-End** de tres etapas y un **Back-End** de dos etapas culminando en compilación JIT con LLVM y ejecución nativa sobre grafos.

### 7.1. Componentes del sistema

| Componente | Archivo Fuente | Rol y Responsabilidad Técnica |
|---|---|---|
| **Especificación Gramatical** | `PathLang.g4` | Especificación léxica y sintáctica libre de ambigüedades en formato ANTLR4. |
| **Módulos Generados** | `gen/PathLang*.py` | Lexer, Parser y Visitor generados automáticamente por ANTLR v4.13.1 con destino Python 3. |
| **Orquestador Principal** | `main.py` | Driver central que gestiona el flujo de compilación en 5 fases, captura excepciones e imprime diagnósticos. |
| **Control de Errores Front-End** | `LexerErrorListener`, `ParserErrorListener` | Clases en `main.py` que reemplazan los listeners estándar de ANTLR para capturar coordenadas exactas de fallas sintácticas. |
| **Tabla de Símbolos** | `tabla_simbolos.py` | Estructura jerárquica con pila de ámbitos (`pila_ambitos`), registro global plano y almacenamiento de ASTs. |
| **Analizador Semántico** | `semantico.py` | Visitor que realiza la pasada de validación de tipos, pertenencia de nodos y las 11 reglas semánticas. |
| **Generador LLVM IR** | `codegen_llvm.py` | Visitor que traduce expresiones matemáticas y heurísticas a código intermedio LLVM IR en SSA form. |
| **Ejecutor JIT y Fallback** | `EjecutorHeuristicaLLVM` | Compilador en tiempo de ejecución basado en `llvmlite` con fallback exacto de recorrido AST. |
| **Motor de Búsqueda y Reglas** | `runtime_astar.py` | Motor de pathfinding A* con `heapq` e intérprete dinámico de reglas de tráfico (`InterpreteReglas`). |
| **Infraestructura de Pruebas** | `Makefile`, `tests/` | Batería automatizada con 32 casos de prueba divididos por niveles funcionales. |

### 7.2. Flujo completo de compilación y ejecución (5 fases)

```
                       CÓDIGO FUENTE (.pl / .txt)
                                   │
                                   ▼
 [ FASE 1: Análisis Léxico ] ───────▶ PathLangLexer + LexerErrorListener
                                   │  (Tokens estructurados)
                                   ▼
 [ FASE 2: Análisis Sintáctico ] ───▶ PathLangParser + ParserErrorListener
                                   │  (Árbol Sintáctico - AST)
                                   ▼
 [ FASE 3: Análisis Semántico ] ────▶ AnalizadorSemantico (Visitor)
                                   │  (Valida E1..E11 y puebla Tabla de Símbolos)
                                   ▼
 [ FASE 4: Generación LLVM IR ] ───▶ GeneradorLLVM (Visitor)
                                   │  (Emite código intermedio .ll para heurísticas)
                                   ▼
 [ FASE 5: Backend y Ejecución ] ──▶ MotorAStar + InterpreteReglas + JIT LLVM
                                   │  (Aplica reglas, evalúa h(n) y calcula ruta)
                                   ▼
                       REPORTE DE RUTA ÓPTIMA EN CONSOLA
```

1. **Fase 1 (Léxico):** El archivo fuente se convierte en un flujo continuo de tokens mediante `PathLangLexer`. Cualquier símbolo ajeno al alfabeto aborta la compilación con mensaje indicando línea y columna.
2. **Fase 2 (Sintáctico):** Se construye el árbol sintáctico derivado de la regla `programa`. Si la estructura infringe la gramática, `ParserErrorListener` detiene el proceso antes del semántico.
3. **Fase 3 (Semántico):** `AnalizadorSemantico` recorre el AST verificando tipos, ámbitos, no negatividad de costos y consistencia relacional. Llena la tabla de símbolos y almacena punteros a los subárboles de heurísticas y reglas.
4. **Fase 4 (Generación de Código):** `GeneradorLLVM` recorre los subárboles de las funciones heurísticas declaradas y genera un módulo LLVM IR estándar (`.ll`), incorporando metadatos de arquitectura (`target triple`, `datalayout`) e instrucciones SSA.
5. **Fase 5 (Ejecución):** `MotorAStar` inicializa la topología del grafo en memoria. Si la consulta invocó una regla, `InterpreteReglas` camina su subárbol modificando dinámicamente los pesos. Luego se ejecuta la búsqueda A*, donde cada cálculo de distancia remota $h(u, v)$ invoca la función compilada mediante JIT nativo de LLVM. Finalmente, se imprime la solución óptima.

### 7.3. Tabla de símbolos con pila de ámbitos y registro de AST

La tabla de símbolos (`tabla_simbolos.py`) resuelve una dualidad fundamental:
- **Pila de Ámbitos LIFO:** Permite abrir entornos locales al entrar a un bloque (`grafo:Lima`, `regla:HoraPunta`, `heuristica:Manhattan`). Esto asegura el aislamiento de parámetros e identificadores locales, detectando redeclaraciones indebidas (**E2**, **E9**).
- **Registro Global Plano:** Almacena todos los símbolos declarados de modo que cuando una consulta posterior (ej. `buscar ruta ... en Lima`) se ejecuta en el ámbito global tras cerrarse el bloque del grafo, pueda resolver los nodos, aristas y características de `Lima` sin desbordamiento de contexto.
- **Registro de Subárboles AST:** Para posibilitar la generación de código y la interpretación dinámica del backend, la tabla de símbolos conserva referencias directas a los contextos del AST:
  - `self.heuristicas_ast[nombre] = ctx_declHeuristica`
  - `self.reglas_ast[nombre] = ctx_declRegla`

---

## 8. Plan de validación del compilador

### 8.1. Niveles de prueba y matriz de 106 casos

La integridad del compilador se valida a través de una matriz sistemática de 106 casos de prueba automatizados que cubren todas las fases del ciclo de compilación:

| Nivel | Propósito de Verificación | Archivos en Repositorio | Cantidad |
|---|---|---|---|
| **Válidos (Integración)** | Evalúa programas sintáctica y semánticamente correctos, verificando que atraviesen las 5 fases hasta la impresión de la ruta. | `tests/validos/test_valido_01.txt` a `24.txt` | 24 casos |
| **Errores Léxicos** | Verifica la detección y rechazo inmediato de caracteres ilegales (`@`, `#`, `"texto"`, `!`). | `tests/errores/lexicos/` | 6 casos |
| **Errores Sintácticos** | Verifica la captura de fallas de estructura (falta de punto y coma, llaves no balanceadas, omisión de palabras clave). | `tests/errores/sintacticos/` | 14 casos |
| **Errores Semánticos** | Verifica de forma individual cada una de las 13 restricciones contextuales (E1 a E13 con código exacto). | `tests/errores/semanticos/` | 20 casos |
| **Advertencias (W1-W3, R2)** | Verifica emisión no bloqueante de avisos (grafo ajeno, tipos inexistentes, coordenadas fuera de rango y regla sin efecto). | `tests/advertencias/` | 7 casos |
| **Oráculo Backend** | Valida optimalidad (A* vs Dijkstra en 500 grafos), precisión JIT vs AST en 1000 puntos, verificación formal de LLVM IR emitido con parse_assembly + verify sobre 24 válidos, casos borde y exit codes 0 y 1. | `tests/oraculo/validar_oraculo.py`, `tests/oraculo/referencia.py` | 35 casos |
| **Total de Casos Únicos** | | | **106 casos** |

### 8.2. Procedimiento automatizado de validación (`correr_pruebas.py` y `Makefile`)

El proyecto incluye un corredor centralizado `correr_pruebas.py` y un `Makefile` con directivas reproducibles:

```bash
# 1. Regenerar el lexer, parser y visitor desde la gramática ANTLR4:
make generate

# 2. Ejecutar la suite automatizada completa (106 pruebas):
python correr_pruebas.py
# o alternativamente:
make correr-pruebas

# 3. Ejecutar subconjuntos especializados:
python correr_pruebas.py --front-only    # Ejecuta los 71 casos del Front-End y Advertencias (Parte A)
python correr_pruebas.py --solo-backend  # Ejecuta los 35 casos de Backend y Oráculo (Parte B)
```

### 8.3. Criterios de aceptación formales
1. **Criterio de Programa Válido:** Debe emitir `Léxico: OK`, `Sintáctico: OK`, `Semántico: OK`, generar el archivo `.ll` de código intermedio y producir el reporte de ruta óptima en consola, terminando con código de salida cero.
2. **Criterio de Error Front-End:** Debe abortar en la fase precisa (Léxico, Sintáctico o Semántico) emitiendo el mensaje estandarizado con número de línea y columna, sin arrojar excepciones no controladas de Python (*tracebacks*).
3. **Criterio de Cero Falsos Positivos/Negativos:** Ningún programa válido debe fallar y ningún programa con error debe pasar inadvertido.

---

## 9. Generación de código intermedio (LLVM IR) y ejecución del backend

Esta sección constituye el núcleo del **Hito 3 (Trabajo Final)**, detallando la solución adoptada para la traducción a bajo nivel y ejecución de consultas de ruteo.

### 9.1. Naturaleza del proyecto y justificación del diseño híbrido

La rúbrica oficial de la cátedra establece:
> *"Generación de código final con LLVM ó generación de código intermedio sin LLVM (de acuerdo a la naturaleza del proyecto), consultar con el docente."*

Un análisis de ingeniería sobre la naturaleza de **PathLang** fundamenta la adopción de una **arquitectura híbrida (DSL Compiler / JIT Runtime)**, análoga a la utilizada en entornos científicos de alto rendimiento como Julia, PyTorch o Numba:

1. **Naturaleza Matemática de las Heurísticas:** Las funciones heurísticas (`heuristica Manhattan(...) { retornar abs(...) }`) son funciones puras que se evalúan miles de veces durante la expansión de la frontera en el algoritmo A*. Su estructura corresponde a expresiones aritméticas sobre datos flotantes (`double`), para las cuales **LLVM IR es el compilador óptimo por excelencia**, generando instrucciones vectorizables y eliminación de subexpresiones comunes.
2. **Naturaleza Estructural de los Grafos y Reglas:** Por el contrario, la topología de una red de transporte (nodos, listas de aristas dinámicas) y la administración de colas de prioridad con ordenamiento logarítmico requerirían, en LLVM IR puro, la implementación manual de un administrador de memoria dinámica (malloc/free) y estructuras de datos en ensamblador de bajo nivel. Dicha complejidad técnica no añade valor al estudio de compiladores y genera una fragilidad extrema en el código generado.
3. **Solución Adoptada:** 
   - **LLVM IR para la capa matemática:** Compilación de heurísticas a código intermedio en SSA Form e integración con motor JIT nativo.
   - **Runtime de Alto Nivel para Grafos y Reglas:** Representación formal en memoria (`GrafoModelo`) y un intérprete de árbol sintáctico (`InterpreteReglas`) para la aplicación de ventanas horarias y mutaciones viales.

### 9.2. Generador de código LLVM IR (`codegen_llvm.py`)

La clase `GeneradorLLVM` hereda de `PathLangVisitor` y realiza la traducción de las heurísticas hacia la representación intermedia de LLVM:
- **Forma SSA (Static Single Assignment):** Cada cálculo intermedio genera un registro virtual único (`%1`, `%2`, `%3`, etc.) que se asigna una sola vez.
- **Tipado Estricto de 64 bits:** Todos los parámetros y literales espaciales se modelan como números en coma flotante de doble precisión (`double`).
- **Mapeo de Funciones Intrínsecas:**
  - `abs(...)` se traduce a la función estándar de LLVM `@llvm.fabs.f64(double %x)`.
  - `sqrt(...)` se enlaza a la instrucción intrínseca `@llvm.sqrt.f64(double %x)`.
- **Comparadores Relacionales:** Se traducen mediante comparaciones flotantes ordenadas `fcmp` (`oeq`, `one`, `olt`, `ole`, `ogt`, `oge`), seguidas de la instrucción `uitofp i1 ... to double` para garantizar homogeneidad aritmética.
- **Construcción con `llvmlite.ir.IRBuilder` (`codegen_llvm.py`):** El generador construye el árbol de instrucciones en memoria mediante la API oficial de LLVM en Python (`llvmlite.ir.IRBuilder`), generando instrucciones en formato SSA canónico (`%".1"`, `%".2"`, ...) y validando estructuralmente el módulo con `llvm.parse_assembly()` y `mod.verify()`.
- **Configuración Dinámica de Target:** Para evitar fallas críticas de aserción en tiempo de enlace (*DataLayout Mismatch Assertion*), el generador toma los metadatos de la máquina objetivo directamente de `TargetMachine`:

```llvm
; ModuleID = "PathLangProgram.pl"
target triple = "x86_64-pc-windows-msvc-elf"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"

declare double @"llvm.fabs.f64"(double %".1")

declare double @"llvm.sqrt.f64"(double %".1")

define double @"Manhattan"(double %"actual_lat", double %"actual_lon", double %"meta_lat", double %"meta_lon")
{
entry:
  %".6" = fsub double %"actual_lat", %"meta_lat"
  %".7" = call double @"llvm.fabs.f64"(double %".6")
  ret double %".7"
}
```

### 9.3. Compilación JIT nativa y mecanismo tolerante a fallos (Fallback AST)

La clase `EjecutorHeuristicaLLVM` orquesta la ejecución física de las heurísticas:
1. **Compilación JIT en Memoria (`llvmlite`):** Parsea el código LLVM IR generado, inicializa el motor de ensamblado nativo del procesador (`TargetMachine`) y compila la función a código máquina real mediante **MCJIT**. A través de la librería `ctypes`, se obtiene un puntero a la función nativa que se ejecuta a velocidad de procesador durante la búsqueda A*.
2. **Fallback AST de Alta Precisión:** Para asegurar portabilidad absoluta en máquinas que carezcan de la biblioteca `llvmlite` o en entornos con diferencias de versión, el compilador implementa un **evaluador AST recursivo exacto**. Si el JIT no está disponible, el sistema camina directamente el árbol sintáctico de la expresión matemática del usuario. Esto garantiza que **la heurística del usuario nunca sea ignorada ni sustituida silenciosamente**, cumpliendo a cabalidad con la semántica del programa.

### 9.4. Intérprete AST de reglas dinámicas de tráfico (`runtime_astar.py`)

La clase `InterpreteReglas` implementa un intérprete formal sobre el subárbol sintáctico de cada bloque `regla`:
- **Iteración sobre Topología:** Las sentencias `para cada arista e de Lima` recorren la lista de adyacencia del grafo en memoria, inyectando la arista en el entorno local de variables.
- **Ventanas Horarias con Cruce de Medianoche:** La condición `si hora entre T1 y T2` convierte las marcas temporales a minutos absolutos del día ($hh \times 60 + mm$). El evaluador maneja ventanas convencionales (ej. `17:00 a 19:00`) y ventanas que cruzan la medianoche (ej. `23:00 a 05:00`), activando el bloque condicional únicamente si la hora de consulta de la búsqueda coincide con el intervalo.
- **Mutación Dinámica de Pesos:** Las asignaciones `e.peso := e.peso * 2;` actualizan el peso efectivo de la arista y registran una traza de auditoría (`modificado_por: "HoraPunta"`).
- **Aislamiento de Búsquedas (`reset_pesos`):** Antes de resolver cualquier consulta, el motor restaura todos los pesos a su valor original (`peso_original`), asegurando que dos consultas consecutivas sobre el mismo grafo no hereden alteraciones de tráfico previas.

### 9.5. Motor de búsqueda A* nativo y reporte de optimización

El motor A* (`MotorAStar`) ejecuta la búsqueda sobre la estructura `GrafoModelo`:
1. Inicializa una **cola de prioridades (min-heap)** mediante el módulo `heapq`, almacenando tuplas con el valor de la función de evaluación $f(n) = g(n) + h(n)$, el costo acumulado real $g(n)$, el nodo actual y el camino recorrido.
2. En cada paso de expansión, se extrae el nodo con menor $f(n)$.
3. Para cada vecino accesible, se calcula la heurística $h(vecino, destino)$ invocando la función compilada en **LLVM IR**.
4. Al alcanzar el nodo destino, se construye un reporte exhaustivo que desglosa la secuencia de nodos óptima, el costo total acumulado en minutos o kilómetros, y el detalle tramo por tramo con las reglas de tráfico aplicadas.

---

## 10. Resultados de la validación del compilador

### 10.1. Resumen cuantitativo de resultados

La ejecución automatizada mediante `python correr_pruebas.py` certifica el paso de los **106 casos de prueba**:

| Categoría de Prueba | Total de Casos | Casos Exitosos (PASS) | Tasa de Aprobación |
|---|---|---|---|
| Programas Válidos de Integración | 24 | 24 | 100% |
| Pruebas de Error Léxico | 6 | 6 | 100% |
| Pruebas de Error Sintáctico | 14 | 14 | 100% |
| Pruebas de Error Semántico (E1 a E13 con código exacto) | 20 | 20 | 100% |
| Pruebas de Advertencias (W1 a W3 y R2) | 7 | 7 | 100% |
| Oráculo Backend, Dijkstra 500 grafos, Verify y Casos Borde | 35 | 35 | 100% |
| **Total General** | **106** | **106** | **100%** |

### 10.2. Evidencias del front-end (pruebas léxicas, sintácticas y semánticas)

#### Errores Léxicos:
- `test_error_01_lexico.txt` (carácter `@`): `[Error Léxico, línea 3:18] token recognition error at: '@'`
- `test_error_02_lexico.txt` (carácter `#`): `[Error Léxico, línea 2:15] token recognition error at: '#'`
- `test_error_03_lexico.txt` (cadena de texto `"ruta"`): `[Error Léxico, línea 1:8] token recognition error at: '"'`
- `test_error_04_lexico.txt` (signo `!` aislado): `[Error Léxico, línea 2:15] token recognition error at: '!'`

#### Errores Sintácticos:
- `test_error_01_sintactico.txt` (falta `;` en nodo): `[Error Sintáctico, línea 1:27] mismatched input '}' expecting ';'`
- `test_error_02_sintactico.txt` (falta `}` en grafo): `[Error Sintáctico, línea 3:0] missing '}' at '<EOF>'`
- `test_error_03_sintactico.txt` (arista sin unidad): `[Error Sintáctico, línea 1:31] mismatched input ';' expecting UNIDAD`
- `test_error_04_sintactico.txt` (falta `retornar`): `[Error Sintáctico, línea 1:21] missing 'retornar' at '0'`
- `test_error_05_sintactico.txt` (falta `entonces`): `[Error Sintáctico, línea 1:22] missing 'entonces' at '{'`
- `test_error_06_sintactico.txt` (expresión incompleta `3 + ;`): `[Error Sintáctico, línea 1:19] mismatched input ';' expecting {NUM, '(', ID}`
- `test_error_07_sintactico.txt` (`sino` sin `si`): `[Error Sintáctico, línea 1:10] mismatched input 'sino'`
- `test_error_08_sintactico.txt` (falta `usando` en búsqueda): `[Error Sintáctico, línea 1:37] mismatched input ';' expecting 'usando'`
- `test_error_09_sintactico.txt` (uso de `=` en vez de `:=`): `[Error Sintáctico, línea 1:14] missing ':=' at '5'`
- `test_error_10_sintactico.txt` (`para cada ruta` inválido): `[Error Sintáctico, línea 1:20] mismatched input 'ruta' expecting {'nodo', 'arista'}`

#### Errores Semánticos (E1 a E13):
- `test_error_01_semantico.txt` (**E1**): `[Error Semántico, línea 4] E1: símbolo 'Z' no declarado`
- `test_error_02_semantico.txt` (**E3**): `[Error Semántico, línea 5] E3: el peso de la arista no puede ser negativo`
- `test_error_03_semantico.txt` (**E4**): `[Error Semántico, línea 4] E4: hora '25:70' fuera del rango válido`
- `test_error_04_semantico.txt` (**E5**): `[Error Semántico, línea 5] E5: el nodo 'B' no pertenece al grafo 'Lima'`
- `test_error_05_semantico.txt` (**E6**): `[Error Semántico, línea 5] E6: heurística 'NoExiste' no declarada`
- `test_error_06_semantico.txt` (**E7**): `[Error Semántico, línea 5] E7: el atributo 'lat' de nodo es inmutable`
- `test_error_07_semantico.txt` (**E2**): `[Error Semántico, línea 4] E2: símbolo 'A' ya declarado en este ámbito`
- `test_error_08_semantico.txt` (**E8**): `[Error Semántico, línea 4] E8: 'arista' no tiene atributo 'velocidad'`
- `test_error_09_semantico.txt` (**E9**): `[Error Semántico, línea 3] E9: 'Transito' ya fue declarado como 'grafo'`
- `test_error_10_semantico.txt` (**E10**): `[Error Semántico, línea 3] E10: grafo 'NoExiste' no declarado`
- `test_error_11_semantico.txt` (**E11**): `[Error Semántico, línea 3] E11: grafo 'Fantasma' no declarado en buscar`
- `test_error_12_semantico.txt` (**E12**): `[Error Semántico, línea 5] E12: grafo 'Lima' mezcla unidades incompatibles ('km' vs 'min')`
- `test_error_13_semantico.txt` (**E1**): `[Error Semántico, línea 8] E1: No existe el nombre 'fantasma'`

### 10.3. Evidencias de generación de código LLVM IR con IRBuilder (`salida/`)

Al ejecutar `python main.py tests/validos/test_valido_08.txt --emit-ir`, el generador `GeneradorLLVM` (basado en `llvmlite.ir.IRBuilder`) construye el módulo en memoria y lo escribe formalmente en `salida/test_valido_08.ll`:

```pathlang
// Prueba Válida 8 (Léxica 8 + Sintáctica 8)
grafo Red { nodo Origen(0,0); nodo Destino(1,1); }
arista Red { Origen -> Destino : 10 min; }

heuristica Negativa(actual, meta) {
    retornar abs(actual.lat - meta.lat) * -1 + 10;
}
regla Inversion {
    factor := -1;
    para cada arista e de Red {
        e.peso := e.peso * -1;
    }
}
buscar ruta r desde Origen hasta Destino en Red usando Negativa;
```

El archivo emitido en `salida/test_valido_08.ll` contiene la definición canónica SSA con literales hexadecimales de 64 bits:

```llvm
; ModuleID = "PathLangProgram.pl"
target triple = "x86_64-pc-windows-msvc-elf"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"

declare double @"llvm.fabs.f64"(double %".1")

declare double @"llvm.sqrt.f64"(double %".1")

define double @"Negativa"(double %"actual_lat", double %"actual_lon", double %"meta_lat", double %"meta_lon")
{
entry:
  %".6" = fsub double %"actual_lat", %"meta_lat"
  %".7" = call double @"llvm.fabs.f64"(double %".6")
  %".8" = fsub double              0x0, 0x3ff0000000000000
  %".9" = fmul double %".7", %".8"
  %".10" = fadd double %".9", 0x4024000000000000
  ret double %".10"
}
```

### 10.4. Resultados del oráculo independiente

Para validar formalmente el backend y certificar la corrección matemática y estabilidad de ejecución, se ejecutaron 35 pruebas de oráculo independientes (`tests/oraculo/validar_oraculo.py`, asistido por `tests/oraculo/referencia.py`):

1. **Fidelidad Matemática JIT vs Evaluador AST (1000 puntos):**
   - Se evaluaron 1000 pares de coordenadas geográficas aleatorias uniformemente distribuidas en $[-90, 90] \times [-180, 180]$ sobre las heurísticas `Manhattan` y `Euclidiana`.
   - Se contrastó el valor numérico obtenido por el código nativo compilado con MCJIT frente al evaluador directo del árbol sintáctico (AST) y frente a funciones matemáticas en Python puro.
   - **Resultado:** Diferencia máxima observada menor a $10^{-9}$ (error numérico cero a nivel de 64 bits).

2. **Optimalidad de A\* vs Algoritmo de Dijkstra Canónico (500 grafos):**
   - Se generó un lote determinista de 500 grafos conexos sintéticos con topologías variadas (dirigidas y no dirigidas, densidades entre 0.2 y 0.6, tamaños entre 3 y 20 nodos) mediante el generador determinista en `referencia.py` (seed fija = 42).
   - Se fijaron pesos $peso(u, v) \ge \text{dist\_euclidiana}(u, v)$, garantizando que la heurística euclidiana sea admisible y consistente por desigualdad triangular.
   - Se resolvió la ruta más corta con `DijkstraOraculo` independiente y con `MotorAStar`.
   - **Resultado:** En el 100% de los 500 grafos (500/500), el costo óptimo de PathLang coincidió exactamente con el costo canónico de Dijkstra (tolerancia $< 10^{-6}$).

3. **Verificación Formal de LLVM IR emitido (24 programas válidos de integración):**
   - Cada uno de los 24 programas válidos de la suite (`test_valido_01.txt` a `24.txt`) fue compilado a LLVM IR y analizado formalmente con `llvmlite.binding.parse_assembly()` y `mod.verify()`.
   - **Resultado:** 24 de 24 módulos superaron la verificación estricta de tipos y forma SSA sin discrepancias.

4. **Robustez Numérica y Casos Borde (JIT vs AST):**
   - Se verificó la consistencia en operaciones límite: comportamiento de `fdiv` por cero e invocaciones de `sqrt` con argumento negativo (`NaN` o manejo seguro en CPU).
   - **Resultado:** Paridad completa y estabilidad en tiempo de ejecución.

5. **Validación Formal de Códigos de Salida del Compilador:**
   - Se evaluaron los flujos de terminación del CLI: código `0` ante programas válidos y advertencias (W1-W3, R2), y código `1` ante cualquier fallo léxico, sintáctico o semántico.
   - **Resultado:** 100% de cumplimiento de los contratos de salida del estándar del proyecto.

### 10.5. Evidencias de ejecución del motor A* y resolución de rutas

Al ejecutar `python main.py tests/validos/test_valido_07.txt`, se observa la salida integral en consola:

```
================================================================================
  PathLang Compiler — Analizando: tests/validos/test_valido_07.txt
================================================================================

[ FASE 1 ] Análisis Léxico
--------------------------------------------------------------------------------
  ✓ Léxico: OK

[ FASE 2 ] Análisis Sintáctico
--------------------------------------------------------------------------------
  ✓ Sintáctico: OK

[ FASE 3 ] Análisis Semántico
--------------------------------------------------------------------------------

================================================================================
  TABLA DE SÍMBOLOS — PathLang
================================================================================
  TIPO         NOMBRE                 ÁMBITO             LÍNEA  ATRIBUTOS
--------------------------------------------------------------------------------
  grafo        Lima                   global             2      dirigido=True
  nodo         A                      grafo:Lima         3      lat=-12.043  lon=-77.028  grafo=Lima
  nodo         B                      grafo:Lima         4      lat=-12.046  lon=-77.030  grafo=Lima
  arista       __arista_A_B_5_4_1     grafo:Lima         5      origen=A  destino=B  flecha=->  peso=15  unidad=min  grafo=Lima  tipo_via=avenida
  heuristica   Manhattan              global             7      param1=actual  param2=meta
  variable     actual                 heuristica:Manhattan 7      
  variable     meta                   heuristica:Manhattan 7      
  regla        HoraPunta              global             10     
  arista       e                      para:e             11     grafo=Lima
  ruta         r                      global             17     desde=A  hasta=B  grafo=Lima  heuristica=Manhattan  hora=18:00
================================================================================
  RESUMEN:
    arista        : 2 símbolo(s)
    grafo         : 1 símbolo(s)
    heuristica    : 1 símbolo(s)
    nodo          : 2 símbolo(s)
    regla         : 1 símbolo(s)
    ruta          : 1 símbolo(s)
    variable      : 2 símbolo(s)
    TOTAL         : 10 símbolo(s)
================================================================================

  ✓ Semántico: OK

  ✓ Validación Completa: PROGRAMA VÁLIDO
================================================================================

[ FASE 4 ] Generación de Código Intermedio LLVM IR
--------------------------------------------------------------------------------
  ✓ Archivo LLVM IR generado: salida\test_valido_07.ll
  --- EXTRACTO DE CÓDIGO LLVM IR GENERADO ---
  ; ModuleID = "PathLangProgram.pl"
  target triple = "x86_64-pc-windows-msvc-elf"
  target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
  
  declare double @"llvm.fabs.f64"(double %".1")
  declare double @"llvm.sqrt.f64"(double %".1")
  
  define double @"Manhattan"(double %"actual_lat", double %"actual_lon", double %"meta_lat", double %"meta_lon")
  {
  entry:
    %".6" = fsub double %"actual_lat", %"meta_lat"
    %".7" = call double @"llvm.fabs.f64"(double %".6")
    ret double %".7"
  }
--------------------------------------------------------------------------------

[ FASE 5 ] Ejecución A* (Algoritmo de Búsqueda y Reglas)
--------------------------------------------------------------------------------
  ✓ Motor JIT LLVM activado exitosamente (Ejecución nativa en CPU)

================================================================================
  RESULTADO DE BÚSQUEDA DE RUTA ÓPTIMA — PathLang A*
================================================================================
  Identificador de Ruta : r
  Grafo de Red          : Lima
  Nodo Origen           : A
  Nodo Destino          : B
  Función Heurística    : Manhattan
  Backend Heurística    : LLVM JIT (Nativo)
  Hora de Consulta      : 18:00
--------------------------------------------------------------------------------
  Trayectoria Óptima    : A -> B
  Costo Total Acumulado : 30.00 min
--------------------------------------------------------------------------------
  DETALLE POR TRAMO:
   1. A -> B : 30.00 min (vía: avenida) [REGLA: HoraPunta (peso=30.00)]
================================================================================

================================================================================
  PROCESO DE COMPILACIÓN Y EJECUCIÓN FINALIZADO EXITOSAMENTE
================================================================================
```

**Análisis del resultado:** El peso original de la arista `A -> B` era de $15\text{ min}$. Debido a que la consulta de búsqueda se programó a las `18:00`, la regla de tráfico `HoraPunta` evaluó su condición `si hora entre 17:00 y 19:00` como verdadera, multiplicando el peso por 2. El motor A* utilizó la función `Manhattan` compilada en LLVM y arrojó el costo final exacto de $30.00\text{ min}$, acreditando la correcta interoperabilidad de todas las fases del compilador.

---

## 11. Conclusiones

1. **Implementación de la Arquitectura Híbrida (Opción A):** La arquitectura híbrida indicada por la cátedra se implementó integrando la generación de código LLVM IR para las funciones heurísticas mediante `llvmlite.ir.IRBuilder` (`codegen_llvm.py`, con verificación formal de SSA mediante `parse_assembly` y `verify`) y compilación JIT nativa (MCJIT), delegando la representación de grafos, la interpretación dinámica de reglas y la búsqueda A* al runtime de Python. Esta solución garantiza tipado estricto de 64 bits en la evaluación espacial y portabilidad del entorno de ejecución.
2. **Estructura Gramatical Libre de Ambigüedad:** La estratificación formal de expresiones aritméticas (`expr` $\rightarrow$ `suma` $\rightarrow$ `termino` $\rightarrow$ `factor` con soporte para negación unaria) y el uso de delimitadores explícitos eliminaron conflictos en el análisis sintáctico, permitiendo la generación de un parser determinista con ANTLR v4.13.1.
3. **Catálogo de Restricciones Semánticas (E1 a E13 y W1 a W3):** La tabla de símbolos con estructura de ámbitos dinámicos y registro plano permitió implementar y validar 13 reglas contextuales de error y 4 advertencias preventivas (W1-W3 y R2), previniendo referencias a símbolos no definidos, redeclaraciones, pesos negativos, inconsistencias métricas de unidades y aridades inválidas.
4. **Verificación Formal con Oráculo Independiente:** El contraste de 1000 puntos aleatorios entre el JIT nativo y el evaluador AST evidenció una discrepancia numérica menor a $10^{-9}$, confirmando la precisión de la compilación intermedia. Asimismo, la comparación sobre 500 grafos sintéticos aleatorios frente al oráculo de Dijkstra independiente validó que el algoritmo A* con heurística admisible alcanza el costo óptimo en todos los casos analizados.
5. **Cobertura de la Suite Automatizada:** La suite de pruebas automatizadas compuesta por 106 casos (24 válidos de integración, 6 léxicos, 14 sintácticos, 20 semánticos exactos, 7 advertencias y 35 del oráculo de backend incluyendo 500 grafos y 1000 evaluaciones JIT) ejecutó con resultado 100% PASS en la totalidad de las pruebas, verificando la consistencia entre las especificaciones del lenguaje y su comportamiento en ejecución.

---

## 12. Anexos

### 12.1. Anexo A: Derivaciones más a la izquierda (24 derivaciones)

A continuación se presentan las derivaciones más a la izquierda correspondientes a las seis gramáticas del lenguaje:

#### Gramática 1: Declaraciones del grafo
```
1. declGrafo ⇒lm grafo id dirigidoOpt { elementos }
             ⇒lm grafo id dirigido { elementos }
             ⇒lm grafo id dirigido { }

2. declNodo  ⇒lm nodo id ( coord , coord ) ;
             ⇒lm nodo id ( - num , coord ) ;
             ⇒lm nodo id ( - num , - num ) ;

3. declArista ⇒lm arista id flecha id : peso unidad tipoOpt ;
              ⇒lm arista id flecha id : num unidad tipoOpt ;
              ⇒lm arista id flecha id : num unidad tipo id ;

4. declGrafo ⇒lm grafo id dirigidoOpt { elementos }
             ⇒lm grafo id { elementos }
             ⇒lm grafo id { elemento elementos }
             ⇒lm grafo id { declNodo elementos }
             ⇒lm grafo id { nodo id ( coord , coord ) ; elementos }
             ⇒*lm grafo id { nodo id ( num , num ) ; elementos }
             ⇒lm grafo id { nodo id ( num , num ) ; elemento elementos }
             ⇒lm grafo id { nodo id ( num , num ) ; declNodo elementos }
             ⇒lm grafo id { nodo id ( num , num ) ; nodo id ( coord , coord ) ; elementos }
             ⇒*lm grafo id { nodo id ( num , num ) ; nodo id ( num , num ) ; elementos }
             ⇒lm grafo id { nodo id ( num , num ) ; nodo id ( num , num ) ; elemento elementos }
             ⇒lm grafo id { nodo id ( num , num ) ; nodo id ( num , num ) ; declArista elementos }
             ⇒lm grafo id { nodo id ( num , num ) ; nodo id ( num , num ) ; arista id flecha id : peso unidad tipoOpt ; elementos }
             ⇒lm grafo id { nodo id ( num , num ) ; nodo id ( num , num ) ; arista id flecha id : num unidad tipoOpt ; elementos }
             ⇒lm grafo id { nodo id ( num , num ) ; nodo id ( num , num ) ; arista id flecha id : num unidad ; elementos }
             ⇒lm grafo id { nodo id ( num , num ) ; nodo id ( num , num ) ; arista id flecha id : num unidad ; }
```

#### Gramática 2: Heurísticas
```
1. declHeuristica ⇒lm heuristica id ( id , id ) { retornar expr ; }
                  ⇒*lm heuristica id ( id , id ) { retornar factor ; }
                  ⇒lm heuristica id ( id , id ) { retornar num ; }

2. declHeuristica ⇒lm heuristica id ( id , id ) { retornar expr ; }
                  ⇒*lm heuristica id ( id , id ) { retornar factor ; }
                  ⇒lm heuristica id ( id , id ) { retornar llamada ; }
                  ⇒lm heuristica id ( id , id ) { retornar id ( argumentos ) ; }
                  ⇒lm heuristica id ( id , id ) { retornar id ( expr masArgumentos ) ; }
                  ⇒lm heuristica id ( id , id ) { retornar id ( suma masArgumentos ) ; }
                  ⇒lm heuristica id ( id , id ) { retornar id ( suma - termino masArgumentos ) ; }
                  ⇒*lm heuristica id ( id , id ) { retornar id ( id . id - termino masArgumentos ) ; }
                  ⇒*lm heuristica id ( id , id ) { retornar id ( id . id - id . id masArgumentos ) ; }
                  ⇒lm heuristica id ( id , id ) { retornar id ( id . id - id . id ) ; }

3. declHeuristica ⇒lm heuristica id ( id , id ) { retornar expr ; }
                  ⇒lm heuristica id ( id , id ) { retornar suma ; }
                  ⇒lm heuristica id ( id , id ) { retornar suma + termino ; }
                  ⇒*lm heuristica id ( id , id ) { retornar id + termino ; }
                  ⇒lm heuristica id ( id , id ) { retornar id + termino * factor ; }
                  ⇒*lm heuristica id ( id , id ) { retornar id + id * factor ; }
                  ⇒lm heuristica id ( id , id ) { retornar id + id * num ; }

4. declHeuristica ⇒lm heuristica id ( id , id ) { retornar expr ; }
                  ⇒*lm heuristica id ( id , id ) { retornar factor ; }
                  ⇒lm heuristica id ( id , id ) { retornar ( expr ) ; }
                  ⇒lm heuristica id ( id , id ) { retornar ( expr oprel suma ) ; }
                  ⇒*lm heuristica id ( id , id ) { retornar ( id oprel suma ) ; }
                  ⇒*lm heuristica id ( id , id ) { retornar ( id oprel id ) ; }
```

#### Gramática 3: Asignación y expresiones
```
1. asignacion ⇒lm acceso := expr ;
              ⇒lm id atributoOpt := expr ;
              ⇒lm id := expr ;
              ⇒*lm id := factor ;
              ⇒lm id := num ;

2. asignacion ⇒lm acceso := expr ;
              ⇒lm id atributoOpt := expr ;
              ⇒lm id := expr ;
              ⇒lm id := suma ;
              ⇒lm id := suma + termino ;
              ⇒*lm id := id + termino ;
              ⇒lm id := id + termino * factor ;
              ⇒*lm id := id + id * factor ;
              ⇒lm id := id + id * num ;

3. asignacion ⇒lm acceso := expr ;
              ⇒lm id atributoOpt := expr ;
              ⇒lm id := expr ;
              ⇒*lm id := factor ;
              ⇒lm id := ( expr ) ;
              ⇒lm id := ( expr oprel suma ) ;
              ⇒*lm id := ( id oprel suma ) ;
              ⇒*lm id := ( id oprel id ) ;

4. asignacion ⇒lm acceso := expr ;
              ⇒lm id atributoOpt := expr ;
              ⇒lm id := expr ;
              ⇒*lm id := factor ;
              ⇒lm id := llamada ;
              ⇒lm id := id ( argumentos ) ;
              ⇒lm id := id ( expr masArgumentos ) ;
              ⇒lm id := id ( suma masArgumentos ) ;
              ⇒lm id := id ( suma - termino masArgumentos ) ;
              ⇒*lm id := id ( id . id - termino masArgumentos ) ;
              ⇒*lm id := id ( id . id - id . id masArgumentos ) ;
              ⇒lm id := id ( id . id - id . id ) ;
```

#### Gramática 4: Reglas y sentencias selectivas
```
1. declRegla ⇒lm regla id bloque
             ⇒lm regla id { instrucciones }
             ⇒lm regla id { instruccion instrucciones }
             ⇒lm regla id { siInstr instrucciones }
             ⇒lm regla id { si condicion entonces bloque sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces bloque sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { instruccion instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { asignacion instrucciones } sinoOpt instrucciones }
             ⇒*lm regla id { si hora entre tiempo y tiempo entonces { id := num ; instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { id := num ; } sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { id := num ; } sino bloque instrucciones }
             ⇒*lm regla id { si hora entre tiempo y tiempo entonces { id := num ; } sino { id := num ; } instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { id := num ; } sino { id := num ; } }

2. declRegla ⇒lm regla id bloque
             ⇒lm regla id { instrucciones }
             ⇒lm regla id { instruccion instrucciones }
             ⇒lm regla id { siInstr instrucciones }
             ⇒lm regla id { si condicion entonces bloque sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces bloque sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { instruccion instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { asignacion instrucciones } sinoOpt instrucciones }
             ⇒*lm regla id { si hora entre tiempo y tiempo entonces { id := num ; instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { id := num ; } sinoOpt instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { id := num ; } instrucciones }
             ⇒lm regla id { si hora entre tiempo y tiempo entonces { id := num ; } }

3. declRegla ⇒lm regla id bloque
             ⇒lm regla id { instrucciones }
             ⇒lm regla id { instruccion instrucciones }
             ⇒lm regla id { siInstr instrucciones }
             ⇒lm regla id { si condicion entonces bloque sinoOpt instrucciones }
             ⇒lm regla id { si expr entonces bloque sinoOpt instrucciones }
             ⇒*lm regla id { si ( id oprel id ) entonces bloque sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel id ) entonces { instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel id ) entonces { instruccion instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel id ) entonces { asignacion instrucciones } sinoOpt instrucciones }
             ⇒*lm regla id { si ( id oprel id ) entonces { id := num ; instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel id ) entonces { id := num ; } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel id ) entonces { id := num ; } instrucciones }
             ⇒lm regla id { si ( id oprel id ) entonces { id := num ; } }

4. declRegla ⇒lm regla id bloque
             ⇒lm regla id { instrucciones }
             ⇒lm regla id { instruccion instrucciones }
             ⇒lm regla id { siInstr instrucciones }
             ⇒lm regla id { si condicion entonces bloque sinoOpt instrucciones }
             ⇒lm regla id { si expr entonces bloque sinoOpt instrucciones }
             ⇒*lm regla id { si ( id oprel num ) entonces bloque sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { instruccion instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { siInstr instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si condicion entonces bloque sinoOpt instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si expr entonces bloque sinoOpt instrucciones } sinoOpt instrucciones }
             ⇒*lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces bloque sinoOpt instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { instrucciones } sinoOpt instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { instruccion instrucciones } sinoOpt instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { asignacion instrucciones } sinoOpt instrucciones } sinoOpt instrucciones }
             ⇒*lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { id := id ; instrucciones } sinoOpt instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { id := id ; } sinoOpt instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { id := id ; } instrucciones } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { id := id ; } } sinoOpt instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { id := id ; } } sino bloque instrucciones }
             ⇒*lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { id := id ; } } sino { id := num ; } instrucciones }
             ⇒lm regla id { si ( id oprel num ) entonces { si ( id oprel id ) entonces { id := id ; } } sino { id := num ; } }
```

#### Gramática 5: Sentencias iterativas
```
1. paraInstr ⇒lm para cada tipoElemento id de id bloque
             ⇒lm para cada arista id de id bloque
             ⇒lm para cada arista id de id { instrucciones }
             ⇒lm para cada arista id de id { instruccion instrucciones }
             ⇒lm para cada arista id de id { asignacion instrucciones }
             ⇒*lm para cada arista id de id { id . id := num ; instrucciones }
             ⇒lm para cada arista id de id { id . id := num ; }

2. paraInstr ⇒lm para cada tipoElemento id de id bloque
             ⇒lm para cada nodo id de id bloque
             ⇒lm para cada nodo id de id { instrucciones }
             ⇒lm para cada nodo id de id { instruccion instrucciones }
             ⇒lm para cada nodo id de id { asignacion instrucciones }
             ⇒*lm para cada nodo id de id { id . id := num ; instrucciones }
             ⇒lm para cada nodo id de id { id . id := num ; }

3. paraInstr ⇒lm para cada tipoElemento id de id bloque
             ⇒lm para cada arista id de id bloque
             ⇒lm para cada arista id de id { instrucciones }
             ⇒lm para cada arista id de id { instruccion instrucciones }
             ⇒lm para cada arista id de id { siInstr instrucciones }
             ⇒lm para cada arista id de id { si condicion entonces bloque sinoOpt instrucciones }
             ⇒lm para cada arista id de id { si expr entonces bloque sinoOpt instrucciones }
             ⇒*lm para cada arista id de id { si ( id . tipo oprel id ) entonces bloque sinoOpt instrucciones }
             ⇒lm para cada arista id de id { si ( id . tipo oprel id ) entonces { instrucciones } sinoOpt instrucciones }
             ⇒lm para cada arista id de id { si ( id . tipo oprel id ) entonces { instruccion instrucciones } sinoOpt instrucciones }
             ⇒lm para cada arista id de id { si ( id . tipo oprel id ) entonces { asignacion instrucciones } sinoOpt instrucciones }
             ⇒*lm para cada arista id de id { si ( id . tipo oprel id ) entonces { id . id := num ; instrucciones } sinoOpt instrucciones }
             ⇒lm para cada arista id de id { si ( id . tipo oprel id ) entonces { id . id := num ; } sinoOpt instrucciones }
             ⇒lm para cada arista id de id { si ( id . tipo oprel id ) entonces { id . id := num ; } instrucciones }
             ⇒lm para cada arista id de id { si ( id . tipo oprel id ) entonces { id . id := num ; } }

4. paraInstr ⇒lm para cada tipoElemento id de id bloque
             ⇒lm para cada nodo id de id bloque
             ⇒lm para cada nodo id de id { instrucciones }
             ⇒lm para cada nodo id de id { instruccion instrucciones }
             ⇒lm para cada nodo id de id { paraInstr instrucciones }
             ⇒lm para cada nodo id de id { para cada tipoElemento id de id bloque instrucciones }
             ⇒lm para cada nodo id de id { para cada arista id de id bloque instrucciones }
             ⇒lm para cada nodo id de id { para cada arista id de id { instrucciones } instrucciones }
             ⇒lm para cada nodo id de id { para cada arista id de id { instruccion instrucciones } instrucciones }
             ⇒lm para cada nodo id de id { para cada arista id de id { asignacion instrucciones } instrucciones }
             ⇒*lm para cada nodo id de id { para cada arista id de id { id . id := id . id * num ; instrucciones } instrucciones }
             ⇒lm para cada nodo id de id { para cada arista id de id { id . id := id . id * num ; } instrucciones }
             ⇒lm para cada nodo id de id { para cada arista id de id { id . id := id . id * num ; } }
```

#### Gramática 6: Consultas de ruteo y salida
```
1. busqueda ⇒lm buscar ruta id desde id hasta id en id usando id conOpt horaOpt ;
            ⇒lm buscar ruta id desde id hasta id en id usando id horaOpt ;
            ⇒lm buscar ruta id desde id hasta id en id usando id a_las tiempo ;

2. busqueda ⇒lm buscar ruta id desde id hasta id en id usando id conOpt horaOpt ;
            ⇒lm buscar ruta id desde id hasta id en id usando id con id horaOpt ;
            ⇒lm buscar ruta id desde id hasta id en id usando id con id ;

3. busqueda ⇒lm buscar ruta id desde id hasta id en id usando id conOpt horaOpt ;
            ⇒lm buscar ruta id desde id hasta id en id usando id horaOpt ;
            ⇒lm buscar ruta id desde id hasta id en id usando id ;

4. mostrar  ⇒lm mostrar id ;
```

---

### 12.2. Anexo B: Pruebas del analizador y registros de consola

A continuación se resumen las características verificadas en la suite léxica:

| N.º | Entrada Probada | Tokens Generados | Qué se Verifica |
|---|---|---|---|
| **1** | `nodo A (-12.043, -77.028);` | `NODO(nodo) ID(A) PAR_A(() MENOS(-) NUM(12.043) COMA(,) MENOS(-) NUM(77.028) PAR_C()) PUNTOYCOMA(;)` | El signo `-` es un token independiente y los decimales forman un solo `NUM`. |
| **2** | `arista A <-> C : 2.5 km tipo avenida;` | `ARISTA(arista) ID(A) FLECHA(<->) ID(C) DOSP(:) NUM(2.5) UNIDAD(km) TIPO(tipo) ID(avenida) PUNTOYCOMA(;)` | `<->` es un solo token `FLECHA` y `km` es `UNIDAD`. |
| **3** | `si hora entre 17:00 y 19:00 entonces { factor := 2; }` | `SI(si) HORA_KW(hora) ENTRE(entre) HORA(17:00) Y(y) HORA(19:00) ENTONCES(entonces) LLAVE_A({) ID(factor) ASIGNA(:=) NUM(2) PUNTOYCOMA(;) LLAVE_C(})` | `17:00` es un solo token `HORA` y `:=` tiene precedencia sobre `:`. |
| **4** | `buscar ruta r desde A hasta B en Lima usando Manhattan a las 18:00;` | `BUSCAR(buscar) RUTA(ruta) ID(r) DESDE(desde) ID(A) HASTA(hasta) ID(B) EN(en) ID(Lima) USANDO(usando) ID(Manhattan) A_LAS(a las) HORA(18:00) PUNTOYCOMA(;)` | `a las` es un solo token compuesto y `Manhattan` es `ID`. |
| **5** | `nodos := 4; // reinicia el contador` | `ID(nodos) ASIGNA(:=) NUM(4) PUNTOYCOMA(;)` | `nodos` se reconoce como `ID` a pesar de que `nodo` es palabra reservada. Comentarios se descartan. |
| **6** | `es_meta := (f_score <= limite) != 1;` | `ID(es_meta) ASIGNA(:=) PAR_A(() ID(f_score) OPREL(<=) ID(limite) PAR_C()) OPREL(!=) NUM(1) PUNTOYCOMA(;)` | Operadores relacionales de dos caracteres (`<=`, `!=`) se reconocen sin fragmentación. |

---

## 13. Referencias bibliográficas

- Aho, A. V., Lam, M. S., Sethi, R., & Ullman, J. D. (2006). *Compilers: Principles, Techniques, and Tools* (2.ª ed.). Pearson Education / Addison-Wesley.
- Hart, P. E., Nilsson, N. J., & Raphael, B. (1968). A Formal Basis for the Heuristic Determination of Minimum Cost Paths. *IEEE Transactions on Systems Science and Cybernetics*, 4(2), 100–107. https://doi.org/10.1109/TSSC.1968.300136
- Lattner, C., & Adve, V. (2004). LLVM: A Compilation Framework for Lifelong Program Analysis & Transformation. In *Proceedings of the international symposium on Code generation and optimization (CGO)* (pp. 75–86). IEEE Computer Society.
- Parr, T. (2013). *The Definitive ANTLR 4 Reference* (2.ª ed.). The Pragmatic Bookshelf.
- Russell, S., & Norvig, P. (2020). *Artificial Intelligence: A Modern Approach* (4.ª ed.). Pearson.
