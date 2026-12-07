import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SERVICES = sorted(path for path in ROOT.glob("*/service/**/*.py") if path.name != "__init__.py")
ABSTRACTIONS = {"ABC", "ABCMeta", "abstractmethod"}


def test_the_services_are_found() -> None:
    assert {path.stem for path in SERVICES} >= {"session", "weight_tracker"}


@pytest.mark.parametrize("path", SERVICES, ids=lambda path: path.stem)
def test_a_service_is_a_concrete_class_and_leaves_abstractions_to_the_repository(path: Path) -> None:
    tree = ast.parse(path.read_text())

    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    names |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for alias in node.names}
    classes = [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef) and node.name.endswith("Impl")]

    assert sorted(names & ABSTRACTIONS) == []
    assert classes == []
