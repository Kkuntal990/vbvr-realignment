#!/usr/bin/env python3
"""Static audit of VBVR-EvalKit: what each of the 100 task evaluators actually scores.

``run_evaluation.py`` passes ``task_specific_only=True``, so the only thing reaching our
headline ``mean_score`` is ``_evaluate_task_specific``.  This module reads the EvalKit
source with :mod:`ast` -- it never imports it, because the evaluator modules need
``cv2``/``torch`` -- and reports, per family, measured facts rather than recollection:

1. **Identity** -- family code, task directory, evaluator class, part file, line span.
   The family/class mapping is parsed out of ``evaluators/__init__.py`` (the
   ``TASK_EVALUATOR_MAP`` dict plus the ``from .Part import X as Alias`` aliases) and
   cross-referenced against the task directories under the bench root.
2. **Which frames the score reads** -- an interprocedural walk from
   ``_evaluate_task_specific`` through every ``self._helper`` it calls, tracking which
   locals are bound to frame-valued expressions, so ``self._detect_x(last_frame)`` where
   ``last_frame = video_frames[-1]`` is resolved rather than guessed.  Families are
   labelled ``final_frame_only`` / ``first_frame_only`` / ``first_and_final`` /
   ``sampled_frames`` / ``all_frames`` / ``unknown``, and every subscript, slice, loop and
   ``len()`` that produced the label is recorded as evidence.  Anything the walk cannot
   resolve forces ``unknown`` -- the label errs toward ignorance over a confident guess.
3. **Colour dependence** -- HSV ``inRange`` bounds, BGR/HSV literal triples, named-colour
   dictionaries and hue comparisons, with the actual values and colour space, so the
   long-quoted "86 of 100 evaluators hardcode colour" can be re-derived instead of
   repeated.
4. **Tolerances** -- numeric literals in comparisons, with the expression each appears in,
   bucketed into distance / area / ratio / count / score, so a reader can see how forgiving
   a family is to appearance change versus geometry or colour change.
5. **The return path** -- the weighted-sum structure, its components and weights, the
   constant fallback values assigned to each sub-score, and whether the family can reach
   1.0 at all (relevant to EvalKit's ~0.92 ceiling).
6. **The answer-bearing surface** -- a plain-language summary derived from 2-5.

Frame classes are reported twice on purpose.  ``frame_class`` covers only the *generated*
clip (``video_frames`` / ``gt_frames``) and is the number that decides how much freedom a
generator has mid-clip; ``frame_class_including_gt`` folds in the ``gt_first_frame`` /
``gt_final_frame`` reference inputs.

Example:
    python scripts/natural_alt/audit_evaluators.py \\
        --evalkit-root /outputs/tools/VBVR-EvalKit \\
        --bench-root /outputs/vbvr-bench \\
        --out /outputs/analysis/evaluator_audit.json
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

SCHEMA = "vbvr-evaluator-audit/v1"

#: Parameters of ``_evaluate_task_specific`` that hold frames of the *generated* clip and
#: of the ground-truth clip, i.e. lists of frames.
FRAME_LIST_PARAMS = ("video_frames", "gt_frames")

#: Parameters that hold a single ground-truth reference frame.
FRAME_PARAMS = ("gt_first_frame", "gt_final_frame")

#: The entry point.  Under ``task_specific_only=True`` nothing else reaches ``mean_score``.
ENTRY_METHOD = "_evaluate_task_specific"

#: Class attributes holding the sub-score weights of the final weighted sum.
WEIGHT_ATTRS = ("TASK_WEIGHTS", "DEFAULT_WEIGHTS")

#: Colour words that appear as dict keys or string comparisons in the evaluators.
COLOUR_NAMES = frozenset(
    {
        "red",
        "green",
        "blue",
        "yellow",
        "cyan",
        "magenta",
        "orange",
        "purple",
        "violet",
        "pink",
        "brown",
        "white",
        "black",
        "gray",
        "grey",
        "gold",
        "silver",
        "lime",
        "navy",
        "teal",
        "maroon",
        "olive",
        "beige",
        "turquoise",
    }
)

#: Frame-access kinds that imply the whole clip is read.
_COVER_ALL = frozenset({"iterate_all", "index_loop_var_full", "slice_full"})

#: Frame-access kinds that imply a proper subset of the clip is read.
_COVER_SAMPLED = frozenset(
    {
        "iterate_subset",
        "index_loop_var_strided",
        "index_loop_var_partial",
        "index_literal",
        "index_computed",
        "index_on_subset",
        "slice_strided",
        "slice_partial",
    }
)

#: Frame-access kinds that defeat the walk and force an ``unknown`` label.
_COVER_UNKNOWN = frozenset(
    {"whole_list_to_unresolved", "index_unknown", "index_loop_var_unknown", "slice_unknown"}
)

#: Method-name prefixes whose names describe the surface the score is read off.
_DETECTOR_PREFIXES = (
    "_detect_",
    "_find_",
    "_track_",
    "_count_",
    "_extract_",
    "_locate_",
    "_get_",
    "_measure_",
    "_identify_",
    "_segment_",
)

#: Builtins that hand a frame list straight through to the loop that consumes it.
_PASSTHROUGH_ITERS = frozenset({"list", "tuple", "sorted", "reversed", "iter"})

#: Numpy constructors that build an index set from a frame-list length.
_INDEX_BUILDERS = ("linspace", "arange")

#: Calls that return the same frame in a different dtype, size or buffer.  Frame identity
#: has to survive these or a ``gen.astype(float) - gt.astype(float)`` compare is invisible.
_FRAME_PRESERVING = frozenset(
    {
        "astype",
        "copy",
        "view",
        "ascontiguousarray",
        "normalize_frame_size",
        "_resize_to_match",
        "squeeze",
    }
)

_FAMILY_RE = re.compile(r"^([GO]-\d+)_")

_MAX_EXPR = 160
_MAX_DEPTH = 8


def _unparse(node: ast.AST) -> str:
    """Render an AST node back to source text, truncated for report readability.

    Args:
        node: The node to render.

    Returns:
        Normalised source text, truncated to 160 characters.
    """
    try:
        text = ast.unparse(node)
    except Exception:  # pragma: no cover - ast.unparse is total on parsed trees
        return "<unparseable>"
    text = " ".join(text.split())
    return text if len(text) <= _MAX_EXPR else text[: _MAX_EXPR - 3] + "..."


def _const_int(node: ast.AST) -> int | None:
    """Return the integer value of a literal node, handling unary minus.

    Args:
        node: Candidate literal node.

    Returns:
        The integer value, or ``None`` if the node is not an integer literal.
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, int):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _const_int(node.operand)
        return None if inner is None else -inner
    return None


def _const_number(node: ast.AST) -> float | None:
    """Return the numeric value of a literal node, handling unary minus.

    Args:
        node: Candidate literal node.

    Returns:
        The float value, or ``None`` if the node is not a numeric literal.
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        if isinstance(node.value, bool):
            return None
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _const_number(node.operand)
        return None if inner is None else -inner
    return None


def _attr_path(node: ast.AST) -> str:
    """Render a dotted attribute path such as ``cv2.COLOR_BGR2HSV``.

    Args:
        node: The node to render.

    Returns:
        The dotted path, or an empty string if the node is not a plain path.
    """
    parts: list[str] = []
    cur: ast.AST = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
        return ".".join(reversed(parts))
    return ""


@dataclass(frozen=True)
class FrameOrigin:
    """Provenance of an expression that carries frames.

    Attributes:
        source: The originating parameter, e.g. ``video_frames``.
        kind: ``'list'`` (a list of frames), ``'frame'`` (one frame), or ``'index'``
            (an integer index into a frame list).
        detail: For lists the subset (``all`` / ``strided`` / ``partial`` / ``unknown``);
            for frames the index kind; for indices the range shape.
        expr: Source text the origin was derived from.
    """

    source: str
    kind: str
    detail: str
    expr: str


@dataclass(frozen=True)
class FrameAccess:
    """One measured read of a frame or frame list.

    Attributes:
        source: The originating parameter the frame came from.
        kind: The access kind, e.g. ``index_final`` or ``iterate_all``.
        expr: The source text of the accessing expression.
        line: Line number within the part file.
        method: The method the access occurs in.
        via: Call chain from ``_evaluate_task_specific`` to that method.
    """

    source: str
    kind: str
    expr: str
    line: int
    method: str
    via: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view.

        Returns:
            Mapping of the access fields.
        """
        return {
            "source": self.source,
            "kind": self.kind,
            "expr": self.expr,
            "line": self.line,
            "method": self.method,
            "via": list(self.via),
        }


