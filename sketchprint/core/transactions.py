"""Atomic FreeCAD transaction and PostAdjust controller (RNF-005, RNF-006, headless)."""

from __future__ import annotations

from contextlib import contextmanager
import sys
from typing import Any, Callable, Iterator, Optional


class TransactionError(RuntimeError):
    """Raised when a transaction or PostAdjust operation cannot be completed safely."""


class TransactionManager:
    """Wraps FreeCAD Document openTransaction/commitTransaction/abortTransaction safely."""

    def __init__(self) -> None:
        self._active_doc: Any = None
        self._active_name: Optional[str] = None

    @property
    def is_open(self) -> bool:
        return self._active_doc is not None

    @property
    def active_name(self) -> Optional[str]:
        return self._active_name

    def open_transaction(self, doc: Any, name: str) -> None:
        if self._active_doc is not None:
            raise TransactionError(
                f"Transaction {self._active_name!r} is already open; cannot open {name!r}"
            )
        if doc is not None and hasattr(doc, "openTransaction"):
            doc.openTransaction(name)
        self._active_doc = doc
        self._active_name = name

    def commit_transaction(self, doc: Any = None) -> None:
        target = doc if doc is not None else self._active_doc
        try:
            if target is not None:
                if hasattr(target, "recompute"):
                    target.recompute()
                if hasattr(target, "commitTransaction"):
                    target.commitTransaction()
            fc = sys.modules.get("FreeCAD")
            if fc is not None and hasattr(fc, "closeActiveTransaction"):
                try:
                    fc.closeActiveTransaction(False)
                except Exception:
                    pass
        finally:
            self._active_doc = None
            self._active_name = None

    def abort_transaction(self, doc: Any = None) -> None:
        target = doc if doc is not None else self._active_doc
        try:
            if target is not None and hasattr(target, "abortTransaction"):
                target.abortTransaction()
            fc = sys.modules.get("FreeCAD")
            if fc is not None and hasattr(fc, "closeActiveTransaction"):
                try:
                    fc.closeActiveTransaction(True)
                except Exception:
                    pass
        finally:
            self._active_doc = None
            self._active_name = None

    @contextmanager
    def transaction(self, doc: Any, name: str) -> Iterator[None]:
        """Execute a block inside an atomic transaction, aborting cleanly on failure."""
        self.open_transaction(doc, name)
        try:
            yield
        except Exception:
            self.abort_transaction(doc)
            raise
        else:
            self.commit_transaction(doc)


class PostAdjustSession:
    """Manages initial commit and live VCB post-commit re-execution in one Undo step."""

    def __init__(
        self,
        doc: Any,
        name: str,
        apply_fn: Callable[[Any], Any],
        rollback_fn: Optional[Callable[[], None]] = None,
        tx_manager: Optional[TransactionManager] = None,
    ) -> None:
        self._doc = doc
        self._name = name
        self._apply_fn = apply_fn
        self._rollback_fn = rollback_fn
        self._tx = tx_manager or TransactionManager()
        self.active: bool = False
        self.last_params: Any = None
        self.last_result: Any = None

    def commit_initial(self, params: Any) -> Any:
        """Apply and commit the initial operation atomically."""
        with self._tx.transaction(self._doc, self._name):
            result = self._apply_fn(params)
        self.active = True
        self.last_params = params
        self.last_result = result
        return result

    def _revert_previous(self) -> None:
        if self._rollback_fn is not None:
            self._rollback_fn()
            return
        if self._doc is not None and hasattr(self._doc, "undo"):
            undo_count = getattr(self._doc, "UndoCount", 1)
            if undo_count > 0:
                self._doc.undo()

    def reapply(self, new_params: Any) -> Any:
        """Revert previous commit and reapply with new_params within one logical Undo step."""
        if not self.active:
            raise TransactionError("PostAdjustSession is not active")

        prev_params = self.last_params
        self._revert_previous()
        try:
            with self._tx.transaction(self._doc, self._name):
                result = self._apply_fn(new_params)
        except Exception:
            # Restore prior valid state if the new parameter fails (RNF-005)
            try:
                with self._tx.transaction(self._doc, self._name):
                    self.last_result = self._apply_fn(prev_params)
            except Exception:
                pass
            raise

        self.last_params = new_params
        self.last_result = result
        return result

    def close(self) -> None:
        """End PostAdjust window."""
        self.active = False
