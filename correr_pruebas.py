#!/usr/bin/env python3
# =============================================================================
#  correr_pruebas.py — Suite Automatizada de Validación para PathLang
#  Hitos 2 y 3: Teoría de Compiladores 2026-2
#
#  Uso:
#    python correr_pruebas.py                 -> Ejecuta suite completa (Parte A + B)
#    python correr_pruebas.py --front-only    -> Ejecuta solo Parte A (Front-End)
#    python correr_pruebas.py --solo-backend  -> Ejecuta solo Parte B (Backend + Oráculo)
# =============================================================================

import sys
import os
import glob
import subprocess
from typing import Dict, List, Tuple

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
GEN_DIR = os.path.join(ROOT_DIR, "gen")
TESTS_DIR = os.path.join(ROOT_DIR, "tests")

# Asegurar PYTHONPATH
os.environ["PYTHONPATH"] = f"{GEN_DIR}{os.pathsep}{os.environ.get('PYTHONPATH', '')}"


class ResultadoPrueba:
    def __init__(self, archivo: str, categoria: str, esperado: str, obtenido: str, exitoso: bool, detalle: str = ""):
        self.archivo = archivo
        self.categoria = categoria
        self.esperado = esperado
        self.obtenido = obtenido
        self.exitoso = exitoso
        self.detalle = detalle


def ejecutar_driver(archivo_prueba: str, flags: List[str] = None) -> Tuple[int, str, str]:
    """Ejecuta main.py sobre un archivo de prueba y captura retorno y salida."""
    cmd = [sys.executable, os.path.join(ROOT_DIR, "main.py"), archivo_prueba]
    if flags:
        cmd.extend(flags)

    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT_DIR)
    return proc.returncode, proc.stdout, proc.stderr


def probar_validos(front_only: bool = False) -> List[ResultadoPrueba]:
    resultados = []
    archivos = sorted(glob.glob(os.path.join(TESTS_DIR, "validos", "test_valido_*.txt")))

    flags = ["--front-only"] if front_only else []

    for f in archivos:
        rel_path = os.path.relpath(f, ROOT_DIR)
        code, out, err = ejecutar_driver(f, flags)

        es_valido = "PROGRAMA VÁLIDO" in out or "PROGRAMA VALIDO" in out
        tiene_error = "Error Léxico" in out or "Error Sintáctico" in out or "Error Semántico" in out or "INVÁLIDO" in out

        exitoso = es_valido and not tiene_error

        res = ResultadoPrueba(
            archivo=rel_path,
            categoria="Válidos (Integración)",
            esperado="PROGRAMA VÁLIDO",
            obtenido="OK (Válido)" if exitoso else "FALLA / ERROR",
            exitoso=exitoso,
            detalle="" if exitoso else out[:200]
        )
        resultados.append(res)

    return resultados


def probar_errores_lexicos() -> List[ResultadoPrueba]:
    resultados = []
    archivos = sorted(glob.glob(os.path.join(TESTS_DIR, "errores", "lexicos", "*.txt")))

    for f in archivos:
        rel_path = os.path.relpath(f, ROOT_DIR)
        code, out, err = ejecutar_driver(f, ["--front-only"])

        exitoso = (code != 0) and ("Error Léxico" in out or "token recognition error" in out or "token recognition error" in err)
        res = ResultadoPrueba(
            archivo=rel_path,
            categoria="Errores Léxicos",
            esperado="[Error Léxico] (exit!=0)",
            obtenido="Capturado" if exitoso else f"No detectado (code={code})",
            exitoso=exitoso,
            detalle="" if exitoso else out[:200]
        )
        resultados.append(res)

    return resultados


