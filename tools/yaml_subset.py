"""A small, strict YAML subset parser for this framework.

The standard library has no YAML parser. Config files stay easy for an agent
to read and write, and the validator stays free of third-party packages.

Supported on purpose:
- UTF-8, spaces only (a tab is an error)
- mappings and lists, indented by multiples of two spaces
- comments that start with whitespace + #, or a line that is only a comment
- scalars: double-quoted strings, single-quoted strings, integers, lowercase
  true/false, null or ~, and plain strings
- empty flow scalars [] and {}, plus one-line flow lists of plain scalars
  such as [en, ja]
- block scalars introduced by |

Not supported: tabs, anchors and aliases, tags, flow collections, merge keys,
and multiple documents. Quote phone numbers, handles, times, and any string
that would otherwise look like a bool or a number.
"""

from __future__ import annotations

import re
from typing import Any


class YamlError(Exception):
    def __init__(self, message: str, line: int | None = None, name: str | None = None):
        self.line = line
        self.name = name
        where = []
        if name:
            where.append(str(name))
        if line is not None:
            where.append(f"line {line}")
        prefix = f"{':'.join(where)}: " if where else ""
        super().__init__(prefix + message)


_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(.*)$")
_URL_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")


class Parser:
    def __init__(self, text: str, name: str = "input"):
        self.name = name
        if text.startswith("\ufeff"):
            text = text[1:]
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        self.lines: list[tuple[int, str]] = []
        for number, raw in enumerate(text.split("\n"), start=1):
            if "\t" in raw:
                self.error("tabs are not allowed; indent with spaces", number)
            if raw.strip() == "---":
                if self.lines:
                    self.error("multiple documents are not supported", number)
                continue
            if raw.strip() == "...":
                self.error("document end marker is not supported", number)
            self.lines.append((number, raw))

    def error(self, message: str, line: int | None) -> None:
        raise YamlError(message, line, self.name)

    def parse(self) -> Any:
        index = self.skip(0)
        if index >= len(self.lines):
            self.error("empty document", 1)
        value, index = self.parse_nested(index, -1)
        index = self.skip(index)
        if index < len(self.lines):
            self.error("extra content after the document", self.lines[index][0])
        return value

    def skip(self, index: int) -> int:
        while index < len(self.lines):
            number, raw = self.lines[index]
            if raw.strip() == "":
                index += 1
                continue
            indent = self.indent(raw, number)
            content = strip_comment(raw[indent:])
            if content == "":
                index += 1
                continue
            break
        return index

    def indent(self, raw: str, number: int) -> int:
        count = 0
        for char in raw:
            if char == " ":
                count += 1
            else:
                break
        if count % 2 != 0:
            self.error("indent must be a multiple of 2 spaces", number)
        return count

    def parse_nested(self, index: int, parent_indent: int) -> tuple[Any, int]:
        index = self.skip(index)
        if index >= len(self.lines):
            return None, index
        number, raw = self.lines[index]
        indent = self.indent(raw, number)
        if indent <= parent_indent:
            return None, index
        content = strip_comment(raw[indent:])
        if content.startswith("-"):
            return self.parse_seq(index, indent)
        return self.parse_map(index, indent)

    def parse_map(self, index: int, indent: int) -> tuple[dict[str, Any], int]:
        mapping: dict[str, Any] = {}
        while True:
            nxt = self.skip(index)
            if nxt >= len(self.lines):
                return mapping, nxt
            number, raw = self.lines[nxt]
            current = self.indent(raw, number)
            if current < indent:
                return mapping, nxt
            if current > indent:
                self.error(
                    f"unexpected indent {current}; keys at this level use {indent} spaces",
                    number,
                )
            content = strip_comment(raw[current:])
            if content.startswith("-"):
                self.error("found a list item where a key was expected; check indentation", number)
            key, rest = self.split_key(content, number)
            if key in mapping:
                self.error(f"duplicate key {key!r}", number)
            index = nxt + 1
            value, index = self.read_value(rest, index, indent, number)
            mapping[key] = value

    def parse_seq(self, index: int, indent: int) -> tuple[list[Any], int]:
        items: list[Any] = []
        while True:
            nxt = self.skip(index)
            if nxt >= len(self.lines):
                return items, nxt
            number, raw = self.lines[nxt]
            current = self.indent(raw, number)
            if current != indent:
                return items, nxt
            content = strip_comment(raw[current:])
            if not content.startswith("-"):
                return items, nxt
            rest = content[1:]
            if rest == "":
                item_rest = ""
            elif rest.startswith(" "):
                item_rest = rest[1:]
            else:
                self.error("use '- ' with a space after the dash", number)
            index = nxt + 1
            if item_rest == "":
                value, index = self.parse_nested(index, indent)
                if value is None:
                    self.error("empty list item needs a nested value", number)
                items.append(value)
                continue
            if _URL_RE.match(item_rest):
                items.append(self.scalar(item_rest, number))
                continue
            if _KEY_RE.match(item_rest):
                value, index = self.parse_item_map(index, indent, item_rest, number)
                items.append(value)
                continue
            items.append(self.scalar(item_rest, number))

    def parse_item_map(
        self,
        index: int,
        dash_indent: int,
        first_content: str,
        first_line: int,
    ) -> tuple[dict[str, Any], int]:
        key, rest = self.split_key(first_content, first_line)
        body_indent = dash_indent + 2
        value, index = self.read_value(rest, index, body_indent, first_line)
        mapping: dict[str, Any] = {key: value}
        more, index = self.parse_map(index, body_indent)
        for other, item in more.items():
            if other in mapping:
                self.error(f"duplicate key {other!r}", first_line)
            mapping[other] = item
        return mapping, index

    def read_value(
        self,
        rest: str,
        index: int,
        parent_indent: int,
        line: int,
    ) -> tuple[Any, int]:
        if rest == "|":
            return self.parse_literal(index, parent_indent)
        if rest == "":
            nxt = self.skip(index)
            if nxt < len(self.lines):
                number, raw = self.lines[nxt]
                if self.indent(raw, number) > parent_indent:
                    return self.parse_nested(index, parent_indent)
            return None, index
        if rest in ("|+", "|-", ">", ">+", ">-"):
            self.error("only '|' block scalars are supported", line)
        return self.scalar(rest, line), index

    def parse_literal(self, index: int, parent_indent: int) -> tuple[str, int]:
        blocks: list[str] = []
        content_indent: int | None = None
        while index < len(self.lines):
            number, raw = self.lines[index]
            if raw.strip() == "":
                blocks.append("")
                index += 1
                continue
            current = self.indent(raw, number)
            if current <= parent_indent:
                break
            if content_indent is None:
                content_indent = current
            if current < content_indent:
                self.error(
                    f"literal line is indented {current} spaces; this block uses {content_indent}",
                    number,
                )
            blocks.append(raw[content_indent:])
            index += 1
        while blocks and blocks[-1] == "":
            blocks.pop()
        text = "\n".join(blocks)
        if blocks:
            text += "\n"
        return text, index

    def split_key(self, content: str, line: int) -> tuple[str, str]:
        match = _KEY_RE.match(content)
        if not match:
            self.error(f"expected a key, found {content!r}", line)
        return match.group(1), match.group(2).strip()

    def scalar(self, token: str, line: int) -> Any:
        if token == "{}":
            return {}
        if token.startswith("[") and token.endswith("]"):
            return self.flow_list(token, line)
        if token.startswith('"'):
            if len(token) < 2 or not token.endswith('"'):
                self.error("unterminated double-quoted string", line)
            return unescape_double(token[1:-1], line, self.name)
        if token.startswith("'"):
            if len(token) < 2 or not token.endswith("'"):
                self.error("unterminated single-quoted string", line)
            return token[1:-1].replace("''", "'")
        if token[:1] in "{[":
            self.error("only one-line flow lists and empty {} are supported", line)
        if token[:1] in "&*!":
            self.error("anchors, aliases, and tags are not supported", line)
        if token in ("true", "false"):
            return token == "true"
        if token in ("null", "~"):
            return None
        if token in ("True", "TRUE", "False", "FALSE", "Null", "NULL", "Yes", "YES", "No", "NO", "On", "OFF", "Off"):
            self.error(
                f"refusing {token!r}; quote it if it is text, or use lowercase true, false, or null",
                line,
            )
        if re.fullmatch(r"-?(0|[1-9][0-9]*)", token):
            return int(token)
        if re.fullmatch(r"-?(0|[1-9][0-9]*)\.[0-9]+", token):
            return float(token)
        if token.startswith(("0", "-0")) and re.fullmatch(r"-?[0-9]+", token):
            self.error("quote numbers with leading zeros", line)
        return token

    def flow_list(self, token: str, line: int) -> list[Any]:
        inner = token[1:-1].strip()
        if inner == "":
            return []
        if any(char in inner for char in "{}[]"):
            self.error("nested flow collections are not supported", line)
        return [self.scalar(part.strip(), line) for part in inner.split(",")]


