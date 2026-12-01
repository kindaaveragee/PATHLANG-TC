# =============================================================================
#  tests/oraculo/validar_oraculo.py — Validación Exhaustiva contra Oráculo
#  Hito 3: Teoría de Compiladores 2026-2
#
#  1. Valida JIT LLVM vs AST vs Oráculo Matemático en 1000 puntos aleatorios (tol=1e-9).
#  2. Valida Motor A* vs Dijkstra canónico en 500 grafos aleatorios (tol=1e-6).
# =============================================================================

import sys
import os
import random
import math
from typing import Tuple, List, Dict, Any

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(ROOT_DIR, "gen"))

from tabla_simbolos import TablaSimbolos, Simbolo, TipoSimbolo
from codegen_llvm import GeneradorLLVM, EjecutorHeuristicaLLVM
from runtime_astar import MotorAStar, GrafoModelo
from tests.oraculo.referencia import DijkstraOraculo, eval_manhattan, eval_euclidiana, generar_lote, GrafoAleatorio


def validar_heuristica_jit_vs_ast(n_puntos: int = 1000, tolerancia: float = 1e-9) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Compara la evaluación compilada con JIT LLVM contra el evaluador AST y
    las funciones matemáticas de referencia en `n_puntos` puntos aleatorios.
    """
    # Programa sintético con dos heurísticas: Manhattan y Euclidiana
    codigo_pathlang = (
        "grafo G { nodo A(0,0); nodo B(1,1); }\n"
        "heuristica Manhattan(a, b) { retornar abs(a.lat - b.lat) + abs(a.lon - b.lon); }\n"
        "heuristica Euclidiana(a, b) { retornar sqrt((a.lat - b.lat)*(a.lat - b.lat) + (a.lon - b.lon)*(a.lon - b.lon)); }\n"
    )

    from antlr4 import InputStream, CommonTokenStream
    from PathLangLexer import PathLangLexer
    from PathLangParser import PathLangParser
    from semantico import AnalizadorSemantico

    lexer = PathLangLexer(InputStream(codigo_pathlang))
    tokens = CommonTokenStream(lexer)
    parser = PathLangParser(tokens)
    tree = parser.programa()

    tabla = TablaSimbolos()
    sem = AnalizadorSemantico(tabla)
    sem.visit(tree)

    gen_llvm = GeneradorLLVM(tabla)
    gen_llvm.visit(tree)
    ir_code = gen_llvm.generar_modulo_completo()

    ejecutor = EjecutorHeuristicaLLVM(ir_code, tabla)
    if not ejecutor.usa_llvmlite_nativo:
        return False, f"El JIT LLVM no se pudo inicializar: {ejecutor.error_jit}", {}

    rng = random.Random(12345)
    max_diff_manhattan = 0.0
    max_diff_euclidiana = 0.0

    for _ in range(n_puntos):
        lat1 = rng.uniform(-90.0, 90.0)
        lon1 = rng.uniform(-180.0, 180.0)
        lat2 = rng.uniform(-90.0, 90.0)
        lon2 = rng.uniform(-180.0, 180.0)

        # 1. Manhattan: JIT vs AST vs Oráculo
        jit_m = ejecutor.evaluar("Manhattan", lat1, lon1, lat2, lon2)
        ast_m = ejecutor.evaluar_ast("Manhattan", lat1, lon1, lat2, lon2)
        ref_m = eval_manhattan(lat1, lon1, lat2, lon2)

        diff_m1 = abs(jit_m - ast_m)
        diff_m2 = abs(jit_m - ref_m)
        max_diff_manhattan = max(max_diff_manhattan, diff_m1, diff_m2)

        if diff_m1 > tolerancia or diff_m2 > tolerancia:
            return False, f"Discrepancia en Manhattan: JIT={jit_m}, AST={ast_m}, Ref={ref_m}", {}

        # 2. Euclidiana: JIT vs AST vs Oráculo
        jit_e = ejecutor.evaluar("Euclidiana", lat1, lon1, lat2, lon2)
        ast_e = ejecutor.evaluar_ast("Euclidiana", lat1, lon1, lat2, lon2)
        ref_e = eval_euclidiana(lat1, lon1, lat2, lon2)

        diff_e1 = abs(jit_e - ast_e)
        diff_e2 = abs(jit_e - ref_e)
        max_diff_euclidiana = max(max_diff_euclidiana, diff_e1, diff_e2)

        if diff_e1 > tolerancia or diff_e2 > tolerancia:
            return False, f"Discrepancia en Euclidiana: JIT={jit_e}, AST={ast_e}, Ref={ref_e}", {}

    stats = {
        "puntos_evaluados": n_puntos,
        "max_diff_manhattan": max_diff_manhattan,
        "max_diff_euclidiana": max_diff_euclidiana,
        "tolerancia": tolerancia,
        "jit_activo": True
    }
    return True, f"OK ({n_puntos} puntos, error max < {tolerancia})", stats


def validar_astar_vs_dijkstra(cantidad_grafos: int = 500, tolerancia: float = 1e-6) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Compara el motor A* (con heurística euclidiana admisible JIT) contra
    DijkstraOraculo en un lote de grafos aleatorios (seed fija = 42).
    """
    # Preparar heurística euclidiana JIT
    codigo_heur = (
        "grafo G { nodo A(0,0); nodo B(1,1); }\n"
        "heuristica Euclidiana(a, b) { retornar sqrt((a.lat - b.lat)*(a.lat - b.lat) + (a.lon - b.lon)*(a.lon - b.lon)); }\n"
    )
    from antlr4 import InputStream, CommonTokenStream
    from PathLangLexer import PathLangLexer
    from PathLangParser import PathLangParser
    from semantico import AnalizadorSemantico

    lexer = PathLangLexer(InputStream(codigo_heur))
    tokens = CommonTokenStream(lexer)
    parser = PathLangParser(tokens)
    tree = parser.programa()

    tabla_base = TablaSimbolos()
    sem = AnalizadorSemantico(tabla_base)
    sem.visit(tree)

    gen_llvm = GeneradorLLVM(tabla_base)
    gen_llvm.visit(tree)
    ir_code = gen_llvm.generar_modulo_completo()
    ejecutor = EjecutorHeuristicaLLVM(ir_code, tabla_base)

    grafos = generar_lote(seed=42, cantidad=cantidad_grafos, nodos_min=3, nodos_max=15)

    coincidentes = 0
    incongruencias = []

    for idx, g_rnd in enumerate(grafos):
        nodos = g_rnd.nombres_nodos()
        origen = nodos[0]
        destino = nodos[-1]

        # 1. Resolver con Dijkstra canónico
        dijk = DijkstraOraculo()
        for n, coords in g_rnd.nodos.items():
            dijk.agregar_nodo(n, coords[0], coords[1])
        for a in g_rnd.aristas:
            dijk.agregar_arista(a["origen"], a["destino"], a["peso"], bidireccional=not g_rnd.dirigido)

        res_dijk = dijk.resolver(origen, destino)

        # 2. Configurar MotorAStar
        # Construir TablaSimbolos para este grafo
        tabla_g = TablaSimbolos()
        tabla_g.heuristicas_ast = dict(tabla_base.heuristicas_ast)

        tabla_g.declarar(
            nombre=g_rnd.nombre,
            tipo=TipoSimbolo.GRAFO,
            linea=1,
            atributos={"dirigido": str(g_rnd.dirigido)}
        )

        linea_idx = 2
        for n, coords in g_rnd.nodos.items():
            tabla_g.declarar(
                nombre=n,
                tipo=TipoSimbolo.NODO,
                linea=linea_idx,
                atributos={"lat": str(coords[0]), "lon": str(coords[1]), "grafo": g_rnd.nombre}
            )
            linea_idx += 1

        for a in g_rnd.aristas:
            flecha = "->" if g_rnd.dirigido else "<->"
            tabla_g.declarar(
                nombre=f"__ar_{a['origen']}_{a['destino']}_{linea_idx}",
                tipo=TipoSimbolo.ARISTA,
                linea=linea_idx,
                atributos={
                    "origen": a["origen"],
                    "destino": a["destino"],
                    "peso": str(a["peso"]),
                    "unidad": "km",
                    "flecha": flecha,
                    "grafo": g_rnd.nombre
                }
            )
            linea_idx += 1

        ruta_nom = f"r_{idx}"
        tabla_g.declarar(
            nombre=ruta_nom,
            tipo=TipoSimbolo.RUTA,
            linea=linea_idx,
            atributos={
                "desde": origen,
                "hasta": destino,
                "grafo": g_rnd.nombre,
                "heuristica": "Euclidiana"
            }
        )

        motor = MotorAStar(tabla_g, ejecutor)
        res_astar = motor.resolver_busqueda(ruta_nom)

        # 3. Comparar resultados
        if res_dijk is None:
            # Dijkstra no encontró ruta
            if not res_astar or not res_astar["encontrado"]:
                coincidentes += 1
            else:
                incongruencias.append(f"Grafo {idx}: Dijkstra no encontró ruta pero A* sí")
        else:
            costo_dijk, camino_dijk = res_dijk
            if not res_astar or not res_astar["encontrado"]:
                incongruencias.append(f"Grafo {idx}: Dijkstra encontró costo {costo_dijk} pero A* no encontró ruta")
            else:
                costo_astar = res_astar["costo_total"]
                if abs(costo_dijk - costo_astar) <= tolerancia:
                    coincidentes += 1
                else:
                    incongruencias.append(
                        f"Grafo {idx}: Diferencia de costo Dijkstra={costo_dijk:.4f} vs A*={costo_astar:.4f}"
                    )

    exitoso = (coincidentes == cantidad_grafos)
    stats = {
        "total_grafos": cantidad_grafos,
        "coincidentes": coincidentes,
        "fallos": len(incongruencias),
        "incongruencias": incongruencias[:5]
    }
    msg = f"OK ({coincidentes}/{cantidad_grafos} grafos coincidentes al 100%)" if exitoso else f"Fallaron {len(incongruencias)} grafos"
    return exitoso, msg, stats