@dataclass(frozen=True)
class ColourUse:
    """One measured piece of colour dependence.

    Attributes:
        kind: Idiom, e.g. ``hsv_inrange`` / ``named_colour_map`` / ``literal_triple``.
        colour_space: ``HSV``, ``BGR``, ``GRAY`` or ``unknown``.
        values: The literal values recovered, if any.
        names: Colour names recovered, if any.
        expr: Source text of the expression.
        line: Line number within the part file.
        method: Method the use occurs in.
    """

    kind: str
    colour_space: str
    values: tuple[Any, ...]
    names: tuple[str, ...]
    expr: str
    line: int
    method: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view.

        Returns:
            Mapping of the colour-use fields.
        """
        return {
            "kind": self.kind,
            "colour_space": self.colour_space,
            "values": [list(v) if isinstance(v, tuple) else v for v in self.values],
            "names": list(self.names),
            "expr": self.expr,
            "line": self.line,
            "method": self.method,
        }


@dataclass(frozen=True)
class Tolerance:
    """One numeric literal used in a comparison or tolerance keyword.

    Attributes:
        value: The literal value.
        op: The comparison operator, or the keyword name.
        expr: Source text of the whole comparison.
        bucket: Heuristic kind -- ``distance`` / ``area`` / ``ratio`` / ``count`` /
            ``score`` / ``colour`` / ``other``.
        line: Line number within the part file.
        method: Method the comparison occurs in.
    """

    value: float
    op: str
    expr: str
    bucket: str
    line: int
    method: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view.

        Returns:
            Mapping of the tolerance fields.
        """
        return {
            "value": self.value,
            "op": self.op,
            "expr": self.expr,
            "bucket": self.bucket,
            "line": self.line,
            "method": self.method,
        }