def probar_errores_sintacticos() -> List[ResultadoPrueba]:
    resultados = []
    archivos = sorted(glob.glob(os.path.join(TESTS_DIR, "errores", "sintacticos", "*.txt")))

    for f in archivos:
        rel_path = os.path.relpath(f, ROOT_DIR)
        code, out, err = ejecutar_driver(f, ["--front-only"])

        # Nota: el caso 09 (antes 16) usa '=' que es atrapado por el léxico o sintáctico
        exitoso = (code != 0) and ("Error Sintáctico" in out or "mismatched input" in out or "missing" in out or "Error Léxico" in out)
        res = ResultadoPrueba(
            archivo=rel_path,
            categoria="Errores Sintácticos",
            esperado="[Error Sintáctico] (exit!=0)",
            obtenido="Capturado" if exitoso else f"No detectado (code={code})",
            exitoso=exitoso,
            detalle="" if exitoso else out[:200]
        )
        resultados.append(res)

    return resultados


CODIGOS_SEMANTICOS_ESPERADOS = {
    "test_error_01_semantico.txt": "E1",
    "test_error_02_semantico.txt": "E3",
    "test_error_03_semantico.txt": "E4",
    "test_error_04_semantico.txt": "E5",
    "test_error_05_semantico.txt": "E6",
    "test_error_06_semantico.txt": "E7",
    "test_error_07_semantico.txt": "E2",
    "test_error_08_semantico.txt": "E8",
    "test_error_09_semantico.txt": "E9",
    "test_error_10_semantico.txt": "E10",
    "test_error_11_semantico.txt": "E11",
    "test_error_12_semantico.txt": "E12",
    "test_error_13_semantico.txt": "E1",
    "test_error_14_semantico.txt": "E13",
    "test_error_15_semantico.txt": "E3",
    "test_error_16_semantico.txt": "E8",
    "test_error_17_semantico.txt": "E7",
    "test_error_18_semantico.txt": "E10",
    "test_error_19_semantico.txt": "E9",
    "test_error_20_semantico.txt": "E10",
}


def probar_errores_semanticos() -> List[ResultadoPrueba]:
    resultados = []
    archivos = sorted(glob.glob(os.path.join(TESTS_DIR, "errores", "semanticos", "*.txt")))

    for f in archivos:
        rel_path = os.path.relpath(f, ROOT_DIR)
        nombre_base = os.path.basename(f)
        codigo_esp = CODIGOS_SEMANTICOS_ESPERADOS.get(nombre_base)
        code, out, err = ejecutar_driver(f, ["--front-only"])

        tiene_sem = "Error Semántico" in out or "Error SEMÁNTICO" in out or "error(es) semántico(s)" in out
        tiene_codigo = (f"[{codigo_esp}]" in out) if codigo_esp else True
        exitoso = (code != 0) and tiene_sem and tiene_codigo
        res = ResultadoPrueba(
            archivo=rel_path,
            categoria="Errores Semánticos (E1 a E13)",
            esperado=f"[{codigo_esp}] (exit!=0)" if codigo_esp else "[Error Semántico]",
            obtenido="Capturado" if exitoso else f"Fallo (code={code}, tiene_codigo={tiene_codigo})",
            exitoso=exitoso,
            detalle="" if exitoso else out[:200]
        )
        resultados.append(res)

    return resultados


