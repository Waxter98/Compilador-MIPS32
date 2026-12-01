# Gramática del lenguaje (EBNF)

Terminales principales: `int`, `float`, `string`, `void`, `if`, `else`, `while`,
`for`, `return`, identificadores, literales, operadores y delimitadores.

```ebnf
programa              = { declaracion_externa } ;
declaracion_externa   = declaracion_variable | declaracion_funcion ;
tipo                  = "int" | "float" | "string" ;
tipo_retorno          = tipo | "void" ;
declaracion_variable  = tipo, declarador, { ",", declarador }, ";" ;
declarador            = ID, [ "=", expresion ] ;
declaracion_funcion   = tipo_retorno, ID, "(", [ parametros ], ")", bloque ;
parametros            = parametro, { ",", parametro } ;
parametro             = tipo, ID ;
bloque                = "{", { sentencia }, "}" ;
sentencia             = declaracion_variable | bloque | if | while | for
                      | return | expresion, ";" | ";" ;
if                    = "if", "(", expresion, ")", sentencia,
                        [ "else", sentencia ] ;
while                 = "while", "(", expresion, ")", sentencia ;
for                   = "for", "(", [ inicializacion ], ";",
                        [ expresion ], ";", [ expresion ], ")", sentencia ;
inicializacion        = declaracion_sin_punto_y_coma | expresion ;
declaracion_sin_punto_y_coma
                      = tipo, declarador, { ",", declarador } ;
return                = "return", [ expresion ], ";" ;
expresion             = asignacion ;
asignacion            = igualdad, [ "=", asignacion ] ;
igualdad              = relacional, { ("==" | "!="), relacional } ;
relacional            = aditiva, { ("<" | ">" | "<=" | ">="), aditiva } ;
aditiva               = multiplicativa, { ("+" | "-"), multiplicativa } ;
multiplicativa        = unaria, { ("*" | "/"), unaria } ;
unaria                = "-", unaria | primaria ;
primaria              = INT_LITERAL | FLOAT_LITERAL | STRING_LITERAL
                      | ID, [ "(", [ argumentos ], ")" ]
                      | "(", expresion, ")" ;
argumentos            = asignacion, { ",", asignacion } ;
```

La asignación es asociativa a la derecha. Los operadores de igualdad, relacionales,
aditivos y multiplicativos son asociativos a la izquierda, respetando la precedencia
indicada por los niveles de la gramática.
