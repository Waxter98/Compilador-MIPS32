# Proyecto final de Compiladores

Compilador académico implementado en Python estándar. Integra análisis léxico, análisis sintáctico descendente recursivo, análisis semántico, generación de código intermedio mediante cuádruplos y traducción a ensamblador MIPS32 para MARS 4.5.

## Requisitos

- Python 3.10 o superior (sin bibliotecas de terceros).
- MARS 4.5 para ejecutar los archivos `.asm`.
- Java instalado para abrir MARS mediante `java -jar`.

## Ejecución desde VS Code

Abre la carpeta del proyecto en Visual Studio Code, selecciona **Terminal > Nuevo terminal** y ejecuta desde la carpeta raíz:

```powershell
python main.py tests/caso_valido.txt
```

Opciones disponibles:

```powershell
python main.py tests/caso_valido.txt --tokens
python main.py tests/caso_valido.txt --ast
python main.py tests/caso_valido.txt --cuadruplos
python main.py tests/caso_valido.txt --asm
```

Las opciones se pueden combinar. El compilador guarda el ensamblador junto al archivo fuente, cambiando su extensión a `.asm`.

## Ejecutar en MARS 4.5

Desde la carpeta del proyecto:

```powershell
java -jar Mars4_5.jar nc tests/caso_valido.asm
```

También se puede abrir `tests/caso_valido.asm` desde la interfaz gráfica de MARS y pulsar **Assemble** y luego **Run**.

## Arquitectura del compilador

1. `lexer.py`: transforma el texto fuente en tokens y reporta errores léxicos.
2. `sintactico.py`: analiza la secuencia de tokens con descenso recursivo y construye el AST.
3. `semantico.py`: administra la tabla de símbolos, ámbitos, tipos, declaraciones, llamadas y retornos. Anota `node.type` en los nodos visitados.
4. `intermedio.py`: recorre el AST tipado y produce cuádruplos de tres direcciones. Administra temporales, etiquetas, conversiones `int` a `float` y renombrado de variables ocultas.
5. `mips.py`: traduce cuádruplos a MIPS32, administra globales y marcos de activación, llamadas, impresión y errores de ejecución.
6. `main.py`: integra las fases y solo continúa cuando la fase anterior no reporta errores.

## Conjunto de instrucciones intermedias

| Cuádruplo | Significado |
|---|---|
| `(=, a, -, x)` | `x = a` |
| `(op, a, b, t)` | operación aritmética o comparación |
| `(neg, a, -, t)` | menos unario |
| `(itof, a, -, t)` | conversión de entero a float |
| `(label, -, -, L)` | etiqueta |
| `(goto, -, -, L)` | salto incondicional |
| `(if_false, a, -, L)` | salta si `a` es cero |
| `(param, a, -, -)` | coloca un argumento |
| `(call, f, n, t)` | llamada a función |
| `(return, a, -, -)` | retorno opcional |
| `(func, f, params, -)` | inicio de función |
| `(end_func, -, -, -)` | fin de función |
| `(halt, -, -, -)` | fin del programa |

Las expresiones generan temporales. En llamadas anidadas se evalúan los argumentos antes de emitir los parámetros de la llamada exterior. Las variables ocultas se renombran, por ejemplo `limite.1`.

## Convención de llamadas y registro de activación

Cada valor ocupa 8 bytes. Los parámetros se colocan en la pila antes de `jal`; el primer parámetro queda en la dirección más alta del bloque de argumentos. El prólogo reserva 16 bytes para `$ra` y `$fp`, establece `$fp` y reserva espacio para locales y temporales. Los parámetros se leen desde `$fp + 16` en adelante; los locales y temporales se direccionan con desplazamientos negativos desde `$fp`.

```text
Dirección              Contenido
$fp + 16 + 8*(n-1-k)   parámetro k
$fp + 8                $ra guardado
$fp + 0                $fp del llamador
$fp - 8*(i+1)          local o temporal i
```