def validar_ir_archivo(ruta_txt: str) -> Tuple[bool, str]:
    """
    Toma un archivo fuente de PathLang, compila sus heurísticas a LLVM IR
    y valida formalmente la sintaxis y tipos con llvmlite (parse_assembly + verify).
    """
    from antlr4 import FileStream, CommonTokenStream
    from PathLangLexer import PathLangLexer
    from PathLangParser import PathLangParser
    from semantico import AnalizadorSemantico
    import llvmlite.binding as llvm

    try:
        lexer = PathLangLexer(FileStream(ruta_txt, encoding="utf-8"))
        parser = PathLangParser(CommonTokenStream(lexer))
        tree = parser.programa()
        tabla = TablaSimbolos()
        sem = AnalizadorSemantico(tabla)
        sem.visit(tree)

        if tabla.errores:
            return False, f"Errores semánticos: {tabla.errores}"

        gen = GeneradorLLVM(tabla)
        gen.visit(tree)
        codigo_ir = gen.generar_modulo_completo()

        llvm.initialize_native_target()
        tm = llvm.Target.from_default_triple().create_target_machine()
        mod = llvm.parse_assembly(codigo_ir)
        mod.triple = tm.triple
        mod.data_layout = str(tm.target_data)
        mod.verify()
        return True, "LLVM IR válido (parse_assembly + verify OK)"
    except Exception as ex:
        return False, f"Fallo de verificación LLVM IR: {ex}"