def probar_advertencias() -> List[ResultadoPrueba]:
    resultados = []
    archivos = sorted(glob.glob(os.path.join(TESTS_DIR, "advertencias", "*.txt")))

    PATRONES_ADVERTENCIA = {
        "w01_regla_otro_grafo.txt": "itera sobre 'G2' pero la búsqueda 'r' usa el grafo 'G1'",
        "w01_no_advertencia.txt": None,
        "w02_tipo_inexistente.txt": "El tipo 'autopista' no existe en el grafo 'G'",
        "w02_no_advertencia.txt": None,
        "w03_coords_fuera.txt": "Coordenadas fuera de rango geográfico",
        "w03_no_advertencia.txt": None,
        "r01_regla_sin_efecto.txt": "no modificó ninguna arista",
    }

    for f in archivos:
        rel_path = os.path.relpath(f, ROOT_DIR)
        nombre_base = os.path.basename(f)
        patron = PATRONES_ADVERTENCIA.get(nombre_base)

        es_runtime = nombre_base.startswith("r0")
        if es_runtime:
            import tempfile
            with tempfile.TemporaryDirectory() as tmpdir:
                flags = ["--run", "--out-dir", tmpdir]
                code, out, err = ejecutar_driver(f, flags)
        else:
            flags = ["--front-only"]
            code, out, err = ejecutar_driver(f, flags)

        if patron is None:
            tiene_adv = "ADVERTENCIA" in out or "ADVERTENCIA" in err
            exitoso = (code == 0) and not tiene_adv
            esperado = "Sin advertencias (exit 0)"
            obtenido = "OK (Sin advertencias)" if exitoso else f"Fallo (code={code}, tiene_adv={tiene_adv})"
        else:
            tiene_patron = patron in out or patron in err
            exitoso = (code == 0) and tiene_patron
            esperado = f"Advertencia: '{patron}' (exit 0)"
            obtenido = "OK (Capturada)" if exitoso else f"Fallo (code={code}, presente={tiene_patron})"

        resultados.append(ResultadoPrueba(
            archivo=rel_path,
            categoria="Advertencias (W1-W3, R2)",
            esperado=esperado,
            obtenido=obtenido,
            exitoso=exitoso,
            detalle="" if exitoso else out[:200]
        ))

    return resultados


