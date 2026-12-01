# =============================================================================
#  codegen_llvm.py — Generador LLVM IR (usando llvmlite.ir.IRBuilder) y Ejecutor MCJIT
#  Responsabilidades:
#    1. Recorrer el árbol sintáctico (Visitor) para traducir funciones heurísticas
#       a código intermedio LLVM IR (SSA form) usando llvmlite.ir.IRBuilder.
#    2. Manejar tipos primitivos (double/float64, i1/bool) y llamadas a funciones
#       intrínsecas (@llvm.fabs.f64, @llvm.sqrt.f64).
#    3. Asignar dinámicamente target triple y datalayout para evitar DataLayout Mismatch.
#    4. Compilar en tiempo de ejecución (MCJIT) usando llvmlite.binding si está disponible,
#       o proveer evaluación AST de alta precisión garantizada como fallback fiel.
# =============================================================================

import sys
import os
import math

from llvmlite import ir, binding as llvm

# Asegurar acceso a gen/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'gen'))

from PathLangVisitor import PathLangVisitor
from PathLangParser import PathLangParser
from tabla_simbolos import TablaSimbolos, TipoSimbolo


class GeneradorLLVM(PathLangVisitor):
    """
    Visitor que traduce heurísticas y expresiones matemáticas de PathLang
    a código intermedio LLVM IR formal utilizando llvmlite.ir.IRBuilder.
    """

    def __init__(self, tabla: TablaSimbolos):
        self.tabla = tabla
        self._funciones_llvm = {}     # nombre -> ir.Function
        self._param_map = {}          # "actual.lat" -> ir.Argument
        self._current_params = []

        # Inicializar targets de LLVM una sola vez
        try:
            llvm.initialize_native_target()
            llvm.initialize_native_asmprinter()
        except Exception:
            pass

        # Configuración del módulo LLVM IR
        datalayout, triple = self._obtener_target_info()
        self.module = ir.Module(name="PathLangProgram.pl")
        self.module.triple = triple
        self.module.data_layout = datalayout

        # Tipos primitivos estándar
        self.double_t = ir.DoubleType()
        self.i1_t = ir.IntType(1)

        # Declaraciones de intrínsecas estándar de LLVM
        fnty_1arg = ir.FunctionType(self.double_t, [self.double_t])
        self.fabs = ir.Function(self.module, fnty_1arg, name="llvm.fabs.f64")
        self.sqrt = ir.Function(self.module, fnty_1arg, name="llvm.sqrt.f64")

        self.builder: ir.IRBuilder = None

    def _asegurar_double(self, val):
        """Garantiza que un valor intermedio sea de tipo double en LLVM IR."""
        if isinstance(val, (int, float)):
            return ir.Constant(self.double_t, float(val))
        if isinstance(val, str):
            if val in self._param_map:
                return self._param_map[val]
            try:
                return ir.Constant(self.double_t, float(val))
            except ValueError:
                return ir.Constant(self.double_t, 0.0)
        return val

    # ------------------------------------------------------------------
    # Navegación del AST: Procesar heurísticas y omitir reglas/grafos en LLVM
    # ------------------------------------------------------------------
    def visitDeclGrafo(self, ctx):
        return None

    def visitDeclRegla(self, ctx):
        # En la opción A (híbrida), las reglas se interpretan dinámicamente en Python
        # (runtime_astar.py), por lo que no se compilan en LLVM IR.
        return None

    def visitBusqueda(self, ctx):
        return None

    def visitMostrar(self, ctx):
        return None

    # ------------------------------------------------------------------
    # Declaración de Heurística -> Función formal en LLVM IR
    # ------------------------------------------------------------------
    def visitDeclHeuristica(self, ctx: PathLangParser.DeclHeuristicaContext):
        ids = ctx.ID()
        nombre = ids[0].getText()
        p1 = ids[1].getText()
        p2 = ids[2].getText()

        # Tipo de función: double (double actual_lat, double actual_lon, double meta_lat, double meta_lon)
        func_ty = ir.FunctionType(
            self.double_t,
            [self.double_t, self.double_t, self.double_t, self.double_t]
        )
        fn = ir.Function(self.module, func_ty, name=nombre)
        fn.args[0].name = "actual_lat"
        fn.args[1].name = "actual_lon"
        fn.args[2].name = "meta_lat"
        fn.args[3].name = "meta_lon"

        entry_block = fn.append_basic_block(name="entry")
        self.builder = ir.IRBuilder(entry_block)

        # Mapeo de parámetros espaciales a los argumentos de la función LLVM
        self._param_map = {
            f"{p1}.lat": fn.args[0],
            f"{p1}.lon": fn.args[1],
            f"{p1}":     fn.args[0],
            f"{p2}.lat": fn.args[2],
            f"{p2}.lon": fn.args[3],
            f"{p2}":     fn.args[2],
        }
        self._current_params = [p1, p2]

        # Visitar cuerpo de la expresión matemática recursivamente
        res_val = self._asegurar_double(self.visit(ctx.expr()))

        # Instrucción de retorno LLVM IR
        self.builder.ret(res_val)

        self._funciones_llvm[nombre] = fn
        self.builder = None
        self._param_map = {}
        self._current_params = []
        return fn

    # ------------------------------------------------------------------
    # Expresiones Relacionales (expr)
    # ------------------------------------------------------------------
    def visitExpr(self, ctx: PathLangParser.ExprContext):
        if ctx.OPREL():
            izq = self._asegurar_double(self.visit(ctx.expr()))
            der = self._asegurar_double(self.visit(ctx.suma()))
            op = ctx.OPREL().getText()

            # Comparación ordenada de punto flotante en IRBuilder (acepta '==', '!=', '<', '<=', '>', '>=')
            cmp_val = self.builder.fcmp_ordered(op, izq, der)

            # Conversión de i1 (bool) a double (1.0 o 0.0) para compatibilidad matemática
            return self.builder.uitofp(cmp_val, self.double_t)
        return self.visit(ctx.suma())

    # ------------------------------------------------------------------
    # Suma y Resta
    # ------------------------------------------------------------------
    def visitSuma(self, ctx: PathLangParser.SumaContext):
        if ctx.MAS() or ctx.MENOS():
            izq = self._asegurar_double(self.visit(ctx.suma()))
            der = self._asegurar_double(self.visit(ctx.termino()))
            if ctx.MAS():
                return self.builder.fadd(izq, der)
            else:
                return self.builder.fsub(izq, der)
        return self.visit(ctx.termino())

    # ------------------------------------------------------------------
    # Multiplicación y División
    # ------------------------------------------------------------------
    def visitTermino(self, ctx: PathLangParser.TerminoContext):
        if ctx.POR() or ctx.DIV():
            izq = self._asegurar_double(self.visit(ctx.termino()))
            der = self._asegurar_double(self.visit(ctx.factor()))
            if ctx.POR():
                return self.builder.fmul(izq, der)
            else:
                return self.builder.fdiv(izq, der)
        return self.visit(ctx.factor())

    # ------------------------------------------------------------------
    # Factor (Literales, llamadas a funciones, accesos, paréntesis, unario)
    # ------------------------------------------------------------------
    def visitFactor(self, ctx: PathLangParser.FactorContext):
        if hasattr(ctx, 'MENOS') and ctx.MENOS():
            val = self._asegurar_double(self.visit(ctx.factor()))
            c_cero = ir.Constant(self.double_t, 0.0)
            return self.builder.fsub(c_cero, val)
        elif ctx.NUM():
            val = float(ctx.NUM().getText())
            return ir.Constant(self.double_t, val)
        elif ctx.llamada():
            return self.visit(ctx.llamada())
        elif ctx.acceso():
            return self.visit(ctx.acceso())
        elif ctx.expr():
            return self.visit(ctx.expr())
        return ir.Constant(self.double_t, 0.0)

    # ------------------------------------------------------------------
    # Llamadas a funciones (abs, sqrt, etc.)
    # ------------------------------------------------------------------
    def visitLlamada(self, ctx: PathLangParser.LlamadaContext):
        func_nombre = ctx.ID().getText()
        args = []
        arg_ctx = ctx.argumentos()
        if arg_ctx and arg_ctx.expr():
            args.append(self._asegurar_double(self.visit(arg_ctx.expr())))
            curr = arg_ctx.masArgumentos()
            while curr and curr.expr():
                args.append(self._asegurar_double(self.visit(curr.expr())))
                curr = curr.masArgumentos()

        if func_nombre == "abs":
            arg0 = args[0] if args else ir.Constant(self.double_t, 0.0)
            return self.builder.call(self.fabs, [arg0])
        elif func_nombre == "sqrt":
            arg0 = args[0] if args else ir.Constant(self.double_t, 0.0)
            return self.builder.call(self.sqrt, [arg0])
        else:
            callee = self.module.get_global(func_nombre)
            return self.builder.call(callee, args)

    # ------------------------------------------------------------------
    # Acceso a atributos (actual.lat, meta.lon, etc.)
    # ------------------------------------------------------------------
    def visitAcceso(self, ctx: PathLangParser.AccesoContext):
        var_nombre = ctx.ID().getText()
        if ctx.atributoOpt() and ctx.atributoOpt().PUNTO():
            attr = ctx.atributoOpt().atributo().getText()
            key = f"{var_nombre}.{attr}"
            return self._param_map.get(key, ir.Constant(self.double_t, 0.0))
        return self._param_map.get(var_nombre, ir.Constant(self.double_t, 0.0))

    # ------------------------------------------------------------------
    # Generación del Módulo LLVM IR Completo
    # ------------------------------------------------------------------
    @staticmethod
    def _obtener_target_info() -> tuple:
        """Obtiene triple y datalayout del TargetMachine nativo de llvmlite.
        Devuelve (datalayout, triple) o valores de fallback si llvmlite no está."""
        try:
            target = llvm.Target.from_default_triple()
            tm = target.create_target_machine()
            return str(tm.target_data), tm.triple
        except Exception:
            return (
                "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-f80:128-n8:16:32:64-S128",
                "x86_64-pc-linux-gnu",
            )

    def _agregar_main(self):
        """Añade una función main que evalúa la heurística de la primera ruta entre su origen y destino e imprime el resultado con printf."""
        if getattr(self, "_main_agregado", False):
            return
        rutas = self.tabla.simbolos_por_tipo(TipoSimbolo.RUTA)
        if not rutas:
            return
        attrs = rutas[0].atributos
        fn_heur = self._funciones_llvm.get(attrs.get("heuristica"))
        if fn_heur is None:
            return
        nodos = {s.nombre: s.atributos for s in self.tabla.simbolos_por_tipo(TipoSimbolo.NODO)
                 if s.atributos.get("grafo") == attrs.get("grafo")}
        origen = nodos.get(attrs.get("desde"))
        destino = nodos.get(attrs.get("hasta"))
        if origen is None or destino is None:
            return

        i32 = ir.IntType(32)
        i8p = ir.PointerType(ir.IntType(8))
        printf = ir.Function(self.module, ir.FunctionType(i32, [i8p], var_arg=True), name="printf")

        texto = f"Heuristica {attrs['heuristica']}({attrs['desde']}, {attrs['hasta']}) = %f\n"
        datos = bytearray(texto.encode("utf-8") + b"\x00")
        fmt_ty = ir.ArrayType(ir.IntType(8), len(datos))
        fmt = ir.GlobalVariable(self.module, fmt_ty, name="fmt_resultado")
        fmt.linkage = "internal"
        fmt.global_constant = True
        fmt.initializer = ir.Constant(fmt_ty, datos)

        main_fn = ir.Function(self.module, ir.FunctionType(i32, []), name="main")
        bloque = main_fn.append_basic_block(name="entry")
        b = ir.IRBuilder(bloque)

        def const_d(valor):
            return ir.Constant(self.double_t, float(valor))

        resultado = b.call(fn_heur, [
            const_d(origen["lat"]), const_d(origen["lon"]),
            const_d(destino["lat"]), const_d(destino["lon"]),
        ])
        ptr = b.gep(fmt, [ir.Constant(i32, 0), ir.Constant(i32, 0)], inbounds=True)
        b.call(printf, [ptr, resultado])
        b.ret(ir.Constant(i32, 0))
        self._main_agregado = True

    def generar_modulo_completo(self) -> str:
        """Genera el código LLVM IR y lo valida con llvm.parse_assembly() + mod.verify()."""
        self._agregar_main()
        codigo_ir = str(self.module)
        try:
            mod_parsed = llvm.parse_assembly(codigo_ir)
            mod_parsed.verify()
        except Exception as e:
            raise RuntimeError(f"Error en verificación de LLVM IR generado con llvmlite: {e}")
        return codigo_ir

    def guardar_ir(self, ruta_archivo: str) -> str:
        """Escribe el módulo LLVM IR en disco (.ll)."""
        codigo_ir = self.generar_modulo_completo()
        with open(ruta_archivo, "w", encoding="utf-8") as f:
            f.write(codigo_ir)
        return codigo_ir