@dataclass
class FamilyAudit:
    """The measured audit of one evaluator family.

    Attributes:
        family: Family code such as ``O-24``.
        task_dir: Task directory name from the registry.
        evaluator_class: The concrete evaluator class name.
        registry_alias: The alias the registry refers to it by.
        part_file: File the class is defined in.
        line_span: ``(start, end)`` line numbers of the class.
        split: ``In_Domain`` or ``Out_of_Domain``.
        category: Category from ``TASK_CATEGORY_MAP``.
        bench_present: Whether the task directory exists under the bench root.
        bench_samples: Number of sample directories found under the bench root.
        frame_class: Coverage over the generated clip.
        frame_class_including_gt: Coverage including GT reference frames.
        frame_evidence: Every recorded frame access.
        gt_inputs_read: Which GT inputs the score reads.
        reads_gt_video: Whether ``gt_frames`` (the GT clip) is read at all.
        unresolved_calls: Calls the walk could not resolve.
        reachable_methods: Methods reachable from the entry point.
        pixel_compares: Raw pixel differences taken between a generated and a GT frame.
        compares_whole_frame_pixels: Whether the score tests pixel identity against GT.
        hardcodes_colour_anywhere_in_class: Same test over every method of the class,
            including ones the score never reaches.
        uses_colour_space_anywhere_in_class: Whether any method converts to a non-grayscale
            colour space; this is what the historical "86 of 100" actually counted.
        colour_uses: Every recorded colour dependence.
        hardcodes_colour: Whether colour is hardcoded.
        colour_dependence: ``hardcoded_colour`` / ``grayscale_only`` / ``none``.
        colour_spaces: Colour spaces converted to.
        colour_names: Colour names referenced.
        tolerances: Numeric comparison literals.
        tolerance_count: Total tolerance literals found.
        return_path: Structure of the returned score.
        answer_bearing_surface: Plain-language summary.
        notes: Anything the analyser wants the reader to know.
    """

    family: str
    task_dir: str
    evaluator_class: str
    registry_alias: str
    part_file: str
    line_span: tuple[int, int]
    split: str
    category: str
    bench_present: bool | None
    bench_samples: int | None
    frame_class: str
    frame_class_including_gt: str
    frame_evidence: list[FrameAccess]
    gt_inputs_read: list[str]
    reads_gt_video: bool
    unresolved_calls: list[dict[str, Any]]
    reachable_methods: list[str]
    pixel_compares: list[dict[str, Any]]
    compares_whole_frame_pixels: bool
    hardcodes_colour_anywhere_in_class: bool
    uses_colour_space_anywhere_in_class: bool
    colour_uses: list[ColourUse]
    hardcodes_colour: bool
    colour_dependence: str
    colour_spaces: list[str]
    colour_names: list[str]
    tolerances: list[Tolerance]
    tolerance_count: int
    return_path: dict[str, Any]
    answer_bearing_surface: str
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view.

        Returns:
            Mapping of every audited field.
        """
        return {
            "family": self.family,
            "task_dir": self.task_dir,
            "evaluator_class": self.evaluator_class,
            "registry_alias": self.registry_alias,
            "part_file": self.part_file,
            "line_span": list(self.line_span),
            "split": self.split,
            "category": self.category,
            "bench_present": self.bench_present,
            "bench_samples": self.bench_samples,
            "frame_class": self.frame_class,
            "frame_class_including_gt": self.frame_class_including_gt,
            "frame_evidence": [a.to_dict() for a in self.frame_evidence],
            "gt_inputs_read": self.gt_inputs_read,
            "reads_gt_video": self.reads_gt_video,
            "unresolved_calls": self.unresolved_calls,
            "reachable_methods": self.reachable_methods,
            "pixel_compares": self.pixel_compares,
            "compares_whole_frame_pixels": self.compares_whole_frame_pixels,
            "hardcodes_colour_anywhere_in_class": self.hardcodes_colour_anywhere_in_class,
            "uses_colour_space_anywhere_in_class": self.uses_colour_space_anywhere_in_class,
            "colour_uses": [c.to_dict() for c in self.colour_uses],
            "hardcodes_colour": self.hardcodes_colour,
            "colour_dependence": self.colour_dependence,
            "colour_spaces": self.colour_spaces,
            "colour_names": self.colour_names,
            "tolerances": [t.to_dict() for t in self.tolerances],
            "tolerance_count": self.tolerance_count,
            "return_path": self.return_path,
            "answer_bearing_surface": self.answer_bearing_surface,
            "notes": self.notes,
        }


class FrameFlowAnalyser:
    """Interprocedural walk recording which frames a family's task score reads.

    The walk starts at ``_evaluate_task_specific`` and follows ``self._helper(...)`` calls,
    binding the callee's parameters to the frame-origin of the corresponding argument, so a
    detector called on an already-subscripted frame is attributed to that frame rather than
    counted as unresolved.
    """

    def __init__(self, methods: dict[str, ast.FunctionDef], class_name: str) -> None:
        """Initialise the analyser for one evaluator class.

        Args:
            methods: Method name to definition, class methods shadowing base methods.
            class_name: Name of the evaluator class, used only in messages.
        """
        self.methods = methods
        self.class_name = class_name
        self.accesses: set[FrameAccess] = set()
        self.unresolved: list[dict[str, Any]] = []
        self.reachable: set[str] = set()
        self.pixel_compares: list[dict[str, Any]] = []

    def run(self) -> None:
        """Walk the entry method and everything it reaches."""
        entry = self.methods.get(ENTRY_METHOD)
        if entry is None:
            return
        env: dict[str, FrameOrigin] = {}
        for name in FRAME_LIST_PARAMS:
            env[name] = FrameOrigin(source=name, kind="list", detail="all", expr=name)
        for name in FRAME_PARAMS:
            env[name] = FrameOrigin(source=name, kind="frame", detail="param", expr=name)
        self.reachable.add(ENTRY_METHOD)
        self._walk_body(entry.body, env, ENTRY_METHOD, ())

    # -- statement walk -------------------------------------------------------------

    def _walk_body(
        self,
        body: list[ast.stmt],
        env: dict[str, FrameOrigin],
        method: str,
        via: tuple[str, ...],
    ) -> None:
        """Walk a statement list in order, threading the local frame environment.

        Args:
            body: Statements to walk.
            env: Local variable name to frame origin.
            method: Name of the method being walked.
            via: Call chain that reached this method.
        """
        for stmt in body:
            self._walk_stmt(stmt, env, method, via)

    def _walk_stmt(
        self,
        stmt: ast.stmt,
        env: dict[str, FrameOrigin],
        method: str,
        via: tuple[str, ...],
    ) -> None:
        """Walk one statement.

        Args:
            stmt: The statement.
            env: Local variable name to frame origin.
            method: Name of the method being walked.
            via: Call chain that reached this method.
        """
        if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            value = stmt.value
            if value is None:
                return
            origin = self._eval(value, env, method, via)
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    if origin is not None:
                        env[target.id] = origin
                    else:
                        env.pop(target.id, None)
            return

        if isinstance(stmt, (ast.For, ast.AsyncFor)):
            self._bind_loop(stmt.target, stmt.iter, env, method, via)
            self._walk_body(stmt.body, env, method, via)
            self._walk_body(stmt.orelse, env, method, via)
            return

        if isinstance(stmt, (ast.If, ast.While)):
            self._eval(stmt.test, env, method, via)
            body_env = dict(env)
            self._walk_body(stmt.body, body_env, method, via)
            else_env = dict(env)
            self._walk_body(stmt.orelse, else_env, method, via)
            env.update(body_env)
            env.update(else_env)
            return

        if isinstance(stmt, (ast.With, ast.AsyncWith)):
            for item in stmt.items:
                self._eval(item.context_expr, env, method, via)
            self._walk_body(stmt.body, env, method, via)
            return

        if isinstance(stmt, ast.Try):
            self._walk_body(stmt.body, env, method, via)
            for handler in stmt.handlers:
                self._walk_body(handler.body, env, method, via)
            self._walk_body(stmt.orelse, env, method, via)
            self._walk_body(stmt.finalbody, env, method, via)
            return

        if isinstance(stmt, (ast.Return, ast.Expr)):
            if stmt.value is not None:
                self._eval(stmt.value, env, method, via)
            return

        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return

        for child in ast.iter_child_nodes(stmt):
            if isinstance(child, ast.expr):
                self._eval(child, env, method, via)
            elif isinstance(child, ast.stmt):
                self._walk_stmt(child, env, method, via)

    def _bind_loop(
        self,
        target: ast.expr,
        iterator: ast.expr,
        env: dict[str, FrameOrigin],
        method: str,
        via: tuple[str, ...],
    ) -> FrameOrigin | None:
        """Bind a loop variable from the iterable's frame origin.

        Handles both ``for frame in video_frames`` (the target becomes a frame) and
        ``for i in range(len(video_frames))`` (the target becomes an index whose range
        shape decides whether a later ``video_frames[i]`` covers the whole clip).

        Args:
            target: Loop target node.
            iterator: Iterable node.
            env: Local variable name to frame origin.
            method: Name of the method being walked.
            via: Call chain that reached this method.

        Returns:
            The frame origin of the iterable, or ``None``.
        """
        expr = _unparse(iterator)
        range_shape = self._range_shape(iterator, env)
        if range_shape is not None:
            source, shape = range_shape
            self._eval_call_args(iterator, env, method, via)
            origin = FrameOrigin(source, "index", shape, expr)
            self._bind_target(target, origin, env)
            return origin

        origin = self._eval(iterator, env, method, via)
        if origin is None:
            self._unbind(target, env)
            return None

        if origin.kind == "index_list":
            self._bind_target(target, FrameOrigin(origin.source, "index", origin.detail, expr), env)
            return origin

        if origin.kind == "enumerate":
            kind = "iterate_all" if origin.detail == "all" else "iterate_subset"
            self._record(origin.source, kind, expr, iterator, method, via)
            frame = FrameOrigin(origin.source, "frame", "loop_" + origin.detail, expr)
            index = FrameOrigin(origin.source, "index", "full_range", expr)
            if isinstance(target, ast.Tuple) and len(target.elts) == 2:
                self._bind_target(target.elts[0], index, env)
                self._bind_target(target.elts[1], frame, env)
            else:
                self._unbind(target, env)
            return origin

        if origin.kind == "list":
            kind = "iterate_all" if origin.detail == "all" else "iterate_subset"
            self._record(origin.source, kind, expr, iterator, method, via)
            self._bind_target(
                target,
                FrameOrigin(origin.source, "frame", "loop_" + origin.detail, expr),
                env,
            )
            return origin

        self._unbind(target, env)
        return None

    @staticmethod
    def _bind_target(target: ast.expr, origin: FrameOrigin, env: dict[str, FrameOrigin]) -> None:
        """Bind a loop target name to a frame origin.

        Args:
            target: The loop target node.
            origin: Origin to bind.
            env: Local variable name to frame origin.
        """
        if isinstance(target, ast.Name):
            env[target.id] = origin

    @staticmethod
    def _unbind(target: ast.expr, env: dict[str, FrameOrigin]) -> None:
        """Drop any stale binding for a loop target.

        Args:
            target: The loop target node.
            env: Local variable name to frame origin.
        """
        for node in ast.walk(target):
            if isinstance(node, ast.Name):
                env.pop(node.id, None)

    def _range_shape(self, node: ast.expr, env: dict[str, FrameOrigin]) -> tuple[str, str] | None:
        """Classify ``range(...)`` calls whose bounds derive from a frame-list length.

        Args:
            node: Candidate iterable node.
            env: Local variable name to frame origin.

        Returns:
            ``(source, shape)`` where shape is ``full_range`` / ``partial_range`` /
            ``strided_range``, or ``None`` if this is not a frame-length range.
        """
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
            return None
        if node.func.id != "range":
            return None
        source = self._length_source(node.args, env)
        if source is None:
            return None

        if len(node.args) >= 3:
            step = _const_int(node.args[2])
            if step is None or step != 1:
                return (source, "strided_range")

        upper = node.args[1] if len(node.args) >= 2 else node.args[0]
        lower = _const_int(node.args[0]) if len(node.args) >= 2 else 0
        if lower in (0, 1) and self._is_full_length(upper, env, source):
            return (source, "full_range")
        return (source, "partial_range")

    def _is_full_length(self, node: ast.expr, env: dict[str, FrameOrigin], source: str) -> bool:
        """Report whether a range bound spans the whole frame list.

        ``len(video_frames)`` and ``len(video_frames) - 1`` span the clip; anything that
        caps the bound, such as ``min(len(video_frames), 10)``, does not.

        Args:
            node: The upper-bound expression.
            env: Local variable name to frame origin.
            source: The frame-list source the range is over.

        Returns:
            True if the bound spans the whole list.
        """
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "len"
            and node.args
        ):
            inner = node.args[0]
            if isinstance(inner, ast.Name):
                origin = env.get(inner.id)
                return origin is not None and origin.kind == "list" and origin.source == source
            return False
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Sub, ast.Add)):
            return self._is_full_length(node.left, env, source) or self._is_full_length(
                node.right, env, source
            )
        return False

    def _length_source(self, args: list[ast.expr], env: dict[str, FrameOrigin]) -> str | None:
        """Find a frame-list source inside ``len(...)`` calls in an argument list.

        Args:
            args: Call arguments to scan.
            env: Local variable name to frame origin.

        Returns:
            The frame-list source name, or ``None``.
        """
        for arg in args:
            for node in ast.walk(arg):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "len"
                    and node.args
                ):
                    inner = node.args[0]
                    if isinstance(inner, ast.Name):
                        origin = env.get(inner.id)
                        if origin is not None and origin.kind == "list":
                            return origin.source
        return None

    # -- expression evaluation ------------------------------------------------------

    def _eval(
        self,
        node: ast.expr,
        env: dict[str, FrameOrigin],
        method: str,
        via: tuple[str, ...],
    ) -> FrameOrigin | None:
        """Evaluate an expression for frame provenance, recording accesses on the way.

        Args:
            node: Expression node.
            env: Local variable name to frame origin.
            method: Name of the method being walked.
            via: Call chain that reached this method.

        Returns:
            The frame origin of the expression, or ``None`` if it carries no frames.
        """
        if isinstance(node, ast.Name):
            origin = env.get(node.id)
            if origin is not None and origin.kind == "frame" and origin.source in FRAME_PARAMS:
                self._record(origin.source, "frame_param_read", node.id, node, method, via)
            return origin

        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            if isinstance(node.operand, ast.Name):
                return None
            self._eval(node.operand, env, method, via)
            return None

        if isinstance(node, ast.Compare) and self._is_none_guard(node):
            if not isinstance(node.left, ast.Name):
                self._eval(node.left, env, method, via)
            return None

        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub):
            left = self._eval(node.left, env, method, via)
            right = self._eval(node.right, env, method, via)
            self._note_pixel_compare(left, right, node, method, via)
            return left or right

        if isinstance(node, ast.Subscript):
            return self._eval_subscript(node, env, method, via)

        if isinstance(node, ast.Call):
            return self._eval_call(node, env, method, via)

        if isinstance(node, ast.IfExp):
            self._eval(node.test, env, method, via)
            body = self._eval(node.body, env, method, via)
            orelse = self._eval(node.orelse, env, method, via)
            return body or orelse

        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            comp_env = dict(env)
            iter_origins: list[FrameOrigin | None] = []
            for gen in node.generators:
                iter_origins.append(self._bind_loop(gen.target, gen.iter, comp_env, method, via))
                for cond in gen.ifs:
                    self._eval(cond, comp_env, method, via)
            if isinstance(node, ast.DictComp):
                self._eval(node.key, comp_env, method, via)
                self._eval(node.value, comp_env, method, via)
                return None
            elt = self._eval(node.elt, comp_env, method, via)
            index_src = next(
                (o for o in iter_origins if o is not None and o.kind == "index_list"), None
            )
            if index_src is not None and elt is None:
                return index_src
            if elt is not None and elt.kind == "frame":
                return FrameOrigin(elt.source, "list", "partial", _unparse(node))
            return None

        if isinstance(node, (ast.List, ast.Tuple)) and node.elts:
            source = self._length_source(list(node.elts), env)
            for child in node.elts:
                self._eval(child, env, method, via)
            if source is not None:
                return FrameOrigin(source, "index_list", "strided_range", _unparse(node))
            return None

        if isinstance(node, ast.Attribute):
            self._eval(node.value, env, method, via)
            return None

        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.expr):
                self._eval(child, env, method, via)
        return None

    def _eval_subscript(
        self,
        node: ast.Subscript,
        env: dict[str, FrameOrigin],
        method: str,
        via: tuple[str, ...],
    ) -> FrameOrigin | None:
        """Evaluate a subscript, recording the frame access it performs.

        Args:
            node: The subscript node.
            env: Local variable name to frame origin.
            method: Name of the method being walked.
            via: Call chain that reached this method.

        Returns:
            The frame origin of the subscript result, or ``None``.
        """
        base = self._eval(node.value, env, method, via)
        index = node.slice

        if base is not None and base.kind == "index_list":
            if isinstance(index, ast.Slice):
                self._eval_slice_parts(index, env, method, via)
                return base
            self._eval(index, env, method, via)
            return FrameOrigin(base.source, "index", base.detail, _unparse(node))

        if base is None or base.kind != "list":
            if isinstance(index, ast.expr):
                self._eval(index, env, method, via)
            return None

        expr = _unparse(node)
        subset_is_all = base.detail == "all"

        if isinstance(index, ast.Slice):
            self._eval_slice_parts(index, env, method, via)
            if index.step is not None:
                self._record(base.source, "slice_strided", expr, node, method, via)
                return FrameOrigin(base.source, "list", "strided", expr)
            if index.lower is None and index.upper is None:
                self._record(base.source, "slice_full", expr, node, method, via)
                return FrameOrigin(base.source, "list", base.detail, expr)
            self._record(base.source, "slice_partial", expr, node, method, via)
            return FrameOrigin(base.source, "list", "partial", expr)

        self._eval(index, env, method, via)
        literal = _const_int(index)
        if literal is not None:
            if not subset_is_all:
                kind = "index_on_subset"
            elif literal == 0:
                kind = "index_first"
            elif literal == -1:
                kind = "index_final"
            else:
                kind = "index_literal"
            self._record(base.source, kind, expr, node, method, via)
            return FrameOrigin(base.source, "frame", kind, expr)

        index_shape = self._index_shape(index, env)
        if index_shape is not None:
            shape = {
                "full_range": "index_loop_var_full",
                "strided_range": "index_loop_var_strided",
                "partial_range": "index_loop_var_partial",
            }.get(index_shape, "index_loop_var_unknown")
            if not subset_is_all:
                shape = "index_on_subset"
            self._record(base.source, shape, expr, node, method, via)
            return FrameOrigin(base.source, "frame", shape, expr)

        if self._mentions_len(index):
            self._record(base.source, "index_computed", expr, node, method, via)
            return FrameOrigin(base.source, "frame", "index_computed", expr)

        self._record(base.source, "index_unknown", expr, node, method, via)
        return FrameOrigin(base.source, "frame", "index_unknown", expr)

    def _eval_slice_parts(
        self,
        index: ast.Slice,
        env: dict[str, FrameOrigin],
        method: str,
        via: tuple[str, ...],
    ) -> None:
        """Evaluate the bound expressions of a slice.

        Args:
            index: The slice node.
            env: Local variable name to frame origin.
            method: Name of the method being walked.
            via: Call chain that reached this method.
        """
        for part in (index.lower, index.upper, index.step):
            if part is not None:
                self._eval(part, env, method, via)

    def _note_pixel_compare(
        self,
        left: FrameOrigin | None,
        right: FrameOrigin | None,
        node: ast.AST,
        method: str,
        via: tuple[str, ...],
    ) -> None:
        """Record a raw pixel difference taken between a generated and a GT frame.

        This is the appearance-identity test: a family that reduces such a difference to a
        scalar scores pixel equality with the ground-truth render, so any restaging that
        changes appearance fails it regardless of whether the reasoning is right.

        Args:
            left: Origin of the left operand.
            right: Origin of the right operand.
            node: The differencing node.
            method: Method the difference occurs in.
            via: Call chain that reached the method.
        """
        if left is None or right is None:
            return
        if left.kind != "frame" or right.kind != "frame":
            return
        sources = {left.source, right.source}
        generated = sources & set(FRAME_LIST_PARAMS)
        reference = sources & set(FRAME_PARAMS)
        if not (generated and reference):
            return
        self.pixel_compares.append(
            {
                "expr": _unparse(node),
                "line": getattr(node, "lineno", -1),
                "method": method,
                "via": list(via),
                "generated": sorted(generated),
                "reference": sorted(reference),
            }
        )

    @staticmethod
    def _is_none_guard(node: ast.Compare) -> bool:
        """Report whether a comparison is a bare ``x is None`` liveness guard.

        Such a guard does not read the frame it names, so counting it as a read would
        over-report which ground-truth inputs a family actually scores against.

        Args:
            node: The comparison node.

        Returns:
            True if this is an ``is None`` / ``is not None`` test.
        """
        return (
            len(node.ops) == 1
            and isinstance(node.ops[0], (ast.Is, ast.IsNot))
            and isinstance(node.comparators[0], ast.Constant)
            and node.comparators[0].value is None
        )

    def _index_shape(self, node: ast.expr, env: dict[str, FrameOrigin]) -> str | None:
        """Recover the range shape of an index expression such as ``i`` or ``i - 1``.

        Args:
            node: The index expression.
            env: Local variable name to frame origin.

        Returns:
            The range shape, or ``None`` if the expression is not an index variable.
        """
        if isinstance(node, ast.Name):
            origin = env.get(node.id)
            if origin is not None and origin.kind == "index":
                return origin.detail
            return None
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            return self._index_shape(node.left, env) or self._index_shape(node.right, env)
        return None

    @staticmethod
    def _mentions_len(node: ast.AST) -> bool:
        """Report whether an expression calls ``len``.

        Args:
            node: The expression.

        Returns:
            True if a ``len(...)`` call appears anywhere inside.
        """
        return any(
            isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "len"
            for sub in ast.walk(node)
        )

    def _eval_call_args(
        self,
        node: ast.Call,
        env: dict[str, FrameOrigin],
        method: str,
        via: tuple[str, ...],
    ) -> list[FrameOrigin | None]:
        """Evaluate every argument of a call.

        Args:
            node: The call node.
            env: Local variable name to frame origin.
            method: Name of the method being walked.
            via: Call chain that reached this method.

        Returns:
            The frame origin of each positional argument, in order.
        """
        origins = [self._eval(arg, env, method, via) for arg in node.args]
        for kw in node.keywords:
            self._eval(kw.value, env, method, via)
        return origins

    def _eval_call(
        self,
        node: ast.Call,
        env: dict[str, FrameOrigin],
        method: str,
        via: tuple[str, ...],
    ) -> FrameOrigin | None:
        """Evaluate a call, resolving ``self._helper`` into the callee's own body.

        Args:
            node: The call node.
            env: Local variable name to frame origin.
            method: Name of the method being walked.
            via: Call chain that reached this method.

        Returns:
            ``None`` -- return values are not tracked as frame origins.
        """
        receiver_origin: FrameOrigin | None = None
        if isinstance(node.func, ast.Attribute):
            receiver = node.func.value
            if not (isinstance(receiver, ast.Name) and receiver.id == "self"):
                receiver_origin = self._eval(receiver, env, method, via)

        if isinstance(node.func, ast.Name) and node.func.id == "len" and node.args:
            inner = self._eval(node.args[0], env, method, via)
            if inner is not None and inner.kind == "list":
                self._record(inner.source, "len_only", _unparse(node), node, method, via)
            return None

        builtin = node.func.id if isinstance(node.func, ast.Name) else ""
        if builtin in _PASSTHROUGH_ITERS or builtin == "enumerate":
            origins = self._eval_call_args(node, env, method, via)
            inner = next((o for o in origins if o is not None and o.kind == "list"), None)
            if inner is None:
                return None
            if builtin == "enumerate":
                return FrameOrigin(inner.source, "enumerate", inner.detail, _unparse(node))
            return inner

        name = node.func.attr if isinstance(node.func, ast.Attribute) else builtin
        if name in _FRAME_PRESERVING:
            origins = [receiver_origin] + self._eval_call_args(node, env, method, via)
            return next((o for o in origins if o is not None and o.kind == "frame"), None)

        if name == "absdiff":
            origins = self._eval_call_args(node, env, method, via)
            if len(origins) >= 2:
                self._note_pixel_compare(origins[0], origins[1], node, method, via)
            return next((o for o in origins if o is not None and o.kind == "frame"), None)

        path = _attr_path(node.func)
        if path.rsplit(".", 1)[-1] in _INDEX_BUILDERS:
            source = self._length_source(node.args, env)
            self._eval_call_args(node, env, method, via)
            if source is not None:
                return FrameOrigin(source, "index_list", "strided_range", _unparse(node))
            return None

        arg_origins = self._eval_call_args(node, env, method, via)
        callee = self._resolve_self_method(node.func)

        if callee is not None and callee in self.methods:
            self._descend(callee, node, arg_origins, method, via)
            return None

        list_args = [o for o in arg_origins if o is not None and o.kind == "list"]
        if list_args:
            target = _attr_path(node.func) or _unparse(node.func)
            for origin in list_args:
                self._record(
                    origin.source, "whole_list_to_unresolved", _unparse(node), node, method, via
                )
            self.unresolved.append(
                {
                    "call": target,
                    "expr": _unparse(node),
                    "line": getattr(node, "lineno", -1),
                    "method": method,
                    "via": list(via),
                    "reason": "whole frame list passed to a call the walk cannot resolve",
                }
            )
        return None

    @staticmethod
    def _resolve_self_method(func: ast.expr) -> str | None:
        """Return the method name of a ``self.<name>`` call target.

        Args:
            func: The call's function node.

        Returns:
            The method name, or ``None`` if the target is not a ``self`` attribute.
        """
        if (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "self"
        ):
            return func.attr
        return None

    def _descend(
        self,
        callee: str,
        node: ast.Call,
        arg_origins: list[FrameOrigin | None],
        method: str,
        via: tuple[str, ...],
    ) -> None:
        """Walk into a resolved helper with its parameters bound to the caller's origins.

        Args:
            callee: Name of the method being entered.
            node: The call node.
            arg_origins: Frame origins of the positional arguments.
            method: Caller method name.
            via: Call chain that reached the caller.
        """
        self.reachable.add(callee)
        chain = via + (method,)
        if callee in chain or len(chain) > _MAX_DEPTH:
            if len(chain) > _MAX_DEPTH:
                self.unresolved.append(
                    {
                        "call": f"self.{callee}",
                        "expr": _unparse(node),
                        "line": getattr(node, "lineno", -1),
                        "method": method,
                        "via": list(via),
                        "reason": "call depth limit reached",
                    }
                )
            return

        func = self.methods[callee]
        params = [a.arg for a in func.args.args]
        if params and params[0] == "self":
            params = params[1:]
        callee_env: dict[str, FrameOrigin] = {}
        for name, origin in zip(params, arg_origins):
            if origin is not None:
                callee_env[name] = origin
        for kw in node.keywords:
            if kw.arg:
                origin = self._eval(kw.value, {}, method, via)
                if origin is not None:
                    callee_env[kw.arg] = origin
        self._walk_body(func.body, callee_env, callee, chain)

    def _record(
        self,
        source: str,
        kind: str,
        expr: str,
        node: ast.AST,
        method: str,
        via: tuple[str, ...],
    ) -> None:
        """Record one frame access.

        Args:
            source: Originating parameter.
            kind: Access kind.
            expr: Source text of the access.
            node: Node the access came from, for its line number.
            method: Method the access occurs in.
            via: Call chain that reached the method.
        """
        self.accesses.add(
            FrameAccess(
                source=source,
                kind=kind,
                expr=expr,
                line=getattr(node, "lineno", -1),
                method=method,
                via=via,
            )
        )


def classify_frame_coverage(accesses: list[FrameAccess], sources: tuple[str, ...]) -> str:
    """Reduce recorded accesses over the given sources to one coverage label.

    Precedence is deliberate: anything unresolved wins, so the label errs toward
    ``unknown`` rather than a confident wrong answer; then whole-clip, then subset, then
    the endpoint labels.

    Args:
        accesses: Recorded accesses.
        sources: Which origin parameters to consider.

    Returns:
        One of ``all_frames`` / ``sampled_frames`` / ``first_and_final`` /
        ``final_frame_only`` / ``first_frame_only`` / ``unknown``.
    """
    kinds = {a.kind for a in accesses if a.source in sources}
    if kinds & _COVER_UNKNOWN:
        return "unknown"
    if kinds & _COVER_ALL:
        return "all_frames"
    if kinds & _COVER_SAMPLED:
        return "sampled_frames"
    first = "index_first" in kinds
    final = "index_final" in kinds
    if first and final:
        return "first_and_final"
    if final:
        return "final_frame_only"
    if first:
        return "first_frame_only"
    return "unknown"


def _classify_including_gt(
    accesses: list[FrameAccess], gt_inputs: list[str], video_class: str
) -> str:
    """Fold the GT reference frames into the coverage label.

    Args:
        accesses: Recorded accesses.
        gt_inputs: GT reference parameters that are read.
        video_class: Coverage over the generated clip alone.

    Returns:
        The combined coverage label.
    """
    if video_class in ("all_frames", "sampled_frames", "unknown"):
        return video_class
    kinds = {a.kind for a in accesses if a.source in FRAME_LIST_PARAMS}
    first = "index_first" in kinds or "gt_first_frame" in gt_inputs
    final = "index_final" in kinds or "gt_final_frame" in gt_inputs
    if first and final:
        return "first_and_final"
    if final:
        return "final_frame_only"
    if first:
        return "first_frame_only"
    return "unknown"


def _tolerance_bucket(expr: str) -> str:
    """Bucket a comparison by what the compared quantity appears to be.

    Args:
        expr: Source text of the comparison.

    Returns:
        ``distance`` / ``area`` / ``ratio`` / ``count`` / ``score`` / ``colour`` / ``other``.
    """
    low = expr.lower()
    if any(w in low for w in ("dist", "radius", "_x", "_y", "dx", "dy", "offset", "pixel")):
        return "distance"
    if "area" in low or "contourarea" in low:
        return "area"
    if any(w in low for w in ("ratio", "iou", "overlap", "fraction", "pct", "percent")):
        return "ratio"
    if any(w in low for w in ("len(", "count", "num_", "n_")):
        return "count"
    if any(w in low for w in ("score", "sim", "corr", "conf")):
        return "score"
    if any(w in low for w in ("hue", "hsv", "color", "colour", "sat", "rgb", "bgr", "gray")):
        return "colour"
    return "other"


class ColourAndToleranceScanner:
    """Scan the reachable methods of one evaluator for colour and tolerance literals."""

    def __init__(self, methods: dict[str, ast.FunctionDef], reachable: set[str]) -> None:
        """Initialise the scanner.

        Args:
            methods: Method name to definition.
            reachable: Method names reachable from the entry point.
        """
        self.methods = methods
        self.reachable = reachable
        self.colour_uses: list[ColourUse] = []
        self.tolerances: list[Tolerance] = []
        self.colour_spaces: set[str] = set()
        self.colour_names: set[str] = set()

    def run(self) -> None:
        """Scan every reachable method."""
        for name in sorted(self.reachable):
            func = self.methods.get(name)
            if func is None:
                continue
            consts = self._literal_env(func)
            self._scan_colour(func, name, consts)
            self._scan_tolerances(func, name)

    @staticmethod
    def _literal_env(func: ast.FunctionDef) -> dict[str, tuple[int, ...]]:
        """Collect local variables bound to 3-element integer literals.

        These are the ``lower_red1 = np.array([0, 100, 100])`` bindings that
        ``cv2.inRange`` is then called with.

        Args:
            func: The method to scan.

        Returns:
            Variable name to integer triple.
        """
        env: dict[str, tuple[int, ...]] = {}
        for node in ast.walk(func):
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if not isinstance(target, ast.Name):
                continue
            triple = ColourAndToleranceScanner._triple(node.value)
            if triple is not None:
                env[target.id] = triple
        return env

    @staticmethod
    def _triple(node: ast.AST) -> tuple[int, ...] | None:
        """Extract a 3- or 4-element integer literal, unwrapping ``np.array(...)``.

        Args:
            node: Candidate node.

        Returns:
            The integer tuple, or ``None``.
        """
        if isinstance(node, ast.Call) and _attr_path(node.func).endswith("array") and node.args:
            return ColourAndToleranceScanner._triple(node.args[0])
        if isinstance(node, (ast.List, ast.Tuple)) and len(node.elts) in (3, 4):
            values = [_const_int(e) for e in node.elts]
            if all(v is not None for v in values):
                return tuple(int(v) for v in values)  # type: ignore[arg-type]
        return None

    def _resolve_bound(
        self, node: ast.AST, consts: dict[str, tuple[int, ...]]
    ) -> tuple[int, ...] | None:
        """Resolve an ``inRange`` bound to a literal triple where possible.

        Args:
            node: The bound expression.
            consts: Local literal bindings.

        Returns:
            The integer tuple, or ``None`` if the bound is not statically known.
        """
        direct = self._triple(node)
        if direct is not None:
            return direct
        if isinstance(node, ast.Name):
            return consts.get(node.id)
        return None

    def _scan_colour(
        self, func: ast.FunctionDef, method: str, consts: dict[str, tuple[int, ...]]
    ) -> None:
        """Record every colour idiom in one method.

        Args:
            func: The method to scan.
            method: Its name.
            consts: Local literal bindings.
        """
        for node in ast.walk(func):
            if isinstance(node, ast.Call):
                path = _attr_path(node.func)
                if path.endswith("cvtColor") and len(node.args) >= 2:
                    code = _attr_path(node.args[1])
                    space = code.rsplit("2", 1)[-1] if "2" in code else "unknown"
                    if space:
                        self.colour_spaces.add(space)
                    continue
                if path.endswith("inRange") and len(node.args) >= 3:
                    lower = self._resolve_bound(node.args[1], consts)
                    upper = self._resolve_bound(node.args[2], consts)
                    values: tuple[Any, ...] = tuple(v for v in (lower, upper) if v is not None)
                    self.colour_uses.append(
                        ColourUse(
                            kind="hsv_inrange" if "HSV" in self.colour_spaces else "inrange",
                            colour_space="HSV" if "HSV" in self.colour_spaces else "unknown",
                            values=values,
                            names=(),
                            expr=_unparse(node),
                            line=getattr(node, "lineno", -1),
                            method=method,
                        )
                    )
                    continue

            if isinstance(node, ast.Dict):
                names = tuple(
                    k.value
                    for k in node.keys
                    if isinstance(k, ast.Constant)
                    and isinstance(k.value, str)
                    and k.value.lower() in COLOUR_NAMES
                )
                if names:
                    self.colour_names.update(n.lower() for n in names)
                    self.colour_uses.append(
                        ColourUse(
                            kind="named_colour_map",
                            colour_space="HSV" if "HSV" in self.colour_spaces else "unknown",
                            values=(),
                            names=names,
                            expr=_unparse(node),
                            line=getattr(node, "lineno", -1),
                            method=method,
                        )
                    )
                continue

            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value.lower() in COLOUR_NAMES:
                    self.colour_names.add(node.value.lower())

            if isinstance(node, (ast.List, ast.Tuple)):
                triple = self._triple(node)
                if triple is not None and all(0 <= v <= 255 for v in triple):
                    self.colour_uses.append(
                        ColourUse(
                            kind="literal_triple",
                            colour_space="HSV" if "HSV" in self.colour_spaces else "BGR",
                            values=(triple,),
                            names=(),
                            expr=_unparse(node),
                            line=getattr(node, "lineno", -1),
                            method=method,
                        )
                    )

    def _scan_tolerances(self, func: ast.FunctionDef, method: str) -> None:
        """Record every numeric comparison literal and tolerance keyword in one method.

        Args:
            func: The method to scan.
            method: Its name.
        """
        for node in ast.walk(func):
            if isinstance(node, ast.Compare):
                expr = _unparse(node)
                operands = [node.left] + list(node.comparators)
                for op, operand in zip(node.ops, node.comparators):
                    del operand
                    for candidate in operands:
                        value = _const_number(candidate)
                        if value is None:
                            continue
                        self.tolerances.append(
                            Tolerance(
                                value=value,
                                op=type(op).__name__,
                                expr=expr,
                                bucket=_tolerance_bucket(expr),
                                line=getattr(node, "lineno", -1),
                                method=method,
                            )
                        )
                    break
            elif isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg in ("atol", "rtol", "thresh", "threshold", "eps", "tol"):
                        value = _const_number(kw.value)
                        if value is not None:
                            self.tolerances.append(
                                Tolerance(
                                    value=value,
                                    op=kw.arg,
                                    expr=_unparse(node),
                                    bucket=_tolerance_bucket(_unparse(node)),
                                    line=getattr(node, "lineno", -1),
                                    method=method,
                                )
                            )


def analyse_return_path(
    entry: ast.FunctionDef | None, weights: dict[str, dict[str, float]]
) -> dict[str, Any]:
    """Describe how the task score is assembled and whether it can reach 1.0.

    Args:
        entry: The ``_evaluate_task_specific`` definition, if present.
        weights: Class weight dicts keyed by attribute name.

    Returns:
        Mapping describing the return structure, the sub-score components, the constant
        values each component can take, and a static upper bound on the score.
    """
    if entry is None:
        return {"kind": "missing", "note": f"class has no {ENTRY_METHOD}"}

    returns: list[dict[str, Any]] = []
    kind = "expression"
    weight_attr: str | None = None
    for node in ast.walk(entry):
        if not isinstance(node, ast.Return) or node.value is None:
            continue
        expr = _unparse(node.value)
        constant = _const_number(node.value)
        returns.append(
            {
                "expr": expr,
                "line": getattr(node, "lineno", -1),
                "constant": constant,
            }
        )
        for attr in WEIGHT_ATTRS:
            if f"self.{attr}" in expr and expr.startswith("sum("):
                kind = "weighted_sum"
                weight_attr = attr

    components: dict[str, dict[str, Any]] = {}
    for node in ast.walk(entry):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not (
            isinstance(target, ast.Subscript)
            and isinstance(target.value, ast.Name)
            and target.value.id == "scores"
            and isinstance(target.slice, ast.Constant)
            and isinstance(target.slice.value, str)
        ):
            continue
        key = target.slice.value
        entry_c = components.setdefault(key, {"constants": [], "has_dynamic": False})
        value = _const_number(node.value)
        if value is None:
            entry_c["has_dynamic"] = True
        else:
            entry_c["constants"].append(value)

    table = weights.get(weight_attr or "", {})
    static_max: float | None = None
    capped: list[str] = []
    if kind == "weighted_sum" and table:
        total = 0.0
        for key, weight in table.items():
            info = components.get(key)
            if info is None:
                best = 1.0
            elif info["has_dynamic"]:
                best = 1.0
            else:
                best = max(info["constants"]) if info["constants"] else 1.0
                if best < 1.0:
                    capped.append(key)
            total += weight * best
        static_max = round(total, 6)

    return {
        "kind": kind,
        "weight_attr": weight_attr,
        "weights": table,
        "weight_sum": round(sum(table.values()), 6) if table else None,
        "components": {
            k: {"constants": sorted(set(v["constants"])), "has_dynamic": v["has_dynamic"]}
            for k, v in sorted(components.items())
        },
        "statically_capped_components": sorted(capped),
        "static_max_score": static_max,
        "can_reach_one": None if static_max is None else static_max >= 1.0 - 1e-9,
        "early_exit_constants": sorted(
            {r["constant"] for r in returns if r["constant"] is not None}
        ),
        "returns": returns,
    }


def _humanise(name: str) -> str:
    """Turn a detector method name into a noun phrase.

    Args:
        name: Method name such as ``_detect_red_markings``.

    Returns:
        A readable phrase such as ``red markings``.
    """
    body = name.lstrip("_")
    for prefix in (
        "detect_",
        "find_",
        "track_",
        "count_",
        "extract_",
        "locate_",
        "get_",
        "measure_",
        "identify_",
        "segment_",
    ):
        if body.startswith(prefix):
            body = body[len(prefix) :]
            break
    return body.replace("_", " ")


_FRAME_PHRASE = {
    "final_frame_only": (
        "only the final frame of the generated clip (video_frames[-1]); every intermediate "
        "frame is unscored"
    ),
    "first_frame_only": "only the first frame of the generated clip (video_frames[0])",
    "first_and_final": (
        "only the first and final frames of the generated clip; every intermediate frame is "
        "unscored"
    ),
    "sampled_frames": "a strided or partial subset of the generated clip",
    "all_frames": "every frame of the generated clip",
    "unknown": "an unresolved set of frames",
}


def _summarise(audit_kwargs: dict[str, Any], detectors: list[str]) -> str:
    """Compose the plain-language answer-bearing-surface summary.

    Args:
        audit_kwargs: The measured fields of the family.
        detectors: Reachable detector-style method names.

    Returns:
        A short paragraph derived entirely from the measured fields.
    """
    parts = [f"Reads {_FRAME_PHRASE[audit_kwargs['frame_class']]}."]

    gt = audit_kwargs["gt_inputs_read"]
    if gt:
        parts.append(f"Compares against {', '.join(gt)}.")
    else:
        parts.append("Uses no ground-truth reference frame.")
    if not audit_kwargs["reads_gt_video"]:
        parts.append("The ground-truth clip (gt_frames) is never read.")

    if detectors:
        shown = ", ".join(_humanise(d) for d in detectors[:5])
        more = "" if len(detectors) <= 5 else f", and {len(detectors) - 5} more"
        parts.append(f"Answer-bearing surface: {shown}{more}.")

    if audit_kwargs["compares_whole_frame_pixels"]:
        parts.append(
            "Scores raw pixel identity against the ground-truth frame, so any change of "
            "appearance fails it regardless of whether the reasoning is correct."
        )

    if audit_kwargs["hardcodes_colour"]:
        names = audit_kwargs["colour_names"]
        space = "/".join(audit_kwargs["colour_spaces"]) or "unknown"
        named = f" ({', '.join(names[:6])})" if names else ""
        parts.append(f"Colour is hardcoded in {space}{named}.")
    elif audit_kwargs["colour_dependence"] == "relative_colour":
        space = "/".join(audit_kwargs["colour_spaces"]) or "unknown"
        parts.append(f"No hardcoded colour, but colour is compared relatively in {space}.")
    elif audit_kwargs["colour_dependence"] == "grayscale_only":
        parts.append("No hardcoded colour: grayscale and geometry only.")
    else:
        parts.append("No colour dependence detected.")

    ret = audit_kwargs["return_path"]
    if ret.get("kind") == "weighted_sum" and ret.get("weights"):
        comps = ", ".join(f"{k} {v}" for k, v in ret["weights"].items())
        parts.append(f"Score = weighted sum of {comps}.")
        if ret.get("can_reach_one") is False:
            parts.append(
                f"Cannot reach 1.0: statically capped at {ret['static_max_score']} by "
                f"constant fallbacks in {', '.join(ret['statically_capped_components'])}."
            )
    else:
        parts.append("Score is a single expression, not a weighted sum.")

    return " ".join(parts)


def _sha256(path: Path) -> str:
    """Hash a file.

    Args:
        path: File to hash.

    Returns:
        Hex sha256 digest.
    """
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_registry(init_path: Path) -> dict[str, Any]:
    """Parse ``evaluators/__init__.py`` for the task/class mapping and metadata.

    Args:
        init_path: Path to the evaluators package ``__init__.py``.

    Returns:
        Mapping with ``task_to_alias``, ``alias_to_class``, ``alias_to_module``,
        ``categories`` and ``ood_prefixes``.
    """
    tree = ast.parse(init_path.read_text(encoding="utf-8"))
    alias_to_class: dict[str, str] = {}
    alias_to_module: dict[str, str] = {}
    task_to_alias: dict[str, str] = {}
    categories: dict[str, str] = {}
    ood_prefixes: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                name = alias.asname or alias.name
                alias_to_class[name] = alias.name
                alias_to_module[name] = node.module
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if not isinstance(target, ast.Name):
                continue
            if target.id == "TASK_EVALUATOR_MAP" and isinstance(node.value, ast.Dict):
                for key, value in zip(node.value.keys, node.value.values):
                    if isinstance(key, ast.Constant) and isinstance(value, ast.Name):
                        task_to_alias[str(key.value)] = value.id
            elif target.id == "TASK_CATEGORY_MAP" and isinstance(node.value, ast.Dict):
                for key, value in zip(node.value.keys, node.value.values):
                    if isinstance(key, ast.Constant) and isinstance(value, ast.Constant):
                        categories[str(key.value)] = str(value.value)
            elif target.id == "OUT_OF_DOMAIN_PREFIXES" and isinstance(node.value, ast.List):
                ood_prefixes = [
                    str(e.value) for e in node.value.elts if isinstance(e, ast.Constant)
                ]

    return {
        "task_to_alias": task_to_alias,
        "alias_to_class": alias_to_class,
        "alias_to_module": alias_to_module,
        "categories": categories,
        "ood_prefixes": ood_prefixes,
    }


def _collect_classes(
    path: Path,
) -> tuple[dict[str, ast.ClassDef], dict[str, dict[str, ast.FunctionDef]]]:
    """Parse one evaluator part file into its classes and their methods.

    Args:
        path: Path to the part file.

    Returns:
        ``(classes, methods_by_class)``.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    classes: dict[str, ast.ClassDef] = {}
    methods: dict[str, dict[str, ast.FunctionDef]] = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            classes[node.name] = node
            methods[node.name] = {
                m.name: m
                for m in node.body
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                and isinstance(m, ast.FunctionDef)
            }
    return classes, methods


