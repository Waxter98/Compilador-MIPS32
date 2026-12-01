"""
semantico.py
Analizador semántico con tabla de símbolos y ámbitos anidados.
Implementación propia en Python, sin dependencias externas.
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Symbol:
    name: str
    category: str
    type: str
    scope: str
    line: int
    return_type: Optional[str] = None
    parameter_types: List[str] = field(default_factory=list)


@dataclass
class SemanticError:
    message: str
    line: int
    column: int

    def __str__(self):
        return (f"[ERROR SEMÁNTICO] {self.message} en Posición: "
                f"[Línea {self.line}, Col {self.column}]")


@dataclass
class Scope:
    name: str
    symbols: dict = field(default_factory=dict)


class SymbolTable:
    """Tabla de símbolos que conserva también los ámbitos ya cerrados."""

    def __init__(self):
        self.scopes = [Scope("global")]
        self.all_symbols: List[Symbol] = []

    @property
    def current_scope(self):
        return self.scopes[-1]

    def push_scope(self, name):
        self.scopes.append(Scope(name))

    def pop_scope(self):
        if len(self.scopes) > 1:
            self.scopes.pop()

    # Nombres equivalentes a los de la plantilla oficial de Fase 3.
    def open_scope(self, name):
        self.push_scope(name)

    def close_scope(self):
        self.pop_scope()

    def declare(self, symbol):
        scope = self.current_scope
        if symbol.name in scope.symbols:
            return False, scope.symbols[symbol.name]
        scope.symbols[symbol.name] = symbol
        self.all_symbols.append(symbol)
        return True, None

    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope.symbols:
                return scope.symbols[name]
        return None

    def lookup_current(self, name):
        return self.current_scope.symbols.get(name)

    def print_table(self):
        print("\n=== TABLA DE SÍMBOLOS ===")
        headers = ("Nombre", "Categoría", "Tipo", "Ámbito", "Línea")
        rows = []
        for symbol in self.all_symbols:
            if symbol.category == "funcion":
                signature = f"{symbol.return_type}({', '.join(symbol.parameter_types)})"
            else:
                signature = symbol.type
            rows.append((symbol.name, symbol.category, signature,
                         symbol.scope, str(symbol.line)))

        widths = [max(len(headers[i]), *(len(row[i]) for row in rows))
                  if rows else len(headers[i]) for i in range(len(headers))]
        print(" | ".join(headers[i].ljust(widths[i]) for i in range(5)))
        print("-+-".join("-" * widths[i] for i in range(5)))
        for row in rows:
            print(" | ".join(row[i].ljust(widths[i]) for i in range(5)))


class SemanticAnalyzer:
    NUMERIC = {"int", "float"}

    def __init__(self):
        self.symbols = SymbolTable()
        self.errors: List[SemanticError] = []
        self.function_stack = []
        self.block_counter = 0
        self.loop_counter = 0

    def error(self, message, node):
        self.errors.append(SemanticError(message, node.line, node.column))

    def analyze(self, ast):
        self.visit(ast)
        return self.errors, self.symbols

    def visit(self, node):
        if node is None:
            return "void"
        method = getattr(self, "visit_" + node.kind.replace(" ", "_"), None)
        if method:
            result = method(node)
        else:
            # Nodos contenedores (Condicion, Entonces, SiNo, Cuerpo, etc.).
            result = "void"
            for child in node.children:
                result = self.visit(child)
        # La Fase 4 consume node.type para crear temporales y conversiones.
        node.type = result
        return result

    def visit_Programa(self, node):
        for child in node.children:
            self.visit(child)
        return "void"

    def _declare(self, name, category, type_name, node,
                 return_type=None, parameter_types=None):
        symbol = Symbol(
            name=name,
            category=category,
            type=type_name,
            scope=self.symbols.current_scope.name,
            line=node.line,
            return_type=return_type,
            parameter_types=parameter_types or [],
        )
        ok, previous = self.symbols.declare(symbol)
        if not ok:
            self.error(
                f"{category.capitalize()} '{name}' ya declarada en este ámbito "
                f"(Línea {previous.line})", node
            )
            return previous
        return symbol

    def visit_Declaracion(self, node):
        declared_type = node.value
        for variable in node.children:
            existing = self.symbols.lookup_current(variable.value)
            if existing:
                self.error(
                    f"Variable '{variable.value}' ya declarada en este ámbito "
                    f"(Línea {existing.line})", variable
                )
                # Analiza el inicializador, aunque la declaración sea duplicada.
                if variable.children:
                    self.visit(variable.children[0])
                continue
            symbol = self._declare(variable.value, "variable", declared_type, variable)
            if variable.children:
                expression_type = self.visit(variable.children[0])
                self.check_assignment(declared_type, expression_type, variable)
        return "void"

    def visit_Funcion(self, node):
        # node.value llega con el formato "tipo nombre".
        parts = (node.value or "").split(maxsplit=1)
        return_type, function_name = parts if len(parts) == 2 else ("int", node.value or "")
        params_node = node.children[0] if node.children else None
        body_node = node.children[1] if len(node.children) > 1 else None
        parameters = []
        if params_node:
            for param in params_node.children:
                ptype, pname = (param.value or "int ?").split(maxsplit=1)
                parameters.append((ptype, pname, param))

        previous = self.symbols.lookup_current(function_name)
        if previous is not None:
            self.error(
                f"Función '{function_name}' ya declarada en este ámbito "
                f"(Línea {previous.line})", node
            )
            return "void"
        function = self._declare(
            function_name, "funcion", return_type, node,
            return_type=return_type,
            parameter_types=[item[0] for item in parameters],
        )

        self.function_stack.append({"name": function_name, "return_type": return_type})
        self.symbols.push_scope(function_name)
        for ptype, pname, param_node in parameters:
            if self.symbols.lookup_current(pname):
                self.error(
                    f"Parámetro '{pname}' ya declarado en este ámbito "
                    f"(Línea {self.symbols.lookup_current(pname).line})", param_node
                )
            else:
                self._declare(pname, "parametro", ptype, param_node)

        if body_node:
            # El bloque exterior de una función comparte ámbito con sus parámetros.
            self._visit_block_contents(body_node)
        self.symbols.pop_scope()
        self.function_stack.pop()
        return "void"

    def _visit_block_contents(self, node):
        for child in node.children:
            self.visit(child)

    def visit_Bloque(self, node):
        self.block_counter += 1
        name = f"{self.symbols.current_scope.name} > bloque L{node.line}"
        self.symbols.push_scope(name)
        self._visit_block_contents(node)
        self.symbols.pop_scope()
        return "void"

    def visit_If(self, node):
        if node.children:
            condition_node = node.children[0].children[0] if node.children[0].children else node.children[0]
            condition_type = self.visit(condition_node)
            self.check_condition(condition_type, "if", condition_node)
        for branch in node.children[1:]:
            self.visit(branch)
        return "void"

    def visit_Else(self, node):
        for child in node.children:
            self.visit(child)
        return "void"

    def visit_While(self, node):
        if node.children:
            condition_node = node.children[0].children[0] if node.children[0].children else node.children[0]
            condition_type = self.visit(condition_node)
            self.check_condition(condition_type, "while", condition_node)
        for child in node.children[1:]:
            self.visit(child)
        return "void"

    def visit_For(self, node):
        self.loop_counter += 1
        self.symbols.push_scope(f"{self.symbols.current_scope.name} > for L{node.line}")
        # Fase 2 genera ForInit, ForCondition, ForStep y el cuerpo en ese orden.
        for child in node.children:
            if child.kind == "ForCondition":
                if child.children:
                    condition_type = self.visit(child.children[0])
                    self.check_condition(condition_type, "for", child.children[0])
            else:
                self.visit(child)
        self.symbols.pop_scope()
        return "void"

    def visit_ForInit(self, node):
        for child in node.children:
            self.visit(child)
        return "void"

    def visit_ForCondition(self, node):
        for child in node.children:
            self.visit(child)
        return "void"

    def visit_ForStep(self, node):
        for child in node.children:
            self.visit(child)
        return "void"

    def visit_Return(self, node):
        token_function = self.function_stack[-1] if self.function_stack else None
        return_type = token_function["return_type"] if token_function else "void"
        has_value = bool(node.children)
        if return_type == "void" and has_value:
            self.error(
                f"La función '{token_function['name']}' es de tipo 'void' "
                f"y no puede retornar un valor", node
            )
            self.visit(node.children[0])
        elif return_type != "void" and not has_value:
            name = token_function["name"] if token_function else "función"
            self.error(
                f"La función '{name}' debe retornar un valor de tipo '{return_type}'",
                node
            )
        elif has_value:
            value_type = self.visit(node.children[0])
            if value_type != "error" and not self.compatible(return_type, value_type):
                name = token_function["name"] if token_function else "función"
                self.error(
                    f"Tipo de retorno incompatible: se esperaba '{return_type}' "
                    f"y se obtuvo '{value_type}'", node
                )
        return "void"

    def visit_SentenciaExpresion(self, node):
        if not node.children:
            return "void"
        child = node.children[0]
        if child.kind == "Llamada":
            result = self.visit_Llamada(child, allow_void=True)
            child.type = result
            return result
        return self.visit(child)

    def visit_SentenciaVacia(self, node):
        return "void"

    def visit_Error(self, node):
        return "error"

    # ---------------------- expresiones y sistema de tipos ----------------

    def visit_Entero(self, node):
        return "int"

    def visit_Flotante(self, node):
        return "float"

    def visit_Cadena(self, node):
        return "string"

    def visit_Identificador(self, node):
        symbol = self.symbols.lookup(node.value)
        if symbol is None:
            self.error(f"Variable '{node.value}' no declarada", node)
            return "error"
        if symbol.category == "funcion":
            self.error(f"La función '{node.value}' no puede usarse como variable", node)
            return "error"
        return symbol.type

    def visit_Asignacion(self, node):
        if len(node.children) < 2:
            return "error"
        left, right = node.children[0], node.children[1]
        right_type = self.visit(right)
        if left.kind != "Identificador":
            self.error("El lado izquierdo de una asignación debe ser una variable", left)
            return "error"
        symbol = self.symbols.lookup(left.value)
        if symbol is None:
            self.error(f"Variable '{left.value}' no declarada", left)
            return "error"
        if symbol.category == "funcion":
            self.error(f"La función '{left.value}' no puede usarse como variable", left)
            return "error"
        left.type = symbol.type
        self.check_assignment(symbol.type, right_type, left)
        return symbol.type if right_type != "error" else "error"

    def check_assignment(self, target_type, source_type, node):
        if source_type == "error":
            return
        if self.compatible(target_type, source_type):
            return
        target_name = node.value if node.kind == "Variable" else (
            node.value if node.kind == "Identificador" else "destino"
        )
        self.error(
            f"Tipos incompatibles: no se puede asignar '{source_type}' "
            f"a '{target_name}' de tipo '{target_type}'", node
        )

    def check_condition(self, condition_type, control_name, node):
        if condition_type == "error":
            return
        if condition_type not in self.NUMERIC:
            self.error(
                f"La condición del '{control_name}' debe ser numérica, "
                f"se encontró '{condition_type}'", node
            )

    def compatible(self, target, source):
        return (
            (target == "int" and source == "int")
            or (target == "float" and source in ("int", "float"))
            or (target == "string" and source == "string")
        )

    def _binary(self, node, operator, left_type, right_type, equality=False):
        if "error" in (left_type, right_type):
            return "error"
        if left_type in self.NUMERIC and right_type in self.NUMERIC:
            if equality or operator in ("<", ">", "<=", ">=", "==", "!="):
                return "int"
            return "float" if "float" in (left_type, right_type) else "int"
        if operator == "+" and left_type == right_type == "string":
            return "string"
        if equality and operator in ("==", "!=") and left_type == right_type == "string":
            return "int"
        self.error(
            f"Operador '{operator}' no aplicable entre '{left_type}' y '{right_type}'",
            node
        )
        return "error"

    def visit_OpBinaria(self, node):
        left_type = self.visit(node.children[0])
        right_type = self.visit(node.children[1])
        is_equality = node.value in ("==", "!=")
        return self._binary(node, node.value, left_type, right_type, equality=is_equality)

    def visit_OpUnaria(self, node):
        operand_type = self.visit(node.children[0]) if node.children else "error"
        if operand_type == "error":
            return "error"
        if operand_type not in self.NUMERIC:
            self.error(f"El operador unario '-' solo acepta valores numéricos, "
                       f"se encontró '{operand_type}'", node)
            return "error"
        return operand_type

    def visit_Llamada(self, node, allow_void=False):
        symbol = self.symbols.lookup(node.value)
        argument_types = [self.visit(argument) for argument in node.children]

        if node.value == "imprimir":
            if not allow_void:
                self.error(
                    "La función 'imprimir' es de tipo 'void' y no puede usarse "
                    "en una expresión", node
                )
                return "error"
            return "void"

        if symbol is None:
            self.error(f"Función '{node.value}' no declarada", node)
            return "error"
        if symbol.category != "funcion":
            self.error(f"'{node.value}' no es una función", node)
            return "error"

        expected = len(symbol.parameter_types)
        received = len(node.children)
        if expected != received:
            self.error(
                f"La función '{node.value}' espera {expected} argumento(s) "
                f"pero recibió {received}", node
            )
        for index, (actual, expected_type) in enumerate(
                zip(argument_types, symbol.parameter_types), start=1):
            if actual != "error" and not self.compatible(expected_type, actual):
                self.error(
                    f"Tipo incompatible en argumento {index} de '{node.value}': "
                    f"se esperaba '{expected_type}' y se recibió '{actual}'", node
                )

        if symbol.return_type == "void" and not allow_void:
            self.error(
                f"La función '{node.value}' es de tipo 'void' y no puede usarse "
                f"en una expresión", node
            )
            return "error"
        return symbol.return_type or symbol.type


def analyze_semantics(ast):
    analyzer = SemanticAnalyzer()
    errors, table = analyzer.analyze(ast)
    return errors, table


def format_table(table: SymbolTable) -> str:
    """Devuelve la tabla de símbolos en texto, como en la plantilla oficial."""
    headers = ("Nombre", "Categoría", "Tipo", "Ámbito", "Línea")
    rows = []
    for symbol in table.all_symbols:
        if symbol.category == "funcion":
            signature = f"{symbol.return_type}({', '.join(symbol.parameter_types)})"
        else:
            signature = symbol.type
        rows.append((symbol.name, symbol.category, signature, symbol.scope, str(symbol.line)))
    widths = [max([len(headers[i])] + [len(row[i]) for row in rows]) for i in range(5)]
    fmt = lambda row: " | ".join(value.ljust(widths[i]) for i, value in enumerate(row))
    return "\n".join([fmt(headers), "-+-".join("-" * width for width in widths)] +
                     [fmt(row) for row in rows])
