from dataclasses import dataclass
from typing import Optional, Sequence


@dataclass(slots=True)
class Location:
    start: int
    end: int
    line: int
    column: int


@dataclass(slots=True)
class Name:
    value: str
    loc: Optional[Location] = None


# Document / Operation / Selection
@dataclass(slots=True)
class DocumentNode:
    definitions: Sequence["DefinitionNode"]
    loc: Optional[Location] = None


DefinitionNode = object  # 占位：具体见下


@dataclass(slots=True)
class OperationDefinitionNode:
    operation: str  # "query" | "mutation" | "subscription"
    name: Optional[Name]
    variable_definitions: Sequence["VariableDefinitionNode"]
    directives: Sequence["DirectiveNode"]
    selection_set: "SelectionSetNode"
    loc: Optional[Location] = None


@dataclass(slots=True)
class SelectionSetNode:
    selections: Sequence["SelectionNode"]
    loc: Optional[Location] = None


SelectionNode = object  # Field | FragmentSpread | InlineFragment（本周先实现 Field）


@dataclass(slots=True)
class FieldNode:
    name: Name
    alias: Optional[Name]
    arguments: Sequence["ArgumentNode"]
    directives: Sequence["DirectiveNode"]
    directives: Sequence["DirectiveNode"]
    directives: Sequence["DirectiveNode"]
    selection_set: Optional[SelectionSetNode]
    loc: Optional[Location] = None


# Arguments / Values
@dataclass(slots=True)
class ArgumentNode:
    name: Name
    value: "ValueNode"
    loc: Optional[Location] = None


# —— Values（最小子集） ——
class ValueNode: ...  # 基类占位


@dataclass(slots=True)
class IntValueNode(ValueNode):
    value: str
    loc: Optional[Location] = None


@dataclass(slots=True)
class FloatValueNode(ValueNode):
    value: str
    loc: Optional[Location] = None


@dataclass(slots=True)
class StringValueNode(ValueNode):
    value: str
    block: bool
    loc: Optional[Location] = None


@dataclass(slots=True)
class BooleanValueNode(ValueNode):
    value: bool
    loc: Optional[Location] = None


@dataclass(slots=True)
class NullValueNode(ValueNode):
    loc: Optional[Location] = None


@dataclass(slots=True)
class EnumValueNode(ValueNode):
    value: str
    loc: Optional[Location] = None


@dataclass(slots=True)
class ListValueNode(ValueNode):
    values: Sequence[ValueNode]
    loc: Optional[Location] = None


@dataclass(slots=True)
class ObjectFieldNode:
    name: Name
    value: ValueNode
    loc: Optional[Location] = None


@dataclass(slots=True)
class ObjectValueNode(ValueNode):
    fields: Sequence[ObjectFieldNode]
    loc: Optional[Location] = None


# —— Directives —— #
@dataclass(slots=True)
class DirectiveNode:
    name: Name
    arguments: Sequence["ArgumentNode"]
    loc: Optional[Location] = None


# —— Fragments —— #
@dataclass(slots=True)
class FragmentDefinitionNode:
    name: Name
    type_condition: "NamedTypeNode"
    directives: Sequence["DirectiveNode"]
    selection_set: "SelectionSetNode"
    loc: Optional[Location] = None


@dataclass(slots=True)
class FragmentSpreadNode:
    name: Name
    directives: Sequence["DirectiveNode"]
    loc: Optional[Location] = None


@dataclass(slots=True)
class InlineFragmentNode:
    type_condition: Optional["NamedTypeNode"]
    directives: Sequence["DirectiveNode"]
    selection_set: "SelectionSetNode"
    loc: Optional[Location] = None


# —— Directives —— #
@dataclass(slots=True)
class DirectiveNode:
    name: Name
    arguments: Sequence["ArgumentNode"]
    loc: Optional[Location] = None


# —— Directives —— #
@dataclass(slots=True)
class DirectiveNode:
    name: Name
    arguments: Sequence["ArgumentNode"]
    loc: Optional[Location] = None


# —— Variables —— #
@dataclass(slots=True)
class VariableNode(ValueNode):
    name: Name
    loc: Optional[Location] = None


# —— Types —— #
class TypeNode: ...  # 基类


@dataclass(slots=True)
class NamedTypeNode(TypeNode):
    name: Name
    loc: Optional[Location] = None


@dataclass(slots=True)
class ListTypeNode(TypeNode):
    type: TypeNode
    loc: Optional[Location] = None


@dataclass(slots=True)
class NonNullTypeNode(TypeNode):
    type: NamedTypeNode | ListTypeNode  # NonNull 不能直接包裹 NonNull
    loc: Optional[Location] = None


# —— Variable Definitions —— #
@dataclass(slots=True)
class VariableDefinitionNode:
    variable: VariableNode
    type: TypeNode
    default_value: Optional[ValueNode]
    loc: Optional[Location] = None