def probar_oraculo_backend() -> List[ResultadoPrueba]:
    """Valida el cálculo de rutas y heurísticas contra el oráculo independiente."""
    resultados = []
    try:
        from tests.oraculo.referencia import DijkstraOraculo, eval_manhattan

        # Caso 1: Comparar grafo de prueba simple contra Dijkstra
        g = DijkstraOraculo()
        g.agregar_nodo("A", 0, 0)
        g.agregar_nodo("B", 1, 1)
        g.agregar_nodo("C", 2, 2)
        g.agregar_arista("A", "B", 10.0)
        g.agregar_arista("B", "C", 20.0)
        g.agregar_arista("A", "C", 50.0)

        costo, camino = g.resolver("A", "C")
        exitoso_dijkstra = (costo == 30.0 and camino == ["A", "B", "C"])

        resultados.append(ResultadoPrueba(
            archivo="tests/oraculo/referencia.py (Dijkstra)",
            categoria="Oráculo Backend",
            esperado="Costo = 30.00, Camino = A -> B -> C",
            obtenido=f"Costo = {costo}, Camino = {' -> '.join(camino)}",
            exitoso=exitoso_dijkstra
        ))

        # Caso 2: Verificar tolerancia matemática de heurística
        h_val = eval_manhattan(0.0, 0.0, 10.0, 20.0)
        exitoso_h = (abs(h_val - 30.0) < 1e-9)

        resultados.append(ResultadoPrueba(
            archivo="tests/oraculo/referencia.py (Manhattan)",
            categoria="Oráculo Backend",
            esperado="Manhattan = 30.00",
            obtenido=f"Manhattan = {h_val:.2f}",
            exitoso=exitoso_h
        ))

        # Caso 3: Validación exhaustiva JIT LLVM vs AST en 1000 puntos aleatorios (tol=1e-9)
        from tests.oraculo.validar_oraculo import validar_heuristica_jit_vs_ast, validar_astar_vs_dijkstra

        ok_h, msg_h, stats_h = validar_heuristica_jit_vs_ast(n_puntos=1000, tolerancia=1e-9)
        resultados.append(ResultadoPrueba(
            archivo="tests/oraculo/validar_oraculo.py (JIT vs AST)",
            categoria="Oráculo Backend",
            esperado="1000 puntos JIT vs AST error < 1e-9",
            obtenido=msg_h,
            exitoso=ok_h,
            detalle="" if ok_h else str(stats_h)
        ))

        # Caso 4: Validación exhaustiva Motor A* vs Dijkstra en 500 grafos aleatorios (tol=1e-6)
        ok_a, msg_a, stats_a = validar_astar_vs_dijkstra(cantidad_grafos=500, tolerancia=1e-6)
        resultados.append(ResultadoPrueba(
            archivo="tests/oraculo/validar_oraculo.py (A* vs Dijkstra)",
            categoria="Oráculo Backend",
            esperado="500/500 grafos coinciden al 100% con Dijkstra",
            obtenido=msg_a,
            exitoso=ok_a,
            detalle="" if ok_a else str(stats_a.get("incongruencias", []))
        ))

        # Caso 5: Validación formal de LLVM IR emitido con parse_assembly + verify() (Fase C2)
        from tests.oraculo.validar_oraculo import (
            validar_ir_todos_los_validos,
            validar_comportamiento_mostrar,
            validar_cruce_medianoche_y_tipo_via,
            validar_aislamiento_reset_pesos,
            validar_edge_cases_jit_vs_ast,
            validar_mostrar_duplicados_y_ausente,
            validar_advertencias_y_exit_codes,
            validar_codigos_salida,
        )

        for ruta_f, ok_ir, msg_ir in validar_ir_todos_los_validos():
            resultados.append(ResultadoPrueba(
                archivo=f"{ruta_f} (LLVM IR Verify)",
                categoria="Oráculo Backend",
                esperado="parse_assembly + verify OK",
                obtenido=msg_ir if ok_ir else "FALLO EN VERIFY",
                exitoso=ok_ir,
                detalle="" if ok_ir else msg_ir
            ))

        # Caso 6: Control selectivo de 'mostrar'
        ok_m, msg_m = validar_comportamiento_mostrar()
        resultados.append(ResultadoPrueba(
            archivo="test_valido_09.txt (Control mostrar)",
            categoria="Oráculo Backend",
            esperado="Imprime r1 y omite r2",
            obtenido=msg_m,
            exitoso=ok_m
        ))

        # Caso 7: Cruce de medianoche (23:00-05:00) y filtro e.tipo == avenida
        ok_cm, msg_cm = validar_cruce_medianoche_y_tipo_via()
        resultados.append(ResultadoPrueba(
            archivo="test_valido_10.txt (Medianoche + e.tipo)",
            categoria="Oráculo Backend",
            esperado="Desvío óptimo 10.00 min",
            obtenido=msg_cm,
            exitoso=ok_cm
        ))

        # Caso 8: Aislamiento entre consultas (reset_pesos)
        ok_rp, msg_rp = validar_aislamiento_reset_pesos()
        resultados.append(ResultadoPrueba(
            archivo="test_valido_09.txt (Aislamiento reset_pesos)",
            categoria="Oráculo Backend",
            esperado="r1=30.00 y r2=15.00",
            obtenido=msg_rp,
            exitoso=ok_rp
        ))

        # Caso 9: Paridad JIT vs AST en sqrt(<0) y división por 0
        ok_ec, msg_ec = validar_edge_cases_jit_vs_ast()
        resultados.append(ResultadoPrueba(
            archivo="codegen_llvm.py (sqrt<0 y /0)",
            categoria="Oráculo Backend",
            esperado="NaN e Inf iguales en JIT y AST",
            obtenido=msg_ec,
            exitoso=ok_ec
        ))

        # Caso 10: mostrar duplicado y mostrar ausente
        ok_md, msg_md = validar_mostrar_duplicados_y_ausente()
        resultados.append(ResultadoPrueba(
            archivo="main.py (mostrar duplicado/ausente)",
            categoria="Oráculo Backend",
            esperado="Deduplicado y silencioso sin mostrar",
            obtenido=msg_md,
            exitoso=ok_md
        ))

        # Caso 11: Advertencias (hora sin 'a las') y exit!=0 limpio
        ok_ae, msg_ae = validar_advertencias_y_exit_codes()
        resultados.append(ResultadoPrueba(
            archivo="main.py / runtime_astar.py (Advertencias y Exit)",
            categoria="Oráculo Backend",
            esperado="Warnings y exit!=0 sin traceback",
            obtenido=msg_ae,
            exitoso=ok_ae
        ))

        # Caso 12: Códigos de salida estándar (exit 0, 1)
        ok_cs, msg_cs = validar_codigos_salida()
        resultados.append(ResultadoPrueba(
            archivo="main.py (Códigos de salida exit 0/1)",
            categoria="Oráculo Backend",
            esperado="exit 0 (OK), exit 1 (error sem/lex/sint)",
            obtenido=msg_cs,
            exitoso=ok_cs
        ))

    except Exception as ex:
        resultados.append(ResultadoPrueba(
            archivo="tests/oraculo/*",
            categoria="Oráculo Backend",
            esperado="Ejecución de oráculo",
            obtenido=f"Excepción: {ex}",
            exitoso=False
        ))

    return resultados


