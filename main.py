import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'gen'))

from antlr4 import *

from PathLangLexer import PathLangLexer
from PathLangParser import PathLangParser
from antlr4.error.ErrorListener import ErrorListener
from tabla_simbolos import TablaSimbolos, TipoSimbolo
from semantico import AnalizadorSemantico

try:
    from codegen_llvm import GeneradorLLVM, EjecutorHeuristicaLLVM
    from runtime_astar import MotorAStar
    BACKEND_DISPONIBLE = True
except ImportError:
    GeneradorLLVM = None
    EjecutorHeuristicaLLVM = None
    MotorAStar = None
    BACKEND_DISPONIBLE = False


# =============================================================================
# Error Listeners — separados para léxico y sintáctico
# =============================================================================
class LexerErrorListener(ErrorListener):
    """Captura errores del analizador LÉXICO (token no reconocido)."""
    def __init__(self):
        super().__init__()
        self.has_errors = False

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
        self.has_errors = True
        print(f"  [Error Léxico, línea {line}:{column}] {msg}")


class ParserErrorListener(ErrorListener):
    """Captura errores del analizador SINTÁCTICO (estructura inválida)."""
    def __init__(self):
        super().__init__()
        self.has_errors = False

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
        self.has_errors = True
        print(f"  [Error Sintáctico, línea {line}:{column}] {msg}")