def strip_comment(text: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for index, char in enumerate(text):
        if in_double and escaped:
            escaped = False
            continue
        if char == "\\" and in_double:
            escaped = True
            continue
        if char == "'" and not in_double:
            in_single = not in_single
            continue
        if char == '"' and not in_single:
            in_double = not in_double
            continue
        if char == "#" and not in_single and not in_double:
            if index == 0 or text[index - 1] == " ":
                return text[:index].rstrip()
    return text.rstrip()


def unescape_double(text: str, line: int, name: str) -> str:
    out: list[str] = []
    index = 0
    escapes = {'b': "\b", 'f': "\f", 'r': "\r", '"': '"', "\\": "\\", "n": "\n", "t": "\t", "/": "/"}
    while index < len(text):
        char = text[index]
        if char != "\\":
            out.append(char)
            index += 1
            continue
        if index + 1 >= len(text):
            raise YamlError("dangling escape in double-quoted string", line, name)
        nxt = text[index + 1]
        if nxt == "u" and re.fullmatch(r"[0-9a-fA-F]{4}", text[index + 2:index + 6]):
            out.append(chr(int(text[index + 2:index + 6], 16)))
            index += 6
            continue
        if nxt not in escapes:
            raise YamlError(f"unsupported escape \\{nxt}", line, name)
        out.append(escapes[nxt])
        index += 2
    return "".join(out)


def parse_yaml(text: str, name: str = "input") -> Any:
    return Parser(text, name).parse()


def load_yaml(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as handle:
        return parse_yaml(handle.read(), name=path)