def validar_ir_todos_los_validos() -> List[Tuple[str, bool, str]]:
    """
    Valida el código LLVM IR emitido para todos los programas de tests/validos/.
    """
    import glob
    archivos = sorted(glob.glob(os.path.join(ROOT_DIR, "tests", "validos", "test_valido_*.txt")))
    resultados = []
    for f in archivos:
        rel = os.path.relpath(f, ROOT_DIR)
        ok, msg = validar_ir_archivo(f)
        resultados.append((rel, ok, msg))
    return resultados


def validar_comportamiento_mostrar() -> Tuple[bool, str]:
    """Verifica que 'mostrar' controle qué rutas se imprimen en test_valido_09.txt."""
    import subprocess
    ruta_09 = os.path.join(ROOT_DIR, "tests", "validos", "test_valido_09.txt")
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT_DIR, "main.py"), ruta_09],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT_DIR
    )
    out = proc.stdout
    tiene_r1 = "Identificador de Ruta : r1" in out
    omite_r2 = "Identificador de Ruta : r2" not in out
    if tiene_r1 and omite_r2:
        return True, "OK (r1 impresa, r2 omitida al no tener mostrar)"
    return False, f"Fallo en control de mostrar (tiene_r1={tiene_r1}, omite_r2={omite_r2})"