def _class_weights(node: ast.ClassDef) -> dict[str, dict[str, float]]:
    """Read the class-level weight dictionaries.

    Args:
        node: The class definition.

    Returns:
        Attribute name to component/weight mapping.
    """
    out: dict[str, dict[str, float]] = {}
    for stmt in node.body:
        if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
            continue
        target = stmt.targets[0]
        if not (isinstance(target, ast.Name) and target.id in WEIGHT_ATTRS):
            continue
        if not isinstance(stmt.value, ast.Dict):
            continue
        table: dict[str, float] = {}
        for key, value in zip(stmt.value.keys, stmt.value.values):
            number = _const_number(value)
            if isinstance(key, ast.Constant) and number is not None:
                table[str(key.value)] = number
        out[target.id] = table
    return out


def _bench_index(bench_root: Path | None) -> dict[str, int]:
    """Count sample directories per task directory under the bench root.

    Only directories whose name carries a family code are counted, so sibling working
    directories on the same PVC -- ``plan_text``, ``vlm_cache`` and per-run caches -- are
    not mistaken for bench tasks.

    Args:
        bench_root: Bench root, or ``None`` to skip.

    Returns:
        Task directory name to sample count.
    """
    if bench_root is None or not bench_root.is_dir():
        return {}
    index: dict[str, int] = {}
    for split_dir in sorted(bench_root.iterdir()):
        if not split_dir.is_dir():
            continue
        for task_dir in sorted(split_dir.iterdir()):
            if task_dir.is_dir() and _FAMILY_RE.match(task_dir.name):
                index[task_dir.name] = sum(1 for p in task_dir.iterdir() if p.is_dir())
    return index


