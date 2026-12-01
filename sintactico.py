"""
sintactico.py
Analizador sintáctico descendente recursivo para la Fase 2 del proyecto.
No utiliza generadores de parsers ni bibliotecas de terceros.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from lexer import Token


@dataclass
class ASTNode:
    """Nodo del árbol sintáctico abstracto."""
    kind: str
    value: Optional[str] = None
    line: int = 1
    column: int = 1
    children: List["ASTNode"] = field(default_factory=list)
    type: Optional[str] = None  # Tipo semántico calculado en la Fase 3

    def add(self, node):
        if node is not None:
            self.children.append(node)
        return node


@dataclass
class ParseError(Exception):
    message: str
    line: int
    column: int

    def __str__(self):
        return f"[ERROR SINTÁCTICO] {self.message} en [Línea {self.line}, Col {self.column}]"


class Parser:
    TYPE_TOKENS = {
        "PR_INT": "int",
        "PR_FLOAT": "float",
        "PR_STRING": "string",
        "PR_VOID": "void",
    }

    STATEMENT_START = {
        "PR_INT", "PR_FLOAT", "PR_STRING", "PR_IF", "PR_WHILE",
        "PR_FOR", "PR_RETURN", "DELIM_BRACE", "DELIM_SEMICOLON", "ID",
        "INT_LITERAL", "FLOAT_LITERAL", "STRING_LITERAL", "DELIM_PAREN",
        "OP_ARITH",
    }

    def __init__(self, tokens):
        self.tokens = list(tokens)
        self.position = 0
        self.errors: List[ParseError] = []

    # ------------------------- utilidades del parser ----------------------

    def current(self):
        if self.position < len(self.tokens):
            return self.tokens[self.position]
        if self.tokens:
            last = self.tokens[-1]
            return Token("EOF", "", last.line, last.column + len(last.value))
        return Token("EOF", "", 1, 1)

    def peek(self, offset=1):
        index = self.position + offset
        if index < len(self.tokens):
            return self.tokens[index]
        return Token("EOF", "", self.current().line, self.current().column)

    def check(self, *types):
        return self.current().type in types

    def advance(self):
        token = self.current()
        if self.position < len(self.tokens):
            self.position += 1
        return token

    def expect(self, token_type, description=None):
        if self.check(token_type):
            return self.advance()
        found = self.current()
        expected = description or token_type
        actual = "fin de archivo" if found.type == "EOF" else f"'{found.value}' ({found.type})"
        self.error(f"Se esperaba {expected}, pero se encontró {actual}", found)
        return None

    def error(self, message, token=None):
        token = token or self.current()
        self.errors.append(ParseError(message, token.line, token.column))

    def synchronize(self):
        """Recuperación panic-mode: avanza hasta un punto de sincronización."""
        start = self.position
        while not self.check("EOF", "DELIM_SEMICOLON", "DELIM_BRACE"):
            if self.current().type in self.STATEMENT_START and self.position > start:
                return
            self.advance()
        if self.check("DELIM_SEMICOLON"):
            self.advance()

    # ------------------------------ programa ------------------------------

    def parse(self):
        root = ASTNode("Programa", line=1, column=1)
        while not self.check("EOF"):
            before = self.position
            try:
                root.add(self.external_declaration())
            except ParseError as exc:
                self.errors.append(exc)
                self.synchronize()
            if self.position == before:
                self.error("No se pudo avanzar durante el análisis; se descarta el token.")
                self.advance()
        return root, self.errors

    def external_declaration(self):
        # El lenguaje de las pruebas permite sentencias y expresiones en el
        # ámbito global, además de declaraciones y definiciones de funciones.
        if self.current().type not in self.TYPE_TOKENS:
            return self.statement()

        type_token = self.advance()
        type_name = self.TYPE_TOKENS[type_token.type]
        name_token = self.expect("ID", "un identificador")
        if name_token is None:
            raise ParseError("Falta el nombre de la declaración",
                             self.current().line, self.current().column)

        if self.check("DELIM_PAREN"):
            if type_name == "string" or type_name in ("int", "float", "void"):
                return self.function_declaration(type_token, type_name, name_token)

        if type_name == "void":
            self.error("El tipo 'void' solo puede utilizarse en funciones", type_token)
        return self.variable_declaration_after_name(type_token, type_name, name_token, True)

    # -------------------------- declaraciones -----------------------------

    def variable_declaration_after_name(self, type_token, type_name, first_name,
                                        consume_semicolon=True):
        node = ASTNode("Declaracion", type_name, type_token.line, type_token.column)
        name = first_name
        while True:
            var = ASTNode("Variable", name.value, name.line, name.column)
            if self.check("OP_ASSIGN"):
                self.advance()
                var.add(self.assignment_expression())
            node.add(var)
            if not self.check("DELIM_COMMA"):
                break
            self.advance()
            name = self.expect("ID", "un identificador después de ','")
            if name is None:
                break
        if consume_semicolon:
            self.expect("DELIM_SEMICOLON", "';'")
        return node

    def variable_declaration(self, consume_semicolon=True):
        type_token = self.advance()
        type_name = self.TYPE_TOKENS[type_token.type]
        if type_name == "void":
            self.error("No se permiten variables de tipo 'void'", type_token)
        first_name = self.expect("ID", "un identificador")
        if first_name is None:
            return ASTNode("Declaracion", type_name, type_token.line, type_token.column)
        return self.variable_declaration_after_name(
            type_token, type_name, first_name, consume_semicolon
        )

    def function_declaration(self, type_token, return_type, name_token):
        node = ASTNode("Funcion", f"{return_type} {name_token.value}",
                       type_token.line, type_token.column)
        self.expect("DELIM_PAREN", "'('")
        params = ASTNode("Parametros", line=name_token.line, column=name_token.column)
        if not self.check("DELIM_PAREN"):
            while True:
                if self.current().type not in ("PR_INT", "PR_FLOAT", "PR_STRING"):
                    self.error("Se esperaba el tipo del parámetro", self.current())
                    break
                ptype = self.advance()
                pname = self.expect("ID", "el nombre del parámetro")
                if pname:
                    params.add(ASTNode("Parametro", f"{self.TYPE_TOKENS[ptype.type]} {pname.value}",
                                       ptype.line, ptype.column))
                if not self.check("DELIM_COMMA"):
                    break
                self.advance()
        self.expect("DELIM_PAREN", "')'")
        node.add(params)
        if self.check("DELIM_BRACE") and self.current().value == "{":
            node.add(self.block())
        else:
            self.error("Se esperaba el bloque de la función '{ ... }'", self.current())
        return node

    # ------------------------------ sentencias -----------------------------

    def statement(self):
        if self.check("DELIM_BRACE") and self.current().value == "{":
            return self.block()
        if self.check("PR_INT", "PR_FLOAT", "PR_STRING"):
            return self.variable_declaration()
        if self.check("PR_IF"):
            return self.if_statement()
        if self.check("PR_WHILE"):
            return self.while_statement()
        if self.check("PR_FOR"):
            return self.for_statement()
        if self.check("PR_RETURN"):
            return self.return_statement()
        if self.check("DELIM_SEMICOLON"):
            token = self.advance()
            return ASTNode("SentenciaVacia", ";", token.line, token.column)
        if self.check("PR_ELSE"):
            token = self.current()
            self.error("'else' sin un 'if' correspondiente", token)
            self.advance()
            if not self.check("EOF"):
                self.statement()
            return ASTNode("Error", "else sin if", token.line, token.column)
        expr = self.expression()
        self.expect("DELIM_SEMICOLON", "';'")
        return ASTNode("SentenciaExpresion", line=expr.line, column=expr.column,
                       children=[expr])

    def block(self):
        opening = self.expect("DELIM_BRACE", "'{'")
        node = ASTNode("Bloque", line=opening.line if opening else self.current().line,
                       column=opening.column if opening else self.current().column)
        while not self.check("EOF") and not (self.check("DELIM_BRACE") and self.current().value == "}"):
            before = self.position
            try:
                node.add(self.statement())
            except ParseError as exc:
                self.errors.append(exc)
                self.synchronize()
            if self.position == before:
                self.advance()
        self.expect("DELIM_BRACE", "'}'")
        return node

    def if_statement(self):
        token = self.expect("PR_IF", "'if'")
        self.expect("DELIM_PAREN", "'('")
        condition = self.expression()
        self.expect("DELIM_PAREN", "')'")
        children = [
            ASTNode("Condicion", line=condition.line, column=condition.column,
                    children=[condition]),
            ASTNode("Entonces", line=token.line, column=token.column,
                    children=[self.statement()]),
        ]
        if self.check("PR_ELSE"):
            else_token = self.advance()
            children.append(ASTNode("SiNo", line=else_token.line, column=else_token.column,
                                    children=[self.statement()]))
        return ASTNode("If", line=token.line, column=token.column, children=children)

    def while_statement(self):
        token = self.advance()
        self.expect("DELIM_PAREN", "'('")
        condition = self.expression()
        self.expect("DELIM_PAREN", "')'")
        body = self.statement()
        return ASTNode("While", line=token.line, column=token.column, children=[
            ASTNode("Condicion", line=condition.line, column=condition.column,
                    children=[condition]),
            body,
        ])

    def for_statement(self):
        token = self.advance()
        node = ASTNode("For", line=token.line, column=token.column)
        self.expect("DELIM_PAREN", "'('")
        init = ASTNode("ForInit", line=token.line, column=token.column)
        if not self.check("DELIM_SEMICOLON"):
            if self.check("PR_INT", "PR_FLOAT", "PR_STRING"):
                init.add(self.variable_declaration(consume_semicolon=False))
            else:
                init.add(self.expression())
        node.add(init)
        self.expect("DELIM_SEMICOLON", "';' después de la inicialización del for")

        condition = ASTNode("ForCondition", line=self.current().line,
                            column=self.current().column)
        if not self.check("DELIM_SEMICOLON"):
            condition.add(self.expression())
        node.add(condition)
        self.expect("DELIM_SEMICOLON", "';' después de la condición del for")

        step = ASTNode("ForStep", line=self.current().line,
                       column=self.current().column)
        if not self.check("DELIM_PAREN"):
            step.add(self.expression())
        node.add(step)
        self.expect("DELIM_PAREN", "')'")
        node.add(self.statement())
        return node

    def return_statement(self):
        token = self.advance()
        node = ASTNode("Return", line=token.line, column=token.column)
        if not self.check("DELIM_SEMICOLON"):
            node.add(self.expression())
        self.expect("DELIM_SEMICOLON", "';'")
        return node

    # ---------------------------- expresiones -----------------------------

    def expression(self):
        return self.assignment_expression()

    def assignment_expression(self):
        left = self.equality_expression()
        if self.check("OP_ASSIGN"):
            op = self.advance()
            right = self.assignment_expression()  # asociatividad derecha
            return ASTNode("Asignacion", op.value, op.line, op.column, [left, right])
        return left

    def equality_expression(self):
        node = self.relational_expression()
        while self.check("OP_REL") and self.current().value in ("==", "!="):
            op = self.advance()
            right = self.relational_expression()
            node = ASTNode("OpBinaria", op.value, op.line, op.column, [node, right])
        return node

    def relational_expression(self):
        node = self.additive_expression()
        while self.check("OP_REL") and self.current().value in ("<", ">", "<=", ">="):
            op = self.advance()
            right = self.additive_expression()
            node = ASTNode("OpBinaria", op.value, op.line, op.column, [node, right])
        return node

    def additive_expression(self):
        node = self.multiplicative_expression()
        while self.check("OP_ARITH") and self.current().value in ("+", "-"):
            op = self.advance()
            right = self.multiplicative_expression()
            node = ASTNode("OpBinaria", op.value, op.line, op.column, [node, right])
        return node

    def multiplicative_expression(self):
        node = self.unary_expression()
        while self.check("OP_ARITH") and self.current().value in ("*", "/"):
            op = self.advance()
            right = self.unary_expression()
            node = ASTNode("OpBinaria", op.value, op.line, op.column, [node, right])
        return node

    def unary_expression(self):
        if self.check("OP_ARITH") and self.current().value == "-":
            token = self.advance()
            operand = self.unary_expression()
            return ASTNode("OpUnaria", "-", token.line, token.column, [operand])
        return self.primary_expression()

    def primary_expression(self):
        token = self.current()
        if self.check("INT_LITERAL"):
            self.advance()
            return ASTNode("Entero", token.value, token.line, token.column)
        if self.check("FLOAT_LITERAL"):
            self.advance()
            return ASTNode("Flotante", token.value, token.line, token.column)
        if self.check("STRING_LITERAL"):
            self.advance()
            return ASTNode("Cadena", token.value, token.line, token.column)
        if self.check("ID"):
            self.advance()
            if self.check("DELIM_PAREN") and self.current().value == "(":
                call = ASTNode("Llamada", token.value, token.line, token.column)
                self.advance()
                if not self.check("DELIM_PAREN") or self.current().value != ")":
                    while True:
                        call.add(self.assignment_expression())
                        if not self.check("DELIM_COMMA"):
                            break
                        self.advance()
                self.expect("DELIM_PAREN", "')'")
                return call
            return ASTNode("Identificador", token.value, token.line, token.column)
        if self.check("DELIM_PAREN") and token.value == "(":
            self.advance()
            node = self.expression()
            self.expect("DELIM_PAREN", "')'")
            return node
        actual = "fin de archivo" if token.type == "EOF" else f"'{token.value}' ({token.type})"
        self.error(f"Expresión incompleta o inesperada: no se esperaba {actual}", token)
        if not self.check("EOF"):
            self.advance()
        return ASTNode("Error", "expresión", token.line, token.column)


def print_ast(node, prefix="", is_last=True, is_root=True):
    """Imprime el AST en formato de árbol con conectores."""
    label = node.kind + (f": {node.value}" if node.value is not None else "")
    if is_root:
        print(label)
    else:
        connector = "└── " if is_last else "├── "
        print(prefix + connector + label)

    if is_root:
        child_prefix = ""
    else:
        child_prefix = prefix + ("    " if is_last else "│   ")

    for index, child in enumerate(node.children):
        print_ast(child, child_prefix, index == len(node.children) - 1, False)