def validar_cruce_medianoche_y_tipo_via() -> Tuple[bool, str]:
    """Verifica cruce de medianoche (23:00-05:00 a las 02:00) y filtro e.tipo == avenida en test_valido_10.txt."""
    import subprocess
    ruta_10 = os.path.join(ROOT_DIR, "tests", "validos", "test_valido_10.txt")
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT_DIR, "main.py"), ruta_10],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT_DIR
    )
    out = proc.stdout
    ok_ruta = "Trayectoria Óptima    : Centro -> Norte -> Meta" in out
    ok_costo = "Costo Total Acumulado : 10.00 min" in out
    if ok_ruta and ok_costo:
        return True, "OK (desvío Centro -> Norte -> Meta, 10.00 min a las 02:00)"
    return False, f"Fallo en cruce de medianoche / tipo_via (ok_ruta={ok_ruta}, ok_costo={ok_costo})"


def validar_aislamiento_reset_pesos() -> Tuple[bool, str]:
    """Verifica que reset_pesos aisle r1 (con HoraPunta=30.0) de r2 (sin regla=15.0)."""
    from antlr4 import FileStream, CommonTokenStream
    from PathLangLexer import PathLangLexer
    from PathLangParser import PathLangParser
    from semantico import AnalizadorSemantico

    ruta_09 = os.path.join(ROOT_DIR, "tests", "validos", "test_valido_09.txt")
    lexer = PathLangLexer(FileStream(ruta_09, encoding="utf-8"))
    parser = PathLangParser(CommonTokenStream(lexer))
    tree = parser.programa()
    tabla = TablaSimbolos()
    AnalizadorSemantico(tabla).visit(tree)

    gen = GeneradorLLVM(tabla)
    gen.visit(tree)
    ejecutor = EjecutorHeuristicaLLVM(gen.generar_modulo_completo(), tabla)
    motor = MotorAStar(tabla, ejecutor)

    res_r1 = motor.resolver_busqueda("r1")
    res_r2 = motor.resolver_busqueda("r2")
    if res_r1 and res_r2 and abs(res_r1["costo_total"] - 30.0) < 1e-6 and abs(res_r2["costo_total"] - 15.0) < 1e-6:
        return True, "OK (r1=30.00 min con HoraPunta, r2=15.00 min aislada)"
    return False, f"Contaminación de pesos: r1={res_r1}, r2={res_r2}"