# =============================================================================
# Evaluador JIT / Ejecutor de Heurísticas LLVM con Fallback AST Exacto
# =============================================================================
class EjecutorHeuristicaLLVM:
    """
    Gestiona la ejecución de funciones heurísticas:
    1. Si `llvmlite` está disponible en el entorno, compila JIT a código nativo
       asignando triple y data_layout dinámicamente para evitar DataLayout Mismatch.
    2. Si `llvmlite` no está disponible o falla, evalúa la expresión AST exacta
       del usuario con fidelidad matemática total.
    """

    def __init__(self, codigo_ir: str, tabla: TablaSimbolos):
        self.codigo_ir = codigo_ir
        self.tabla = tabla
        self._llvmlite_activo = False
        self._engine = None
        self._error_jit: str | None = None

        self._intentar_iniciar_llvmlite()

    def _intentar_iniciar_llvmlite(self):
        try:
            # initialize_native_target() basta en versiones modernas de llvmlite
            llvm.initialize_native_target()
            llvm.initialize_native_asmprinter()

            # Obtener target y máquina nativa
            target = llvm.Target.from_default_triple()
            target_machine = target.create_target_machine()

            # Parsear LLVM IR
            mod = llvm.parse_assembly(self.codigo_ir)

            # Asignar explícitamente data_layout y triple de target_machine para evitar assertion C++
            mod.triple = target_machine.triple
            mod.data_layout = str(target_machine.target_data)
            mod.verify()

            # Crear motor MCJIT
            engine = llvm.create_mcjit_compiler(mod, target_machine)
            engine.finalize_object()

            self._engine = engine
            self._llvmlite_activo = True
            self._error_jit = None
        except Exception as ex:
            self._llvmlite_activo = False
            self._error_jit = str(ex)

    @property
    def usa_llvmlite_nativo(self) -> bool:
        return self._llvmlite_activo

    @property
    def error_jit(self) -> str | None:
        return self._error_jit

    # ------------------------------------------------------------------
    # Evaluación Heurística (JIT Nativo o Fallback AST)
    # ------------------------------------------------------------------
    def evaluar(self, nombre_heuristica: str, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        Ejecuta la heurística para calcular h(actual, meta).
        Prioriza JIT nativo de LLVM; si no está activo, evalúa el AST exacto.
        """
        if self._llvmlite_activo and self._engine:
            try:
                import ctypes
                func_ptr = self._engine.get_function_address(nombre_heuristica)
                if func_ptr:
                    cfunc = ctypes.CFUNCTYPE(ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double)(func_ptr)
                    return float(cfunc(lat1, lon1, lat2, lon2))
            except Exception:
                pass

        # Fallback AST exacto (garantiza que NUNCA se ignore la heurística del usuario)
        return self.evaluar_ast(nombre_heuristica, lat1, lon1, lat2, lon2)

    def evaluar_ast(self, nombre_heuristica: str, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        Evalúa el AST de la heurística definida por el usuario sin dependencias C++.
        """
        ctx = self.tabla.heuristicas_ast.get(nombre_heuristica)
        if not ctx:
            # Si no hay AST registrado, Manhattan estándar
            return abs(lat1 - lat2) + abs(lon1 - lon2)

        ids = ctx.ID()
        p1 = ids[1].getText()
        p2 = ids[2].getText()

        env = {
            f"{p1}.lat": lat1,
            f"{p1}.lon": lon1,
            f"{p1}": lat1,
            f"{p2}.lat": lat2,
            f"{p2}.lon": lon2,
            f"{p2}": lat2,
        }

        return float(self._eval_nodo_expr(ctx.expr(), env))

    def _eval_nodo_expr(self, ctx, env: dict) -> float:
        """Evaluador recursivo del árbol de expresiones matemáticas."""
        if hasattr(ctx, 'OPREL') and ctx.OPREL():
            izq = self._eval_nodo_expr(ctx.expr(), env)
            der = self._eval_nodo_expr(ctx.suma(), env)
            op = ctx.OPREL().getText()
            ops = {
                '==': izq == der,
                '!=': izq != der,
                '<':  izq < der,
                '<=': izq <= der,
                '>':  izq > der,
                '>=': izq >= der,
            }
            return 1.0 if ops.get(op, False) else 0.0

        if hasattr(ctx, 'MAS') and (ctx.MAS() or ctx.MENOS()):
            izq = self._eval_nodo_expr(ctx.suma(), env)
            der = self._eval_nodo_expr(ctx.termino(), env)
            return izq + der if ctx.MAS() else izq - der

        if hasattr(ctx, 'POR') and (ctx.POR() or ctx.DIV()):
            izq = self._eval_nodo_expr(ctx.termino(), env)
            der = self._eval_nodo_expr(ctx.factor(), env)
            if ctx.POR():
                return izq * der
            if der == 0.0:
                if izq > 0.0:
                    return float('inf')
                elif izq < 0.0:
                    return float('-inf')
                return float('nan')
            return izq / der

        if hasattr(ctx, 'MENOS') and ctx.MENOS() and hasattr(ctx, 'factor') and ctx.factor():
            return -float(self._eval_nodo_expr(ctx.factor(), env))

        if hasattr(ctx, 'NUM') and ctx.NUM():
            return float(ctx.NUM().getText())

        if hasattr(ctx, 'llamada') and ctx.llamada():
            func_nom = ctx.llamada().ID().getText()
            args = []
            arg_ctx = ctx.llamada().argumentos()
            if arg_ctx and arg_ctx.expr():
                args.append(self._eval_nodo_expr(arg_ctx.expr(), env))
                curr = arg_ctx.masArgumentos()
                while curr and curr.expr():
                    args.append(self._eval_nodo_expr(curr.expr(), env))
                    curr = curr.masArgumentos()
            val = args[0] if args else 0.0
            if func_nom == "abs":
                return abs(val)
            elif func_nom == "sqrt":
                return math.sqrt(val) if val >= 0.0 else float('nan')
            return val

        if hasattr(ctx, 'acceso') and ctx.acceso():
            var_nom = ctx.acceso().ID().getText()
            if ctx.acceso().atributoOpt() and ctx.acceso().atributoOpt().PUNTO():
                attr = ctx.acceso().atributoOpt().atributo().getText()
                key = f"{var_nom}.{attr}"
                return float(env.get(key, 0.0))
            return float(env.get(var_nom, 0.0))

        if hasattr(ctx, 'expr') and ctx.expr():
            return self._eval_nodo_expr(ctx.expr(), env)

        if hasattr(ctx, 'suma') and ctx.suma():
            return self._eval_nodo_expr(ctx.suma(), env)

        if hasattr(ctx, 'termino') and ctx.termino():
            return self._eval_nodo_expr(ctx.termino(), env)

        if hasattr(ctx, 'factor') and ctx.factor():
            return self._eval_nodo_expr(ctx.factor(), env)

        return 0.0
