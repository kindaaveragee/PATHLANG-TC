# =============================================================================
#  runtime_astar.py — Motor de Búsqueda A* e Intérprete Real de Reglas Dinámicas
#  Hito 3: Back-End y Ejecución de PathLang
# =============================================================================

import heapq
import math
from typing import Dict, List, Any, Optional, Tuple
from tabla_simbolos import TablaSimbolos, TipoSimbolo
from codegen_llvm import EjecutorHeuristicaLLVM


class GrafoModelo:
    """Representación del grafo en memoria para el motor A*."""
    def __init__(self, nombre: str, dirigido: bool):
        self.nombre = nombre
        self.dirigido = dirigido
        self.nodos: Dict[str, Tuple[float, float]] = {}           # id -> (lat, lon)
        self.aristas: Dict[str, List[Dict[str, Any]]] = {}        # u -> [{destino, peso, unidad, tipo}]

    def agregar_nodo(self, nombre: str, lat: float, lon: float):
        self.nodos[nombre] = (lat, lon)
        if nombre not in self.aristas:
            self.aristas[nombre] = []

    def agregar_arista(self, origen: str, destino: str, peso: float, unidad: str, flecha: str, tipo_via: Optional[str] = None):
        if not origen or not destino:
            return
        if origen not in self.aristas:
            self.aristas[origen] = []
        if destino not in self.aristas:
            self.aristas[destino] = []

        item = {
            "destino": destino,
            "origen": origen,
            "peso": peso,
            "peso_original": peso,
            "unidad": unidad,
            "tipo_via": tipo_via or "estandar",
            "tipo": tipo_via or "estandar",
            "flecha": flecha,
            "modificado_por": None
        }
        self.aristas[origen].append(item)

        # Si es bidireccional (<->) o el grafo no es dirigido
        if flecha == "<->" or not self.dirigido:
            item_inv = dict(item)
            item_inv["origen"] = destino
            item_inv["destino"] = origen
            self.aristas[destino].append(item_inv)