def validar_edge_cases_jit_vs_ast() -> Tuple[bool, str]:
    """Verifica paridad JIT vs AST en sqrt(<0) (NaN) y división por 0 (inf)."""
    from antlr4 import InputStream, CommonTokenStream
    from PathLangLexer import PathLangLexer
    from PathLangParser import PathLangParser
    from semantico import AnalizadorSemantico

    codigo = (
        "grafo G { nodo A(0,0); nodo B(1,1); }\n"
        "heuristica RaizNeg(a, b) { retornar sqrt(0 - 4); }\n"
        "heuristica DivCero(a, b) { retornar 1 / 0; }\n"
    )
    tree = PathLangParser(CommonTokenStream(PathLangLexer(InputStream(codigo)))).programa()
    tabla = TablaSimbolos()
    AnalizadorSemantico(tabla).visit(tree)

    gen = GeneradorLLVM(tabla)
    gen.visit(tree)
    ej = EjecutorHeuristicaLLVM(gen.generar_modulo_completo(), tabla)
    if not ej.usa_llvmlite_nativo:
        return False, "JIT no activo"

    r_jit = ej.evaluar("RaizNeg", 0, 0, 1, 1)
    r_ast = ej.evaluar_ast("RaizNeg", 0, 0, 1, 1)
    d_jit = ej.evaluar("DivCero", 0, 0, 1, 1)
    d_ast = ej.evaluar_ast("DivCero", 0, 0, 1, 1)

    ok_nan = math.isnan(r_jit) and math.isnan(r_ast)
    ok_inf = math.isinf(d_jit) and math.isinf(d_ast) and d_jit > 0 and d_ast > 0
    if ok_nan and ok_inf:
        return True, "OK (sqrt(-4)->NaN y 1/0->inf en JIT y AST)"
    return False, f"Divergencia edge cases: r=({r_jit},{r_ast}), d=({d_jit},{d_ast})"


def validar_mostrar_duplicados_y_ausente() -> Tuple[bool, str]:
    """Verifica deduplicación de 'mostrar r; mostrar r;' y ausencia de 'mostrar'."""
    import tempfile
    import subprocess

    prog_dup = (
        "grafo G { nodo A(0,0); nodo B(1,1); arista A -> B : 5 min; }\n"
        "heuristica H(a, b) { retornar 0; }\n"
        "buscar ruta r desde A hasta B en G usando H;\n"
        "mostrar r;\n"
        "mostrar r;\n"
    )
    prog_sin = (
        "grafo G { nodo A(0,0); nodo B(1,1); arista A -> B : 5 min; }\n"
        "heuristica H(a, b) { retornar 0; }\n"
        "buscar ruta r desde A hasta B en G usando H;\n"
    )

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f1:
        f1.write(prog_dup)
        p1 = f1.name
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f2:
        f2.write(prog_sin)
        p2 = f2.name

    try:
        out1 = subprocess.run([sys.executable, os.path.join(ROOT_DIR, "main.py"), p1], stdout=subprocess.PIPE, text=True, cwd=ROOT_DIR).stdout
        out2 = subprocess.run([sys.executable, os.path.join(ROOT_DIR, "main.py"), p2], stdout=subprocess.PIPE, text=True, cwd=ROOT_DIR).stdout
        ok_dup = out1.count("Identificador de Ruta : r") == 1
        ok_sin = "Identificador de Ruta" not in out2 and "No se especificaron sentencias 'mostrar" in out2
        if ok_dup and ok_sin:
            return True, "OK (duplicado imprime 1 vez; sin mostrar no imprime reporte)"
        return False, f"Fallo mostrar: ok_dup={ok_dup}, ok_sin={ok_sin}"
    finally:
        for p in (p1, p2):
            if os.path.exists(p):
                os.remove(p)
            base = os.path.splitext(os.path.basename(p))[0]
            ll_tmp = os.path.join(ROOT_DIR, "salida", f"{base}.ll")
            if os.path.exists(ll_tmp):
                os.remove(ll_tmp)


