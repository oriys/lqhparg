# python


from core.graphql.ast.nodes import (
    DocumentNode,
    OperationDefinitionNode,
    SelectionSetNode,
    FieldNode,
    ArgumentNode,
    Name,
    Location,
    ValueNode,
    IntValueNode,
    FloatValueNode,
    StringValueNode,
    BooleanValueNode,
    NullValueNode,
    EnumValueNode,
    ListValueNode,
    ObjectValueNode,
    ObjectFieldNode,
    DirectiveNode,
    VariableNode,
    TypeNode,
    NamedTypeNode,
    ListTypeNode,
    NonNullTypeNode,
    FragmentDefinitionNode,
    FragmentSpreadNode,
    InlineFragmentNode,
)
from core.graphql.ast.nodes import VariableDefinitionNode
from core.graphql.lexer import Lexer, Token, GraphQLSyntaxError


def _tok_loc(tok: Token) -> Location:
    return Location(start=tok.start, end=tok.end, line=tok.line, column=tok.column)


def _make_loc(start_tok: Token, end_tok: Token) -> Location:
    return Location(
        start=start_tok.start,
        end=end_tok.end,
        line=start_tok.line,
        column=start_tok.column,
    )


class Parser:
    def __init__(self, src: str) -> None:
        self.lx = Lexer(src)

    # Document -> Definition* EOF
    def parse_document(self) -> DocumentNode:
        start_tok = self.lx.peek()
        defs: list = []
        while not self.peek_kind("EOF"):
            defs.append(self.parse_definition())
        end_tok = self.expect("EOF")
        loc = _make_loc(start_tok, end_tok)
        return DocumentNode(definitions=defs, loc=loc)

    # Definition -> OperationDefinition | FragmentDefinition
    def parse_definition(self) -> object:
        tok = self.lx.peek()
        if (tok.kind == "NAME" and tok.value == "fragment") or tok.kind == "FRAGMENT":
            return self.parse_fragment_definition()
        return self.parse_operation_definition()

    # OperationDefinition ->
    #   SelectionSet |
    #   OperationType Name? VariableDefinitions? Directives? SelectionSet
    def parse_operation_definition(self) -> OperationDefinitionNode:
        start_tok = self.lx.peek()
        # Anonymous query starting with '{'
        if self.peek_kind("{"):
            selection_set = self.parse_selection_set()
            end_tok = self._last_token(selection_set)
            return OperationDefinitionNode(
                operation="query",
                name=None,
                variable_definitions=[],
                directives=[],
                selection_set=selection_set,
                loc=_make_loc(start_tok, end_tok),
            )

        # Explicit operation
        op_token = self.expect_name()
        op = op_token.value
        if op not in ("query", "mutation", "subscription"):
            raise GraphQLSyntaxError(
                f"Unexpected operation type: {op}", op_token.line, op_token.column
            )

        name: Name | None = None
        if self.peek_kind("NAME"):
            nm_tok = self.expect_name()
            name = Name(nm_tok.value, loc=_tok_loc(nm_tok))

        # VariableDefinitions?
        var_defs: list[VariableDefinitionNode] = []
        if self.peek_kind("("):
            var_defs = self.parse_variable_definitions()

        # Directives?
        directives = self.parse_directives()

        selection_set = self.parse_selection_set()
        end_tok = self._last_token(selection_set)
        return OperationDefinitionNode(
            operation=op,
            name=name,
            variable_definitions=var_defs,
            directives=directives,
            selection_set=selection_set,
            loc=_make_loc(start_tok, end_tok),
        )

    # '{' Selection+ '}'
    def parse_selection_set(self) -> SelectionSetNode:
        start = self.expect("{")
        selections: list = [self.parse_selection()]
        while not self.peek_kind("}"):
            selections.append(self.parse_selection())
        end = self.expect("}")
        return SelectionSetNode(selections=selections, loc=_make_loc(start, end))

    # Selection -> Field | FragmentSpread | InlineFragment
    def parse_selection(self) -> object:
        if self.peek_kind("..."):
            # Lookahead after '...'
            spread = self.expect("...")
            if self.peek_kind("ON") or (self.peek_kind("NAME") and self.lx.peek().value == "on"):
                # InlineFragment with type condition
                return self.parse_inline_fragment(spread)
            if self.peek_kind("NAME"):
                # FragmentSpread
                return self.parse_fragment_spread(spread)
            # InlineFragment without type condition (only directives + selection set)
            return self.parse_inline_fragment(spread)
        return self.parse_field()

    # fragment Name on TypeCondition Directives? SelectionSet
    def parse_fragment_definition(self) -> FragmentDefinitionNode:
        start = self.expect_name()  # 'fragment'
        frag_name_tok = self.expect_name()
        on_tok = self.expect_name()
        if on_tok.value != "on":
            raise GraphQLSyntaxError(
                f"Expected 'on' in fragment definition, found {on_tok.value}",
                on_tok.line,
                on_tok.column,
            )
        type_name_tok = self.expect_name()
        type_condition = NamedTypeNode(
            name=Name(type_name_tok.value, loc=_tok_loc(type_name_tok)),
            loc=_tok_loc(type_name_tok),
        )
        directives = self.parse_directives()
        selection_set = self.parse_selection_set()
        end_tok = self._last_token(selection_set)
        return FragmentDefinitionNode(
            name=Name(frag_name_tok.value, loc=_tok_loc(frag_name_tok)),
            type_condition=type_condition,
            directives=directives,
            selection_set=selection_set,
            loc=_make_loc(start, end_tok),
        )

    # '...' Name Directives?
    def parse_fragment_spread(self, spread_tok: Token) -> FragmentSpreadNode:
        name_tok = self.expect_name()
        directives = self.parse_directives()
        return FragmentSpreadNode(
            name=Name(name_tok.value, loc=_tok_loc(name_tok)),
            directives=directives,
            loc=_tok_loc(spread_tok),
        )

    # '...' ('on' NamedType)? Directives? SelectionSet
    def parse_inline_fragment(self, spread_tok: Token) -> InlineFragmentNode:
        type_condition = None
        if self.peek_kind("ON") or (self.peek_kind("NAME") and self.lx.peek().value == "on"):
            self.expect_name()  # consume 'on' (accepts ON token as well)
            type_name_tok = self.expect_name()
            type_condition = NamedTypeNode(
                name=Name(type_name_tok.value, loc=_tok_loc(type_name_tok)),
                loc=_tok_loc(type_name_tok),
            )
        directives = self.parse_directives()
        selection_set = self.parse_selection_set()
        end_tok = self._last_token(selection_set)
        return InlineFragmentNode(
            type_condition=type_condition,
            directives=directives,
            selection_set=selection_set,
            loc=_make_loc(spread_tok, end_tok),
        )

    # Field -> Alias? Name Arguments? SelectionSet?; Alias -> Name ':'
    def parse_field(self) -> FieldNode:
        start_tok = self.lx.peek()
        name_tok = self.expect_name()

        alias: Name | None = None
        field_name_tok = name_tok

        # Alias?
        if self.peek_kind(":"):
            self.expect(":")
            alias = Name(name_tok.value, loc=_tok_loc(name_tok))
            field_name_tok = self.expect_name()

        name = Name(field_name_tok.value, loc=_tok_loc(field_name_tok))

        # Arguments?
        arguments = self.parse_arguments()

        # Directives?
        directives = self.parse_directives()

        # SelectionSet?
        selection_set = None
        if self.peek_kind("{"):
            selection_set = self.parse_selection_set()

        end_tok = field_name_tok
        if arguments:
            # 尝试用最后一个参数的 loc 终结
            end_tok = field_name_tok  # 简化：用字段名 token
        if selection_set:
            end_tok = self._last_token(selection_set)

        return FieldNode(
            name=name,
            alias=alias,
            arguments=arguments,
            directives=directives,
            selection_set=selection_set,
            loc=_make_loc(start_tok, end_tok),
        )

    # Arguments -> '(' Argument+ ')' | ε
    def parse_arguments(self) -> list[ArgumentNode]:
        args: list[ArgumentNode] = []
        if not self.peek_kind("("):
            return args
        self.expect("(")
        args.append(self.parse_argument())
        while not self.peek_kind(")"):
            args.append(self.parse_argument())
        self.expect(")")
        return args

    # Argument -> Name ':' Value
    def parse_argument(self) -> ArgumentNode:
        name_tok = self.expect_name()
        self.expect(":")
        value = self.parse_value()
        return ArgumentNode(
            name=Name(name_tok.value, loc=_tok_loc(name_tok)), value=value
        )

    # Directives -> Directive+ | ε
    # Directive -> '@' Name Arguments?
    def parse_directives(self) -> list[DirectiveNode]:
        directives: list[DirectiveNode] = []
        while self.peek_kind("@"):
            directives.append(self.parse_directive())
        return directives

    def parse_directive(self) -> DirectiveNode:
        start = self.expect("@")
        name_tok = self.expect_name()
        args = self.parse_arguments()
        return DirectiveNode(
            name=Name(name_tok.value, loc=_tok_loc(name_tok)),
            arguments=args,
            loc=_tok_loc(start),
        )

    # VariableDefinitions -> '(' VariableDefinition+ ')'
    # VariableDefinition -> '$' Name ':' Type DefaultValue?
    # DefaultValue -> '=' Value
    def parse_variable_definitions(self) -> list[VariableDefinitionNode]:
        self.expect("(")
        defs: list[VariableDefinitionNode] = [self.parse_variable_definition()]
        while not self.peek_kind(")"):
            defs.append(self.parse_variable_definition())
        self.expect(")")
        # defs 的 loc 单独在各自节点上，这里不额外包装
        return defs

    def parse_variable_definition(self) -> VariableDefinitionNode | None:
        dollar = self.expect("$")
        name_tok = self.expect_name()
        var_node = VariableNode(
            name=Name(name_tok.value, loc=_tok_loc(name_tok)), loc=_tok_loc(dollar)
        )
        self.expect(":")
        typ = self.parse_type()
        default_value = None
        if self.peek_kind("="):
            self.expect("=")
            default_value = self.parse_value()
        # 以类型（或默认值末尾）作为 end
        if (
            isinstance(typ, NonNullTypeNode)
            or isinstance(typ, ListTypeNode)
            or isinstance(typ, NamedTypeNode)
        ):
            return VariableDefinitionNode(
                variable=var_node,
                type=typ,
                default_value=default_value,
                loc=_tok_loc(name_tok),
            )
        return None

    # Type -> NamedType | ListType | NonNullType
    # NamedType -> Name
    # ListType -> '[' Type ']'
    # NonNullType -> (NamedType | ListType) '!'
    def parse_type(self) -> TypeNode:
        if self.peek_kind("["):
            lbr = self.expect("[")
            inner = self.parse_type()
            rbr = self.expect("]")
            node: TypeNode = ListTypeNode(type=inner, loc=_make_loc(lbr, rbr))
            if self.peek_kind("!"):
                bang = self.expect("!")
                node = NonNullTypeNode(type=node, loc=_make_loc(lbr, bang))
            return node
        # NamedType
        name_tok = self.expect_name()
        named = NamedTypeNode(
            name=Name(name_tok.value, loc=_tok_loc(name_tok)), loc=_tok_loc(name_tok)
        )
        if self.peek_kind("!"):
            bang = self.expect("!")
            return NonNullTypeNode(type=named, loc=_make_loc(name_tok, bang))
        return named

    # Value -> Variable | Int | Float | String | Boolean | Null | Enum | List | Object
    def parse_value(self) -> ValueNode:
        tok = self.lx.peek()

        # Variable
        if self.peek_kind("$"):
            start = self.expect("$")
            name_tok = self.expect_name()
            return VariableNode(
                name=Name(name_tok.value, loc=_tok_loc(name_tok)), loc=_tok_loc(start)
            )

        # Numbers
        if self.peek_kind("INT"):
            t = self.expect("INT")
            return IntValueNode(t.value, loc=_tok_loc(t))
        if self.peek_kind("FLOAT"):
            t = self.expect("FLOAT")
            return FloatValueNode(t.value, loc=_tok_loc(t))

        # Strings
        if self.peek_kind("STRING"):
            t = self.expect("STRING")
            return StringValueNode(t.value, block=False, loc=_tok_loc(t))
        if self.peek_kind("BLOCK_STRING"):
            t = self.expect("BLOCK_STRING")
            return StringValueNode(t.value, block=True, loc=_tok_loc(t))

        # Lists
        if self.peek_kind("["):
            start = self.expect("[")
            values: list[ValueNode] = []
            if not self.peek_kind("]"):
                values.append(self.parse_value())
                while not self.peek_kind("]"):
                    values.append(self.parse_value())
            end = self.expect("]")
            return ListValueNode(values=values, loc=_make_loc(start, end))

        # Objects
        if self.peek_kind("{"):
            start = self.expect("{")
            fields: list[ObjectFieldNode] = []
            if not self.peek_kind("}"):
                fields.append(self._parse_object_field())
                while not self.peek_kind("}"):
                    fields.append(self._parse_object_field())
            end = self.expect("}")
            return ObjectValueNode(fields=fields, loc=_make_loc(start, end))

        # Booleans and null as dedicated tokens (lexer may emit these)
        if self.peek_kind("BOOLEAN"):
            t = self.expect("BOOLEAN")
            # lexer provides value "true" or "false"
            return BooleanValueNode(t.value == "true", loc=_tok_loc(t))
        if self.peek_kind("TRUE"):
            t = self.expect("TRUE")
            return BooleanValueNode(True, loc=_tok_loc(t))
        if self.peek_kind("FALSE"):
            t = self.expect("FALSE")
            return BooleanValueNode(False, loc=_tok_loc(t))
        if self.peek_kind("NULL"):
            t = self.expect("NULL")
            return NullValueNode(loc=_tok_loc(t))

        # Names: true/false/null/enum
        if self.peek_kind("NAME"):
            t = self.expect_name()
            v = t.value
            if v == "true":
                return BooleanValueNode(True, loc=_tok_loc(t))
            if v == "false":
                return BooleanValueNode(False, loc=_tok_loc(t))
            if v == "null":
                return NullValueNode(loc=_tok_loc(t))
            return EnumValueNode(v, loc=_tok_loc(t))

        raise GraphQLSyntaxError(
            f"Unexpected value token: {tok.kind}", tok.line, tok.column
        )

    # —— 小工具 —— #
    def expect(self, kind: str) -> Token:
        tok = self.lx.peek()
        if tok.kind != kind:
            raise GraphQLSyntaxError(
                f"Expected {kind}, found {tok.kind}", tok.line, tok.column
            )
        return self.lx.next_token()

    def expect_name(self) -> Token:
        tok = self.lx.peek()
        # Accept NAME and keyword tokens emitted by the lexer that represent names/keywords
        accepted_kinds = {
            "NAME",
            "QUERY",
            "MUTATION",
            "SUBSCRIPTION",
            "FRAGMENT",
            "ON",
            "TRUE",
            "FALSE",
            "NULL",
            "SCALAR_TYPE",  # e.g., ID, Boolean, String, Int, Float
        }
        if tok.kind not in accepted_kinds:
            raise GraphQLSyntaxError(
                f"Expected NAME, found {tok.kind}", tok.line, tok.column
            )
        return self.lx.next_token()

    def peek_kind(self, kind: str) -> bool:
        return self.lx.peek().kind == kind

    # —— 内部辅助 —— #
    def _parse_object_field(self) -> ObjectFieldNode:
        name_tok = self.expect_name()
        self.expect(":")
        value = self.parse_value()
        return ObjectFieldNode(
            name=Name(name_tok.value, loc=_tok_loc(name_tok)),
            value=value,
        )

    def _skip_balanced_parens(self) -> None:
        depth = 0
        while True:
            tok = self.lx.next_token()
            if tok.kind == "EOF":
                raise GraphQLSyntaxError(
                    "Unterminated parentheses", tok.line, tok.column
                )
            if tok.kind == "(":
                depth += 1
            elif tok.kind == ")":
                depth -= 1
                if depth == 0:
                    break

    def _skip_directive(self) -> None:
        self.expect("@")
        _name = self.expect_name()
        if self.peek_kind("("):
            self._skip_balanced_parens()

    def _last_token(self, _node) -> Token:
        return self.lx.peek()
