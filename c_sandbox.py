"""Secure C Programming Execution Sandbox (Pure-Python C Subset Interpreter + Virtual Memory).

Provides safe, deterministic execution of C programs (stdio, variables, operators,
conditionals, loops, arrays, functions, pointers, and structs) without requiring a
host C compiler or allowing OS/filesystem/network access.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


class CSandboxError(Exception):
    def __init__(self, message: str, line: int = 1):
        super().__init__(message)
        self.message = message
        self.line = line


FORBIDDEN_PATTERNS = [
    (re.compile(r"\bsystem\s*\("), "Security violation: system() calls are blocked in the C sandbox."),
    (re.compile(r"\bpopen\s*\("), "Security violation: popen() calls are blocked in the C sandbox."),
    (re.compile(r"\bfork\s*\("), "Security violation: fork() is blocked in the C sandbox."),
    (re.compile(r"\bexec[lv][pe]?\s*\("), "Security violation: exec*() calls are blocked in the C sandbox."),
    (re.compile(r"\bfopen\s*\("), "Security violation: file I/O (fopen) is blocked in the C sandbox."),
    (re.compile(r"#\s*include\s*<(unistd|sys/|windows\.h|winsock)"), "Security violation: restricted system header."),
]

ALLOWED_HEADERS = {"stdio.h", "stdbool.h", "string.h", "math.h", "limits.h", "ctype.h"}
TYPE_KEYWORDS = {"int", "float", "double", "char", "void", "long", "short", "unsigned"}


@dataclass
class Token:
    kind: str
    lexeme: str
    value: Any
    line: int


@dataclass
class CType:
    base: str  # int, float, char, void, struct
    pointer_depth: int = 0
    struct_name: Optional[str] = None
    is_array: bool = False
    array_size: Optional[int] = None


@dataclass
class CExecutionResult:
    success: bool
    output_lines: List[str]
    raw_output: str = ""
    error_message: Optional[str] = None
    error_line: Optional[int] = None
    steps_executed: int = 0
    exit_code: int = 0


# ---------------- Lexer ----------------

KEYWORDS = {
    "int", "float", "double", "char", "void", "long", "short", "unsigned", "const",
    "struct", "typedef", "if", "else", "for", "while", "do", "switch", "case", "default",
    "break", "continue", "return", "sizeof",
}

MULTI_CHAR_OPS = [
    "->", "++", "--", "&&", "||", "<=", ">=", "==", "!=", "+=", "-=", "*=", "/=", "%="
]


def preprocess_and_check(source: str) -> Tuple[str, Dict[str, str]]:
    for pattern, msg in FORBIDDEN_PATTERNS:
        m = pattern.search(source)
        if m:
            line = source[: m.start()].count("\n") + 1
            raise CSandboxError(msg, line)

    defines: Dict[str, str] = {}
    out_lines: List[str] = []
    in_block_comment = False

    for idx, raw_line in enumerate(source.splitlines(), start=1):
        # Strip block and line comments while preserving line numbers
        i = 0
        cleaned = []
        in_str = False
        str_char = ""
        n = len(raw_line)
        while i < n:
            ch = raw_line[i]
            if in_block_comment:
                if ch == "*" and i + 1 < n and raw_line[i + 1] == "/":
                    in_block_comment = False
                    i += 2
                else:
                    i += 1
                continue
            if in_str:
                cleaned.append(ch)
                if ch == "\\" and i + 1 < n:
                    cleaned.append(raw_line[i + 1])
                    i += 2
                    continue
                if ch == str_char:
                    in_str = False
                i += 1
                continue
            if ch in ('"', "'"):
                in_str = True
                str_char = ch
                cleaned.append(ch)
                i += 1
                continue
            if ch == "/" and i + 1 < n and raw_line[i + 1] == "/":
                break
            if ch == "/" and i + 1 < n and raw_line[i + 1] == "*":
                in_block_comment = True
                i += 2
                continue
            cleaned.append(ch)
            i += 1

        line_text = "".join(cleaned)
        stripped = line_text.strip()
        if stripped.startswith("#"):
            inc_m = re.match(r"#\s*include\s*<([^>]+)>", stripped)
            if inc_m:
                hdr = inc_m.group(1).strip()
                if hdr not in ALLOWED_HEADERS:
                    raise CSandboxError(f"Header <{hdr}> is not supported in the C sandbox.", idx)
            else:
                def_m = re.match(r"#\s*define\s+([A-Za-z_]\w*)\s+(.+)$", stripped)
                if def_m:
                    defines[def_m.group(1)] = def_m.group(2).strip()
            out_lines.append("")  # preserve line count
        else:
            out_lines.append(line_text)

    if in_block_comment:
        raise CSandboxError("Unterminated /* block comment.", len(source.splitlines()))

    return "\n".join(out_lines), defines


def tokenize(source: str, defines: Dict[str, str]) -> List[Token]:
    tokens: List[Token] = []
    i = 0
    n = len(source)
    line = 1

    while i < n:
        ch = source[i]
        if ch in " \t\r":
            i += 1
            continue
        if ch == "\n":
            line += 1
            i += 1
            continue

        # String literal
        if ch == '"':
            start_line = line
            i += 1
            buf = []
            closed = False
            while i < n:
                c = source[i]
                if c == "\n":
                    raise CSandboxError("Unterminated string literal.", start_line)
                if c == "\\" and i + 1 < n:
                    esc = source[i + 1]
                    esc_map = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "0": "\0"}
                    buf.append(esc_map.get(esc, esc))
                    i += 2
                    continue
                if c == '"':
                    closed = True
                    i += 1
                    break
                buf.append(c)
                i += 1
            if not closed:
                raise CSandboxError("Unterminated string literal.", start_line)
            tokens.append(Token("STRING", '"' + "".join(buf) + '"', "".join(buf), start_line))
            continue

        # Char literal
        if ch == "'":
            start_line = line
            i += 1
            if i >= n:
                raise CSandboxError("Unterminated character literal.", start_line)
            if source[i] == "\\" and i + 1 < n:
                esc = source[i + 1]
                esc_map = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", "0": "\0"}
                val = esc_map.get(esc, esc)
                i += 2
            else:
                val = source[i]
                i += 1
            if i >= n or source[i] != "'":
                raise CSandboxError("Invalid character literal (expected closing ').", start_line)
            i += 1
            tokens.append(Token("CHAR", f"'{val}'", val, start_line))
            continue

        # Number literal
        if ch.isdigit() or (ch == "." and i + 1 < n and source[i + 1].isdigit()):
            start = i
            is_float = False
            if source[i:i+2].lower() == "0x":
                i += 2
                while i < n and source[i] in "0123456789abcdefABCDEF":
                    i += 1
                num_str = source[start:i]
                tokens.append(Token("NUMBER", num_str, int(num_str, 16), line))
                continue
            while i < n and (source[i].isdigit() or source[i] == "."):
                if source[i] == ".":
                    if is_float:
                        break
                    is_float = True
                i += 1
            if i < n and source[i] in ("f", "F", "l", "L"):
                if source[i] in ("f", "F"):
                    is_float = True
                i += 1
            lex = source[start:i]
            clean_num = lex.rstrip("fFlL")
            val = float(clean_num) if is_float else int(clean_num)
            tokens.append(Token("NUMBER", lex, val, line))
            continue

        # Identifier / Keyword
        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (source[i].isalnum() or source[i] == "_"):
                i += 1
            ident = source[start:i]
            if ident in defines:
                rep = defines[ident]
                try:
                    val = float(rep) if "." in rep else int(rep)
                    tokens.append(Token("NUMBER", rep, val, line))
                    continue
                except ValueError:
                    pass
            if ident == "true":
                tokens.append(Token("NUMBER", "1", 1, line))
            elif ident == "false":
                tokens.append(Token("NUMBER", "0", 0, line))
            elif ident == "NULL":
                tokens.append(Token("NUMBER", "0", 0, line))
            elif ident in KEYWORDS:
                tokens.append(Token(ident.upper(), ident, ident, line))
            else:
                tokens.append(Token("IDENT", ident, ident, line))
            continue

        # Multi-character operators
        matched_multi = False
        for op in MULTI_CHAR_OPS:
            if source.startswith(op, i):
                tokens.append(Token(op, op, op, line))
                i += len(op)
                matched_multi = True
                break
        if matched_multi:
            continue

        if ch in "+-*/%<>=!&|(){}[];,.:?":
            tokens.append(Token(ch, ch, ch, line))
            i += 1
            continue

        raise CSandboxError(f"Unexpected character '{ch}'.", line)

    tokens.append(Token("EOF", "", None, line))
    return tokens


# ---------------- AST Nodes ----------------

@dataclass
class ProgramNode:
    structs: Dict[str, "StructDef"]
    globals: List[Any]
    functions: Dict[str, "FuncDef"]


@dataclass
class StructDef:
    name: str
    fields: List[Tuple[CType, str]]  # (type, field_name)


@dataclass
class ParamDef:
    ctype: CType
    name: str


@dataclass
class FuncDef:
    return_type: CType
    name: str
    params: List[ParamDef]
    body: Optional["BlockStmt"]
    line: int


@dataclass
class BlockStmt:
    stmts: List[Any]
    line: int


@dataclass
class VarDeclStmt:
    ctype: CType
    decls: List[Tuple[str, Optional[int], Any]]  # (name, array_len, init_expr)
    line: int


@dataclass
class ExprStmt:
    expr: Any
    line: int


@dataclass
class IfStmt:
    cond: Any
    then_branch: Any
    else_branch: Optional[Any]
    line: int


@dataclass
class WhileStmt:
    cond: Any
    body: Any
    is_do_while: bool
    line: int


@dataclass
class ForStmt:
    init: Any
    cond: Any
    step: Any
    body: Any
    line: int


@dataclass
class SwitchStmt:
    expr: Any
    cases: List[Tuple[Optional[Any], List[Any]]]
    line: int


@dataclass
class ReturnStmt:
    expr: Any
    line: int


@dataclass
class BreakStmt:
    line: int


@dataclass
class ContinueStmt:
    line: int


@dataclass
class LiteralExpr:
    value: Any
    is_char: bool = False
    is_string: bool = False
    line: int = 1


@dataclass
class InitListExpr:
    items: List[Any]
    line: int


@dataclass
class VarExpr:
    name: str
    line: int


@dataclass
class BinaryExpr:
    op: str
    left: Any
    right: Any
    line: int


@dataclass
class UnaryExpr:
    op: str
    operand: Any
    prefix: bool
    line: int


@dataclass
class AssignExpr:
    op: str
    target: Any
    value: Any
    line: int


@dataclass
class TernaryExpr:
    cond: Any
    then_expr: Any
    else_expr: Any
    line: int


@dataclass
class CastExpr:
    ctype: CType
    expr: Any
    line: int


@dataclass
class SizeofExpr:
    target: Any
    line: int


@dataclass
class CallExpr:
    name: str
    args: List[Any]
    line: int


@dataclass
class IndexExpr:
    array: Any
    index: Any
    line: int


@dataclass
class MemberExpr:
    obj: Any
    field: str
    via_arrow: bool
    line: int


# ---------------- Parser ----------------

class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
        self.structs: Dict[str, StructDef] = {}
        self.typedefs: Dict[str, CType] = {}

    def peek(self, offset: int = 0) -> Token:
        idx = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[idx]

    def advance(self) -> Token:
        tok = self.peek()
        if tok.kind != "EOF":
            self.pos += 1
        return tok

    def match(self, *kinds: str) -> Optional[Token]:
        if self.peek().kind in kinds:
            return self.advance()
        return None

    def expect(self, kind: str, msg: str) -> Token:
        tok = self.peek()
        if tok.kind != kind:
            raise CSandboxError(f"{msg} (found '{tok.lexeme or 'EOF'}')", tok.line)
        return self.advance()

    def is_type_start(self, offset: int = 0) -> bool:
        tok = self.peek(offset)
        if tok.kind == "CONST":
            return self.is_type_start(offset + 1)
        if tok.lexeme in TYPE_KEYWORDS or tok.kind == "STRUCT":
            return True
        if tok.kind == "IDENT" and tok.lexeme in self.typedefs:
            return True
        return False

    def parse_type(self) -> CType:
        while self.match("CONST"):
            pass
        tok = self.peek()
        if tok.kind == "STRUCT":
            self.advance()
            name_tok = self.expect("IDENT", "Expected struct name after 'struct'")
            base = "struct"
            struct_name = name_tok.lexeme
        elif tok.kind == "IDENT" and tok.lexeme in self.typedefs:
            self.advance()
            td = self.typedefs[tok.lexeme]
            base = td.base
            struct_name = td.struct_name
        elif tok.lexeme in TYPE_KEYWORDS:
            parts = []
            while self.peek().lexeme in TYPE_KEYWORDS:
                parts.append(self.advance().lexeme)
            if "float" in parts or "double" in parts:
                base = "float"
            elif "char" in parts:
                base = "char"
            elif "void" in parts:
                base = "void"
            else:
                base = "int"
            struct_name = None
        else:
            raise CSandboxError(f"Expected type specifier, found '{tok.lexeme}'.", tok.line)

        ptr = 0
        while self.match("*"):
            ptr += 1
        return CType(base=base, pointer_depth=ptr, struct_name=struct_name)

    def parse_program(self) -> ProgramNode:
        globals_list: List[Any] = []
        functions: Dict[str, FuncDef] = {}

        while self.peek().kind != "EOF":
            if self.peek().kind == "TYPEDEF":
                self.parse_typedef()
                continue
            if self.peek().kind == "STRUCT" and self.peek(1).kind == "IDENT" and self.peek(2).kind == "{":
                self.parse_struct_def()
                continue

            ctype = self.parse_type()
            name_tok = self.expect("IDENT", "Expected identifier name")
            if self.peek().kind == "(":
                fn = self.parse_func_def(ctype, name_tok)
                if fn.body is not None or fn.name not in functions:
                    functions[fn.name] = fn
            else:
                stmt = self.parse_var_decl_rest(ctype, name_tok, expect_semi=True)
                globals_list.append(stmt)

        return ProgramNode(structs=self.structs, globals=globals_list, functions=functions)

    def parse_struct_def(self) -> StructDef:
        self.expect("STRUCT", "Expected 'struct'")
        name_tok = self.expect("IDENT", "Expected struct name")
        self.expect("{", "Expected '{' to start struct body")
        fields: List[Tuple[CType, str]] = []
        while self.peek().kind != "}" and self.peek().kind != "EOF":
            ft = self.parse_type()
            while True:
                fn_tok = self.expect("IDENT", "Expected field name in struct")
                f_type = CType(ft.base, ft.pointer_depth, ft.struct_name)
                if self.match("["):
                    arr_len = None
                    if self.peek().kind != "]":
                        size_tok = self.expect("NUMBER", "Expected array size in struct field")
                        arr_len = int(size_tok.value)
                    self.expect("]", "Expected ']'")
                    f_type.is_array = True
                    f_type.array_size = arr_len
                fields.append((f_type, fn_tok.lexeme))
                if not self.match(","):
                    break
            self.expect(";", "Expected ';' after struct field")
        self.expect("}", "Expected '}' to close struct")
        self.expect(";", "Expected ';' after struct definition")
        sd = StructDef(name=name_tok.lexeme, fields=fields)
        self.structs[sd.name] = sd
        return sd

    def parse_typedef(self):
        self.expect("TYPEDEF", "Expected 'typedef'")
        if self.peek().kind == "STRUCT":
            self.advance()
            sname = self.advance().lexeme if self.peek().kind == "IDENT" else f"__anon_{self.pos}"
            if self.match("{"):
                fields = []
                while self.peek().kind != "}" and self.peek().kind != "EOF":
                    ft = self.parse_type()
                    fn_tok = self.expect("IDENT", "Expected field name")
                    f_type = CType(ft.base, ft.pointer_depth, ft.struct_name)
                    if self.match("["):
                        sz = int(self.expect("NUMBER", "Expected array size").value) if self.peek().kind != "]" else None
                        self.expect("]", "Expected ']'")
                        f_type.is_array = True
                        f_type.array_size = sz
                    fields.append((f_type, fn_tok.lexeme))
                    self.expect(";", "Expected ';'")
                self.expect("}", "Expected '}'")
                self.structs[sname] = StructDef(sname, fields)
            alias = self.expect("IDENT", "Expected typedef alias name").lexeme
            self.expect(";", "Expected ';' after typedef")
            self.typedefs[alias] = CType(base="struct", struct_name=sname)
        else:
            ctype = self.parse_type()
            alias = self.expect("IDENT", "Expected typedef alias name").lexeme
            self.expect(";", "Expected ';'")
            self.typedefs[alias] = ctype

    def parse_func_def(self, return_type: CType, name_tok: Token) -> FuncDef:
        self.expect("(", "Expected '(' in function declaration")
        params: List[ParamDef] = []
        if self.peek().kind != ")":
            if self.peek().kind == "VOID" and self.peek(1).kind == ")":
                self.advance()
            else:
                while True:
                    ptype = self.parse_type()
                    pname = self.expect("IDENT", "Expected parameter name").lexeme
                    if self.match("["):
                        if self.peek().kind != "]":
                            self.parse_expr()
                        self.expect("]", "Expected ']' in array parameter")
                        ptype.is_array = True
                    params.append(ParamDef(ptype, pname))
                    if not self.match(","):
                        break
        self.expect(")", "Expected ')' after function parameters")
        if self.match(";"):
            return FuncDef(return_type, name_tok.lexeme, params, None, name_tok.line)
        body = self.parse_block()
        return FuncDef(return_type, name_tok.lexeme, params, body, name_tok.line)

    def parse_block(self) -> BlockStmt:
        lbrace = self.expect("{", "Expected '{'")
        stmts: List[Any] = []
        while self.peek().kind != "}" and self.peek().kind != "EOF":
            stmts.append(self.parse_statement())
        self.expect("}", "Expected '}'")
        return BlockStmt(stmts, lbrace.line)

    def parse_statement(self) -> Any:
        tok = self.peek()
        if tok.kind == ";":
            self.advance()
            return ExprStmt(None, tok.line)
        if tok.kind == "{":
            return self.parse_block()
        if tok.kind == "IF":
            return self.parse_if()
        if tok.kind == "WHILE":
            return self.parse_while()
        if tok.kind == "DO":
            return self.parse_do_while()
        if tok.kind == "FOR":
            return self.parse_for()
        if tok.kind == "SWITCH":
            return self.parse_switch()
        if tok.kind == "RETURN":
            self.advance()
            expr = None if self.peek().kind == ";" else self.parse_expr()
            self.expect(";", "Expected ';' after return statement")
            return ReturnStmt(expr, tok.line)
        if tok.kind == "BREAK":
            self.advance()
            self.expect(";", "Expected ';' after break")
            return BreakStmt(tok.line)
        if tok.kind == "CONTINUE":
            self.advance()
            self.expect(";", "Expected ';' after continue")
            return ContinueStmt(tok.line)
        if self.is_type_start():
            ctype = self.parse_type()
            first_name = self.expect("IDENT", "Expected variable name")
            return self.parse_var_decl_rest(ctype, first_name, expect_semi=True)

        expr = self.parse_expr()
        self.expect(";", "Expected ';' at end of statement")
        return ExprStmt(expr, tok.line)

    def parse_var_decl_rest(self, ctype: CType, first_name: Token, expect_semi: bool) -> VarDeclStmt:
        decls: List[Tuple[str, Optional[int], Any]] = []
        name_tok = first_name
        while True:
            arr_len: Optional[int] = None
            is_arr = False
            if self.match("["):
                is_arr = True
                if self.peek().kind != "]":
                    len_tok = self.expect("NUMBER", "Expected constant array length")
                    arr_len = int(len_tok.value)
                self.expect("]", "Expected ']'")
            init_expr = None
            if self.match("="):
                if self.peek().kind == "{":
                    init_expr = self.parse_init_list()
                else:
                    init_expr = self.parse_assignment()
            decls.append((name_tok.lexeme, arr_len if is_arr else -1, init_expr))
            if not self.match(","):
                break
            # handle int *p = &a, *q = &b; or int a, b;
            while self.match("*"):
                pass
            name_tok = self.expect("IDENT", "Expected variable name")
        if expect_semi:
            self.expect(";", "Expected ';' after variable declaration")
        return VarDeclStmt(ctype, decls, first_name.line)

    def parse_init_list(self) -> InitListExpr:
        lbrace = self.expect("{", "Expected '{'")
        items: List[Any] = []
        if self.peek().kind != "}":
            while True:
                if self.peek().kind == "{":
                    items.append(self.parse_init_list())
                else:
                    items.append(self.parse_assignment())
                if not self.match(","):
                    break
                if self.peek().kind == "}":
                    break
        self.expect("}", "Expected '}' in initializer list")
        return InitListExpr(items, lbrace.line)

    def parse_if(self) -> IfStmt:
        tok = self.expect("IF", "Expected 'if'")
        self.expect("(", "Expected '(' after if")
        cond = self.parse_expr()
        self.expect(")", "Expected ')' after if condition")
        then_br = self.parse_statement()
        else_br = self.parse_statement() if self.match("ELSE") else None
        return IfStmt(cond, then_br, else_br, tok.line)

    def parse_while(self) -> WhileStmt:
        tok = self.expect("WHILE", "Expected 'while'")
        self.expect("(", "Expected '(' after while")
        cond = self.parse_expr()
        self.expect(")", "Expected ')' after while condition")
        body = self.parse_statement()
        return WhileStmt(cond, body, is_do_while=False, line=tok.line)

    def parse_do_while(self) -> WhileStmt:
        tok = self.expect("DO", "Expected 'do'")
        body = self.parse_statement()
        self.expect("WHILE", "Expected 'while' after do body")
        self.expect("(", "Expected '('")
        cond = self.parse_expr()
        self.expect(")", "Expected ')'")
        self.expect(";", "Expected ';' after do-while")
        return WhileStmt(cond, body, is_do_while=True, line=tok.line)

    def parse_for(self) -> ForStmt:
        tok = self.expect("FOR", "Expected 'for'")
        self.expect("(", "Expected '(' after for")
        init = None
        if self.peek().kind != ";":
            if self.is_type_start():
                ctype = self.parse_type()
                ntok = self.expect("IDENT", "Expected loop variable name")
                init = self.parse_var_decl_rest(ctype, ntok, expect_semi=False)
            else:
                init = self.parse_expr()
        self.expect(";", "Expected ';' after for-loop initializer")
        cond = None if self.peek().kind == ";" else self.parse_expr()
        self.expect(";", "Expected ';' after for-loop condition")
        step = None if self.peek().kind == ")" else self.parse_expr()
        self.expect(")", "Expected ')' after for clauses")
        body = self.parse_statement()
        return ForStmt(init, cond, step, body, tok.line)

    def parse_switch(self) -> SwitchStmt:
        tok = self.expect("SWITCH", "Expected 'switch'")
        self.expect("(", "Expected '('")
        expr = self.parse_expr()
        self.expect(")", "Expected ')'")
        self.expect("{", "Expected '{'")
        cases: List[Tuple[Optional[Any], List[Any]]] = []
        while self.peek().kind != "}" and self.peek().kind != "EOF":
            if self.match("CASE"):
                cval = self.parse_expr()
                self.expect(":", "Expected ':' after case value")
            elif self.match("DEFAULT"):
                cval = None
                self.expect(":", "Expected ':' after default")
            else:
                raise CSandboxError("Expected 'case' or 'default' inside switch.", self.peek().line)
            stmts = []
            while self.peek().kind not in ("CASE", "DEFAULT", "}", "EOF"):
                stmts.append(self.parse_statement())
            cases.append((cval, stmts))
        self.expect("}", "Expected '}'")
        return SwitchStmt(expr, cases, tok.line)

    def parse_expr(self) -> Any:
        expr = self.parse_assignment()
        while self.match(","):
            right = self.parse_assignment()
            expr = BinaryExpr(",", expr, right, self.peek().line)
        return expr

    def parse_assignment(self) -> Any:
        left = self.parse_ternary()
        op_tok = self.match("=", "+=", "-=", "*=", "/=", "%=")
        if op_tok:
            right = self.parse_assignment()
            return AssignExpr(op_tok.lexeme, left, right, op_tok.line)
        return left

    def parse_ternary(self) -> Any:
        expr = self.parse_or()
        if self.match("?"):
            t = self.parse_expr()
            self.expect(":", "Expected ':' in ternary expression")
            e = self.parse_ternary()
            return TernaryExpr(expr, t, e, self.peek().line)
        return expr

    def parse_or(self) -> Any:
        expr = self.parse_and()
        while self.match("||"):
            expr = BinaryExpr("||", expr, self.parse_and(), self.peek().line)
        return expr

    def parse_and(self) -> Any:
        expr = self.parse_eq()
        while self.match("&&"):
            expr = BinaryExpr("&&", expr, self.parse_eq(), self.peek().line)
        return expr

    def parse_eq(self) -> Any:
        expr = self.parse_rel()
        while True:
            op = self.match("==", "!=")
            if not op:
                break
            expr = BinaryExpr(op.lexeme, expr, self.parse_rel(), op.line)
        return expr

    def parse_rel(self) -> Any:
        expr = self.parse_add()
        while True:
            op = self.match("<", "<=", ">", ">=")
            if not op:
                break
            expr = BinaryExpr(op.lexeme, expr, self.parse_add(), op.line)
        return expr

    def parse_add(self) -> Any:
        expr = self.parse_mul()
        while True:
            op = self.match("+", "-")
            if not op:
                break
            expr = BinaryExpr(op.lexeme, expr, self.parse_mul(), op.line)
        return expr

    def parse_mul(self) -> Any:
        expr = self.parse_unary()
        while True:
            op = self.match("*", "/", "%")
            if not op:
                break
            expr = BinaryExpr(op.lexeme, expr, self.parse_unary(), op.line)
        return expr

    def parse_unary(self) -> Any:
        tok = self.peek()
        if tok.kind == "(" and self.is_type_start(1):
            self.advance()
            ctype = self.parse_type()
            self.expect(")", "Expected ')' after cast type")
            return CastExpr(ctype, self.parse_unary(), tok.line)
        if tok.kind == "SIZEOF":
            self.advance()
            self.expect("(", "Expected '(' after sizeof")
            if self.is_type_start():
                t = self.parse_type()
                self.expect(")", "Expected ')'")
                return SizeofExpr(t, tok.line)
            e = self.parse_expr()
            self.expect(")", "Expected ')'")
            return SizeofExpr(e, tok.line)
        op = self.match("+", "-", "!", "*", "&", "++", "--")
        if op:
            return UnaryExpr(op.lexeme, self.parse_unary(), prefix=True, line=op.line)
        return self.parse_postfix()

    def parse_postfix(self) -> Any:
        expr = self.parse_primary()
        while True:
            if self.match("("):
                args: List[Any] = []
                if self.peek().kind != ")":
                    while True:
                        args.append(self.parse_assignment())
                        if not self.match(","):
                            break
                self.expect(")", "Expected ')' after function arguments")
                if not isinstance(expr, VarExpr):
                    raise CSandboxError("Only named function calls are supported.", self.peek().line)
                expr = CallExpr(expr.name, args, expr.line)
            elif self.match("["):
                idx = self.parse_expr()
                self.expect("]", "Expected ']'")
                expr = IndexExpr(expr, idx, self.peek().line)
            elif self.match("."):
                f = self.expect("IDENT", "Expected struct member name after '.'")
                expr = MemberExpr(expr, f.lexeme, via_arrow=False, line=f.line)
            elif self.match("->"):
                f = self.expect("IDENT", "Expected struct member name after '->'")
                expr = MemberExpr(expr, f.lexeme, via_arrow=True, line=f.line)
            elif self.peek().kind in ("++", "--"):
                op = self.advance()
                expr = UnaryExpr(op.lexeme, expr, prefix=False, line=op.line)
            else:
                break
        return expr

    def parse_primary(self) -> Any:
        tok = self.peek()
        if tok.kind == "NUMBER":
            self.advance()
            return LiteralExpr(tok.value, line=tok.line)
        if tok.kind == "CHAR":
            self.advance()
            return LiteralExpr(tok.value, is_char=True, line=tok.line)
        if tok.kind == "STRING":
            self.advance()
            return LiteralExpr(tok.value, is_string=True, line=tok.line)
        if tok.kind == "IDENT":
            self.advance()
            return VarExpr(tok.lexeme, tok.line)
        if tok.kind == "(":
            self.advance()
            inner = self.parse_expr()
            self.expect(")", "Expected ')'")
            return inner
        raise CSandboxError(f"Unexpected token '{tok.lexeme or 'EOF'}' in expression.", tok.line)


# ---------------- Virtual Memory & Evaluator ----------------

class ReturnSignal(Exception):
    def __init__(self, value: Any):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


@dataclass
class CPointer:
    address: int
    target_type: Optional[CType] = None


@dataclass
class CStructInstance:
    struct_name: str
    field_addrs: Dict[str, int]


@dataclass
class CArrayRef:
    base_addr: int
    length: int
    elem_type: CType


@dataclass
class CValue:
    val: Any
    ctype: CType


class CInterpreter:
    MAX_STEPS = 15000
    MAX_DEPTH = 64
    MAX_OUTPUT = 16384

    def __init__(self, program: ProgramNode):
        self.program = program
        self.memory: Dict[int, CValue] = {}
        self.next_addr = 0x1000
        self.scopes: List[Dict[str, Tuple[int, CType]]] = [{}]  # var_name -> (addr, type)
        self.output: List[str] = []
        self.output_len = 0
        self.steps = 0
        self.depth = 0

    def tick(self, line: int):
        self.steps += 1
        if self.steps > self.MAX_STEPS:
            raise CSandboxError(
                "Execution halted: step limit (15,000) reached. Check for an infinite loop!",
                line,
            )

    def alloc(self, ctype: CType, val: Any) -> int:
        addr = self.next_addr
        self.next_addr += 4
        self.memory[addr] = CValue(val=val, ctype=ctype)
        return addr

    def declare_var(self, name: str, ctype: CType, addr: int, line: int):
        self.scopes[-1][name] = (addr, ctype)

    def lookup_var(self, name: str, line: int) -> Tuple[int, CType]:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        raise CSandboxError(f"Undeclared variable '{name}'.", line)

    def default_value(self, ctype: CType) -> Any:
        if ctype.pointer_depth > 0:
            return CPointer(0, ctype)
        if ctype.base == "float":
            return 0.0
        if ctype.base == "char":
            return "\0"
        if ctype.base == "struct" and ctype.struct_name:
            return self.make_struct_instance(ctype.struct_name, None, 1)
        return 0

    def make_struct_instance(self, struct_name: str, init_list: Optional[InitListExpr], line: int) -> CStructInstance:
        sdef = self.program.structs.get(struct_name)
        if not sdef:
            raise CSandboxError(f"Unknown struct 'struct {struct_name}'.", line)
        field_addrs: Dict[str, int] = {}
        init_items = init_list.items if init_list else []
        for idx, (ftype, fname) in enumerate(sdef.fields):
            if ftype.is_array:
                sz = ftype.array_size or 32
                init_val = self.eval(init_items[idx]) if idx < len(init_items) else None
                base_addr = self.alloc_array(ftype, sz, init_val, line)
                field_addrs[fname] = self.alloc(ftype, CArrayRef(base_addr, sz, ftype))
            else:
                val = self.eval(init_items[idx]) if idx < len(init_items) else self.default_value(ftype)
                val = self.coerce(val, ftype, line)
                field_addrs[fname] = self.alloc(ftype, val)
        return CStructInstance(struct_name, field_addrs)

    def alloc_array(self, elem_type: CType, length: Optional[int], init_val: Any, line: int) -> int:
        elems: List[Any] = []
        if isinstance(init_val, InitListExpr):
            elems = [self.coerce(self.eval(it), elem_type, line) for it in init_val.items]
        elif isinstance(init_val, str) and elem_type.base == "char":
            elems = list(init_val) + ["\0"]
        elif isinstance(init_val, list):
            elems = init_val

        actual_len = length if length is not None else max(1, len(elems))
        base = self.next_addr
        for i in range(actual_len):
            v = elems[i] if i < len(elems) else self.default_value(elem_type)
            self.alloc(CType(elem_type.base, elem_type.pointer_depth, elem_type.struct_name), v)
        return base

    def coerce(self, val: Any, ctype: CType, line: int) -> Any:
        if ctype.pointer_depth > 0 or isinstance(val, (CPointer, CArrayRef, CStructInstance)):
            return val
        if ctype.base == "int":
            if isinstance(val, str) and len(val) == 1:
                return ord(val)
            if isinstance(val, (int, float)):
                return int(val)
            return val
        if ctype.base == "float":
            if isinstance(val, str) and len(val) == 1:
                return float(ord(val))
            if isinstance(val, (int, float)):
                return float(val)
            return val
        if ctype.base == "char":
            if isinstance(val, int):
                return chr(val & 0xFF)
            if isinstance(val, str) and len(val) >= 1:
                return val[0]
            return val
        return val

    def to_num(self, val: Any, line: int) -> Any:
        if isinstance(val, bool):
            return 1 if val else 0
        if isinstance(val, (int, float)):
            return val
        if isinstance(val, str) and len(val) == 1:
            return ord(val)
        if isinstance(val, CPointer):
            return val.address
        raise CSandboxError(f"Expected numeric value, got {type(val).__name__}.", line)

    def is_truthy(self, val: Any) -> bool:
        if isinstance(val, CPointer):
            return val.address != 0
        if isinstance(val, (int, float)):
            return val != 0
        if isinstance(val, str):
            return len(val) > 0 and val != "\0"
        return bool(val)

    def run(self) -> CExecutionResult:
        try:
            for g in self.program.globals:
                self.exec_stmt(g)
            main_fn = self.program.functions.get("main")
            if not main_fn or not main_fn.body:
                raise CSandboxError("Missing int main() function.", 1)
            ret = self.call_function("main", [], main_fn.line)
            raw = "".join(self.output)
            lines = raw.splitlines()
            return CExecutionResult(
                success=True,
                output_lines=lines,
                raw_output=raw,
                steps_executed=self.steps,
                exit_code=int(ret) if isinstance(ret, (int, float)) else 0,
            )
        except CSandboxError as err:
            return CExecutionResult(
                success=False,
                output_lines="".join(self.output).splitlines(),
                raw_output="".join(self.output),
                error_message=f"Line {err.line}: {err.message}",
                error_line=err.line,
                steps_executed=self.steps,
                exit_code=1,
            )

    def exec_stmt(self, stmt: Any):
        if stmt is None:
            return
        self.tick(getattr(stmt, "line", 1))

        if isinstance(stmt, BlockStmt):
            self.scopes.append({})
            try:
                for s in stmt.stmts:
                    self.exec_stmt(s)
            finally:
                self.scopes.pop()
            return

        if isinstance(stmt, VarDeclStmt):
            for name, arr_len, init_expr in stmt.decls:
                if arr_len != -1:
                    # Array variable
                    init_val = init_expr
                    if init_val is not None and not isinstance(init_val, InitListExpr):
                        init_val = self.eval(init_val)
                    sz = None if arr_len is None else arr_len
                    base = self.alloc_array(stmt.ctype, sz, init_val, stmt.line)
                    actual_sz = sz if sz is not None else (
                        len(init_val.items) if isinstance(init_val, InitListExpr)
                        else (len(init_val) + 1 if isinstance(init_val, str) else 1)
                    )
                    arr_type = CType(stmt.ctype.base, stmt.ctype.pointer_depth, stmt.ctype.struct_name, True, actual_sz)
                    holder_addr = self.alloc(arr_type, CArrayRef(base, actual_sz, stmt.ctype))
                    self.declare_var(name, arr_type, holder_addr, stmt.line)
                elif stmt.ctype.base == "struct" and stmt.ctype.pointer_depth == 0:
                    if isinstance(init_expr, InitListExpr):
                        inst = self.make_struct_instance(stmt.ctype.struct_name, init_expr, stmt.line)
                    elif init_expr is not None:
                        inst = self.eval(init_expr)
                    else:
                        inst = self.make_struct_instance(stmt.ctype.struct_name, None, stmt.line)
                    addr = self.alloc(stmt.ctype, inst)
                    self.declare_var(name, stmt.ctype, addr, stmt.line)
                else:
                    val = self.eval(init_expr) if init_expr is not None else self.default_value(stmt.ctype)
                    val = self.coerce(val, stmt.ctype, stmt.line)
                    addr = self.alloc(stmt.ctype, val)
                    self.declare_var(name, stmt.ctype, addr, stmt.line)
            return

        if isinstance(stmt, ExprStmt):
            if stmt.expr is not None:
                self.eval(stmt.expr)
            return

        if isinstance(stmt, IfStmt):
            if self.is_truthy(self.eval(stmt.cond)):
                self.exec_stmt(stmt.then_branch)
            elif stmt.else_branch is not None:
                self.exec_stmt(stmt.else_branch)
            return

        if isinstance(stmt, WhileStmt):
            if stmt.is_do_while:
                while True:
                    self.tick(stmt.line)
                    try:
                        self.exec_stmt(stmt.body)
                    except ContinueSignal:
                        pass
                    except BreakSignal:
                        break
                    if not self.is_truthy(self.eval(stmt.cond)):
                        break
            else:
                while self.is_truthy(self.eval(stmt.cond)):
                    self.tick(stmt.line)
                    try:
                        self.exec_stmt(stmt.body)
                    except ContinueSignal:
                        continue
                    except BreakSignal:
                        break
            return

        if isinstance(stmt, ForStmt):
            self.scopes.append({})
            try:
                if stmt.init is not None:
                    if isinstance(stmt.init, VarDeclStmt):
                        self.exec_stmt(stmt.init)
                    else:
                        self.eval(stmt.init)
                while stmt.cond is None or self.is_truthy(self.eval(stmt.cond)):
                    self.tick(stmt.line)
                    try:
                        self.exec_stmt(stmt.body)
                    except ContinueSignal:
                        pass
                    except BreakSignal:
                        break
                    if stmt.step is not None:
                        self.eval(stmt.step)
            finally:
                self.scopes.pop()
            return

        if isinstance(stmt, SwitchStmt):
            target = self.eval(stmt.expr)
            matched = False
            try:
                for cval, stmts in stmt.cases:
                    if not matched and (cval is None or self.eval(cval) == target):
                        matched = True
                    if matched:
                        for s in stmts:
                            self.exec_stmt(s)
            except BreakSignal:
                pass
            return

        if isinstance(stmt, ReturnStmt):
            val = self.eval(stmt.expr) if stmt.expr is not None else None
            raise ReturnSignal(val)

        if isinstance(stmt, BreakStmt):
            raise BreakSignal()

        if isinstance(stmt, ContinueStmt):
            raise ContinueSignal()

    def resolve_lvalue_addr(self, expr: Any) -> int:
        if isinstance(expr, VarExpr):
            addr, _ = self.lookup_var(expr.name, expr.line)
            return addr
        if isinstance(expr, UnaryExpr) and expr.op == "*":
            ptr = self.eval(expr.operand)
            if not isinstance(ptr, CPointer) or ptr.address == 0:
                raise CSandboxError("Null or invalid pointer dereference.", expr.line)
            return ptr.address
        if isinstance(expr, IndexExpr):
            arr_val = self.eval(expr.array)
            idx = int(self.to_num(self.eval(expr.index), expr.line))
            if isinstance(arr_val, CArrayRef):
                if idx < 0 or idx >= arr_val.length:
                    raise CSandboxError(f"Array index {idx} out of bounds (valid 0..{arr_val.length - 1}).", expr.line)
                return arr_val.base_addr + idx * 4
            if isinstance(arr_val, CPointer):
                addr = arr_val.address + idx * 4
                if addr not in self.memory:
                    raise CSandboxError(f"Pointer index {idx} out of bounds.", expr.line)
                return addr
            raise CSandboxError("Subscripted value is not an array or pointer.", expr.line)
        if isinstance(expr, MemberExpr):
            obj = self.eval(expr.obj)
            if expr.via_arrow:
                if not isinstance(obj, CPointer) or obj.address not in self.memory:
                    raise CSandboxError("Invalid struct pointer dereference (->).", expr.line)
                obj = self.memory[obj.address].val
            if not isinstance(obj, CStructInstance):
                raise CSandboxError("Member access on non-struct value.", expr.line)
            if expr.field not in obj.field_addrs:
                raise CSandboxError(f"Struct '{obj.struct_name}' has no member '{expr.field}'.", expr.line)
            return obj.field_addrs[expr.field]
        raise CSandboxError("Expression is not assignable (invalid lvalue).", getattr(expr, "line", 1))

    def read_char_array_string(self, arr: CArrayRef) -> str:
        chars = []
        for i in range(arr.length):
            cell = self.memory.get(arr.base_addr + i * 4)
            if not cell:
                break
            ch = cell.val
            if ch == "\0" or ch == 0:
                break
            chars.append(str(ch))
        return "".join(chars)

    def eval(self, expr: Any) -> Any:
        if expr is None:
            return None
        line = getattr(expr, "line", 1)
        self.tick(line)

        if isinstance(expr, LiteralExpr):
            return expr.value

        if isinstance(expr, VarExpr):
            addr, _ = self.lookup_var(expr.name, line)
            return self.memory[addr].val

        if isinstance(expr, IndexExpr):
            arr_val = self.eval(expr.array)
            idx = int(self.to_num(self.eval(expr.index), line))
            if isinstance(arr_val, str):
                if idx < 0 or idx >= len(arr_val):
                    raise CSandboxError(f"String index {idx} out of bounds.", line)
                return arr_val[idx]
            addr = self.resolve_lvalue_addr(expr)
            return self.memory[addr].val

        if isinstance(expr, MemberExpr):
            addr = self.resolve_lvalue_addr(expr)
            return self.memory[addr].val

        if isinstance(expr, UnaryExpr):
            if expr.op == "&":
                addr = self.resolve_lvalue_addr(expr.operand)
                cell = self.memory[addr]
                if isinstance(cell.val, CArrayRef):
                    return CPointer(cell.val.base_addr, cell.val.elem_type)
                return CPointer(addr, cell.ctype)
            if expr.op == "*":
                ptr = self.eval(expr.operand)
                if not isinstance(ptr, CPointer) or ptr.address not in self.memory:
                    raise CSandboxError("Cannot dereference invalid or NULL pointer.", line)
                return self.memory[ptr.address].val
            if expr.op in ("++", "--"):
                addr = self.resolve_lvalue_addr(expr.operand)
                cell = self.memory[addr]
                old_val = self.to_num(cell.val, line)
                delta = 1 if expr.op == "++" else -1
                new_val = self.coerce(old_val + delta, cell.ctype, line)
                cell.val = new_val
                return new_val if expr.prefix else old_val
            val = self.eval(expr.operand)
            if expr.op == "!":
                return 0 if self.is_truthy(val) else 1
            num = self.to_num(val, line)
            return -num if expr.op == "-" else +num

        if isinstance(expr, AssignExpr):
            addr = self.resolve_lvalue_addr(expr.target)
            cell = self.memory[addr]
            rhs = self.eval(expr.value)
            if expr.op == "=":
                new_val = self.coerce(rhs, cell.ctype, line)
            else:
                lhs_n = self.to_num(cell.val, line)
                rhs_n = self.to_num(rhs, line)
                if expr.op == "+=":
                    res = lhs_n + rhs_n
                elif expr.op == "-=":
                    res = lhs_n - rhs_n
                elif expr.op == "*=":
                    res = lhs_n * rhs_n
                elif expr.op == "/=":
                    if rhs_n == 0:
                        raise CSandboxError("Division by zero.", line)
                    res = int(lhs_n / rhs_n) if isinstance(lhs_n, int) and isinstance(rhs_n, int) else lhs_n / rhs_n
                else:  # %=
                    if rhs_n == 0:
                        raise CSandboxError("Modulo by zero.", line)
                    res = int(lhs_n) % int(rhs_n)
                new_val = self.coerce(res, cell.ctype, line)
            cell.val = new_val
            return new_val

        if isinstance(expr, BinaryExpr):
            if expr.op == ",":
                self.eval(expr.left)
                return self.eval(expr.right)
            if expr.op == "&&":
                return 1 if (self.is_truthy(self.eval(expr.left)) and self.is_truthy(self.eval(expr.right))) else 0
            if expr.op == "||":
                return 1 if (self.is_truthy(self.eval(expr.left)) or self.is_truthy(self.eval(expr.right))) else 0

            lval = self.eval(expr.left)
            rval = self.eval(expr.right)

            # Pointer arithmetic: ptr + int
            if isinstance(lval, CPointer) and expr.op in ("+", "-"):
                offset = int(self.to_num(rval, line)) * 4
                return CPointer(lval.address + (offset if expr.op == "+" else -offset), lval.target_type)
            if isinstance(lval, CArrayRef) and expr.op == "+":
                offset = int(self.to_num(rval, line)) * 4
                return CPointer(lval.base_addr + offset, lval.elem_type)

            ln = self.to_num(lval, line)
            rn = self.to_num(rval, line)
            if expr.op == "+":
                return ln + rn
            if expr.op == "-":
                return ln - rn
            if expr.op == "*":
                return ln * rn
            if expr.op == "/":
                if rn == 0:
                    raise CSandboxError("Division by zero.", line)
                return int(ln / rn) if isinstance(ln, int) and isinstance(rn, int) else ln / rn
            if expr.op == "%":
                if rn == 0:
                    raise CSandboxError("Modulo by zero.", line)
                return int(ln) % int(rn)
            if expr.op == "==":
                return 1 if ln == rn else 0
            if expr.op == "!=":
                return 1 if ln != rn else 0
            if expr.op == "<":
                return 1 if ln < rn else 0
            if expr.op == "<=":
                return 1 if ln <= rn else 0
            if expr.op == ">":
                return 1 if ln > rn else 0
            if expr.op == ">=":
                return 1 if ln >= rn else 0

        if isinstance(expr, TernaryExpr):
            return self.eval(expr.then_expr) if self.is_truthy(self.eval(expr.cond)) else self.eval(expr.else_expr)

        if isinstance(expr, CastExpr):
            return self.coerce(self.eval(expr.expr), expr.ctype, line)

        if isinstance(expr, SizeofExpr):
            if isinstance(expr.target, CType):
                return 4
            val = self.eval(expr.target)
            if isinstance(val, CArrayRef):
                return val.length * 4
            return 4

        if isinstance(expr, CallExpr):
            args = [self.eval(a) for a in expr.args]
            return self.call_function(expr.name, args, line)

        raise CSandboxError("Unsupported expression node.", line)

    def emit_output(self, text: str, line: int):
        if self.output_len + len(text) > self.MAX_OUTPUT:
            raise CSandboxError("Output size limit exceeded (16KB).", line)
        self.output.append(text)
        self.output_len += len(text)

    def format_printf(self, fmt: str, args: List[Any], line: int) -> str:
        out: List[str] = []
        i = 0
        arg_idx = 0
        n = len(fmt)
        while i < n:
            if fmt[i] == "%":
                if i + 1 < n and fmt[i + 1] == "%":
                    out.append("%")
                    i += 2
                    continue
                m = re.match(r"%[-+0 #]*(\d+)?(\.\d+)?(l|ll)?([diufFeEgGcspx])", fmt[i:])
                if not m:
                    raise CSandboxError("Invalid printf format specifier.", line)
                spec = m.group(4)
                prec = m.group(2)
                if arg_idx >= len(args):
                    raise CSandboxError("Too few arguments passed to printf().", line)
                val = args[arg_idx]
                arg_idx += 1
                if spec in ("d", "i"):
                    out.append(str(int(self.to_num(val, line))))
                elif spec == "u":
                    out.append(str(abs(int(self.to_num(val, line)))))
                elif spec in ("f", "F", "lf"):
                    num = float(self.to_num(val, line))
                    digits = int(prec[1:]) if prec else 6
                    out.append(f"{num:.{digits}f}")
                elif spec == "c":
                    if isinstance(val, int):
                        out.append(chr(val & 0xFF))
                    else:
                        out.append(str(val)[0] if str(val) else "\0")
                elif spec == "s":
                    if isinstance(val, CArrayRef):
                        out.append(self.read_char_array_string(val))
                    else:
                        out.append(str(val))
                elif spec in ("p", "x"):
                    addr = val.address if isinstance(val, CPointer) else int(self.to_num(val, line))
                    out.append(hex(addr))
                i += len(m.group(0))
            else:
                out.append(fmt[i])
                i += 1
        return "".join(out)

    def call_function(self, name: str, args: List[Any], line: int) -> Any:
        # Standard library built-ins
        if name == "printf":
            if not args or not isinstance(args[0], str):
                raise CSandboxError("printf() expects a format string as its first argument.", line)
            text = self.format_printf(args[0], args[1:], line)
            self.emit_output(text, line)
            return len(text)
        if name == "puts":
            s = self.read_char_array_string(args[0]) if isinstance(args[0], CArrayRef) else str(args[0])
            self.emit_output(s + "\n", line)
            return 0
        if name == "putchar":
            ch = chr(int(args[0]) & 0xFF) if isinstance(args[0], int) else str(args[0])[0]
            self.emit_output(ch, line)
            return ord(ch)
        if name == "strlen":
            s = self.read_char_array_string(args[0]) if isinstance(args[0], CArrayRef) else str(args[0])
            return len(s)
        if name == "abs":
            return abs(int(self.to_num(args[0], line)))
        if name == "sqrt":
            return math.sqrt(float(self.to_num(args[0], line)))
        if name == "pow":
            return math.pow(float(self.to_num(args[0], line)), float(self.to_num(args[1], line)))

        fn = self.program.functions.get(name)
        if not fn or not fn.body:
            raise CSandboxError(f"Undefined function '{name}()'.", line)
        if len(args) != len(fn.params):
            raise CSandboxError(
                f"Function '{name}' expects {len(fn.params)} argument(s), got {len(args)}.",
                line,
            )

        self.depth += 1
        if self.depth > self.MAX_DEPTH:
            self.depth -= 1
            raise CSandboxError("Maximum call stack depth (64) exceeded.", line)

        self.scopes.append({})
        try:
            for p, a in zip(fn.params, args):
                if p.ctype.is_array and isinstance(a, CArrayRef):
                    addr = self.alloc(p.ctype, a)
                    self.declare_var(p.name, p.ctype, addr, fn.line)
                else:
                    coerced = self.coerce(a, p.ctype, fn.line)
                    addr = self.alloc(p.ctype, coerced)
                    self.declare_var(p.name, p.ctype, addr, fn.line)
            try:
                self.exec_stmt(fn.body)
                return 0 if fn.return_type.base != "void" else None
            except ReturnSignal as ret:
                return ret.value
        finally:
            self.scopes.pop()
            self.depth -= 1


def execute_c_code(source: str) -> CExecutionResult:
    if not source or not source.strip():
        return CExecutionResult(
            success=False,
            output_lines=[],
            error_message="Line 1: Code editor is empty. Write a C program with int main().",
            error_line=1,
        )
    try:
        cleaned, defines = preprocess_and_check(source)
        tokens = tokenize(cleaned, defines)
        program = Parser(tokens).parse_program()
        return CInterpreter(program).run()
    except CSandboxError as err:
        return CExecutionResult(
            success=False,
            output_lines=[],
            error_message=f"Line {err.line}: {err.message}",
            error_line=err.line,
            exit_code=1,
        )
    except Exception as exc:
        return CExecutionResult(
            success=False,
            output_lines=[],
            error_message=f"Syntax/Compile Error: {exc}",
            error_line=1,
            exit_code=1,
        )
