"""
MÓDULO: lexer.py
PROYECTO FINAL: COMPILADORES - FASE 1

Analizador Léxico
"""

import re
from typing import List, Tuple, NamedTuple


# ============================================================================
# 1. ESTRUCTURAS DE DATOS
# ============================================================================

class Token(NamedTuple):
    """Representa un token detectado."""
    type: str
    value: str
    line: int
    column: int


class LexicalError(NamedTuple):
    """Representa un error léxico."""
    message: str
    char: str
    line: int
    column: int


# ============================================================================
# 2. ANALIZADOR LÉXICO
# ============================================================================

class Lexer:

    # ------------------------------------------------------------------------
    # PALABRAS RESERVADAS
    # ------------------------------------------------------------------------

    KEYWORD_MAP = {
        'int': 'PR_INT',
        'float': 'PR_FLOAT',
        'if': 'PR_IF',
        'else': 'PR_ELSE',
        'while': 'PR_WHILE',
        'return': 'PR_RETURN',
        'string': 'PR_STRING',
        'void': 'PR_VOID',
        'for': 'PR_FOR',
    }

    # ------------------------------------------------------------------------
    # ESPECIFICACIÓN DE TOKENS
    # ------------------------------------------------------------------------

    TOKEN_SPECIFICATION = [

        # Espacios y saltos de línea
        ('NEWLINE', r'\n'),
        ('SKIP', r'[ \t\r]+'),

        # Comentarios
        ('COMMENT_SINGLE', r'//[^\n]*'),
        ('COMMENT_MULTI', r'/\*[\s\S]*?\*/'),

        # Literales
        ('FLOAT_LITERAL', r'\d+\.\d+'),
        ('INT_LITERAL', r'\d+'),
        ('STRING_LITERAL', r'"[^"\n]*"'),

        # Identificadores
        ('ID', r'[a-zA-Z_][a-zA-Z0-9_]*'),

        # Operadores relacionales
        ('OP_REL', r'==|!=|<=|>=|<|>'),

        # Operador de asignación
        ('OP_ASSIGN', r'='),

        # Operadores aritméticos
        ('OP_ARITH', r'[+\-*/]'),

        # Delimitadores
        ('DELIM_PAREN', r'[()]'),
        ('DELIM_BRACE', r'[{}]'),
        ('DELIM_SEMICOLON', r';'),
        ('DELIM_COMMA', r','),

        # Cualquier carácter no reconocido
        ('MISMATCH', r'.'),
    ]

    # ------------------------------------------------------------------------
    # CONSTRUCTOR
    # ------------------------------------------------------------------------

    def __init__(self, code: str):

        self.code = code

        tok_regex = '|'.join(
            f'(?P<{name}>{pattern})'
            for name, pattern in self.TOKEN_SPECIFICATION
        )

        self.regex = re.compile(tok_regex)

    # ------------------------------------------------------------------------
    # TOKENIZACIÓN
    # ------------------------------------------------------------------------

    def tokenize(self) -> Tuple[List[Token], List[LexicalError]]:

        tokens = []
        errors = []

        line_num = 1
        line_start = 0

        for match in self.regex.finditer(self.code):

            kind = match.lastgroup
            value = match.group()
            position = match.start()

            column = position - line_start + 1

            # ---------------------------------------------------------------
            # SALTO DE LÍNEA
            # ---------------------------------------------------------------

            if kind == 'NEWLINE':

                line_num += 1
                line_start = match.end()
                continue

            # ---------------------------------------------------------------
            # ESPACIOS
            # ---------------------------------------------------------------

            if kind == 'SKIP':
                continue

            # ---------------------------------------------------------------
            # COMENTARIO DE UNA LÍNEA
            # ---------------------------------------------------------------

            if kind == 'COMMENT_SINGLE':
                continue

            # ---------------------------------------------------------------
            # COMENTARIO MULTILÍNEA
            # ---------------------------------------------------------------

            if kind == 'COMMENT_MULTI':

                saltos = value.count('\n')

                if saltos > 0:

                    line_num += saltos

                    ultimo_salto = value.rfind('\n')

                    line_start = position + ultimo_salto + 1

                continue

            # ---------------------------------------------------------------
            # IDENTIFICADOR / PALABRA RESERVADA
            # ---------------------------------------------------------------

            if kind == 'ID':

                if value in self.KEYWORD_MAP:
                    token_type = self.KEYWORD_MAP[value]
                else:
                    token_type = 'ID'

                token = Token(
                    token_type,
                    value,
                    line_num,
                    column
                )

                tokens.append(token)

                self.mostrar_token(token)

                continue

            # ---------------------------------------------------------------
            # ERROR LÉXICO
            # ---------------------------------------------------------------

            if kind == 'MISMATCH':

                error = LexicalError(
                    "Carácter no reconocido",
                    value,
                    line_num,
                    column
                )

                errors.append(error)

                self.mostrar_error(error)

                continue

            # ---------------------------------------------------------------
            # TOKEN VÁLIDO
            # ---------------------------------------------------------------

            token = Token(
                kind,
                value,
                line_num,
                column
            )

            tokens.append(token)

            self.mostrar_token(token)

        return tokens, errors

    # ------------------------------------------------------------------------
    # MOSTRAR TOKEN
    # ------------------------------------------------------------------------

    @staticmethod
    def mostrar_token(token: Token):

        print(
            f"[TOKEN] Tipo: {token.type:<15} | "
            f"Lexema: '{token.value}' | "
            f"Posición: [Línea {token.line}, Col {token.column}]"
        )

    # ------------------------------------------------------------------------
    # MOSTRAR ERROR
    # ------------------------------------------------------------------------

    @staticmethod
    def mostrar_error(error: LexicalError):

        print(
            f"[ERROR LÉXICO] Carácter no reconocido "
            f"'{error.char}' en Posición: "
            f"[Línea {error.line}, Col {error.column}]"
        )
