"""
MÓDULO: intermedio.py
PROYECTO FINAL: COMPILADORES - FASE 4 (PARTE A)
(Plantilla)

Generador de Código Intermedio: recorre el AST decorado por la Fase 3 (cada
expresión tiene el atributo .type) y produce Código de Tres Direcciones,
representado internamente como una lista de Cuádruplos (op, arg1, arg2, result).
"""

from typing import Dict, List, NamedTuple, Optional

from sintactico import ASTNode

# ==============================================================================
# 1. ESTRUCTURAS DE DATOS
# ==============================================================================

class Quad(NamedTuple):
    """Cuádruplo: una instrucción de código de tres direcciones."""
    op: str
    arg1: Optional[str] = None
    arg2: Optional[str] = None
    result: Optional[str] = None

    def __str__(self) -> str:
        op, a1, a2, r = self
        if op == '=':
            return f"{r} = {a1}"
        if op in BINARY_OPS:
            return f"{r} = {a1} {op} {a2}"
        if op == 'neg':
            return f"{r} = -{a1}"
        if op == 'itof':
            return f"{r} = (float) {a1}"
        if op == 'label':
            return f"{r}:"
        if op == 'goto':
            return f"goto {r}"
        if op == 'if_false':
            return f"if_false {a1} goto {r}"
        if op == 'param':
            return f"param {a1}"
        if op == 'call':
            return f"{r} = call {a1}, {a2}" if r else f"call {a1}, {a2}"
        if op == 'return':
            return f"return {a1}" if a1 is not None else "return"
        if op == 'func':
            return f"func {a1}({a2 or ''}):"
        return op                                   # end_func, halt


BINARY_OPS = {'+', '-', '*', '/', '<', '>', '<=', '>=', '==', '!='}
ARITHMETIC_OPS = {'+', '-', '*', '/'}
DEFAULTS = {'int': '0', 'float': '0.0', 'string': '""'}

# ==============================================================================
# 2. GENERADOR
# ==============================================================================

