# python


from dataclasses import dataclass
from typing import Optional

from core.graphql.utils.charclass import is_name_start, is_name_continue


@dataclass(slots=True)
class Token:
    kind: str  # e.g. "NAME", "INT", "STRING", "{", "}" ...
    value: Optional[str]
    start: int  # source offset (0-based)
    end: int  # exclusive
    line: int  # 1-based
    column: int  # 1-based (visual column)


class GraphQLSyntaxError(SyntaxError):
    def __init__(self, message: str, line: int, column: int) -> None:
        super().__init__(f"{message} (line {line}, column {column})")
        self.line = line
        self.column = column


def _classify_keyword(name: str) -> str:
    """将标识符分类为关键字类型或普通NAME。"""
    # GraphQL 基础标量类型
    scalar_types = {"String", "Int", "Float", "Boolean", "ID"}

    # GraphQL 关键字
    keywords = {
        "query",
        "mutation",
        "subscription",
        "fragment",
        "on",
        "type",
        "interface",
        "union",
        "enum",
        "input",
        "schema",
        "extend",
        "directive",
        "implements",
        "scalar",
    }

    # 布尔字面量
    if name in ("true", "false"):
        return "BOOLEAN"

    # null 字面量
    if name == "null":
        return "NULL"

    # 标量类型
    if name in scalar_types:
        return "SCALAR_TYPE"

    # 关键字
    if name in keywords:
        return name.upper()  # "query" -> "QUERY"

    # 普通标识符
    return "NAME"


