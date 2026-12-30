"""The service's own import-linter contracts: front doors (CQ-8) and outside libraries (CQ-9).

pyproject.toml registers both types under [tool.importlinter] contract_types and sets one
contract of each; `lint-imports` imports this file from server/, the folder it runs in.

Why these are custom contracts (checked on 2026-12-26 against import-linter 2.17 and 2.18,
the versions `import-linter>=2.17` allows today; source at
https://github.com/import-linter/import-linter, tag v2.17, docs/contract_types/*.md and
src/importlinter/contracts/*.py):

- Front doors. No built-in type can say "a module's inner files may be imported only from
  inside that module" for modules nobody has named yet. `forbidden` with source
  `pkg.core.*` and forbidden `pkg.core.*.*` and allow_indirect_imports works in 2.17 (it
  skips a source and forbidden module that overlap), but 2.18 changed overlaps: it then
  fails a module's own __init__.py importing its own inner file (tried on both versions).
  `protected` has one list of allowed importers for all its modules, `independence` also
  forbids the front door, and `private_modules` needs inner files named with an underscore.
- Outside libraries. With include_external_packages, the graph holds every outside
  package as one squashed module, and the standard library is among them (seen with Grimp
  3.21). The built-in types match modules only by name or wildcard, and none can leave out
  the standard library, so they could fail only on packages someone listed by hand. This
  contract fails on any outside package that is neither in the standard library nor an
  approved core helper, including one nobody listed.

How a custom type is written and registered: docs/custom_contract_types.md at tag v2.17
(subclass importlinter.Contract, declare options as importlinter.fields, implement check
and render_broken_contract, register it as "name: module.Class" in contract_types).
check takes **kwargs because 2.18 asks for it (src/importlinter/domain/contract.py).

A dynamic import (importlib.import_module) is not in the import graph, so neither
contract sees it.
"""

import sys
from typing import Any, cast

from grimp import ImportGraph
from importlinter import Contract, ContractCheck, fields, output

ARROW = "\N{RIGHTWARDS ARROW}"


def inside(module: str, package: str) -> bool:
    """Whether `module` is `package` or one of its descendants."""
    return module == package or module.startswith(f"{package}.")


def line_numbers(graph: ImportGraph, importer: str, imported: str) -> str:
    details = graph.get_import_details(importer=importer, imported=imported)
    return ", ".join(str(detail["line_number"]) for detail in details)


def render_links(links: list[tuple[str, str, str]], fix: str) -> None:
    for importer, imported, lines in links:
        output.print_error(f"- {importer} -> {imported} (l.{lines})", bold=False)
    output.new_line()
    output.print_error(fix, bold=False)


class FrontDoorContract(Contract):
    """Feature modules meet only through their front doors (CQ-8).

    Each child of a layer in `layers` (such as pkg.core.scoring) is a feature module, and
    its __init__.py is its front door. A module inside it (pkg.core.scoring.rules) may be
    imported only from inside the same feature module.
    """

    layers = fields.ListField(subfield=fields.StringField())

    def check(self, graph: ImportGraph, verbose: bool, **kwargs: Any) -> ContractCheck:
        layers = cast(list[str], self.layers)
        missing = [layer for layer in layers if layer not in graph.modules]
        if missing:
            raise ValueError(f"front-doors: {', '.join(missing)} is not in the package")
        links: list[tuple[str, str, str]] = []
        for imported in sorted(graph.modules):
            front_door = feature_module(imported, layers)
            if front_door is None or front_door == imported:
                continue
            for importer in sorted(graph.find_modules_that_directly_import(imported)):
                if not inside(importer, front_door):
                    links.append((importer, imported, line_numbers(graph, importer, imported)))
        output.verbose_print(verbose, f"Found {len(links)} imports past a front door.")
        return ContractCheck(kept=not links, metadata={"links": links})

    def render_broken_contract(self, check: ContractCheck) -> None:
        what = "CQ-8: a module imports a file inside another feature module"
        fix = "import it from that module's front door (its __init__.py) instead"
        render_links(check.metadata["links"], f"{what} {ARROW} {fix}")


def feature_module(module: str, layers: list[str]) -> str | None:
    """The feature module (a layer's child) that holds `module`, or None."""
    for layer in layers:
        if module != layer and inside(module, layer):
            child = module[len(layer) + 1 :].split(".", 1)[0]
            return f"{layer}.{child}"
    return None


class OutsideImportsContract(Contract):
    """Outside libraries are imported only in their adapter (CQ-9).

    Code outside `allowed_in` may import the standard library, the package itself and the
    `approved_core_helpers` only. Needs include_external_packages = true.
    """

    allowed_in = fields.ListField(subfield=fields.StringField())
    approved_core_helpers = fields.ListField(subfield=fields.StringField(), required=False)

    def check(self, graph: ImportGraph, verbose: bool, **kwargs: Any) -> ContractCheck:
        if str(self.session_options.get("include_external_packages")).lower() != "true":
            raise ValueError(
                "outside-libraries: set include_external_packages = true in "
                "[tool.importlinter], or outside packages are not in the import graph"
            )
        roots = cast(list[str], self.session_options["root_packages"])
        allowed_in = cast(list[str], self.allowed_in)
        allowed = set(sys.stdlib_module_names) | set(
            cast(list[str] | None, self.approved_core_helpers) or []
        )
        links: list[tuple[str, str, str]] = []
        for importer in sorted(graph.modules):
            if not any(inside(importer, r) for r in roots):
                continue
            if any(inside(importer, place) for place in allowed_in):
                continue
            for imported in sorted(graph.find_modules_directly_imported_by(importer)):
                if any(inside(imported, r) for r in roots):
                    continue
                if imported.split(".", 1)[0] not in allowed:
                    links.append((importer, imported, line_numbers(graph, importer, imported)))
        output.verbose_print(verbose, f"Found {len(links)} outside imports out of place.")
        return ContractCheck(kept=not links, metadata={"links": links})

    def render_broken_contract(self, check: ContractCheck) -> None:
        places = " or ".join(cast(list[str], self.allowed_in))
        what = "CQ-9: code outside the adapters imports an outside library"
        fix = (
            f"move the import into its adapter in {places}, or, for a small helper the core "
            "needs, ask the owner to approve it in approved_core_helpers (pyproject.toml)"
        )
        render_links(check.metadata["links"], f"{what} {ARROW} {fix}")
