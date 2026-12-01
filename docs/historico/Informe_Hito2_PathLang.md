> Documento histórico del Hito 2. La versión vigente está en docs/Informe_Hito3_PathLang.md

# INFORME TÉCNICO — HITO 2 (SEGUNDO AVANCE)
## Compilador PathLang: Lenguaje para Búsqueda y Optimización de Rutas en Redes de Transporte

**Curso:** Teoría de Compiladores  
**Ciclo Académico:** 2026-2  
**Entregable:** Hito 2 — Segundo Avance (50% de Implementación: Front-End Completo y Análisis Semántico)  

---

## 1. Introducción y Justificación del DSL

El proyecto **PathLang** consiste en el diseño e implementación de un compilador para un Lenguaje de Dominio Específico (*Domain-Specific Language* — DSL) enfocado en la modelación de redes de transporte, la definición de funciones heurísticas admisibles, la estipulación de reglas dinámicas de congestión y tráfico, y la ejecución de consultas de optimización de rutas fundamentadas en el algoritmo **A\***.

En entornos de transporte y logística, la formulación de consultas sobre grafos dirigidos o bidireccionales con costos variables (distancia en km, tiempo en minutos, costo de peaje) suele depender de código embebido complejo en lenguajes de propósito general. PathLang abstrae dicha complejidad proveyendo una sintaxis declarativa, concisa y segura en tiempo de compilación.

### Objetivos del Hito 2:
1. Presentar la **gramática formal actualizada y libre de ambigüedades** en formato ANTLR4.
2. Demostrar la **arquitectura modular del compilador**, separando el análisis léxico, sintáctico, la tabla de símbolos y el analizador semántico.
3. Consolidar el **analizador semántico completo** implementado mediante el patrón *Visitor*, con detección rigurosa de al menos 6 errores semánticos contextuales (**PathLang implementa 11 errores semánticos documentados**).
4. Proveer un **plan de validación integral** con una suite automatizada de pruebas válidas y negativas.

---

## 2. Gramática Formal Actualizada (`PathLang.g4`)

La gramática se implementa mediante la herramienta generadora **ANTLR v4.13.1**, utilizando el modo de generación para Python 3 con soporte de visitantes (`-visitor`).

### 2.1. Componentes Léxicos (Lexer)
El léxico se descompone en tokens clasificados mediante expresiones regulares:
- **Palabras Reservadas Estructurales:** `grafo`, `dirigido`, `nodo`, `arista`, `tipo`.
- **Definición de Lógica Heurística y Reglas:** `heuristica`, `retornar`, `regla`, `si`, `entonces`, `sino`.
- **Estructuras de Control Temporal e Iterativo:** `hora`, `entre`, `y`, `para`, `cada`, `de`.
- **Operaciones de Planificación y Búsqueda:** `buscar`, `ruta`, `desde`, `hasta`, `en`, `usando`, `con`, `mostrar`.
- **Tokens Compuestos y Unidades:** `a las`, `min`, `km`.
- **Operadores y Delimitadores:** `->`, `<->`, `:=`, `==`, `!=`, `<=`, `>=`, `<`, `>`, `+`, `-`, `*`, `/`, `:`, `;`, `,`, `.`, `(`, `)`, `{`, `}`.
- **Literales:** `HORA` (`[0-9][0-9]:[0-9][0-9]`), `NUM` (enteros y flotantes), `ID` (`[a-zA-Z_][a-zA-Z0-9_]*`).
- **Canales Omitidos (*Skip*):** Comentarios de línea (`// ...`) y separadores en blanco (`WS`).

### 2.2. Componentes Sintácticos (Parser) y Justificación de Reglas Vacías
El parser define la estructura jerárquica del programa. A continuación, se justifican las decisiones de diseño sintáctico:

1. **Uso de Producciones Vacías (`/* vacío */` o $\epsilon$):**
   - **Cláusulas Opcionales:** Reglas como `dirigidoOpt`, `tipoOpt`, `sinoOpt`, `conOpt` y `horaOpt` admiten la producción vacía para otorgar flexibilidad al programador sin exigir la presencia de modificadores no esenciales.
   - **Listas y Secuencias:** Las reglas `elementos` e `instrucciones` implementan recursión por la derecha con caso base vacío, permitiendo secuencias de cero, una o múltiples declaraciones dentro de un bloque `{ ... }`.
2. **Estratificación de Expresiones Aritmético-Lógicas:**
   Para preservar la precedencia estándar de operadores sin ambigüedades, la gramática descompone las expresiones en cuatro niveles:
   $$\text{expr (relacional)} \longrightarrow \text{suma (+, -)} \longrightarrow \text{termino (*, /)} \longrightarrow \text{factor (literales, llamadas, subexpresiones)}$$

---

## 3. Arquitectura del Compilador

La arquitectura sigue una separación estricta de responsabilidades en cuatro módulos desacoplados:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        ARQUITECTURA MODULAR                            │
├─────────────────┬─────────────────┬──────────────────┬─────────────────┤
│    main.py      │  semantico.py   │tabla_simbolos.py │   PathLang.g4   │
│  (Orquestador)  │ (Visitor AST)   │ (Scopes y Datos) │ (Léxico/Parser) │
└─────────────────┴─────────────────┴──────────────────┴─────────────────┘
```

1. **`main.py`:** Administra el ciclo de vida de la compilación. Lee el archivo fuente, intercepta errores léxicos y sintácticos mediante Listeners especializados (`LexerErrorListener`, `ParserErrorListener`), invoca el analizador semántico si no hay fallas previas e imprime el informe diagnóstico.
2. **`semantico.py` (`AnalizadorSemantico`):** Hereda de `PathLangVisitor`. Realiza una pasada sobre el Árbol de Análisis Sintáctico (AST/Parse Tree), ejecutando las reglas de validación semántica contextual y poblando la tabla de símbolos.
3. **`tabla_simbolos.py` (`TablaSimbolos`, `Ambito`, `Simbolo`):** Estructura jerárquica que soporta ámbitos léxicos anidados (pila de ámbitos para control local de duplicados) y un registro global plano para resolución de referencias cruzadas.
4. **`gen/`:** Módulos de bajo nivel generados por ANTLR4 (`PathLangLexer.py`, `PathLangParser.py`, `PathLangVisitor.py`).

---

## 4. Analizador Semántico y Tabla de Símbolos

### 4.1. Diseño de la Tabla de Símbolos
Cada identificador se modela como una instancia de `Simbolo`, parametrizada por:
- `nombre`: Identificador declarado.
- `tipo`: Miembro de la enumeración `TipoSimbolo` (`GRAFO`, `NODO`, `ARISTA`, `HEURISTICA`, `REGLA`, `RUTA`, `VARIABLE`).
- `ambito`: Nombre calificado del entorno donde reside (`global`, `grafo:Lima`, `heuristica:Manhattan`, etc.).
- `linea` y `columna`: Localización en el código fuente para diagnóstico.
- `atributos`: Diccionario dinámico con propiedades semánticas (`lat`, `lon`, `peso`, `unidad`, `dirigido`, `hora`, etc.).

#### Gestión de Ámbitos (Scopes):
- **Pila de Ámbitos:** Permite abrir y cerrar entornos léxicos (`entrar_ambito` / `salir_ambito`). Al declarar un símbolo, se verifica primeramente si ya existe en el ámbito actual; de ser así, se reporta un error de redeclaración (**E2** o **E9**).
- **Registro Global Plano:** Almacena todos los símbolos declarados a lo largo del programa, permitiendo que una consulta posterior (ej. `buscar ... en Lima`) resuelva nodos y grafos definidos en bloques previos que ya cerraron su ámbito activo.

---

### 4.2. Catálogo Exhaustivo de Errores Semánticos (11 Errores)

PathLang implementa 11 reglas de consistencia semántica:

#### E1 — Uso de Nombre No Declarado
- **Causa:** Se intenta referenciar un símbolo que no fue previamente registrado en ningún ámbito accesible.
- **Ejemplo:**
  ```pathlang
  grafo Lima dirigido {
      nodo A (0, 0);
      arista A -> Z : 4 min; // Z no existe
  }
  ```
- **Diagnóstico:** `[E1] Error SEMÁNTICO (línea 4): No existe el nombre 'Z'`

#### E2 — Redeclaración de Símbolo en el Mismo Ámbito
- **Causa:** Se intenta declarar dos veces un símbolo con el mismo nombre y la misma categoría en un mismo bloque.
- **Ejemplo:**
  ```pathlang
  grafo Lima {
      nodo A (0, 0);
      nodo A (1, 1); // A duplicado
  }
  ```
- **Diagnóstico:** `[E2] Error SEMÁNTICO (línea 4): 'A' ya fue declarado en la línea 3`

#### E3 — Peso Negativo en Arista
- **Causa:** El algoritmo de búsqueda heurística A* exige que los costos de las aristas sean no negativos ($c(u, v) \geq 0$) para garantizar la admisibilidad y encontrar el camino de coste óptimo.
- **Ejemplo:**
  ```pathlang
  grafo Lima {
      nodo A (0, 0);
      nodo B (1, 1);
      arista A -> B : -4 min;
  }
  ```
- **Diagnóstico:** `[E3] Error SEMÁNTICO (línea 5): Peso negativo en arista A -> B: A* exige pesos >= 0`

#### E4 — Formato de Hora Inválido
- **Causa:** Se estipula un literal de tiempo con componente de horas $> 23$ o minutos $> 59$.
- **Ejemplo:**
  ```pathlang
  buscar ruta R1 desde A hasta B en Lima usando Manhattan a las 25:70;
  ```
- **Diagnóstico:** `[E4] Error SEMÁNTICO (línea 5): Hora inválida '25:70'`

#### E5 — Nodo de Búsqueda No Pertenece al Grafo Especificado
- **Causa:** En la cláusula `buscar ruta ... desde X hasta Y en G`, alguno de los nodos no pertenece a la topología del grafo `G`.
- **Ejemplo:**
  ```pathlang
  grafo RedNorte { nodo A (0, 0); }
  grafo RedSur   { nodo B (1, 1); }
  buscar ruta R1 desde A hasta B en RedSur usando H; // A pertenece a RedNorte
  ```
- **Diagnóstico:** `[E5] Error SEMÁNTICO (línea 5): El nodo 'A' no pertenece al grafo 'RedSur'`

#### E6 — Heurística No Declarada
- **Causa:** La cláusula `usando H` de una búsqueda referencia una función heurística no definida.
- **Ejemplo:**
  ```pathlang
  buscar ruta R1 desde A hasta B en Lima usando Euclidiana;
  ```
- **Diagnóstico:** `[E6] Error SEMÁNTICO (línea 5): No existe la heurística 'Euclidiana'`

#### E7 — Modificación de Atributo Inmutable en Nodo
- **Causa:** Las coordenadas geográficas (`lat`, `lon`) de un nodo constituyen propiedades estáticas e inmutables del espacio topológico.
- **Ejemplo:**
  ```pathlang
  regla Ajuste {
      para cada nodo n de Lima {
          n.lat := 50; // Inmutable
      }
  }
  ```
- **Diagnóstico:** `[E7] Error SEMÁNTICO (línea 4): 'n.lat' es inmutable: el nodo no se puede modificar`

#### E8 — Acceso a Atributo Inexistente
- **Causa:** Se intenta acceder o mutar una propiedad que la entidad no posee (ej. `velocidad` en una arista que solo posee `peso` y `tipo`).
- **Ejemplo:**
  ```pathlang
  regla Ajuste {
      para cada arista e de Lima {
          e.velocidad := 80;
      }
  }
  ```
- **Diagnóstico:** `[E8] Error SEMÁNTICO (línea 4): La arista 'e' no tiene el atributo 'velocidad'`

#### E9 — Redeclaración con Distinta Categoría en el Mismo Ámbito
- **Causa:** Colisión de identificadores de distinta naturaleza en el mismo espacio léxico.
- **Ejemplo:**
  ```pathlang
  grafo Transito dirigido { nodo A (0, 0); }
  heuristica Transito(p1, p2) { retornar 5; } // Colisión en ámbito global
  ```
- **Diagnóstico:** `[E9] Error SEMÁNTICO (línea 3): 'Transito' ya fue declarado en la línea 1 como grafo`

#### E10 — Categoría de Símbolo Incorrecta
- **Causa:** El identificador existe en la tabla de símbolos, pero su tipo no coincide con el rol esperado por la instrucción.
- **Ejemplo:**
  ```pathlang
  buscar ruta R1 desde A hasta B en Red usando A; // Se pasa nodo donde se esperaba heurística
  ```
- **Diagnóstico:** `[E10] Error SEMÁNTICO (línea 5): 'A' es de categoría nodo, se esperaba heuristica`

#### E11 — Nodo de Arista Pertenece a Otro Grafo
- **Causa:** Al declarar una arista dentro del grafo $G_1$, se intentan enlazar nodos formalmente declarados dentro del grafo $G_2$.
- **Ejemplo:**
  ```pathlang
  grafo GrafoA { nodo N1 (0, 0); }
  grafo GrafoB { nodo N2 (1, 1); arista N1 -> N2 : 5 min; }
  ```
- **Diagnóstico:** `[E11] Error SEMÁNTICO (línea 3): El nodo 'N1' no pertenece al grafo 'GrafoB'`

---

## 5. Plan de Validación y Resultados de Ejecución

La validación del compilador se sustenta en una batería de **32 casos de prueba automatizados** distribuidos en:
- **7 Pruebas Funcionales Válidas:** Verifican la integración de todas las características del lenguaje, generando tablas de símbolos con atributos completos.
- **4 Pruebas de Error Léxico:** Confirman la captura de caracteres ilegales y tokens desconocidos.
- **10 Pruebas de Error Sintáctico:** Prueban la resiliencia del parser ante omisiones de tokens, estructuras incompletas o palabras clave ausentes.
- **11 Pruebas de Error Semántico:** Acreditan la efectividad de cada una de las 11 reglas semánticas implementadas (E1 a E11).

### Automatización con `Makefile`:
```bash
# Compilar gramática y ejecutar suite completa:
make test-all