def validar_advertencias_y_exit_codes() -> Tuple[bool, str]:
    """Verifica advertencia de hora sin 'a las' y exit!=0 sin traceback en error runtime."""
    import tempfile
    import subprocess

    # 1. Regla con hora entre sin 'a las'
    prog_adv = (
        "grafo G { nodo A(0,0); nodo B(10,0); arista A -> B : 10 min; }\n"
        "heuristica H(a, b) { retornar abs(a.lat - b.lat); }\n"
        "regla HP { si hora entre 17:00 y 19:00 entonces { factor := 2; } }\n"
        "buscar ruta r desde A hasta B en G usando H con HP;\n"
        "mostrar r;\n"
    )
    # 2. Peso negativo dinámico en runtime -> exit != 0 limpio sin Traceback
    prog_rt_err = (
        "grafo G { nodo A(0,0); nodo B(1,1); arista A -> B : 5 min; }\n"
        "heuristica H(a, b) { retornar 0; }\n"
        "regla Neg { para cada arista e de G { e.peso := e.peso - 10; } }\n"
        "buscar ruta r desde A hasta B en G usando H con Neg;\n"
        "mostrar r;\n"
    )

    with tempfile.TemporaryDirectory() as tmp_out:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f1:
            f1.write(prog_adv)
            p1 = f1.name
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f2:
            f2.write(prog_rt_err)
            p2 = f2.name

        try:
            r1 = subprocess.run([sys.executable, os.path.join(ROOT_DIR, "main.py"), p1, "--out-dir", tmp_out], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT_DIR)
            r2 = subprocess.run([sys.executable, os.path.join(ROOT_DIR, "main.py"), p2, "--out-dir", tmp_out], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT_DIR)

            ok_adv_hora = "no especificó 'a las HH:MM'" in r1.stdout
            ok_rt_exit = (r2.returncode != 0) and ("[Error de Ejecución]" in r2.stdout) and ("Traceback" not in r2.stderr)

            if ok_adv_hora and ok_rt_exit:
                return True, "OK (advertencia de hora y exit!=0 limpio sin traceback)"
            return False, f"Fallo: hora={ok_adv_hora}, rt={ok_rt_exit}"
        finally:
            for p in (p1, p2):
                if os.path.exists(p):
                    os.remove(p)


def validar_codigos_salida() -> Tuple[bool, str]:
    """Verifica códigos de salida estándar de main.py: exit 0 (éxito), exit 1 (error de lenguaje o no encontrado)."""
    import subprocess
    # Exit 0
    f_val = os.path.join(ROOT_DIR, "tests", "validos", "test_valido_01.txt")
    r0 = subprocess.run([sys.executable, os.path.join(ROOT_DIR, "main.py"), f_val], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT_DIR)

    # Exit 1 (error semántico)
    f_err = os.path.join(ROOT_DIR, "tests", "errores", "semanticos", "test_error_01_semantico.txt")
    r1 = subprocess.run([sys.executable, os.path.join(ROOT_DIR, "main.py"), f_err], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT_DIR)

    # Exit 1 (archivo no encontrado)
    r_fnf = subprocess.run([sys.executable, os.path.join(ROOT_DIR, "main.py"), "archivo_inexistente_999.txt"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT_DIR)

    ok0 = (r0.returncode == 0)
    ok1 = (r1.returncode == 1 and r_fnf.returncode == 1)

    if ok0 and ok1:
        return True, "OK (exit 0 en válido, exit 1 en errores/no encontrado)"
    return False, f"Fallo en códigos: exit0={ok0} ({r0.returncode}), exit1={ok1} ({r1.returncode},{r_fnf.returncode})"


if __name__ == "__main__":
    print("Probando Heurística JIT vs AST...")
    ok_h, msg_h, stats_h = validar_heuristica_jit_vs_ast(1000)
    print("Resultado Heurística:", ok_h, msg_h)

    print("Probando A* vs Dijkstra en 500 grafos...")
    ok_a, msg_a, stats_a = validar_astar_vs_dijkstra(500)
    print("Resultado A* vs Dijkstra:", ok_a, msg_a)
