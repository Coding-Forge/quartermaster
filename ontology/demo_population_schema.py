"""Closed structural inventory for the original shell plus four demo tables.

Inventory rows are [qualified_name, columns, keys, checks, foreign_keys, indexes].
Column order is declaration order: [name, SQL type, collation, nullable].
Only declared names are portable; a null name denotes an engine-named object
whose full name/ID must be captured and whose structural match must be unique.
Inherited collation is represented by $database and separately target-bound.
No general SQL execution or whitespace-stripped expression comparison.
"""

import re
from demo_population import canonical, require


_TOKEN = re.compile(
    r"\s*(N?'(?:[^']|'')*'|\[(?:[^\]]|\]\])+\]|"
    r"[A-Za-z_][A-Za-z_0-9]*|\d+(?:\.\d*)?|<=|>=|<>|!=|[(),.=<>+-])")


def tokens(text):
    result, offset = [], 0
    while offset < len(text.rstrip()):
        match = _TOKEN.match(text, offset)
        require(match is not None, "schema-mismatch")
        token = match[1]
        if token.startswith("["):
            token = token[1:-1].replace("]]", "]")
        if not token.startswith(("'", "N'")):
            token = token.lower()
        result.append(token)
        offset = match.end()
    return result


def expression(text):
    """Finite CHECK/filter AST, preserving NULL predicates and exact literals."""
    data = tokens(text)
    position = 0

    def consume(value=None):
        nonlocal position
        require(position < len(data), "schema-mismatch")
        item = data[position]
        require(value is None or value == item, "schema-mismatch")
        position += 1
        return item

    def peek(value):
        return position < len(data) and data[position] == value

    def atom():
        if peek("("):
            consume("(")
            value = disjunction()
            consume(")")
            return value
        item = consume()
        if re.fullmatch(r"\d+(?:\.0*)?", item):
            return ["integer", int(item.split(".")[0])]
        if item.startswith(("'", "N'")):
            return ["literal", item[item.index("'") + 1:-1].replace("''", "'")]
        if peek("("):
            require(item == "datalength", "schema-mismatch")
            consume("(")
            value = atom()
            consume(")")
            return ["datalength", value]
        require(re.fullmatch("[a-z_][a-z_0-9]*", item) is not None, "schema-mismatch")
        return ["column", item]

    def comparison():
        left = atom()
        if peek("is"):
            consume("is")
            negate = peek("not")
            if negate:
                consume("not")
            consume("null")
            return ["is-not-null" if negate else "is-null", left]
        if peek("in"):
            consume("in")
            consume("(")
            values = [["=", left, atom()]]
            while peek(","):
                consume(",")
                values.append(["=", left, atom()])
            consume(")")
            return join("or", values)
        if position < len(data) and data[position] in ("=", "<>", "!=", "<", ">", "<=", ">="):
            op = consume()
            return ["<>" if op == "!=" else op, left, atom()]
        return left

    def join(op, values):
        flattened = []
        for value in values:
            flattened.extend(value[1:] if value[0] == op else [value])
        return flattened[0] if len(flattened) == 1 else [
            op, *sorted(flattened, key=canonical)]

    def conjunction():
        values = [comparison()]
        while peek("and"):
            consume("and")
            values.append(comparison())
        return join("and", values)

    def disjunction():
        values = [conjunction()]
        while peek("or"):
            consume("or")
            values.append(conjunction())
        return join("or", values)

    result = disjunction()
    require(position == len(data), "schema-mismatch")
    return result


def split_columns(text):
    parts, depth, start, quoted, i = [], 0, 0, False, 0
    while i < len(text):
        char = text[i]
        if char == "'":
            if quoted and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            quoted = not quoted
        if not quoted:
            depth += (char == "(") - (char == ")")
            if char == "," and depth == 0:
                parts.append(text[start:i].strip())
                start = i + 1
        i += 1
    parts.append(text[start:].strip())
    return parts


def inventory(sql):
    """Source authoring/validation only, over the fixed reviewed SQL grammar."""
    text = re.sub(r"--[^\n]*", "", sql.decode("utf-8"))
    tables = {}
    for match in re.finditer(r"CREATE TABLE ontology_i2\.(\w+)\s*\((.*?)\);", text, re.S):
        name, body = match.groups()
        table = ["ontology_i2." + name, [], [], [], [], []]
        tables[name] = table
        for entry in split_columns(body):
            declared = re.match(r"CONSTRAINT (\w+)\s+(.*)", entry, re.S)
            cname, entry = declared.groups() if declared else (None, entry)
            column = None
            typed = re.match(
                r"(\w+)\s+(nvarchar\(\d+\)|varchar\(\d+\)|char\(\d+\)|"
                r"varbinary\(max\)|uniqueidentifier|tinyint|bigint|int|bit|date)"
                r"(?:\s+COLLATE (\w+))?\s+(NOT NULL|NULL)(.*)", entry, re.S)
            if typed:
                column, kind, collation, nullable, entry = typed.groups()
                if collation is None and kind.startswith(("nvarchar", "varchar", "char")):
                    collation = "$database"
                table[1].append([column, kind, collation, nullable == "NULL"])
            key = re.search(r"(PRIMARY KEY|UNIQUE)(?:\s*\(([^)]+)\))?", entry)
            if key:
                columns = key[2].replace(" ", "").split(",") if key[2] else [column]
                table[2].append([cname, "PK" if key[1] == "PRIMARY KEY" else "UQ", columns])
            check = re.search(r"CHECK\s*\((.*)\)\s*$", entry, re.S)
            if check:
                table[3].append([cname, expression(check[1])])
            fk = re.search(
                r"(?:FOREIGN KEY\s*\(([^)]+)\)\s*)?"
                r"REFERENCES ontology_i2\.(\w+)\(([^)]+)\)", entry, re.S)
            if fk:
                table[4].append([cname,
                                 fk[1].replace(" ", "").split(",") if fk[1] else [column],
                                 "ontology_i2." + fk[2],
                                 fk[3].replace(" ", "").split(",")])
            require(typed is not None or key is not None or check is not None or fk is not None,
                    "schema-mismatch")
    for match in re.finditer(
        r"ALTER TABLE ontology_i2\.(\w+) ADD CONSTRAINT (\w+)\s+"
        r"FOREIGN KEY\s*\(([^)]+)\)\s+REFERENCES ontology_i2\.(\w+)\(([^)]+)\);", text):
        table, name, columns, target, refs = match.groups()
        tables[table][4].append([name, columns.replace(" ", "").split(","),
                                 "ontology_i2." + target, refs.replace(" ", "").split(",")])
    for match in re.finditer(
        r"CREATE (UNIQUE )?INDEX (\w+)\s+ON ontology_i2\.(\w+)\(([^)]+)\)"
        r"(?:\s+WHERE ([^;]+))?;", text):
        unique, name, table, columns, predicate = match.groups()
        tables[table][5].append([name, unique is not None,
                                 columns.replace(" ", "").split(","),
                                 expression(predicate) if predicate else None])
    for table in tables.values():
        for members in table[2:]:
            members.sort(key=canonical)
    return sorted(tables.values(), key=lambda t: t[0].encode("utf-8"))