def main():
    args = set(sys.argv[1:])
    solo_backend = "--solo-backend" in args
    front_only = "--front-only" in args

    print("=" * 80)
    print("  PATHLANG — CORREDOR AUTOMATIZADO DE PRUEBAS (HITOS 2 Y 3)")
    print("=" * 80)

    todas_las_pruebas: List[ResultadoPrueba] = []

    if not solo_backend:
        print("\n[ PARTE A ] Ejecutando Pruebas de Front-End...")
        todas_las_pruebas.extend(probar_validos(front_only=front_only))
        todas_las_pruebas.extend(probar_errores_lexicos())
        todas_las_pruebas.extend(probar_errores_sintacticos())
        todas_las_pruebas.extend(probar_errores_semanticos())
        todas_las_pruebas.extend(probar_advertencias())

    if not front_only:
        print("\n[ PARTE B ] Ejecutando Pruebas de Backend y Oráculo...")
        todas_las_pruebas.extend(probar_oraculo_backend())

    # Agrupar y reportar resumen
    print("\n" + "=" * 80)
    print("  RESUMEN DE RESULTADOS POR CATEGORÍA")
    print("=" * 80)
    print(f"{'Categoría':<35} | {'Total':<6} | {'PASS':<6} | {'FAIL':<6} | {'Tasa':<8}")
    print("-" * 80)

    categorias = {}
    for p in todas_las_pruebas:
        if p.categoria not in categorias:
            categorias[p.categoria] = {"total": 0, "pass": 0, "fail": 0}
        categorias[p.categoria]["total"] += 1
        if p.exitoso:
            categorias[p.categoria]["pass"] += 1
        else:
            categorias[p.categoria]["fail"] += 1

    total_general = len(todas_las_pruebas)
    total_pass = sum(c["pass"] for c in categorias.values())
    total_fail = sum(c["fail"] for c in categorias.values())

    for cat_nombre, stats in categorias.items():
        tasa = (stats["pass"] / stats["total"]) * 100.0 if stats["total"] > 0 else 0.0
        print(f"{cat_nombre:<35} | {stats['total']:<6} | {stats['pass']:<6} | {stats['fail']:<6} | {tasa:>6.1f} %")

    print("-" * 80)
    tasa_global = (total_pass / total_general) * 100.0 if total_general > 0 else 0.0
    print(f"{'TOTAL GENERAL':<35} | {total_general:<6} | {total_pass:<6} | {total_fail:<6} | {tasa_global:>6.1f} %")
    print("=" * 80)

    if total_fail > 0:
        print("\n  [!] DETALLE DE CASOS FALLIDOS:")
        for p in todas_las_pruebas:
            if not p.exitoso:
                print(f"   ✗ {p.archivo} ({p.categoria}) -> Obtenido: {p.obtenido}")
                if p.detalle:
                    print(f"     Detalle: {p.detalle.strip()}")
        print("\n  RESULTADO: FAIL (Existen pruebas no aprobadas)")
        sys.exit(1)
    else:
        print("\n  ✓ RESULTADO: PASS (Todas las pruebas pasaron exitosamente)")
        sys.exit(0)


if __name__ == "__main__":
    main()