def analyse_evaluators(
    evalkit_root: str | Path,
    bench_root: str | Path | None = None,
    max_tolerances: int = 60,
) -> dict[str, Any]:
    """Audit every VBVR-EvalKit task evaluator by static analysis.

    Args:
        evalkit_root: Root of the VBVR-EvalKit checkout.
        bench_root: Optional bench root used to cross-reference task directories.
        max_tolerances: Maximum tolerance records kept per family.

    Returns:
        The audit report, ready to serialise as JSON.

    Raises:
        FileNotFoundError: If the evaluators package cannot be found.
    """
    root = Path(evalkit_root)
    pkg = root / "vbvr_bench" / "evaluators"
    init_path = pkg / "__init__.py"
    if not init_path.is_file():
        raise FileNotFoundError(f"no evaluators package at {pkg}")

    registry = parse_registry(init_path)
    bench = _bench_index(Path(bench_root) if bench_root else None)

    part_paths = sorted(p for p in pkg.glob("*.py") if p.name != "__init__.py")
    skipped: list[dict[str, str]] = []
    for extra in sorted(pkg.glob("*.py.*")):
        skipped.append(
            {
                "file": extra.name,
                "reason": "not a .py module; excluded from the audit",
                "sha256": _sha256(extra),
            }
        )

    classes: dict[str, ast.ClassDef] = {}
    methods: dict[str, dict[str, ast.FunctionDef]] = {}
    file_of_class: dict[str, str] = {}
    hashes: dict[str, str] = {"__init__.py": _sha256(init_path)}
    for path in part_paths:
        hashes[path.name] = _sha256(path)
        file_classes, file_methods = _collect_classes(path)
        for name, node in file_classes.items():
            classes[name] = node
            methods[name] = file_methods[name]
            file_of_class[name] = path.name

    base_methods = methods.get("BaseEvaluator", {})

    families: list[FamilyAudit] = []
    problems: list[dict[str, str]] = []

    for task_dir, alias in sorted(registry["task_to_alias"].items()):
        class_name = registry["alias_to_class"].get(alias, alias)
        node = classes.get(class_name)
        if node is None:
            problems.append(
                {"task_dir": task_dir, "problem": f"class {class_name} not found in any part file"}
            )
            continue

        own = methods.get(class_name, {})
        resolvable = dict(base_methods)
        resolvable.update(own)

        flow = FrameFlowAnalyser(resolvable, class_name)
        flow.run()
        accesses = sorted(flow.accesses, key=lambda a: (a.line, a.kind, a.expr))

        gt_inputs = sorted(
            {
                a.source
                for a in accesses
                if a.source in FRAME_PARAMS and a.kind == "frame_param_read"
            }
        )

        frame_class = classify_frame_coverage(accesses, FRAME_LIST_PARAMS)
        frame_class_gt = _classify_including_gt(accesses, gt_inputs, frame_class)
        reads_gt_video = any(a.source == "gt_frames" for a in accesses)

        scanner = ColourAndToleranceScanner(resolvable, flow.reachable)
        scanner.run()
        hardcodes = bool(
            [
                c
                for c in scanner.colour_uses
                if c.kind in ("hsv_inrange", "inrange", "named_colour_map", "literal_triple")
            ]
            or scanner.colour_names
        )
        non_gray = {s for s in scanner.colour_spaces if s not in ("GRAY", "unknown")}
        if hardcodes:
            dependence = "hardcoded_colour"
        elif non_gray:
            dependence = "relative_colour"
        elif "GRAY" in scanner.colour_spaces:
            dependence = "grayscale_only"
        else:
            dependence = "none"

        all_scanner = ColourAndToleranceScanner(own, set(own))
        all_scanner.run()
        hardcodes_anywhere = bool(
            [
                c
                for c in all_scanner.colour_uses
                if c.kind in ("hsv_inrange", "inrange", "named_colour_map", "literal_triple")
            ]
            or all_scanner.colour_names
        )
        colour_space_anywhere = bool(
            {sp for sp in all_scanner.colour_spaces if sp not in ("GRAY", "unknown")}
        )

        weights = _class_weights(node)
        return_path = analyse_return_path(own.get(ENTRY_METHOD), weights)

        detectors = sorted(
            m for m in flow.reachable if any(m.startswith(p) for p in _DETECTOR_PREFIXES)
        )

        family_match = _FAMILY_RE.match(task_dir)
        family_code = family_match.group(1) if family_match else task_dir

        tolerances = sorted(scanner.tolerances, key=lambda t: (t.line, t.value))
        notes: list[str] = []
        if ENTRY_METHOD not in own:
            notes.append(f"{class_name} does not define {ENTRY_METHOD}; it inherits the base stub.")
        if flow.unresolved:
            notes.append(
                f"{len(flow.unresolved)} call(s) received the whole frame list and could not be "
                "resolved; frame class forced to unknown."
            )
        if not reads_gt_video:
            notes.append("gt_frames (the ground-truth clip) is never read by the task score.")

        kwargs: dict[str, Any] = {
            "frame_class": frame_class,
            "gt_inputs_read": gt_inputs,
            "reads_gt_video": reads_gt_video,
            "hardcodes_colour": hardcodes,
            "colour_dependence": dependence,
            "colour_names": sorted(scanner.colour_names),
            "colour_spaces": sorted(scanner.colour_spaces),
            "return_path": return_path,
            "compares_whole_frame_pixels": bool(flow.pixel_compares),
        }

        families.append(
            FamilyAudit(
                family=family_code,
                task_dir=task_dir,
                evaluator_class=class_name,
                registry_alias=alias,
                part_file=file_of_class[class_name],
                line_span=(node.lineno, getattr(node, "end_lineno", node.lineno)),
                split="Out_of_Domain"
                if any(task_dir.startswith(p) for p in registry["ood_prefixes"])
                else "In_Domain",
                category=registry["categories"].get(task_dir, "Unknown"),
                bench_present=(task_dir in bench) if bench else None,
                bench_samples=bench.get(task_dir) if bench else None,
                frame_class=frame_class,
                frame_class_including_gt=frame_class_gt,
                frame_evidence=accesses,
                gt_inputs_read=gt_inputs,
                reads_gt_video=reads_gt_video,
                unresolved_calls=flow.unresolved,
                reachable_methods=sorted(flow.reachable),
                pixel_compares=flow.pixel_compares,
                compares_whole_frame_pixels=bool(flow.pixel_compares),
                hardcodes_colour_anywhere_in_class=hardcodes_anywhere,
                uses_colour_space_anywhere_in_class=colour_space_anywhere,
                colour_uses=scanner.colour_uses,
                hardcodes_colour=hardcodes,
                colour_dependence=dependence,
                colour_spaces=sorted(scanner.colour_spaces),
                colour_names=sorted(scanner.colour_names),
                tolerances=tolerances[:max_tolerances],
                tolerance_count=len(scanner.tolerances),
                return_path=return_path,
                answer_bearing_surface=_summarise(kwargs, detectors),
                notes=notes,
            )
        )

    corpus = _corpus_summary(families, bench, registry, problems, skipped)

    return {
        "schema": SCHEMA,
        "generated_from": {
            "evalkit_root": str(root),
            "bench_root": str(bench_root) if bench_root else None,
            "evaluators_package": str(pkg),
            "file_sha256": hashes,
            "skipped_files": skipped,
            "entry_method": ENTRY_METHOD,
            "note": (
                "run_evaluation.py passes task_specific_only=True, so only "
                f"{ENTRY_METHOD} reaches mean_score; the 5-dimension blend is not used."
            ),
        },
        "families": [f.to_dict() for f in families],
        "corpus": corpus,
    }


