"""Scheme subset pretty-printer. Run: python SPP.py < input.scm."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum, auto
import re
import sys


class SchemeError(ValueError):
    pass


class TokenType(Enum):
    QUOTE = auto()
    LPAREN = auto()
    RPAREN = auto()
    DOT = auto()
    TRUE = auto()
    FALSE = auto()
    INT = auto()
    STRING = auto()
    IDENT = auto()


@dataclass
class Token:
    tt: TokenType
    line: int
    column: int


@dataclass
class IntToken(Token):
    value: int


@dataclass
class StringToken(Token):
    value: str


@dataclass
class IdentToken(Token):
    name: str


class Scanner:
    identifier = re.compile(r"(?:[a-z!$%&*/:<=>?^_~][a-z0-9!$%&*/:<=>?^_~+\-.@]*|\+|-|\.\.\.)", re.I)

    def __init__(self, source):
        if not source.isascii():
            raise SchemeError('input must contain only ASCII characters')
        self.source = source
        self.pos = 0
        self.line = self.column = 1

    def advance(self):
        char = self.source[self.pos]
        self.pos += 1
        if char == '\n':
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return char

    def getNextToken(self):
        while self.pos < len(self.source):
            char = self.source[self.pos]
            if char in ' \t\n\r\f':
                self.advance()
            elif char == ';':
                while self.pos < len(self.source) and self.source[self.pos] not in '\r\n':
                    self.advance()
            else:
                break
        if self.pos == len(self.source):
            return None
        line, column = self.line, self.column
        char = self.advance()
        punctuation = {"'": TokenType.QUOTE, '(': TokenType.LPAREN, ')': TokenType.RPAREN}
        if char in punctuation:
            return Token(punctuation[char], line, column)
        if char == '"':
            value = []
            while self.pos < len(self.source):
                char = self.advance()
                if char == '"':
                    return StringToken(TokenType.STRING, line, column, ''.join(value))
                if char == '\\':
                    if self.pos == len(self.source):
                        break
                    char = self.advance()
                    if char not in ('"', '\\'):
                        raise SchemeError(f'{line}:{column}: unsupported string escape')
                value.append(char)
            raise SchemeError(f'{line}:{column}: unterminated string')
        word = char
        while self.pos < len(self.source) and self.source[self.pos] not in ' \t\n\r\f();"':
            word += self.advance()
        if not word.isascii():
            raise SchemeError(f'{line}:{column}: expected ASCII token')
        if word.lower() in ('#t', '#f'):
            return Token(TokenType.TRUE if word.lower() == '#t' else TokenType.FALSE, line, column)
        if word == '.':
            return Token(TokenType.DOT, line, column)
        if re.fullmatch(r'[0-9]+', word):
            return IntToken(TokenType.INT, line, column, int(word))
        if self.identifier.fullmatch(word):
            return IdentToken(TokenType.IDENT, line, column, word.lower())
        raise SchemeError(f'{line}:{column}: invalid token {word!r}')


class Node(ABC):
    @abstractmethod
    def print(self, column=0, regular=False):
        """Return formatted text, starting at the given output column."""


@dataclass
class Ident(Node):
    name: str

    def print(self, column=0, regular=False):
        return self.name


@dataclass
class IntLit(Node):
    value: int

    def print(self, column=0, regular=False):
        return str(self.value)


@dataclass
class StringLit(Node):
    value: str

    def print(self, column=0, regular=False):
        return '"' + self.value.replace('\\', '\\\\').replace('"', '\\"') + '"'


class Nil(Node):
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def print(self, column=0, regular=False):
        return '()'


class BoolLit(Node):
    _instances = {}

    def __new__(cls, value):
        value = bool(value)
        if value not in cls._instances:
            instance = super().__new__(cls)
            instance.value = value
            cls._instances[value] = instance
        return cls._instances[value]

    def print(self, column=0, regular=False):
        return '#t' if self.value else '#f'


NIL = Nil()
TRUE, FALSE = BoolLit(True), BoolLit(False)


class Special(ABC):
    @abstractmethod
    def print(self, cell, column):
        pass

    def block(self, cell, column, header_count, regular_body=False):
        items, tail = cell.parts()
        if tail is not NIL or len(items) <= header_count:
            return Regular().print(cell, column)
        header = '(' + ' '.join(item.print(regular=True) for item in items[:header_count])
        # Body expressions may themselves be special forms. Structural headers
        # (parameters, tests, bindings, clauses) use ordinary list notation.
        body = [' ' * (column + 2) + item.print(column + 2, regular=regular_body) for item in items[header_count:]]
        return '\n'.join([header, *body, ' ' * column + ')'])


class Regular(Special):
    def print(self, cell, column):
        items, tail = cell.parts()
        text = '('
        for index, item in enumerate(items):
            if index:
                text += ' '
            rendered = item.print(column + 2)
            text += rendered
            if isinstance(item, Cons) and '\n' in rendered:
                text += '\n'
        if tail is not NIL:
            text += ' . ' + tail.print(column + 2)
        return text + ')'


def print_data(node):
    """Print quoted data without interpreting any nested special forms."""
    if not isinstance(node, Cons):
        return node.print()
    items, tail = node.parts()
    text = '(' + ' '.join(print_data(item) for item in items)
    if tail is not NIL:
        text += ' . ' + print_data(tail)
    return text + ')'


class Quote(Special):
    def print(self, cell, column):
        items, tail = cell.parts()
        if len(items) == 2 and tail is NIL:
            return "'" + print_data(items[1])
        return Regular().print(cell, column)


class Begin(Special):
    def print(self, cell, column):
        return self.block(cell, column, 1)


class Let(Begin):
    def print(self, cell, column):
        items, tail = cell.parts()
        if tail is not NIL or len(items) < 3:
            return Regular().print(cell, column)
        lines = ['(let', ' ' * (column + 2) + items[1].print(regular=True)]
        lines.extend(' ' * (column + 2) + item.print(column + 2) for item in items[2:])
        return '\n'.join([*lines, ' ' * column + ')'])


class Cond(Begin):
    def print(self, cell, column):
        items, tail = cell.parts()
        if tail is not NIL or len(items) < 2:
            return Regular().print(cell, column)
        return '(cond\n' + '\n'.join(' ' * (column + 2) + item.print(regular=True) for item in items[1:]) + '\n' + ' ' * column + ')'


class If(Special):
    def print(self, cell, column):
        return self.block(cell, column, 2)


class Lambda(If):
    pass


class Define(If):
    def print(self, cell, column):
        items, _ = cell.parts()
        if len(items) > 1 and isinstance(items[1], Cons):
            return self.block(cell, column, 2)
        return Regular().print(cell, column)


class Set(Regular):
    pass


class Cons(Node):
    strategies = {'quote': Quote, 'begin': Begin, 'let': Let, 'cond': Cond,
                  'if': If, 'lambda': Lambda, 'define': Define, 'set!': Set}

    def __init__(self, car, cdr):
        self.car, self.cdr = car, cdr
        strategy = self.strategies.get(car.name, Regular) if isinstance(car, Ident) else Regular
        self.special = strategy()

    def parts(self):
        items, tail = [], self
        while isinstance(tail, Cons):
            items.append(tail.car)
            tail = tail.cdr
        return items, tail

    def print(self, column=0, regular=False):
        return (Regular() if regular else self.special).print(self, column)


class Parser:
    def __init__(self, scanner):
        self.scanner = scanner

    def parseExp(self):
        token = self.scanner.getNextToken()
        return None if token is None else self.expression(token)

    def expression(self, token):
        kind = token.tt
        if kind == TokenType.LPAREN:
            return self.rest()
        if kind == TokenType.QUOTE:
            child = self.parseExp()
            if child is None:
                raise SchemeError(f'{token.line}:{token.column}: quote needs an expression')
            return Cons(Ident('quote'), Cons(child, NIL))
        if kind == TokenType.TRUE:
            return TRUE
        if kind == TokenType.FALSE:
            return FALSE
        if kind == TokenType.INT:
            return IntLit(token.value)
        if kind == TokenType.STRING:
            return StringLit(token.value)
        if kind == TokenType.IDENT:
            return Ident(token.name)
        raise SchemeError(f'{token.line}:{token.column}: unexpected {kind.name}')

    def rest(self):
        items = []
        while True:
            token = self.scanner.getNextToken()
            if token is None:
                raise SchemeError('unexpected end of input inside list')
            if token.tt == TokenType.RPAREN:
                tail = NIL
                break
            if token.tt == TokenType.DOT:
                if not items:
                    raise SchemeError(f'{token.line}:{token.column}: dot needs a preceding expression')
                tail = self.parseExp()
                if tail is None:
                    raise SchemeError('unexpected end of input after dot')
                closing = self.scanner.getNextToken()
                if closing is None or closing.tt != TokenType.RPAREN:
                    raise SchemeError('dotted tail must be followed by closing parenthesis')
                break
            items.append(self.expression(token))
        for item in reversed(items):
            tail = Cons(item, tail)
        return tail


def pretty_print(source):
    parser = Parser(Scanner(source))
    output = []
    while (node := parser.parseExp()) is not None:
        output.append(node.print())
    return '\n'.join(output) + ('\n' if output else '')


def debug_token(token):
    name = 'STRING' if token.tt == TokenType.STRING else token.tt.name
    if isinstance(token, IntToken):
        return name + ', intVal = ' + str(token.value)
    if isinstance(token, StringToken):
        return name + ', strVal = ' + token.value
    if isinstance(token, IdentToken):
        return name + ', name = ' + token.name
    return name


def main():
    if sys.argv[1:] not in ([], ['-d']):
        print('usage: python SPP.py [-d] < input.scm', file=sys.stderr)
        return 2
    try:
        source = sys.stdin.read()
        if '-d' in sys.argv:
            scanner = Scanner(source)
            while (token := scanner.getNextToken()) is not None:
                print(debug_token(token))
        else:
            sys.stdout.write(pretty_print(source))
        return 0
    except (SchemeError, RecursionError) as error:
        print(f'SPP: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