Al retornar, el valor se coloca en `$v0` (o `$f0` para retorno double en la ruta extendida) y se salta al epílogo, que restaura `$sp`, `$fp` y `$ra`. Cada llamada tiene su propio marco, por lo que la recursión conserva sus variables locales.

## Alcance MIPS y limitaciones

La parte obligatoria MIPS implementa operaciones enteras, comparaciones, menos unario, saltos, llamadas, `imprimir`, división entre cero y límite de profundidad de llamadas. Los literales string fijos se admiten como argumentos de `imprimir(...)`. La generación intermedia conserva `int`, `float` y `string`; la traducción de operaciones aritméticas float y operaciones string en MIPS son extras opcionales y no se presentan como soportadas en esta versión.

## Casos de prueba

- `tests/caso_valido.txt`: promedio de tres notas, funciones, condición e impresión.
- `tests/caso_recursion.txt`: factorial recursivo.
- `tests/caso_error_division.txt`: provoca división entre cero en tiempo de ejecución.
- También se conservan casos de pruebas léxicas, sintácticas y semánticas de fases anteriores.

## Flujo de datos

```text
Código fuente
    -> Tokens
    -> AST
    -> AST decorado + tabla de símbolos
    -> Cuádruplos
    -> Ensamblador MIPS32
    -> Ejecución en MARS 4.5
```


## Pruebas ampliadas para la defensa

Además de los casos básicos, se incluyen dos programas para demostrar errores detectados durante la ejecución en MARS:

- `tests/caso_error_pila.txt`: realiza llamadas recursivas sin condición de salida. El código MIPS incrementa el contador global de profundidad y salta a `__err_stack` cuando supera 1000 llamadas anidadas.
- `tests/caso_error_sin_return.txt`: invoca una función no `void` que puede alcanzar el final sin ejecutar `return`. El epílogo generado muestra el mensaje específico de esa función.

El caso `tests/caso_recursion.txt` combina una función factorial recursiva con un ciclo `while` que calcula e imprime los factoriales desde 1 hasta 5.

### Salida intermedia comentada: ejemplo breve

Para una asignación `total = base + incremento;`, la representación de tres direcciones puede dividir la expresión en dos pasos:

```text
t1 = base + incremento   # calcula la suma en un temporal
total = t1               # copia el resultado a la variable destino
```

En la tabla de cuádruplos, esto corresponde a:

```text
(op='+', arg1='base', arg2='incremento', result='t1')
(op='=', arg1='t1', arg2=None, result='total')
```

Las comparaciones producen `1` si son verdaderas y `0` si son falsas. Por eso `if_false condicion goto L1` realiza el salto cuando el valor de la condición es cero.

### Comandos para generar cada archivo ensamblador

```powershell
python main.py tests/caso_valido.txt --cuadruplos
python main.py tests/caso_recursion.txt --asm
python main.py tests/caso_error_division.txt --asm
python main.py tests/caso_error_pila.txt --asm
python main.py tests/caso_error_sin_return.txt --asm
```

Los archivos `.asm` se guardan junto a cada archivo fuente. Para ejecutarlos, abrirlos en MARS 4.5 y usar **Assemble** y **Run**, o ejecutar desde la terminal:

```powershell
java -jar Mars4_5.jar nc tests/caso_valido.asm
java -jar Mars4_5.jar nc tests/caso_recursion.asm
java -jar Mars4_5.jar nc tests/caso_error_division.asm
```

### Evidencias de MARS pendientes

Las capturas de pantalla deben obtenerse ejecutando realmente los tres casos obligatorios en MARS 4.5. No se incluyen capturas simuladas. Guardarlas en `tests/evidencias/` con nombres como:

- `mars_caso_valido.png`
- `mars_caso_recursion.png`
- `mars_caso_error_division.png`

La generación del archivo `.asm` desde Python no sustituye la ejecución y comprobación en MARS.