# Ejecutar únicamente pruebas válidas:
make test-valid

# Ejecutar únicamente pruebas de error:
make test-errors
```

**Resultado:** 100% de casos validados con éxito sin interrupciones no controladas de ejecución.

---

## 6. Conclusiones y Trabajo Futuro (Hacia el Hito 3 / Final)

### 6.1. Logros Alcanzados en el Hito 2
1. **Front-End Completo y Robusto:** Integración exitosa de las fases de análisis léxico, sintáctico y semántico sobre ANTLR4 y Python 3.
2. **Tabla de Símbolos Avanzada:** Implementación eficiente con soporte de ámbitos jerárquicos y registro global para consultas complejas.
3. **Validación Semántica Rigurosa:** Detección de 11 errores semánticos contextuales, superando holgadamente los 6 requeridos por la rúbrica oficial.
4. **Diseño Modular Limpio:** Separación estricta de responsabilidades entre el driver (`main.py`), el evaluador semántico (`semantico.py`) y la estructura de datos (`tabla_simbolos.py`).

### 6.2. Hoja de Ruta para el Hito 3 y Entrega Final
- **Generación de Código Intermedio:** Representación intermedia basada en LLVM IR o código de tres direcciones (3AC) para las heurísticas y grafos.
- **Motor de Ejecución A\* Integrado:** Implementación del algoritmo A* utilizando las heurísticas compiladas y aplicando dinámicamente las reglas de tráfico antes de resolver la ruta óptima.
- **Optimizaciones de Código:** Poda de aristas redundantes y optimización de expresiones constantes en reglas de tráfico.

