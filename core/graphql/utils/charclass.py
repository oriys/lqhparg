# python


def is_name_start(ch: str) -> bool:
    # GraphQL NameStart: letter or underscore
    return ch == "_" or ch.isalpha()


def is_name_continue(ch: str) -> bool:
    # GraphQL NameContinue: letter | digit | underscore
    return ch == "_" or ch.isalpha() or ch.isdigit()