class Lexer:
    def __init__(self, src: str) -> None:
        """保存源码、初始化游标、line/column 计数器。"""
        self.src = src
        self.length = len(src)
        self.i = 0
        self.line = 1
        self.col = 1
        self._lookahead: Optional[Token] = None

    def peek(self) -> Token:
        """返回下一个 Token 但不前进；需缓存一个 lookahead。"""
        if self._lookahead is None:
            self._lookahead = self._scan_next()
        return self._lookahead

    def next_token(self) -> Token:
        """返回并消费下一个 Token。到结尾返回 kind="EOF"。"""
        if self._lookahead is not None:
            tok = self._lookahead
            self._lookahead = None
            return tok
        return self._scan_next()

    # —— 内部工具（建议以 _ 开头） ——
    def _scan_next(self) -> Token:
        self._skip_ignored()
        if self.i >= self.length:
            return self._make_token("EOF", None, self.i, self.i)

        ch = self.src[self.i]

        # Spread or punctuator
        if ch == ".":
            if self._match("..."):
                start = self._snapshot_pos()
                self._advance_n(3)
                return self._make_token("...", None, start[0], self.i)
            # 单个 '.' 非法
            raise self._syntax_error("Unexpected '.'; did you mean '...'?")

        # Name
        if is_name_start(ch) or ch == "_":
            return self._read_name()

        # Number
        if ch == "-" or ch.isdigit():
            return self._read_number()

        # String / Block String
        if ch == '"':
            if self._match('"""'):
                return self._read_block_string()
            return self._read_string()

        # Punctuator
        punctuators = set(
            "!$():=@[]{}|,&"
        )  # 逗号会在忽略阶段跳过，这里保留以防将来需要
        if ch in punctuators:
            start = self._snapshot_pos()
            self._advance()
            return self._make_token(ch, None, start[0], self.i)

        # 其他
        raise self._syntax_error(f"Unexpected character: {repr(ch)}")

    def _skip_ignored(self) -> None:
        """跳过空白、逗号、BOM、注释（# ... ）。更新行列信息。"""
        while self.i < self.length:
            ch = self.src[self.i]

            # BOM
            if ch == "\ufeff":
                self._advance()
                continue

            # Whitespace
            if ch in (" ", "\t", "\f", "\v"):
                self._advance()
                continue

            # Newlines: handle \r\n, \n, \r
            if ch == "\n":
                self._advance_newline("\n")
                continue
            if ch == "\r":
                # \r\n or \r
                if self._peek_char() == "\n":
                    self._advance()  # \r
                    self._advance_newline("\n")  # consume \n as newline
                else:
                    self._advance_newline("\r")
                continue

            # Comma is ignored in GraphQL
            if ch == ",":
                self._advance()
                continue

            # Comment: # until end of line
            if ch == "#":
                self._advance()
                while self.i < self.length:
                    c = self.src[self.i]
                    if c == "\n":
                        self._advance_newline("\n")
                        break
                    if c == "\r":
                        if self._peek_char() == "\n":
                            self._advance()
                            self._advance_newline("\n")
                        else:
                            self._advance_newline("\r")
                        break
                    self._advance()
                continue

            break

    def _read_name(self) -> Token:
        """读取 NAME：/[_A-Za-z][_0-9A-Za-z]*/。识别关键字并分类为对应类型。"""
        start_off, _, _ = self._snapshot_pos()
        # First char already ensured
        self._advance()
        while self.i < self.length and is_name_continue(self.src[self.i]):
            self._advance()
        value = self.src[start_off: self.i]

        # GraphQL 关键字识别
        kind = _classify_keyword(value)
        return self._make_token(kind, value, start_off, self.i)

    def _read_number(self) -> Token:
        """读取 INT 或 FLOAT（含可选负号、指数）。按 GraphQL 数字规则报错前导零等。"""
        start_off, _, _ = self._snapshot_pos()

        # Optional leading minus
        if self._current_char() == "-":
            self._advance()
            if self.i >= self.length or not self._current_char().isdigit():
                raise self._syntax_error("Invalid number, expected digit after '-'")

        # Integer part
        if self._current_char() == "0":
            self._advance()
            # Leading zero not allowed if followed by digit
            if self.i < self.length and self._current_char().isdigit():
                raise self._syntax_error("Invalid number, unexpected digit after 0")
        else:
            if not self._current_char().isdigit():
                raise self._syntax_error("Invalid number, expected digit")
            while self.i < self.length and self._current_char().isdigit():
                self._advance()

        kind = "INT"

        # Fractional part
        if self.i < self.length and self._current_char() == ".":
            # Must have at least one digit after '.'
            if self._peek_char() is None or not self._peek_char().isdigit():
                raise self._syntax_error("Invalid number, expected digit after '.'")
            kind = "FLOAT"
            self._advance()  # consume '.'
            while self.i < self.length and self._current_char().isdigit():
                self._advance()

        # Exponent part
        if self.i < self.length and self._current_char() in ("e", "E"):
            kind = "FLOAT"
            self._advance()
            if self.i < self.length and self._current_char() in ("+", "-"):
                self._advance()
            if self.i >= self.length or not self._current_char().isdigit():
                raise self._syntax_error("Invalid number, expected digit in exponent")
            while self.i < self.length and self._current_char().isdigit():
                self._advance()

        value = self.src[start_off: self.i]
        return self._make_token(kind, value, start_off, self.i)

    def _read_string(self) -> Token:
        """读取双引号字符串，处理转义与 \\uXXXX；遇到非法转义抛语法错。"""
        start_off, _, _ = self._snapshot_pos()
        assert self._current_char() == '"'
        self._advance()  # consume opening "

        chars: list[str] = []
        while self.i < self.length:
            ch = self._current_char()
            if ch == '"':
                self._advance()
                value = "".join(chars)
                return self._make_token("STRING", value, start_off, self.i)
            if ch in ("\n", "\r"):
                raise self._syntax_error("Unterminated string")
            if ch == "\\":
                self._advance()
                if self.i >= self.length:
                    raise self._syntax_error("Unterminated string escape")
                esc = self._current_char()
                self._advance()
                if esc == '"':
                    chars.append('"')
                elif esc == "\\":
                    chars.append("\\")
                elif esc == "/":
                    chars.append("/")
                elif esc == "b":
                    chars.append("\b")
                elif esc == "f":
                    chars.append("\f")
                elif esc == "n":
                    chars.append("\n")
                elif esc == "r":
                    chars.append("\r")
                elif esc == "t":
                    chars.append("\t")
                elif esc == "u":
                    # \uXXXX
                    hex_digits = self._read_hex4()
                    chars.append(chr(int(hex_digits, 16)))
                else:
                    raise self._syntax_error(f"Invalid string escape: \\{esc}")
            else:
                chars.append(ch)
                self._advance()

        raise self._syntax_error("Unterminated string")

    def _read_block_string(self) -> Token:
        """读取 \"\"\" 块字符串，执行公共缩进剥离和首末空行规范化。"""
        start_off, _, _ = self._snapshot_pos()
        assert self._match('"""')
        self._advance_n(3)

        buf: list[str] = []
        while self.i < self.length:
            # End """ (not escaped)
            if self._match('"""'):
                self._advance_n(3)
                raw = "".join(buf)
                normalized = self._normalize_block_string(raw)
                return self._make_token("BLOCK_STRING", normalized, start_off, self.i)
            ch = self._current_char()
            # GraphQL 允许在块字符串中出现 \"\"\" 通过反斜线转义
            if ch == "\\" and self._peek_n(3) == '"""':
                # keep as """ (without backslash)
                self._advance()  # consume backslash
                buf.append('"""')
                self._advance_n(3)
                continue
            buf.append(ch)
            if ch == "\n":
                self._advance_newline("\n")
            elif ch == "\r":
                if self._peek_char() == "\n":
                    self._advance()
                    self._advance_newline("\n")
                    buf.append(
                        ""
                    )  # we already appended '\r', but normalize to '\r\n' -> '\n'
                else:
                    self._advance_newline("\r")
            else:
                self._advance()

        raise self._syntax_error("Unterminated block string")

    def _normalize_block_string(self, raw: str) -> str:
        # Normalize line endings to '\n'
        raw = raw.replace("\r\n", "\n").replace("\r", "\n")

        lines = raw.split("\n")

        # Trim leading and trailing blank lines
        if lines and lines[0].strip() == "":
            lines = lines[1:]
        if lines and lines[-1].strip() == "":
            lines = lines[:-1]

        # Compute common indentation (exclude blank lines)
        def leading_spaces(s: str) -> int:
            i = 0
            while i < len(s) and s[i] == " ":
                i += 1
            return i

        common = None
        for ln in lines:
            if ln.strip() == "":
                continue
            sp = leading_spaces(ln)
            common = sp if common is None else min(common, sp)
        if common is None:
            common = 0

        # Dedent
        if common > 0:
            lines = [ln[common:] if ln.startswith(" " * common) else ln for ln in lines]

        return "\n".join(lines)

    def _read_punctuator_or_spread(self) -> Token:
        """识别 '...' 为独立 token，否则识别单字符标点。"""
        # 已在 _scan_next 中合并处理，此处保留接口占位以便将来拆分
        return self._scan_next()

    def _make_token(
            self, kind: str, value: Optional[str], start: int, end: int
    ) -> Token:
        """构造 Token，填充 line/column（使用当前行列起始快照）。"""
        # 我们在调用前用 _snapshot_pos() 记录了起始位置与行列
        # 但为简化，我们在此重新计算起始的行列：调用点需传入 snapshot 的 start
        # 这里假设调用点紧跟 snapshot 后进行消费，因此当前 self.line/self.col 是结束位置。
        # 为保证准确，在 snapshot 时我们已记录 line/col，但为了接口简洁，这里通过闭包保存。
        # 实际上，我们在 snapshot 时返回 (off, line, col)，因此这里需要那个行列。
        # 为保持接口简单，调用方应在 snapshot 后立刻调用本方法，不在扫描中间跨行多步前创建其他 snapshot。
        # 为避免误差，这里我们重新扫描行列：在本实现中，我们把 snapshot 的行列存到一个属性上。
        # 简化处理：我们在 _snapshot_pos 返回 (off, line, col)，并临时存入 _snap_line/_snap_col。
        line = self._snap_line
        col = self._snap_col
        return Token(
            kind=kind, value=value, start=start, end=end, line=line, column=col
        )

    def _syntax_error(self, msg: str) -> GraphQLSyntaxError:
        """构造带位置信息的语法错误对象。"""
        return GraphQLSyntaxError(msg, self.line, self.col)

    # —— 游标与位置工具 ——
    def _current_char(self) -> str:
        return self.src[self.i]

    def _peek_char(self) -> Optional[str]:
        if self.i + 1 < self.length:
            return self.src[self.i + 1]
        return None

    def _peek_n(self, n: int) -> str:
        end = self.i + n
        return (
            self.src[self.i: end]
            if end <= self.length
            else self.src[self.i: self.length]
        )

    def _match(self, s: str) -> bool:
        end = self.i + len(s)
        return self.src[self.i: end] == s

    def _advance(self) -> None:
        ch = self.src[self.i]
        self.i += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1

    def _advance_n(self, n: int) -> None:
        for _ in range(n):
            self._advance()

    def _advance_newline(self, nl: str) -> None:
        # Consume newline as a single logical line break
        # Assuming current char is the newline char already
        self.i += 1
        self.line += 1
        self.col = 1

    def _snapshot_pos(self) -> tuple[int, int, int]:
        self._snap_line = self.line
        self._snap_col = self.col
        return self.i, self.line, self.col

    def _read_hex4(self) -> str:
        if self.i + 4 > self.length:
            raise self._syntax_error("Invalid Unicode escape, expected 4 hex digits")
        hex_digits = self.src[self.i: self.i + 4]
        for c in hex_digits:
            if not ("0" <= c <= "9" or "a" <= c.lower() <= "f"):
                raise self._syntax_error("Invalid Unicode escape, expected hex digit")
        self._advance_n(4)
        return hex_digits