class IntermediateCodeGenerator:

    def __init__(self):
        self.code: List[Quad] = []
        self.temp_count = 0
        self.label_count = 0
        self.scopes: List[Dict[str, str]] = [{}]       # nombre fuente -> nombre en el código
        self.rename_count: Dict[str, int] = {}
        self.global_names = set()
        self.functions: Dict[str, ASTNode] = {}
        self.current_return_type: Optional[str] = None
        # Tipo de cada variable y temporal, por función ('' = código global).
        # La generación de MIPS lo necesita para elegir instrucciones de enteros o de float.
        self.current_function = ''
        self.types: Dict[str, Dict[str, str]] = {'': {}}
        self.return_types: Dict[str, str] = {}
        self.function_params: Dict[str, List[str]] = {}
        self.function_param_types: Dict[str, List[str]] = {}

    # ---------- utilidades ----------
    def emit(self, op, arg1=None, arg2=None, result=None):
        self.code.append(Quad(op, arg1, arg2, result))

    def new_temp(self, type_: str) -> str:
        self.temp_count += 1
        name = f"t{self.temp_count}"
        self.types[self.current_function][name] = type_
        return name

    def new_label(self) -> str:
        self.label_count += 1
        return f"L{self.label_count}"

    def declare(self, name: str, type_: str) -> str:
        """Da a cada variable un nombre único cuando oculta a otra (limite -> limite.1)."""
        visible = any(name in s for s in self.scopes) or \
            (len(self.scopes) > 1 and name in self.global_names)
        if visible:
            self.rename_count[name] = self.rename_count.get(name, 0) + 1
            ir_name = f"{name}.{self.rename_count[name]}"
        else:
            ir_name = name
        self.scopes[-1][name] = ir_name
        self.types[self.current_function][ir_name] = type_
        return ir_name

    def resolve(self, name: str) -> str:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return name

    def convert(self, operand: str, from_type: str, to_type: str) -> str:
        """Inserta la conversión implícita int -> float que validó la Fase 3."""
        if from_type == 'int' and to_type == 'float':
            t = self.new_temp('float')
            self.emit('itof', operand, None, t)
            return t
        return operand

    # ---------- programa ----------
    def generate(self, ast: ASTNode) -> List[Quad]:
        """
        Estructura del código generado:
          1. Código global (variables globales y sentencias fuera de funciones)
          2. call main, 0  (si existe main)  y  halt
          3. Cada función: func nombre(params): ... end_func
        """
        functions = [n for n in ast.children if n.kind == 'Funcion']
        for n in ast.children:
            if n.kind == 'Declaracion':
                self.global_names.update(v.value for v in n.children)
        for f in functions:
            self.functions[f.value.split()[1]] = f

        for n in ast.children:
            if n.kind != 'Funcion':
                self.statement(n)
        if 'main' in self.functions:
            self.emit('call', 'main', '0')
        self.emit('halt')
        for f in functions:
            self.function(f)
        return self.code

    def function(self, node: ASTNode):
        parts = (node.value or "int ?").split(maxsplit=1)
        return_type, name = parts if len(parts) == 2 else ("int", node.value or "")
        params_node = node.children[0] if node.children else None
        body = node.children[1] if len(node.children) > 1 else None
        self.current_function = name
        self.current_return_type = return_type
        self.return_types[name] = return_type
        self.types.setdefault(name, {})
        self.scopes.append({})
        param_names, param_types = [], []
        if params_node:
            for param in params_node.children:
                ptype, pname = (param.value or "int ?").split(maxsplit=1)
                ir_name = self.declare(pname, ptype)
                param_names.append(ir_name)
                param_types.append(ptype)
        self.function_params[name] = param_names
        self.function_param_types[name] = param_types
        self.emit('func', name, ', '.join(param_names) if param_names else None)
        if body:
            # El bloque exterior comparte ámbito con los parámetros.
            for child in body.children:
                self.statement(child)
        self.emit('end_func')
        self.scopes.pop()
        self.current_function = ''
        self.current_return_type = None

    # ---------- sentencias ----------
    def statement(self, node: ASTNode):
        method = getattr(self, f"stmt_{node.kind}", None)
        if method is None:
            raise NotImplementedError(f"TODO: stmt_{node.kind}")
        method(node)

    def stmt_Declaracion(self, node: ASTNode):
        declared_type = node.value or 'int'
        for var in node.children:
            ir_name = self.declare(var.value, declared_type)
            if var.children:
                value = self.expr(var.children[0])
                value = self.convert(value, var.children[0].type or declared_type, declared_type)
            else:
                value = DEFAULTS.get(declared_type, '0')
            self.emit('=', value, None, ir_name)

    def stmt_SentenciaExpresion(self, node: ASTNode):
        if node.children:
            child = node.children[0]
            if child.kind == 'Llamada':
                self.call(child, want_result=False)
            else:
                self.expr(child)

    def stmt_SentenciaVacia(self, node: ASTNode):
        pass

    def stmt_Bloque(self, node: ASTNode):
        self.scopes.append({})
        for child in node.children:
            self.statement(child)
        self.scopes.pop()

    def stmt_If(self, node: ASTNode):
        cond_node = node.children[0].children[0]
        cond = self.expr(cond_node)
        otherwise = self.new_label()
        end = self.new_label() if len(node.children) > 2 else otherwise
        self.emit('if_false', cond, None, otherwise)
        self.statement(node.children[1].children[0])
        if len(node.children) > 2:
            self.emit('goto', None, None, end)
        self.emit('label', None, None, otherwise)
        if len(node.children) > 2:
            self.statement(node.children[2].children[0])
            self.emit('label', None, None, end)

    # ---------- EJEMPLO RESUELTO ----------
    def stmt_While(self, node: ASTNode):
        start, end = self.new_label(), self.new_label()
        self.emit('label', None, None, start)
        cond = self.expr(node.children[0].children[0])
        self.emit('if_false', cond, None, end)
        self.statement(node.children[1])
        self.emit('goto', None, None, start)
        self.emit('label', None, None, end)

    def stmt_For(self, node: ASTNode):
        init, cond_node, step_node, body = node.children
        self.scopes.append({})
        if init.children:
            first = init.children[0]
            self.statement(first) if first.kind == 'Declaracion' else self.expr(first)
        start, end = self.new_label(), self.new_label()
        self.emit('label', None, None, start)
        if cond_node.children:
            cond = self.expr(cond_node.children[0])
            self.emit('if_false', cond, None, end)
        self.statement(body)
        if step_node.children:
            self.expr(step_node.children[0])
        self.emit('goto', None, None, start)
        self.emit('label', None, None, end)
        self.scopes.pop()

    def stmt_Return(self, node: ASTNode):
        if node.children:
            value_node = node.children[0]
            value = self.expr(value_node)
            value = self.convert(value, value_node.type or self.current_return_type or 'int',
                                 self.current_return_type or (value_node.type or 'int'))
            self.emit('return', value)
        else:
            self.emit('return')

    # ---------- expresiones: retornan el operando que tiene el resultado ----------
    def expr(self, node: ASTNode) -> str:
        kind = node.kind
        if kind in ('Entero', 'Flotante', 'Cadena'):
            return str(node.value)
        if kind == 'Identificador':
            return self.resolve(node.value)
        if kind == 'Asignacion':
            left, right = node.children
            value = self.expr(right)
            target = self.resolve(left.value)
            target_type = left.type or self.types[self.current_function].get(target, 'int')
            value = self.convert(value, right.type or target_type, target_type)
            self.emit('=', value, None, target)
            return target
        if kind == 'OpUnaria':
            operand_node = node.children[0]
            operand = self.expr(operand_node)
            temp = self.new_temp(node.type or operand_node.type or 'int')
            self.emit('neg', operand, None, temp)
            return temp
        if kind == 'OpBinaria':
            left_node, right_node = node.children
            left = self.expr(left_node)
            right = self.expr(right_node)
            if left_node.type in ('int', 'float') and right_node.type in ('int', 'float') and (left_node.type == 'float' or right_node.type == 'float'):
                left = self.convert(left, left_node.type or 'int', 'float')
                right = self.convert(right, right_node.type or 'int', 'float')
            temp = self.new_temp(node.type or 'int')
            self.emit(node.value, left, right, temp)
            return temp
        if kind == 'Llamada':
            return self.call(node, want_result=True) or '0'
        raise NotImplementedError(f"No se puede generar expresión para nodo {kind}")

    def call(self, node: ASTNode, want_result: bool) -> Optional[str]:
        arg_values = []
        expected = self.function_param_types.get(node.value, [])
        for i, arg in enumerate(node.children):
            value = self.expr(arg)
            if i < len(expected):
                value = self.convert(value, arg.type or expected[i], expected[i])
            arg_values.append(value)
        for value in arg_values:
            self.emit('param', value)
        result = self.new_temp(node.type or self.return_types.get(node.value, 'int')) if want_result and node.type != 'void' else None
        self.emit('call', node.value, str(len(arg_values)), result)
        return result


def format_code(code: List[Quad]) -> str:
    """Código de tres direcciones numerado; el cuerpo de las funciones va con sangría."""
    lines, inside = [], False
    for i, q in enumerate(code):
        if q.op == 'func':
            inside = True
        indent = "" if q.op in ('func', 'end_func', 'label') or not inside else "    "
        lines.append(f"{i:>4}: {indent}{q}")
        if q.op == 'end_func':
            inside = False
    return "\n".join(lines)


def format_quads(code: List[Quad]) -> str:
    """Tabla de cuádruplos: # | op | arg1 | arg2 | resultado."""
    rows = [(str(i), q.op, q.arg1 or "", q.arg2 or "", q.result or "") for i, q in enumerate(code)]
    headers = ("#", "op", "arg1", "arg2", "resultado")
    widths = [max([len(h)] + [len(r[c]) for r in rows]) for c, h in enumerate(headers)]
    fmt = lambda r: " | ".join(v.ljust(w) for v, w in zip(r, widths)).rstrip()
    return "\n".join([fmt(headers), "-+-".join("-" * w for w in widths)] + [fmt(r) for r in rows])