# =============================================================================
# MAIN
# =============================================================================
def main():
    if len(sys.argv) < 2:
        print("Uso: python main.py <archivo_de_prueba> [--front-only | --emit-ir | --run] [--out-dir <ruta>]")
        sys.exit(1)

    # Identificar flags y argumentos posicionales
    out_dir_custom = None
    args_list = sys.argv[1:]
    for idx_arg, arg_val in enumerate(args_list):
        if arg_val == "--out-dir" and idx_arg + 1 < len(args_list):
            out_dir_custom = args_list[idx_arg + 1]

    positional = []
    skip_next = False
    for a in args_list:
        if skip_next:
            skip_next = False
            continue
        if a == "--out-dir":
            skip_next = True
            continue
        if not a.startswith("-"):
            positional.append(a)

    if not positional:
        print("Error: No se especificó el archivo de entrada.")
        sys.exit(1)

    input_file = positional[0]
    args = set(args_list)
    front_only = "--front-only" in args
    emit_ir_only = "--emit-ir" in args
    run_explicit = "--run" in args

    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            source = f.read()
    except FileNotFoundError:
        print(f"Error: No se encontró el archivo '{input_file}'")
        sys.exit(1)

    print("=" * 80)
    print(f"  PathLang Compiler — Analizando: {input_file}")
    print("=" * 80)

    # ------------------------------------------------------------------
    # Fase 1: Análisis LÉXICO
    # ------------------------------------------------------------------
    print("\n[ FASE 1 ] Análisis Léxico")
    print("-" * 80)

    input_stream = InputStream(source)
    lexer = PathLangLexer(input_stream)
    lexer_listener = LexerErrorListener()
    lexer.removeErrorListeners()
    lexer.addErrorListener(lexer_listener)
    token_stream = CommonTokenStream(lexer)
    token_stream.fill()

    if lexer_listener.has_errors:
        print("\n  ✗ Resultado: INVÁLIDO — Errores léxicos.")
        print("=" * 80)
        sys.exit(1)
    print("  ✓ Léxico: OK")

    # ------------------------------------------------------------------
    # Fase 2: Análisis SINTÁCTICO
    # ------------------------------------------------------------------
    print("\n[ FASE 2 ] Análisis Sintáctico")
    print("-" * 80)

    token_stream.reset()
    parser = PathLangParser(token_stream)
    parser_listener = ParserErrorListener()
    parser.removeErrorListeners()
    parser.addErrorListener(parser_listener)
    tree = parser.programa()

    if parser_listener.has_errors:
        print("\n  ✗ Resultado: INVÁLIDO — Errores sintácticos.")
        print("=" * 80)
        sys.exit(1)
    print("  ✓ Sintáctico: OK")

    # ------------------------------------------------------------------
    # Fase 3: Análisis Semántico + Tabla de Símbolos
    # ------------------------------------------------------------------
    print("\n[ FASE 3 ] Análisis Semántico")
    print("-" * 80)

    tabla = TablaSimbolos()
    semantico = AnalizadorSemantico(tabla)
    semantico.visit(tree)
    tabla.imprimir()

    if tabla.errores:
        print(f"  ✗ Resultado: INVÁLIDO — {len(tabla.errores)} error(es) semántico(s).")
        print("=" * 80)
        sys.exit(1)

    print("  ✓ Semántico: OK")
    print()
    print("  ✓ Validación Completa: PROGRAMA VÁLIDO")
    print("=" * 80)

    if front_only:
        print("\n  [INFO] Modo --front-only: compilación detenida exitosamente tras Fase 3.")
        print("=" * 80)
        return

    if not BACKEND_DISPONIBLE:
        print("\n  [INFO] Backend no cargado (codegen_llvm/runtime_astar ausentes).")
        print("         Front-End completado exitosamente (Fases 1 a 3).")
        print("=" * 80)
        return

    # ------------------------------------------------------------------
    # Fase 4: Generación de Código Intermedio LLVM IR (Hito 3)
    # ------------------------------------------------------------------
    print("\n[ FASE 4 ] Generación de Código Intermedio LLVM IR")
    print("-" * 80)

    gen_llvm = GeneradorLLVM(tabla)
    gen_llvm.visit(tree)
    codigo_llvm = gen_llvm.generar_modulo_completo()

    salida_dir = os.path.abspath(out_dir_custom) if out_dir_custom else os.path.join(os.path.dirname(__file__), "salida")
    os.makedirs(salida_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(input_file))[0]
    output_ll = os.path.join(salida_dir, f"{base_name}.ll")
    gen_llvm.guardar_ir(output_ll)

    print(f"  ✓ Archivo LLVM IR generado: {output_ll}")
    print("  --- EXTRACTO DE CÓDIGO LLVM IR GENERADO ---")
    lineas_llvm = codigo_llvm.splitlines()
    for linea in lineas_llvm[:30]:
        print(f"  {linea}")
    if len(lineas_llvm) > 30:
        print("  ... [código restante en archivo .ll] ...")
    print("-" * 80)

    if emit_ir_only and not run_explicit:
        print("\n  [INFO] Modo --emit-ir: código LLVM IR emitido exitosamente en salida/.")
        print("=" * 80)
        return

    if run_explicit:
        print("\n  [INFO] Modo --run: ejecutando Fases 1 a 5 (compilación y ejecución completa).")

    # ------------------------------------------------------------------
    # Fase 5: Motor de Ejecución A* y Evaluación de Reglas Dinámicas
    # ------------------------------------------------------------------
    rutas = tabla.simbolos_por_tipo(TipoSimbolo.RUTA)
    if rutas:
        print("\n[ FASE 5 ] Ejecución A* (Algoritmo de Búsqueda y Reglas)")
        print("-" * 80)

        ejecutor = EjecutorHeuristicaLLVM(codigo_llvm, tabla)
        if ejecutor.usa_llvmlite_nativo:
            print("  ✓ Motor JIT LLVM activado exitosamente (Ejecución nativa en CPU)")
        elif ejecutor.error_jit:
            print(f"  ⓘ Motor JIT LLVM: No activo ({ejecutor.error_jit})")
            print("    -> Se usará el Evaluador AST exacto de alta precisión para las heurísticas.")

        motor = MotorAStar(tabla, ejecutor)

        if tabla.rutas_a_mostrar:
            try:
                for nombre_mostrar in tabla.rutas_a_mostrar:
                    motor.resolver_busqueda(nombre_mostrar)
                    motor.imprimir_resultado(nombre_mostrar)
            except ValueError as ex:
                print(f"\n  [Error de Ejecución] {ex}")
                print("=" * 80)
                sys.exit(1)
        else:
            print("  ⓘ No se especificaron sentencias 'mostrar <ruta>;' para imprimir resultados.")
    else:
        print("\n[ FASE 5 ] No se especificaron sentencias de búsqueda de ruta.")

    print("=" * 80)
    print("  PROCESO DE COMPILACIÓN Y EJECUCIÓN FINALIZADO EXITOSAMENTE")
    print("=" * 80)


if __name__ == "__main__":
    main()
