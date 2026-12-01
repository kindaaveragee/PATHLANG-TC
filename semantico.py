import sys
import os
from typing import Optional

# Asegurar que encuentre la carpeta gen/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'gen'))

from PathLangVisitor import PathLangVisitor
from PathLangParser import PathLangParser
from tabla_simbolos import TablaSimbolos, TipoSimbolo

# =============================================================================
# Analizador Semántico — Visitor completo con Tabla de Símbolos
#
# Errores implementados:
#   E1  — Uso de nombre no declarado
#   E2  — Redeclaración en el mismo ámbito
#   E3  — Peso negativo en arista (A* exige pesos >= 0)
#   E4  — Hora inválida (HH > 23 o MM > 59)
#   E5  — Nodo de búsqueda no pertenece al grafo
#   E6  — Heurística no declarada
#   E7  — Modificación de atributo inmutable de nodo (lat/lon)
#   E8  — Atributo inexistente en entidad
#   E9  — Colisión de nombre con distinta categoría
#   E10 — Categoría de símbolo incorrecta
#   E11 — Nodo de arista pertenece a otro grafo
#   E12 — Unidad inconsistente en el mismo grafo (un grafo, una sola unidad de peso)
#   E13 — Aridad incorrecta en llamada a función
# =============================================================================
class AnalizadorSemantico(PathLangVisitor):

    def __init__(self, tabla: TablaSimbolos):
        self.tabla = tabla
        # Registra en qué grafo estamos actualmente (para anidar el ámbito)
        self._grafo_actual: str | None = None
        self._contador_aristas: int = 0
        self._en_heuristica: bool = False
        self._params_heuristica: set = set()
        self._regla_actual: str | None = None
        self._unidades_grafo: dict[str, str] = {}
        self._heuristicas_reservadas_fallidas: set = set()
        self._grafos_usados: set = set()
        self._heuristicas_usadas: set = set()
        self._reglas_usadas: set = set()
        self._aristas_vistas: set = set()
        self._nodos_con_arista: dict[str, set] = {}

    # ------------------------------------------------------------------
    # Programa completo
    # ------------------------------------------------------------------
    def visitPrograma(self, ctx: PathLangParser.ProgramaContext):
        return self.visitChildren(ctx)

    # ------------------------------------------------------------------
    # Declaración de grafo
    # ------------------------------------------------------------------
    def visitDeclGrafo(self, ctx: PathLangParser.DeclGrafoContext):
        nombre = ctx.ID().getText()
        dirigido = ctx.dirigidoOpt().DIRIGIDO() is not None

        self.tabla.declarar(
            nombre   = nombre,
            tipo     = TipoSimbolo.GRAFO,
            linea    = ctx.start.line,
            columna  = ctx.start.column,
            atributos = {"dirigido": str(dirigido)}
        )

        # Abrimos ámbito propio del grafo para nodos y aristas
        self._grafo_actual = nombre
        self.tabla.tipos_via_por_grafo.setdefault(nombre, set())
        self.tabla.entrar_ambito(f"grafo:{nombre}")
        resultado = self.visitChildren(ctx)
        self.tabla.salir_ambito()
        self._grafo_actual = None
        return resultado

    # ------------------------------------------------------------------
    # Declaración de nodo
    # ------------------------------------------------------------------
    def visitDeclNodo(self, ctx: PathLangParser.DeclNodoContext):
        nombre = ctx.ID().getText()
        coords  = ctx.coord()

        # Construye el valor de las coordenadas extrayendo el texto
        def coord_val(c):
            return "-" + c.NUM().getText() if c.MENOS() else c.NUM().getText()

        lat_s = coord_val(coords[0])
        lon_s = coord_val(coords[1])
        lat_f = float(lat_s)
        lon_f = float(lon_s)
        if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lon_f <= 180.0):
            self.tabla.advertencias.append(
                f"[ADVERTENCIA, línea {ctx.start.line}] Coordenadas fuera de rango geográfico en el nodo '{nombre}' ({lat_s}, {lon_s})"
            )

        self.tabla.declarar(
            nombre   = nombre,
            tipo     = TipoSimbolo.NODO,
            linea    = ctx.start.line,
            columna  = ctx.start.column,
            atributos = {
                "lat": lat_s,
                "lon": lon_s,
                "grafo": self._grafo_actual or "?",
            }
        )
        return self.visitChildren(ctx)

    # ------------------------------------------------------------------
    # Declaración de arista
    # ------------------------------------------------------------------
    def visitDeclArista(self, ctx: PathLangParser.DeclAristaContext):
        # arista ID FLECHA ID ':' peso UNIDAD tipoOpt ';'
        ids   = ctx.ID()          # [0]=nodo origen, [1]=nodo destino
        nodo_origen = ids[0].getText()
        nodo_destino  = ids[1].getText()
        flecha = ctx.FLECHA().getText()
        peso   = ctx.peso().NUM().getText()
        
        is_negative = ctx.peso().MENOS() is not None
        if is_negative:
            peso = "-" + peso
            self.tabla.errores.append(
                f"[E3] Error SEMÁNTICO (línea {ctx.start.line}): "
                f"Peso negativo en arista {nodo_origen} {flecha} {nodo_destino}: A* exige pesos >= 0"
            )

        unidad = ctx.UNIDAD().getText()

        # [E12] Verificar consistencia de unidad en el grafo (un grafo, una sola unidad de peso)
        if self._grafo_actual:
            if self._grafo_actual in self._unidades_grafo:
                unidad_existente = self._unidades_grafo[self._grafo_actual]
                if unidad != unidad_existente:
                    self.tabla.errores.append(
                        f"[E12] Error SEMÁNTICO (línea {ctx.start.line}): "
                        f"Unidad inconsistente '{unidad}' en el grafo '{self._grafo_actual}': ya utiliza '{unidad_existente}' (un grafo debe usar una sola unidad de peso)"
                    )
            else:
                self._unidades_grafo[self._grafo_actual] = unidad

        # Verificar que el nodo origen está declarado
        sim_origen = self.tabla.resolver(
            nombre          = nodo_origen,
            linea           = ctx.start.line,
            tipos_esperados = [TipoSimbolo.NODO],
            grafo           = self._grafo_actual
        )
        if sim_origen and sim_origen.atributos.get('grafo') != self._grafo_actual:
            self.tabla.errores.append(
                f"[E11] Error SEMÁNTICO (línea {ctx.start.line}): "
                f"El nodo '{nodo_origen}' no pertenece al grafo '{self._grafo_actual}'"
            )

        # Verificar que el nodo destino está declarado
        sim_destino = self.tabla.resolver(
            nombre          = nodo_destino,
            linea           = ctx.start.line,
            tipos_esperados = [TipoSimbolo.NODO],
            grafo           = self._grafo_actual
        )
        if sim_destino and sim_destino.atributos.get('grafo') != self._grafo_actual:
            self.tabla.errores.append(
                f"[E11] Error SEMÁNTICO (línea {ctx.start.line}): "
                f"El nodo '{nodo_destino}' no pertenece al grafo '{self._grafo_actual}'"
            )

        # Atributo opcional 'tipo'
        tipo_via = None
        if ctx.tipoOpt().TIPO():
            tipo_via = ctx.tipoOpt().ID().getText()
            if self._grafo_actual:
                self.tabla.tipos_via_por_grafo.setdefault(self._grafo_actual, set()).add(tipo_via)

        attrs = {
            "origen" : nodo_origen,
            "destino": nodo_destino,
            "flecha" : flecha,
            "peso"   : peso,
            "unidad" : unidad,
            "grafo"  : self._grafo_actual or "?",
        }
        if tipo_via:
            attrs["tipo_via"] = tipo_via

        # Generar un nombre único interno (anonimo) para que no haya colisión E2 ni E9
        self._contador_aristas += 1
        anon_name = f"__arista_{nodo_origen}_{nodo_destino}_{ctx.start.line}_{ctx.start.column}_{self._contador_aristas}"

        self.tabla.declarar(
            nombre    = anon_name,
            tipo      = TipoSimbolo.ARISTA,
            linea     = ctx.start.line,
            columna   = ctx.start.column,
            atributos = attrs,
        )
        return self.visitChildren(ctx)

    # ------------------------------------------------------------------
    # Declaración de heurística
    # ------------------------------------------------------------------
    def visitDeclHeuristica(self, ctx: PathLangParser.DeclHeuristicaContext):
        ids = ctx.ID()            # [0]=nombre, [1]=param1, [2]=param2
        nombre = ids[0].getText()
        p1     = ids[1].getText()
        p2     = ids[2].getText()

        if nombre in ('abs', 'sqrt'):
            self._heuristicas_reservadas_fallidas.add(nombre)
            self.tabla.errores.append(
                f"[E9] Error SEMÁNTICO (línea {ctx.start.line}): "
                f"El nombre '{nombre}' está reservado para función intrínseca y no puede redeclararse como heurística"
            )
            return None

        self.tabla.declarar(
            nombre    = nombre,
            tipo      = TipoSimbolo.HEURISTICA,
            linea     = ctx.start.line,
            columna   = ctx.start.column,
            atributos = {"param1": p1, "param2": p2},
        )
        self.tabla.heuristicas_ast[nombre] = ctx

        # Ámbito local de la heurística para sus parámetros
        self.tabla.entrar_ambito(f"heuristica:{nombre}")
        self.tabla.declarar(p1, TipoSimbolo.VARIABLE, ctx.start.line)
        self.tabla.declarar(p2, TipoSimbolo.VARIABLE, ctx.start.line)

        self._en_heuristica = True
        self._params_heuristica = {p1, p2}
        resultado = self.visitChildren(ctx)
        self._en_heuristica = False
        self._params_heuristica = set()

        self.tabla.salir_ambito()
        return resultado

    # ------------------------------------------------------------------
    # Declaración de regla
    # ------------------------------------------------------------------
    def visitDeclRegla(self, ctx: PathLangParser.DeclReglaContext):
        nombre = ctx.ID().getText()

        self.tabla.declarar(
            nombre    = nombre,
            tipo      = TipoSimbolo.REGLA,
            linea     = ctx.start.line,
            columna   = ctx.start.column,
        )
        self.tabla.reglas_ast[nombre] = ctx

        self.tabla.entrar_ambito(f"regla:{nombre}")
        prev_regla = self._regla_actual
        self._regla_actual = nombre
        resultado = self.visitChildren(ctx)
        self._regla_actual = prev_regla
        self.tabla.salir_ambito()
        return resultado

    # ------------------------------------------------------------------
    # Sentencias Iterativas (para cada ...)
    # ------------------------------------------------------------------
    def visitParaInstr(self, ctx: PathLangParser.ParaInstrContext):
        nombre_var = ctx.ID(0).getText()
        nombre_grafo = ctx.ID(1).getText()
        tipo_elem = ctx.tipoElemento().getText()

        # Verificar que el grafo iterado exista
        self.tabla.resolver(nombre_grafo, ctx.start.line, [TipoSimbolo.GRAFO])
        self._grafos_usados.add(nombre_grafo)
        if self._regla_actual:
            self.tabla.regla_grafos.setdefault(self._regla_actual, [])
            if nombre_grafo not in self.tabla.regla_grafos[self._regla_actual]:
                self.tabla.regla_grafos[self._regla_actual].append(nombre_grafo)

        tipo_sim = TipoSimbolo.NODO if tipo_elem == 'nodo' else TipoSimbolo.ARISTA

        # Crear un ámbito local e inyectar la variable de iteración
        self.tabla.entrar_ambito(f"para:{nombre_var}")
        self.tabla.declarar(
            nombre    = nombre_var,
            tipo      = tipo_sim,
            linea     = ctx.start.line,
            columna   = ctx.start.column,
            atributos = {"grafo": nombre_grafo}
        )

        resultado = self.visitChildren(ctx)
        self.tabla.salir_ambito()
        return resultado

    # ------------------------------------------------------------------
    # Asignación — declara variables locales de regla o verifica atributos
    # ------------------------------------------------------------------
    def visitAsignacion(self, ctx: PathLangParser.AsignacionContext):
        nombre_var = ctx.acceso().ID().getText()
        atributo = None
        if ctx.acceso().atributoOpt().PUNTO():
            atributo = ctx.acceso().atributoOpt().atributo().getText()
            
        if atributo:
            # Es una asignación a un atributo (e.peso := ... o n.lat := ...)
            sim = self.tabla.resolver(nombre_var, ctx.start.line)
            if sim:
                if sim.tipo == TipoSimbolo.NODO:
                    if atributo in ['lat', 'lon']:
                        self.tabla.errores.append(
                            f"[E7] Error SEMÁNTICO (línea {ctx.start.line}): "
                            f"'{nombre_var}.{atributo}' es inmutable: el nodo no se puede modificar"
                        )
                    else:
                        self.tabla.errores.append(
                            f"[E8] Error SEMÁNTICO (línea {ctx.start.line}): "
                            f"El nodo '{nombre_var}' no tiene el atributo '{atributo}'"
                        )
                elif sim.tipo == TipoSimbolo.ARISTA:
                    if atributo not in ['peso', 'tipo']:
                        self.tabla.errores.append(
                            f"[E8] Error SEMÁNTICO (línea {ctx.start.line}): "
                            f"La arista '{nombre_var}' no tiene el atributo '{atributo}'"
                        )
        else:
            # Verificar si se intenta reasignar directamente una variable de bucle (para cada arista/nodo)
            sim_local = self.tabla.ambito_actual.buscar_local(nombre_var)
            if sim_local and sim_local.tipo in (TipoSimbolo.ARISTA, TipoSimbolo.NODO):
                self.tabla.errores.append(
                    f"[E10] Error SEMÁNTICO (línea {ctx.start.line}): "
                    f"No se puede reasignar directamente la variable de iteración '{nombre_var}' (use '{nombre_var}.peso := ...')"
                )
            # Si la variable no existe en el ámbito actual, la declaramos
            elif sim_local is None:
                self.tabla.declarar(
                    nombre    = nombre_var,
                    tipo      = TipoSimbolo.VARIABLE,
                    linea     = ctx.start.line,
                    columna   = ctx.start.column,
                )

        # Verificar asignación de peso negativo literal en regla (E3)
        if atributo == 'peso':
            expr_ctx = ctx.expr()
            # Desenvolver expr -> suma -> termino -> factor si no hay operadores binarios
            if (not expr_ctx.OPREL() and expr_ctx.suma()
                    and not (expr_ctx.suma().MAS() or expr_ctx.suma().MENOS())
                    and expr_ctx.suma().termino()
                    and not (expr_ctx.suma().termino().POR() or expr_ctx.suma().termino().DIV())):
                fac = expr_ctx.suma().termino().factor()
                if fac and fac.MENOS() and fac.factor() and fac.factor().NUM():
                    self.tabla.errores.append(
                        f"[E3] Error SEMÁNTICO (línea {ctx.start.line}): "
                        f"El peso asignado a '{nombre_var}.peso' no puede ser negativo: A* exige pesos >= 0"
                    )

        # Visitar lado derecho (RHS) de la expresión para validar variables usadas
        return self.visit(ctx.expr())

    def _obtener_op_literal_tipo_via(self, ctx: PathLangParser.AccesoContext) -> Optional[str]:
        """Si un identificador sin punto se compara con '.tipo', retorna el operador relacional."""
        curr = ctx.parentCtx
        while curr is not None:
            if isinstance(curr, PathLangParser.ExprContext) and curr.OPREL():
                izq_txt = curr.expr().getText() if curr.expr() else ""
                der_txt = curr.suma().getText() if curr.suma() else ""
                var_txt = ctx.getText()
                if (der_txt == var_txt and ".tipo" in izq_txt) or (izq_txt == var_txt and ".tipo" in der_txt):
                    return curr.OPREL().getText()
                return None
            curr = curr.parentCtx
        return None

    # ------------------------------------------------------------------
    # Validación Semántica de Accesos en Expresiones
    # ------------------------------------------------------------------
    def visitAcceso(self, ctx: PathLangParser.AccesoContext):
        nombre_var = ctx.ID().getText()
        atributo = None
        if ctx.atributoOpt() and ctx.atributoOpt().PUNTO():
            atributo = ctx.atributoOpt().atributo().getText()

        if self._en_heuristica:
            if nombre_var not in self._params_heuristica:
                self.tabla.errores.append(
                    f"[E1] Error SEMÁNTICO (línea {ctx.start.line}): "
                    f"No existe el parámetro o variable '{nombre_var}' en la heurística"
                )
            elif not atributo:
                self.tabla.errores.append(
                    f"[E8] Error SEMÁNTICO (línea {ctx.start.line}): "
                    f"El parámetro '{nombre_var}' en heurística debe acceder a '.lat' o '.lon'"
                )
            elif atributo not in ['lat', 'lon']:
                self.tabla.errores.append(
                    f"[E8] Error SEMÁNTICO (línea {ctx.start.line}): "
                    f"El parámetro '{nombre_var}' no tiene el atributo '{atributo}'"
                )
        else:
            if not atributo:
                op_tipo = self._obtener_op_literal_tipo_via(ctx)
                if op_tipo is not None:
                    if self._regla_actual and op_tipo in ('==', '!='):
                        self.tabla.regla_comparaciones_tipo.setdefault(self._regla_actual, []).append(
                            (op_tipo, nombre_var, ctx.start.line)
                        )
                    return self.visitChildren(ctx)
            # Brecha 1: Validar variables y accesos en cuerpos de reglas y expresiones generales
            # tabla.resolver ya registra [E1] si el símbolo no existe (evitamos duplicar el error)
            sim = self.tabla.resolver(nombre_var, ctx.start.line)
            if sim and atributo:
                if sim.tipo == TipoSimbolo.NODO and atributo not in ['lat', 'lon']:
                    self.tabla.errores.append(
                        f"[E8] Error SEMÁNTICO (línea {ctx.start.line}): "
                        f"El nodo '{nombre_var}' no tiene el atributo '{atributo}'"
                    )
                elif sim.tipo == TipoSimbolo.ARISTA and atributo not in ['peso', 'tipo', 'origen', 'destino']:
                    self.tabla.errores.append(
                        f"[E8] Error SEMÁNTICO (línea {ctx.start.line}): "
                        f"La arista '{nombre_var}' no tiene el atributo '{atributo}'"
                    )

        return self.visitChildren(ctx)

    # ------------------------------------------------------------------
    # Validación Semántica de Llamadas en Expresiones
    # ------------------------------------------------------------------
    def visitLlamada(self, ctx: PathLangParser.LlamadaContext):
        func_nom = ctx.ID().getText()
        if func_nom not in ['abs', 'sqrt'] and func_nom not in self.tabla.heuristicas_ast:
            self.tabla.errores.append(
                f"[E1] Error SEMÁNTICO (línea {ctx.start.line}): "
                f"No existe la función o heurística '{func_nom}'"
            )
        else:
            num_args = 0
            if ctx.argumentos() and ctx.argumentos().expr():
                num_args += 1
                curr = ctx.argumentos().masArgumentos()
                while curr and curr.expr():
                    num_args += 1
                    curr = curr.masArgumentos()

            if func_nom in ['abs', 'sqrt']:
                if num_args != 1:
                    self.tabla.errores.append(
                        f"[E13] Error SEMÁNTICO (línea {ctx.start.line}): "
                        f"La función '{func_nom}' espera 1 argumento, se recibieron {num_args}"
                    )
            elif func_nom in self.tabla.heuristicas_ast:
                if num_args != 2:
                    self.tabla.errores.append(
                        f"[E13] Error SEMÁNTICO (línea {ctx.start.line}): "
                        f"La heurística '{func_nom}' espera 2 argumentos, se recibieron {num_args}"
                    )
                    return None
                if self._en_heuristica:
                    self.tabla.errores.append(
                        f"[E10] Error SEMÁNTICO (línea {ctx.start.line}): "
                        f"No está soportado invocar la heurística '{func_nom}' dentro de otra heurística"
                    )
                    return None
            if func_nom == 'sqrt' and ctx.argumentos() and ctx.argumentos().expr():
                arg_expr = ctx.argumentos().expr()
                if (not arg_expr.OPREL() and arg_expr.suma()
                        and not (arg_expr.suma().MAS() or arg_expr.suma().MENOS())
                        and arg_expr.suma().termino()
                        and not (arg_expr.suma().termino().POR() or arg_expr.suma().termino().DIV())):
                    fac = arg_expr.suma().termino().factor()
                    if fac and fac.MENOS() and fac.factor() and fac.factor().NUM():
                        self.tabla.advertencias.append(
                            f"[ADVERTENCIA, línea {ctx.start.line}] Raíz cuadrada de literal negativo en 'sqrt(...)'; producirá NaN."
                        )
        return self.visitChildren(ctx)

    def visitTermino(self, ctx: PathLangParser.TerminoContext):
        if ctx.DIV() and ctx.factor() and ctx.factor().NUM():
            if float(ctx.factor().NUM().getText()) == 0.0:
                self.tabla.advertencias.append(
                    f"[ADVERTENCIA, línea {ctx.start.line}] División literal por cero ('/ 0'); producirá Inf o NaN."
                )
        return self.visitChildren(ctx)

    # ------------------------------------------------------------------
    # Sentencia buscar
    # ------------------------------------------------------------------
    def visitBusqueda(self, ctx: PathLangParser.BusquedaContext):
        # buscar ruta ID[0] desde ID[1] hasta ID[2] en ID[3] usando ID[4] ...
        ids = ctx.ID()
        nombre_ruta  = ids[0].getText()
        nodo_origen  = ids[1].getText()
        nodo_destino = ids[2].getText()
        nombre_grafo = ids[3].getText()
        heuristica   = ids[4].getText()

        linea = ctx.start.line

        # Verificar que el grafo fue declarado
        self.tabla.resolver(nombre_grafo, linea, [TipoSimbolo.GRAFO])
        self._grafos_usados.add(nombre_grafo)

        # Verificar nodo origen y destino en el grafo correspondiente
        sim_origen = self.tabla.resolver(nodo_origen,  linea, [TipoSimbolo.NODO], grafo=nombre_grafo)
        sim_destino = self.tabla.resolver(nodo_destino, linea, [TipoSimbolo.NODO], grafo=nombre_grafo)
        
        if sim_origen and sim_origen.atributos.get('grafo') != nombre_grafo:
            self.tabla.errores.append(
                f"[E5] Error SEMÁNTICO (línea {linea}): El nodo '{nodo_origen}' no pertenece al grafo '{nombre_grafo}'"
            )
        if sim_destino and sim_destino.atributos.get('grafo') != nombre_grafo:
            self.tabla.errores.append(
                f"[E5] Error SEMÁNTICO (línea {linea}): El nodo '{nodo_destino}' no pertenece al grafo '{nombre_grafo}'"
            )

        # Verificar heurística (FIX1: no emitir E6 si ya falló por E9 con nombre reservado)
        if heuristica not in self._heuristicas_reservadas_fallidas:
            self.tabla.resolver(heuristica, linea, [TipoSimbolo.HEURISTICA])
            self._heuristicas_usadas.add(heuristica)

        # Verificar regla opcional (con ID)
        if ctx.conOpt().CON():
            nombre_regla = ctx.conOpt().ID().getText()
            self.tabla.resolver(nombre_regla, linea, [TipoSimbolo.REGLA])
            self._reglas_usadas.add(nombre_regla)
            # W1: regla aplicada a otro grafo
            grafos_regla = self.tabla.regla_grafos.get(nombre_regla, [])
            if grafos_regla and nombre_grafo not in grafos_regla:
                for g_reg in grafos_regla:
                    self.tabla.advertencias.append(
                        f"[ADVERTENCIA, línea {linea}] La regla '{nombre_regla}' itera sobre '{g_reg}' pero la búsqueda '{nombre_ruta}' usa el grafo '{nombre_grafo}'; la regla no tendrá efecto."
                    )
            # W2: tipo de vía inexistente en el grafo (solo si la regla se usa)
            tipos_grafo = self.tabla.tipos_via_por_grafo.get(nombre_grafo, set())
            for op_tipo, tipo_lit, lin_cond in self.tabla.regla_comparaciones_tipo.get(nombre_regla, []):
                if tipo_lit not in tipos_grafo:
                    efecto = "siempre falsa" if op_tipo == "==" else "siempre verdadera"
                    self.tabla.advertencias.append(
                        f"[ADVERTENCIA, línea {lin_cond}] El tipo '{tipo_lit}' no existe en el grafo '{nombre_grafo}'; la condición será {efecto}."
                    )

        # Declarar la ruta resultante en el ámbito global
        attrs = {
            "desde"     : nodo_origen,
            "hasta"     : nodo_destino,
            "grafo"     : nombre_grafo,
            "heuristica": heuristica,
        }
        if ctx.conOpt().CON():
            attrs["regla"] = ctx.conOpt().ID().getText()

        if ctx.horaOpt().A_LAS():
            hora_str = ctx.horaOpt().HORA().getText()
            attrs["hora"] = hora_str
            hh, mm = map(int, hora_str.split(':'))
            if hh > 23 or mm > 59:
                self.tabla.errores.append(
                    f"[E4] Error SEMÁNTICO (línea {linea}): Hora inválida '{hora_str}'"
                )
        elif "regla" in attrs and attrs["regla"] in self.tabla.reglas_usan_hora:
            self.tabla.advertencias.append(
                f"[ADVERTENCIA, línea {linea}] La regla '{attrs['regla']}' usa 'hora entre ...' pero la búsqueda "
                f"'{nombre_ruta}' no especificó 'a las HH:MM'; la condición horaria será falsa."
            )

        self.tabla.declarar(
            nombre    = nombre_ruta,
            tipo      = TipoSimbolo.RUTA,
            linea     = linea,
            atributos = attrs,
        )
        return self.visitChildren(ctx)
        
    # ------------------------------------------------------------------
    # Condicion — valida hora en sentencias selectivas
    # ------------------------------------------------------------------
    def visitCondicion(self, ctx: PathLangParser.CondicionContext):
        if ctx.HORA_KW():
            if self._regla_actual:
                self.tabla.reglas_usan_hora.add(self._regla_actual)
            horas = ctx.HORA()
            for h in horas:
                hora_str = h.getText()
                hh, mm = map(int, hora_str.split(':'))
                if hh > 23 or mm > 59:
                    self.tabla.errores.append(
                        f"[E4] Error SEMÁNTICO (línea {ctx.start.line}): Hora inválida '{hora_str}'"
                    )
        return self.visitChildren(ctx)

    # ------------------------------------------------------------------
    # mostrar — verifica que la ruta exista
    # ------------------------------------------------------------------
    def visitMostrar(self, ctx: PathLangParser.MostrarContext):
        nombre = ctx.ID().getText()
        sim = self.tabla.resolver(nombre, ctx.start.line, [TipoSimbolo.RUTA])
        if sim:
            if nombre not in self.tabla.rutas_a_mostrar:
                self.tabla.rutas_a_mostrar.append(nombre)
        return self.visitChildren(ctx)
