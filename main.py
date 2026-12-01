"""Punto de entrada: lexer -> parser -> semántica -> IR -> MIPS."""
import argparse
from pathlib import Path
from lexer import Lexer
from sintactico import Parser, print_ast
from semantico import SemanticAnalyzer, format_table
from intermedio import IntermediateCodeGenerator, format_code, format_quads
from mips import MipsGenerator

def main(argv=None):
    ap = argparse.ArgumentParser(description='Compilador académico MIPS32/MARS')
    ap.add_argument('source', help='archivo fuente')
    ap.add_argument('--tokens', action='store_true')
    ap.add_argument('--ast', action='store_true')
    ap.add_argument('--cuadruplos', action='store_true')
    ap.add_argument('--asm', action='store_true')
    args = ap.parse_args(argv)
    path = Path(args.source)
    if not path.is_file():
        print(f"Error: no se encontró el archivo '{path}'.")
        return 1
    try:
        source = path.read_text(encoding='utf-8')
    except OSError as exc:
        print(f'Error al leer el archivo: {exc}')
        return 1

    print('========== ANÁLISIS LÉXICO ==========')
    tokens, lex_errors = Lexer(source).tokenize()
    if args.tokens:
        for token in tokens: print(token)
    for error in lex_errors: print(error)

    print('\n========== ANÁLISIS SINTÁCTICO ==========')
    ast, syn_errors = Parser(tokens).parse()
    for error in syn_errors: print(error)
    if not syn_errors:
        print('Análisis sintáctico completado sin errores.')
        if args.ast: print_ast(ast)
    print(f'\nErrores léxicos: {len(lex_errors)}')
    print(f'Errores sintácticos: {len(syn_errors)}')
    if lex_errors or syn_errors:
        print('\nAnálisis semántico omitido: corrija primero los errores anteriores.')
        print('Resultado: COMPILACIÓN CON ERRORES')
        return 1

    print('\n========== ANÁLISIS SEMÁNTICO ==========')
    analyzer = SemanticAnalyzer()
    sem_errors, table = analyzer.analyze(ast)
    for error in sem_errors: print(error)
    if not sem_errors: print('Análisis semántico completado sin errores.')
    print('\n' + format_table(table))
    print(f'\nErrores semánticos: {len(sem_errors)}')
    if sem_errors:
        print('Generación de código omitida por errores semánticos.')
        print('Resultado: COMPILACIÓN CON ERRORES')
        return 1

    print('\n========== CÓDIGO INTERMEDIO (TRES DIRECCIONES) ==========')
    generator = IntermediateCodeGenerator()
    quads = generator.generate(ast)
    print(format_code(quads))
    if args.cuadruplos:
        print('\n========== CUÁDRUPLOS ==========')
        print(format_quads(quads))
    try:
        asm = MipsGenerator(quads, generator.types, generator.return_types).generate()
    except (NotImplementedError, KeyError, ValueError) as exc:
        print(f'\nNo se pudo generar MIPS para este programa: {exc}')
        print('El código intermedio sí fue generado; MIPS obligatorio está limitado a programas enteros.')
        print('Resultado: COMPILACIÓN PARCIAL')
        return 2
    asm_path = path.with_suffix('.asm')
    try:
        asm_path.write_text(asm, encoding='utf-8')
    except OSError as exc:
        print(f'Error al guardar el ensamblador: {exc}')
        return 1
    print('\n========== CÓDIGO MIPS ==========')
    print(f'Ensamblador generado: {asm_path.name} ({len(asm.splitlines())} líneas)')
    print(f'Para ejecutarlo: java -jar Mars4_5.jar nc "{asm_path.name}"')
    if args.asm: print('\n' + asm)
    print('\nResultado: COMPILACIÓN EXITOSA')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
