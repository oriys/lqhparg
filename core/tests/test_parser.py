# core/tests/test_parser.py

from core.graphql.ast.nodes import (
    OperationDefinitionNode,
    SelectionSetNode,
    FieldNode,
    ArgumentNode,
    IntValueNode,
    StringValueNode,
    BooleanValueNode,
    ListValueNode,
    ObjectValueNode,
    VariableNode,
    VariableDefinitionNode,
    NamedTypeNode,
    NonNullTypeNode,
)
from core.graphql.parser import Parser


def _get_field(ss: SelectionSetNode, name: str) -> FieldNode:
    for sel in ss.selections:
        assert isinstance(sel, FieldNode)
        if sel.name.value == name:
            return sel
    raise AssertionError(f"Field {name} not found")


def test_parse_anonymous_query_with_nested_selection():
    src = """
    {
      user(id: 123) {
        name
        email
        orders {
          id
          total
        }
      }
    }
    """
    parser = Parser(src)
    doc = parser.parse_document()
    assert len(doc.definitions) == 1
    op = doc.definitions[0]
    assert isinstance(op, OperationDefinitionNode)
    assert op.operation == "query"
    assert op.name is None

    user = _get_field(op.selection_set, "user")
    assert len(user.arguments) == 1
    arg = user.arguments[0]
    assert isinstance(arg, ArgumentNode)
    assert arg.name.value == "id"
    assert isinstance(arg.value, IntValueNode)
    assert arg.value.value == "123"

    user_ss = user.selection_set
    assert isinstance(user_ss, SelectionSetNode)

    _get_field(user_ss, "name")
    _get_field(user_ss, "email")
    orders = _get_field(user_ss, "orders")
    orders_ss = orders.selection_set
    assert isinstance(orders_ss, SelectionSetNode)
    _get_field(orders_ss, "id")
    _get_field(orders_ss, "total")


def test_parse_query_with_variables_and_usage():
    src = """
    query GetUser($id: ID!, $withOrders: Boolean = true) {
      user(id: $id) {
        id
        name
      }
    }
    """
    parser = Parser(src)
    doc = parser.parse_document()
    op = doc.definitions[0]
    assert isinstance(op, OperationDefinitionNode)
    assert op.operation == "query"
    assert op.name and op.name.value == "GetUser"

    # variable definitions
    assert len(op.variable_definitions) == 2
    vd1 = op.variable_definitions[0]
    assert isinstance(vd1, VariableDefinitionNode)
    assert vd1.variable.name.value == "id"
    assert isinstance(vd1.type, NonNullTypeNode)
    assert isinstance(vd1.type.type, NamedTypeNode)
    assert vd1.type.type.name.value == "ID"

    vd2 = op.variable_definitions[1]
    assert vd2.variable.name.value == "withOrders"
    assert isinstance(vd2.type, NamedTypeNode)
    assert vd2.type.name.value == "Boolean"
    assert vd2.default_value is not None
    assert isinstance(vd2.default_value, BooleanValueNode)
    assert vd2.default_value.value is True

    # variable usage in argument
    user = _get_field(op.selection_set, "user")
    assert len(user.arguments) == 1
    arg = user.arguments[0]
    assert arg.name.value == "id"
    assert isinstance(arg.value, VariableNode)
    assert arg.value.name.value == "id"


def test_parse_object_and_list_argument_values():
    src = r"""
    {
      search(filter: { price: 10, tags: ["a", "b"], nested: { enabled: true } }) {
        id
        title
      }
    }
    """
    parser = Parser(src)
    doc = parser.parse_document()
    op = doc.definitions[0]
    search = _get_field(op.selection_set, "search")
    assert len(search.arguments) == 1
    arg = search.arguments[0]
    assert arg.name.value == "filter"
    assert isinstance(arg.value, ObjectValueNode)

    fields_by_name = {f.name.value: f for f in arg.value.fields}
    # price
    assert "price" in fields_by_name
    assert isinstance(fields_by_name["price"].value, IntValueNode)
    assert fields_by_name["price"].value.value == "10"
    # tags
    assert "tags" in fields_by_name
    tags_val = fields_by_name["tags"].value
    assert isinstance(tags_val, ListValueNode)
    assert [isinstance(v, StringValueNode) for v in tags_val.values]
    assert [v.value for v in tags_val.values] == ["a", "b"]
    # nested
    nested_val = fields_by_name["nested"].value
    assert isinstance(nested_val, ObjectValueNode)
    nested_fields = {f.name.value: f for f in nested_val.fields}
    assert "enabled" in nested_fields
    assert isinstance(nested_fields["enabled"].value, BooleanValueNode)
    assert nested_fields["enabled"].value.value is True
