"""Loading rules shared by configs/safety/*.yaml and configs/robots/ports.yaml.

Every number in those files cites an appendix row in a same-line comment or is the
string TBD-measure. Code that needs a TBD-measure value raises NotMeasuredError rather
than guessing, so an unmeasured threshold stops the run before any bus I/O.
"""

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, PositiveFloat

TBD = "TBD-measure"
MaybePositive = PositiveFloat | Literal["TBD-measure"]


class NotMeasuredError(RuntimeError):
    """A config value is still TBD-measure."""


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError(f"{Path(path).name}: expected a mapping with schema_version: 1")
    return data


def measured(value: float | str, name: str) -> float:
    if value == TBD:
        raise NotMeasuredError(f"{name} is TBD-measure; fill it from its evidence file first")
    return float(value)
