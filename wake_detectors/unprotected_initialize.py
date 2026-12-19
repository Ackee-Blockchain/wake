from __future__ import annotations

from typing import List, Optional, Set

import networkx as nx
import rich_click as click

import wake.ir as ir
import wake.ir.types as types
from wake.detectors import (
    Detection,
    Detector,
    DetectorConfidence,
    DetectorImpact,
    DetectorResult,
    detector,
)
from wake_detectors.utils import generate_detector_uri

# modifiers of the OpenZeppelin Initializable pattern (and its derivatives)
# that make it impossible to call the function again after initialization
# or restrict it to the initialization phase
_GUARD_MODIFIERS = {"initializer", "onlyInitializing", "reinitializer"}


class UnprotectedInitializeDetector(Detector):
    _detections: List[DetectorResult]

    def __init__(self) -> None:
        self._detections = []

    def detect(self) -> List[DetectorResult]:
        return self._detections

    def visit_function_definition(self, node: ir.FunctionDefinition):
        from wake.analysis.ownable import statement_is_publicly_executable

        # only regular functions defined in a contract (not libraries,
        # constructors, fallback/receive or free functions)
        if node.kind != ir.enums.FunctionKind.FUNCTION:
            return
        if not isinstance(node.parent, ir.ContractDefinition):
            return
        if node.parent.kind == ir.enums.ContractKind.LIBRARY:
            return
        if not node.implemented or node.body is None:
            return
        if node.visibility not in {
            ir.enums.Visibility.PUBLIC,
            ir.enums.Visibility.EXTERNAL,
        }:
            return
        if not node.name.startswith("initialize"):
            return

        # OpenZeppelin-style guard modifiers make the function safe
        for modifier in node.modifiers:
            mod_decl = modifier.modifier_name.referenced_declaration
            if (
                isinstance(mod_decl, ir.ModifierDefinition)
                and mod_decl.name in _GUARD_MODIFIERS
            ):
                return

        contract = node.parent

        # implementation contracts that disable initializers in a constructor
        # cannot be initialized by anyone
        if self._initializers_disabled(contract):
            return

        # an initialize function that never writes state is harmless;
        # find the first statement that writes state, either directly or
        # through the usual init chain of internal functions
        effect = self._find_state_effect(node, set())
        if effect is None:
            return

        # hand-rolled protection: an `initialized` flag is checked
        # in a require or in an if condition inside the function
        if self._checks_initialized_flag(node):
            return

        # access control (onlyOwner and similar) is evaluated through
        # the CFG: the state-writing statement must be reachable
        # by an unauthorized caller
        if not statement_is_publicly_executable(effect):
            return

        self._detections.append(
            DetectorResult(
                Detection(
                    node,
                    "Initialize function is not protected and can be called by anyone",
                ),
                impact=DetectorImpact.HIGH,
                confidence=DetectorConfidence.MEDIUM,
                uri=generate_detector_uri(
                    name="unprotected-initialize",
                    version=self.extra["package_versions"]["eth-wake"],
                ),
            )
        )

    def _initializers_disabled(self, contract: ir.ContractDefinition) -> bool:
        contracts = (contract, *contract.linearized_base_contracts)
        for c in contracts:
            for func in c.functions:
                if func.kind != ir.enums.FunctionKind.CONSTRUCTOR:
                    continue
                if func.body is None:
                    continue
                for sub in func.body:
                    if isinstance(sub, ir.FunctionCall):
                        called = sub.function_called
                        if (
                            isinstance(called, ir.FunctionDefinition)
                            and called.name == "_disableInitializers"
                        ):
                            return True
        return False

    def _find_state_effect(
        self, func: ir.FunctionDefinition, visited: Set[ir.FunctionDefinition]
    ) -> Optional[ir.StatementAbc]:
        if func in visited or func.body is None:
            return None
        visited.add(func)

        contract = func.parent
        assert isinstance(contract, ir.ContractDefinition)
        hierarchy = {contract, *contract.linearized_base_contracts}

        for sub in func.body:
            if isinstance(sub, ir.Assignment):
                for path in sub.assigned_variables:
                    if path is None:
                        continue
                    for option in path:
                        for var in option:
                            if (
                                isinstance(var, ir.VariableDeclaration)
                                and var.is_state_variable
                            ):
                                return sub.statement
            elif isinstance(sub, ir.FunctionCall):
                called = sub.function_called
                if not isinstance(called, ir.FunctionDefinition):
                    continue
                # the OpenZeppelin __X_init / __X_init_unchained chain
                # sets state by construction
                if called.name.startswith("__") and "_init" in called.name:
                    return sub.statement
                # recurse into internal helpers of the same contract hierarchy
                if (
                    isinstance(called.parent, ir.ContractDefinition)
                    and called.parent in hierarchy
                    and called.visibility
                    in {ir.enums.Visibility.INTERNAL, ir.enums.Visibility.PRIVATE}
                ):
                    effect = self._find_state_effect(called, visited)
                    if effect is not None:
                        return effect
        return None

    def _checks_initialized_flag(self, func: ir.FunctionDefinition) -> bool:
        assert func.body is not None
        for sub in func.body:
            if isinstance(sub, ir.FunctionCall) and sub.function_called in {
                ir.enums.GlobalSymbol.REQUIRE,
                ir.enums.GlobalSymbol.ASSERT,
            }:
                for arg in sub.arguments:
                    if self._references_initialized_flag(arg):
                        return True
            elif isinstance(sub, ir.IfStatement):
                if self._references_initialized_flag(sub.condition):
                    return True
        return False

    def _references_initialized_flag(self, expr: ir.ExpressionAbc) -> bool:
        for sub in expr:
            if isinstance(sub, (ir.Identifier, ir.MemberAccess)):
                decl = sub.referenced_declaration
                if (
                    isinstance(decl, ir.VariableDeclaration)
                    and decl.is_state_variable
                    and "initial" in decl.name.lower()
                ):
                    return True
        return False

    @detector.command(name="unprotected-initialize")
    def cli(self) -> None:
        """
        initialize function that may be called by unauthorized parties
        """
