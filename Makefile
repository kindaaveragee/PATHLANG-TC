# Makefile para PathLang
# Uso en Linux/WSL:
#   make generate         -> compila la gramática con ANTLR4 hacia la carpeta gen/
#   make test-lexer       -> muestra tokens para todos los tests
#   make test-valid       -> análisis completo de tests válidos
#   make test-semanticos  -> análisis específico de tests de error semántico (E1 a E13)
#   make test-sintacticos -> análisis de tests de error sintáctico
#   make test-lexicos     -> análisis de tests de error léxico
#   make test-errors      -> análisis completo de todos los tests de error
#   make test-all         -> corre todos los tests completos
#   make clean            -> limpia archivos generados

ANTLR_JAR   = antlr-4.13.1-complete.jar
PYTHON      = python3
TEST_DIR    = tests
GEN_DIR     = gen

generate:
	java -jar $(ANTLR_JAR) -Dlanguage=Python3 -visitor -o $(GEN_DIR) PathLang.g4
	@echo "Archivos Python generados correctamente en la carpeta $(GEN_DIR)."

test-valid: generate
	@echo "\n===== TESTS VÁLIDOS ====="
	@for f in $(TEST_DIR)/validos/test_valido_*.txt; do \
		echo "\n--- $$f ---"; \
		PYTHONPATH=$(GEN_DIR) $(PYTHON) main.py $$f; \
	done

test-semanticos: generate
	@echo "\n===== TESTS DE ERROR SEMÁNTICO (E1 A E13) ====="
	@for f in $(TEST_DIR)/errores/semanticos/test_error_*_semantico.txt; do \
		echo "\n--- $$f ---"; \
		PYTHONPATH=$(GEN_DIR) $(PYTHON) main.py $$f; \
	done

test-sintacticos: generate
	@echo "\n===== TESTS DE ERROR SINTÁCTICO ====="
	@for f in $(TEST_DIR)/errores/sintacticos/test_error_*_sintactico.txt; do \
		echo "\n--- $$f ---"; \
		PYTHONPATH=$(GEN_DIR) $(PYTHON) main.py $$f; \
	done

test-lexicos: generate
	@echo "\n===== TESTS DE ERROR LÉXICO ====="
	@for f in $(TEST_DIR)/errores/lexicos/test_error_*_lexico.txt; do \
		echo "\n--- $$f ---"; \
		PYTHONPATH=$(GEN_DIR) $(PYTHON) main.py $$f; \
	done

test-errors: generate
	@echo "\n===== TESTS DE ERROR ====="
	@for f in $(TEST_DIR)/errores/*/*.txt; do \
		echo "\n--- $$f ---"; \
		PYTHONPATH=$(GEN_DIR) $(PYTHON) main.py $$f; \
	done

test-validos: test-valid

test-all: test-valid test-errors

correr-pruebas: generate
	$(PYTHON) correr_pruebas.py

test-front: generate
	$(PYTHON) correr_pruebas.py --front-only

test-backend: generate
	$(PYTHON) correr_pruebas.py --solo-backend

test-lexer: generate
	@echo "\n===== ANÁLISIS LÉXICO (tokens) ====="
	PYTHONPATH=$(GEN_DIR) $(PYTHON) lexer_test.py


clean:
	rm -rf $(GEN_DIR)
	rm -rf __pycache__
	rm -f *.ll
	rm -rf salida

