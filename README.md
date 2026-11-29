# Scheme Pretty-Printer

Group members: Isma Swati, Corbin Brescher

Requires Python 3.10 or newer.

Run from this directory:

```sh
python SPP.py < example.scm
python SPP.py -d < example.scm
python -m unittest -v
```

PowerShell input example: `Get-Content -Raw example.scm | python SPP.py`.

`SPP.py` contains the entry point, token hierarchy, scanner, recursive-descent
parser, abstract Node hierarchy, and Special formatting strategies. Cons cells
store car/cdr links and select a strategy from their first element. Nil and
boolean nodes are singletons. The parser accepts general lists as required for
Project 1; it does not validate special-form semantics or evaluate Scheme.

Supported: comments, whitespace, unsigned decimal integers, booleans,
case-insensitive R5RS identifiers, strings with escaped quotes/backslashes,
empty/proper/dotted lists, and quote shorthand. Errors go to stderr with a
nonzero exit code. `-d` displays tokens for scanner debugging.

Formatting follows the examples: begin/let/cond put the keyword on the first
line; if/lambda/function definitions put two elements on that line. Bodies
indent by two spaces, with closing parentheses on their own aligned line.
Quoted data uses regular list formatting throughout. Parameter lists, let
bindings, and cond clauses use regular list structure; nested expressions
retain their own formatting strategies. Regular lists can contain specially
formatted expressions, including lambdas used as operators.
Malformed special forms still parse as data; improper
special forms fall back to regular formatting. Cons-cell normalization means
`(a . (b c))` prints as `(a b c)`.

Limitations: Deeply nested input can
reach Python's recursion limit. Exact behavior in unspecified cases can differ
from the Java reference. In particular, quoted special forms stay regular.
R5RS's peculiar identifier `...` is recognized as one identifier; the Java
reference instead emits three DOT tokens. Malformed quote forms retain their
full list contents; the reference can discard extra arguments.

AI use: Chatgpt reviewed and applied corrections to parts of the code.

Identifier reference: https://people.csail.mit.edu/jaffer/r5rs_9.html