class InterpreteReglas:
    """
    Intérprete del Árbol Sintáctico (AST) de las Reglas de Tráfico.
    Ejecuta fielmente:
      - 'para cada arista/nodo ...'
      - 'si hora entre T1 y T2 ... sino ...' (incluyendo cruce de medianoche)
      - 'si (condicion_expr) ...'
      - asignaciones dinámicas 'e.peso := e.peso * 5;' o 'factor := 2;'
    """

    def __init__(self, grafo: GrafoModelo, hora_consulta: Optional[str] = None):
        self.grafo = grafo
        self.hora_consulta = hora_consulta
        self.minutos_consulta = None
        self.aristas_modificadas = 0
        if hora_consulta:
            hh, mm = map(int, hora_consulta.split(":"))
            self.minutos_consulta = hh * 60 + mm

    def ejecutar_regla(self, ctx_regla, nombre_regla: str):
        if not ctx_regla:
            return
        env: Dict[str, Any] = {}
        self._ejecutar_bloque(ctx_regla.bloque(), env, nombre_regla)

    def _ejecutar_bloque(self, bloque_ctx, env: Dict[str, Any], nombre_regla: str):
        if not bloque_ctx:
            return
        instrs_ctx = bloque_ctx.instrucciones()
        while instrs_ctx and hasattr(instrs_ctx, 'instruccion') and instrs_ctx.instruccion():
            self._ejecutar_instruccion(instrs_ctx.instruccion(), env, nombre_regla)
            instrs_ctx = instrs_ctx.instrucciones()

    def _ejecutar_instruccion(self, instr_ctx, env: Dict[str, Any], nombre_regla: str):
        if instr_ctx.siInstr():
            self._ejecutar_si(instr_ctx.siInstr(), env, nombre_regla)
        elif instr_ctx.paraInstr():
            self._ejecutar_para(instr_ctx.paraInstr(), env, nombre_regla)
        elif instr_ctx.asignacion():
            self._ejecutar_asignacion(instr_ctx.asignacion(), env, nombre_regla)

    def _eval_condicion(self, cond_ctx, env: Dict[str, Any]) -> bool:
        if cond_ctx.HORA_KW():
            if self.minutos_consulta is None:
                return False
            horas = cond_ctx.HORA()
            h1_str = horas[0].getText()
            h2_str = horas[1].getText()
            hh1, mm1 = map(int, h1_str.split(':'))
            hh2, mm2 = map(int, h2_str.split(':'))
            t1 = hh1 * 60 + mm1
            t2 = hh2 * 60 + mm2
            if t1 <= t2:
                return t1 <= self.minutos_consulta <= t2
            else:
                # Cruce de medianoche (ej. 23:00 a 05:00)
                return self.minutos_consulta >= t1 or self.minutos_consulta <= t2
        elif cond_ctx.expr():
            val = self._eval_expr(cond_ctx.expr(), env)
            return bool(val) and val != 0.0
        return False

    def _ejecutar_si(self, si_ctx, env: Dict[str, Any], nombre_regla: str):
        if self._eval_condicion(si_ctx.condicion(), env):
            self._ejecutar_bloque(si_ctx.bloque(), env, nombre_regla)
        elif si_ctx.sinoOpt() and si_ctx.sinoOpt().bloque():
            self._ejecutar_bloque(si_ctx.sinoOpt().bloque(), env, nombre_regla)

    def _ejecutar_para(self, para_ctx, env: Dict[str, Any], nombre_regla: str):
        tipo_elem = para_ctx.tipoElemento().getText()  # 'arista' o 'nodo'
        var_id = para_ctx.ID(0).getText()
        grafo_id = para_ctx.ID(1).getText()

        if grafo_id != self.grafo.nombre:
            return

        if tipo_elem == 'arista':
            # Recorrer todas las aristas del grafo objetivo
            for origen, lista_aristas in self.grafo.aristas.items():
                for arista in lista_aristas:
                    local_env = dict(env)
                    local_env[var_id] = arista
                    self._ejecutar_bloque(para_ctx.bloque(), local_env, nombre_regla)
        elif tipo_elem == 'nodo':
            for nodo_id, coords in self.grafo.nodos.items():
                local_env = dict(env)
                local_env[var_id] = {"id": nodo_id, "lat": coords[0], "lon": coords[1]}
                self._ejecutar_bloque(para_ctx.bloque(), local_env, nombre_regla)

    def _ejecutar_asignacion(self, asig_ctx, env: Dict[str, Any], nombre_regla: str):
        acceso = asig_ctx.acceso()
        var_id = acceso.ID().getText()
        val = self._eval_expr(asig_ctx.expr(), env)

        if acceso.atributoOpt() and acceso.atributoOpt().PUNTO():
            attr = acceso.atributoOpt().atributo().getText()
            if var_id in env and isinstance(env[var_id], dict):
                target = env[var_id]
                if attr == 'peso':
                    nuevo_peso = float(val)
                    if nuevo_peso < 0.0:
                        raise ValueError(
                            f"[E3 Runtime] Peso negativo ({nuevo_peso:.2f}) en arista "
                            f"{target['origen']} -> {target['destino']} tras regla '{nombre_regla}': A* exige pesos >= 0"
                        )
                    target['peso'] = nuevo_peso
                    target['modificado_por'] = f"{nombre_regla} (peso={nuevo_peso:.2f})"
                    self.aristas_modificadas += 1
                elif attr in ('tipo', 'tipo_via'):
                    target['tipo'] = val
                    target['tipo_via'] = val
                else:
                    target[attr] = val
        else:
            env[var_id] = val

    def _eval_expr(self, ctx, env: Dict[str, Any]) -> Any:
        if hasattr(ctx, 'OPREL') and ctx.OPREL():
            izq = self._eval_expr(ctx.expr(), env)
            der = self._eval_expr(ctx.suma(), env)
            op = ctx.OPREL().getText()
            if op == '==':
                return 1.0 if izq == der else 0.0
            elif op == '!=':
                return 1.0 if izq != der else 0.0
            else:
                try:
                    fizq, fder = float(izq), float(der)
                    ops = {
                        '<':  fizq < fder,
                        '<=': fizq <= fder,
                        '>':  fizq > fder,
                        '>=': fizq >= fder,
                    }
                    return 1.0 if ops.get(op, False) else 0.0
                except (ValueError, TypeError):
                    return 0.0

        if hasattr(ctx, 'MAS') and (ctx.MAS() or ctx.MENOS()):
            izq = self._eval_expr(ctx.suma(), env)
            der = self._eval_expr(ctx.termino(), env)
            try:
                fizq, fder = float(izq), float(der)
                return fizq + fder if ctx.MAS() else fizq - fder
            except (ValueError, TypeError):
                return 0.0

        if hasattr(ctx, 'POR') and (ctx.POR() or ctx.DIV()):
            izq = self._eval_expr(ctx.termino(), env)
            der = self._eval_expr(ctx.factor(), env)
            try:
                fizq, fder = float(izq), float(der)
                return fizq * fder if ctx.POR() else (fizq / fder if fder != 0 else 0.0)
            except (ValueError, TypeError):
                return 0.0

        if hasattr(ctx, 'MENOS') and ctx.MENOS() and hasattr(ctx, 'factor') and ctx.factor():
            return -float(self._eval_expr(ctx.factor(), env))

        if hasattr(ctx, 'NUM') and ctx.NUM():
            return float(ctx.NUM().getText())

        if hasattr(ctx, 'llamada') and ctx.llamada():
            func_nom = ctx.llamada().ID().getText()
            args = []
            arg_ctx = ctx.llamada().argumentos()
            if arg_ctx and arg_ctx.expr():
                args.append(self._eval_expr(arg_ctx.expr(), env))
                curr = arg_ctx.masArgumentos()
                while curr and curr.expr():
                    args.append(self._eval_expr(curr.expr(), env))
                    curr = curr.masArgumentos()
            val = args[0] if args else 0.0
            if func_nom == "abs":
                return abs(val)
            elif func_nom == "sqrt":
                return math.sqrt(max(0.0, val))
            return val

        if hasattr(ctx, 'acceso') and ctx.acceso():
            var_nom = ctx.acceso().ID().getText()
            if ctx.acceso().atributoOpt() and ctx.acceso().atributoOpt().PUNTO():
                attr = ctx.acceso().atributoOpt().atributo().getText()
                if var_nom in env and isinstance(env[var_nom], dict):
                    return env[var_nom].get(attr, 0.0)
                return 0.0
            # Literal o variable
            if var_nom in env:
                return env[var_nom]
            return var_nom

        if hasattr(ctx, 'expr') and ctx.expr():
            return self._eval_expr(ctx.expr(), env)

        if hasattr(ctx, 'suma') and ctx.suma():
            return self._eval_expr(ctx.suma(), env)

        if hasattr(ctx, 'termino') and ctx.termino():
            return self._eval_expr(ctx.termino(), env)

        if hasattr(ctx, 'factor') and ctx.factor():
            return self._eval_expr(ctx.factor(), env)

        return 0.0


