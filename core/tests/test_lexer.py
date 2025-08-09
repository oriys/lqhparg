# core/tests/test_lexer.py
from core.graphql.lexer import Lexer


def test_complex_query_tokens():
    src = """
    query GetUser($id: ID!, $withOrders: Boolean = true) {
      user(id: $id) {
        name
        email
        orders @include(if: $withOrders) {
          id
          total
          items {
            product { name price }
            quantity
          }
        }
      }
    }
    """
    lx = Lexer(src)
    tokens = []
    tok = lx.next_token()
    while tok.kind != "EOF":
        tokens.append((tok.kind, tok.value))
        tok = lx.next_token()
    # 检查部分关键 token 是否正确
    assert ("QUERY", "query") in tokens
    assert ("NAME", "GetUser") in tokens
    assert ("NAME", "user") in tokens
    assert ("NAME", "orders") in tokens
    assert ("NAME", "items") in tokens
    assert ("NAME", "product") in tokens
    assert ("NAME", "price") in tokens