def _corpus_summary(
    families: list[FamilyAudit],
    bench: dict[str, int],
    registry: dict[str, Any],
    problems: list[dict[str, str]],
    skipped: list[dict[str, str]],
) -> dict[str, Any]:
    """Aggregate the per-family audits into corpus-level counts.

    Args:
        families: The per-family audits.
        bench: Task directory to sample count.
        registry: Parsed registry.
        problems: Families that could not be analysed.
        skipped: Files excluded from the audit.

    Returns:
        Corpus-level counts, including the re-derived colour claim check.
    """
    total = len(families)

    def _count(key: str) -> dict[str, int]:
        out: dict[str, int] = {}
        for fam in families:
            out[getattr(fam, key)] = out.get(getattr(fam, key), 0) + 1
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))

    colour_n = sum(1 for f in families if f.hardcodes_colour)
    colour_naive = sum(1 for f in families if f.hardcodes_colour_anywhere_in_class)
    colour_space_n = sum(1 for f in families if f.uses_colour_space_anywhere_in_class)
    claim = 86
    capped = [f.family for f in families if f.return_path.get("can_reach_one") is False]
    unknown = [f.family for f in families if f.frame_class == "unknown"]

    registry_tasks = set(registry["task_to_alias"])
    bench_tasks = set(bench)

    return {
        "n_families": total,
        "frame_class_counts": _count("frame_class"),
        "frame_class_including_gt_counts": _count("frame_class_including_gt"),
        "colour_dependence_counts": _count("colour_dependence"),
        "split_counts": _count("split"),
        "families_reading_gt_video": [f.family for f in families if f.reads_gt_video],
        "pixel_identity_check": {
            "families": [f.family for f in families if f.compares_whole_frame_pixels],
            "n": sum(1 for f in families if f.compares_whole_frame_pixels),
            "note": (
                "these families difference the generated frame against the ground-truth "
                "frame pixel-for-pixel; a natural restaging changes every pixel, so they "
                "score near zero however correct the reasoning is"
            ),
        },
        "families_with_unresolved_calls": unknown,
        "colour_claim_check": {
            "claim": f"{claim} of 100 evaluators hardcode colour",
            "measured_total": total,
            "converts_to_colour_space_anywhere_in_class": colour_space_n,
            "hardcodes_colour_anywhere_in_class": colour_naive,
            "hardcodes_colour_reachable_from_score": colour_n,
            "verdict": "CONFIRMED" if colour_n == claim else "CORRECTED",
            "reconciliation": (
                f"The quoted {claim} is reproducible, but it counts the wrong thing: exactly "
                f"{colour_space_n} of {total} classes convert to a non-grayscale colour space "
                "somewhere in the class body, and that is the figure that has been repeated as "
                f"'{claim} hardcode colour'. Hardcoding a colour VALUE is narrower: "
                f"{colour_naive} classes do it anywhere, and only {colour_n} reach that code "
                f"from {ENTRY_METHOD} -- the only method contributing to mean_score under "
                "task_specific_only. The gap between anywhere and reachable is dead helpers "
                "left behind by rewritten evaluators; the clearest case is O-30, whose colour "
                "detectors are reachable only from a retired _evaluate_task_specific_old. Use "
                f"{colour_n}, not {claim}."
            ),
            "method": (
                "a family counts as hardcoding colour if a method contains a cv2.inRange "
                "bound, a named-colour dict key or string, or a 0-255 three-element literal "
                "triple; 'reachable' restricts that scan to methods reachable from "
                f"{ENTRY_METHOD}"
            ),
        },
        "ceiling_check": {
            "families_that_cannot_reach_1.0": capped,
            "n_capped": len(capped),
            "note": (
                "a family is capped when every assignment to some weighted sub-score is a "
                "constant below 1.0, so the weighted sum has a static maximum under 1.0; this "
                "is a lower bound on the causes of EvalKit's ~0.92 empirical ceiling"
            ),
        },
        "registry_vs_bench": {
            "n_registry_tasks": len(registry_tasks),
            "n_bench_task_dirs": len(bench_tasks),
            "in_registry_not_on_disk": sorted(registry_tasks - bench_tasks) if bench else [],
            "on_disk_not_in_registry": sorted(bench_tasks - registry_tasks) if bench else [],
            "total_bench_samples": sum(bench.values()) if bench else None,
        },
        "unanalysable": problems,
        "skipped_files": skipped,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser.

    Returns:
        The configured parser.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--evalkit-root",
        default="/outputs/tools/VBVR-EvalKit",
        help="root of the VBVR-EvalKit checkout",
    )
    parser.add_argument(
        "--bench-root",
        default="/outputs/vbvr-bench",
        help="bench root used to cross-reference task directories (pass '' to skip)",
    )
    parser.add_argument("--out", required=True, help="path to write the JSON report to")
    parser.add_argument(
        "--max-tolerances",
        type=int,
        default=60,
        help="maximum tolerance records kept per family",
    )
    return parser


def main() -> int:
    """Run the audit from the command line.

    Returns:
        Process exit code.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = build_parser().parse_args()

    report = analyse_evaluators(
        args.evalkit_root,
        args.bench_root or None,
        max_tolerances=args.max_tolerances,
    )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=False), encoding="utf-8")

    corpus = report["corpus"]
    logger.info("audited %d families -> %s", corpus["n_families"], out)
    logger.info("frame classes: %s", corpus["frame_class_counts"])
    logger.info("colour claim: %s", corpus["colour_claim_check"])
    logger.info("cannot reach 1.0: %d families", corpus["ceiling_check"]["n_capped"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