class MotorAStar:
    """Motor de ejecución del algoritmo A* con evaluación heurística LLVM y reglas dinámicas interpretadas."""

    def __init__(self, tabla: TablaSimbolos, ejecutor_llvm: EjecutorHeuristicaLLVM):
        self.tabla = tabla
        self.ejecutor_llvm = ejecutor_llvm
        self.grafos: Dict[str, GrafoModelo] = {}
        self.rutas_calculadas: Dict[str, Dict[str, Any]] = {}

        self._construir_grafos()

    def _construir_grafos(self):
        """Carga la topología de grafos, nodos y aristas desde la Tabla de Símbolos."""
        for s in self.tabla.simbolos_por_tipo(TipoSimbolo.GRAFO):
            dirigido = s.atributos.get("dirigido", "False") == "True"
            self.grafos[s.nombre] = GrafoModelo(s.nombre, dirigido)

        for s in self.tabla.simbolos_por_tipo(TipoSimbolo.NODO):
            grafo_nom = s.atributos.get("grafo")
            if grafo_nom in self.grafos:
                lat = float(s.atributos.get("lat", 0.0))
                lon = float(s.atributos.get("lon", 0.0))
                self.grafos[grafo_nom].agregar_nodo(s.nombre, lat, lon)

        for s in self.tabla.simbolos_por_tipo(TipoSimbolo.ARISTA):
            grafo_nom = s.atributos.get("grafo")
            if grafo_nom in self.grafos:
                orig = s.atributos.get("origen")
                dest = s.atributos.get("destino")
                if not orig or not dest:
                    continue
                peso = float(s.atributos.get("peso", 1.0))
                unidad = s.atributos.get("unidad", "min")
                flecha = s.atributos.get("flecha", "->")
                tipo_via = s.atributos.get("tipo_via")
                self.grafos[grafo_nom].agregar_arista(orig, dest, peso, unidad, flecha, tipo_via)

    def reset_pesos(self, grafo: GrafoModelo):
        """Restaura todos los pesos originales del grafo para evitar contaminación entre búsquedas."""
        for lista_aristas in grafo.aristas.values():
            for arista in lista_aristas:
                arista["peso"] = arista["peso_original"]
                arista["modificado_por"] = None

    def aplicar_regla(self, grafo: GrafoModelo, nombre_regla: Optional[str], hora_consulta: Optional[str]) -> int:
        """Ejecuta el AST de la regla invocada explícitamente en la búsqueda y retorna aristas modificadas."""
        if not nombre_regla:
            return 0

        ctx_regla = self.tabla.reglas_ast.get(nombre_regla)
        if not ctx_regla:
            return 0

        interprete = InterpreteReglas(grafo, hora_consulta)
        interprete.ejecutar_regla(ctx_regla, nombre_regla)
        return interprete.aristas_modificadas

    def resolver_busqueda(self, nombre_ruta: str) -> Optional[Dict[str, Any]]:
        """
        Ejecuta el algoritmo A* aislando el estado de pesos y evaluando heurísticas LLVM.
        """
        sim_ruta = None
        for s in self.tabla.simbolos_por_tipo(TipoSimbolo.RUTA):
            if s.nombre == nombre_ruta:
                sim_ruta = s
                break

        if not sim_ruta:
            return None

        grafo_nom = sim_ruta.atributos.get("grafo")
        origen = sim_ruta.atributos.get("desde")
        destino = sim_ruta.atributos.get("hasta")
        heuristica_nom = sim_ruta.atributos.get("heuristica")
        nombre_regla = sim_ruta.atributos.get("regla")
        hora = sim_ruta.atributos.get("hora")

        if grafo_nom not in self.grafos:
            return None

        grafo = self.grafos[grafo_nom]

        # 1. AISLAMIENTO: Reiniciar pesos a valores originales
        self.reset_pesos(grafo)

        # 2. INTERPRETACIÓN DE REGLAS: Solo si fue invocada explícitamente en la consulta
        aristas_mod = 0
        if nombre_regla:
            aristas_mod = self.aplicar_regla(grafo, nombre_regla, hora)

        if origen not in grafo.nodos or destino not in grafo.nodos:
            return None

        dest_lat, dest_lon = grafo.nodos[destino]

        # 3. Algoritmo A* con Cola de Prioridad (Priority Queue)
        h_inicial = self.ejecutor_llvm.evaluar(
            heuristica_nom,
            grafo.nodos[origen][0], grafo.nodos[origen][1],
            dest_lat, dest_lon
        )

        frontier = []
        heapq.heappush(frontier, (h_inicial, 0.0, origen, [origen], []))
        costo_minimo = {origen: 0.0}

        mejor_camino = None
        mejor_costo = float("inf")
        mejor_aristas = []

        while frontier:
            f, g, u, path, edges_used = heapq.heappop(frontier)

            if u == destino:
                mejor_camino = path
                mejor_costo = g
                mejor_aristas = edges_used
                break

            if g > costo_minimo.get(u, float("inf")):
                continue

            for arista in grafo.aristas.get(u, []):
                v = arista["destino"]
                peso = arista["peso"]
                nuevo_g = g + peso

                if nuevo_g < costo_minimo.get(v, float("inf")):
                    costo_minimo[v] = nuevo_g
                    v_lat, v_lon = grafo.nodos[v]

                    # Cálculo de h(v, destino) mediante la función LLVM / Fallback AST exacto
                    h_val = self.ejecutor_llvm.evaluar(heuristica_nom, v_lat, v_lon, dest_lat, dest_lon)
                    nuevo_f = nuevo_g + h_val

                    heapq.heappush(frontier, (
                        nuevo_f,
                        nuevo_g,
                        v,
                        path + [v],
                        edges_used + [arista]
                    ))

        advertencias = []
        # R2: Regla sin efecto en la búsqueda activa
        if nombre_regla and aristas_mod == 0:
            advertencias.append(
                f"La regla '{nombre_regla}' no modificó ninguna arista en la búsqueda '{nombre_ruta}'"
            )

        resultado = {
            "nombre": nombre_ruta,
            "grafo": grafo_nom,
            "origen": origen,
            "destino": destino,
            "heuristica": heuristica_nom,
            "regla": nombre_regla,
            "hora": hora,
            "encontrado": mejor_camino is not None,
            "camino": mejor_camino,
            "costo_total": mejor_costo,
            "aristas": mejor_aristas,
            "advertencias": advertencias,
            "backend": "LLVM JIT (Nativo)" if self.ejecutor_llvm.usa_llvmlite_nativo else "Evaluador AST Exacto (Fiel al Código)"
        }

        self.rutas_calculadas[nombre_ruta] = resultado
        return resultado

    def imprimir_resultado(self, nombre_ruta: str):
        """Imprime en consola el reporte formateado de la ruta encontrada."""
        res = self.rutas_calculadas.get(nombre_ruta)
        if not res:
            res = self.resolver_busqueda(nombre_ruta)

        if not res or not res["encontrado"]:
            print(f"\n[A* Engine] Sin ruta entre {res.get('origen', '?')} y {res.get('destino', '?')}")
            return

        print()
        print("=" * 80)
        print("  RESULTADO DE BÚSQUEDA DE RUTA ÓPTIMA — PathLang A*")
        print("=" * 80)
        print(f"  Identificador de Ruta : {res['nombre']}")
        print(f"  Grafo de Red          : {res['grafo']}")
        print(f"  Nodo Origen           : {res['origen']}")
        print(f"  Nodo Destino          : {res['destino']}")
        print(f"  Función Heurística    : {res['heuristica']}")
        print(f"  Backend Heurística    : {res['backend']}")
        if res['regla']:
            print(f"  Regla Invocada        : {res['regla']}")
        if res['hora']:
            print(f"  Hora de Consulta      : {res['hora']}")
        print("-" * 80)
        print(f"  Trayectoria Óptima    : {' -> '.join(res['camino'])}")
        print(f"  Costo Total Acumulado : {res['costo_total']:.2f} {res['aristas'][0]['unidad'] if res['aristas'] else 'min'}")
        print("-" * 80)
        print("  DETALLE POR TRAMO:")
        for i, a in enumerate(res['aristas'], 1):
            mod_info = f" [REGLA: {a['modificado_por']}]" if a['modificado_por'] else ""
            print(f"   {i}. {a['origen']} {a['flecha']} {a['destino']} : {a['peso']:.2f} {a['unidad']} (vía: {a['tipo_via']}){mod_info}")
        for adv in res.get("advertencias", []):
            print(f"  ⚠ ADVERTENCIA: {adv}")
        print("=" * 80)
        print()
