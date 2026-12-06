"""JM1's 21 metrics, in the published CSV order."""
from typing import Any

FEATURES: list[dict[str, Any]] = [
    {"key": "loc", "label": "Lines of code", "short": "LOC", "unit": "lines", "min": 1, "max": 3442, "default": 23, "step": 1},
    {"key": "v_g", "dataset_column": "v(g)", "label": "Cyclomatic complexity", "short": "v(g) complexity", "unit": "score", "min": 1, "max": 470, "default": 3, "step": 1},
    {"key": "ev_g", "dataset_column": "ev(g)", "label": "Essential complexity", "short": "ev(g) essential", "unit": "score", "min": 1, "max": 165, "default": 1, "step": 1},
    {"key": "iv_g", "dataset_column": "iv(g)", "label": "Design complexity", "short": "iv(g) design", "unit": "score", "min": 1, "max": 402, "default": 2, "step": 1},
    {"key": "n", "label": "Halstead program length", "short": "Halstead length", "unit": "operators + operands", "min": 0, "max": 8441, "default": 49, "step": 1},
    {"key": "v", "label": "Halstead volume", "short": "Halstead volume", "unit": "volume", "min": 0, "max": 80843.08, "default": 217.13, "step": 0.01},
    {"key": "l", "label": "Halstead program level", "short": "Halstead level", "unit": "ratio", "min": 0, "max": 1.3, "default": 0.08, "step": 0.01},
    {"key": "d", "label": "Halstead difficulty", "short": "Halstead difficulty", "unit": "score", "min": 0, "max": 418.2, "default": 9.09, "step": 0.01},
    {"key": "i", "label": "Program intelligence", "short": "Intelligence", "unit": "score", "min": 0, "max": 569.78, "default": 21.93, "step": 0.01},
    {"key": "e", "label": "Halstead effort", "short": "Halstead effort", "unit": "effort", "min": 0, "max": 31079782.27, "default": 2031.02, "step": 0.01},
    {"key": "b", "label": "Halstead estimated bugs", "short": "Halstead bugs", "unit": "bugs", "min": 0, "max": 26.95, "default": 0.07, "step": 0.01},
    {"key": "t", "label": "Halstead programming time", "short": "Halstead time", "unit": "seconds", "min": 0, "max": 1726654.57, "default": 112.83, "step": 0.01},
    {"key": "lOCode", "label": "Logical lines of code", "short": "Logical LOC", "unit": "lines", "min": 0, "max": 2824, "default": 13, "step": 1},
    {"key": "lOComment", "label": "Comment lines", "short": "Comment LOC", "unit": "lines", "min": 0, "max": 344, "default": 0, "step": 1},
    {"key": "lOBlank", "label": "Blank lines", "short": "Blank LOC", "unit": "lines", "min": 0, "max": 447, "default": 2, "step": 1},
    {"key": "locCodeAndComment", "label": "Code and comment lines", "short": "Code + comment LOC", "unit": "lines", "min": 0, "max": 108, "default": 0, "step": 1},
    {"key": "uniq_Op", "dataset_column": "uniq_Op", "label": "Unique operators", "short": "Unique operators", "unit": "count", "min": 0, "max": 411, "default": 11, "step": 1},
    {"key": "uniq_Opnd", "dataset_column": "uniq_Opnd", "label": "Unique operands", "short": "Unique operands", "unit": "count", "min": 0, "max": 1026, "default": 11, "step": 1},
    {"key": "total_Op", "dataset_column": "total_Op", "label": "Total operators", "short": "Total operators", "unit": "count", "min": 0, "max": 5420, "default": 29, "step": 1},
    {"key": "total_Opnd", "dataset_column": "total_Opnd", "label": "Total operands", "short": "Total operands", "unit": "count", "min": 0, "max": 3021, "default": 19, "step": 1},
    {"key": "branchCount", "label": "Branch count", "short": "Branches", "unit": "branches", "min": 1, "max": 826, "default": 5, "step": 1},
]

FEATURE_KEYS = [f["key"] for f in FEATURES]
DATASET_COLUMNS = [f.get("dataset_column", f["key"]) for f in FEATURES]
for index, feature in enumerate(FEATURES):
    feature["group"] = "McCabe" if index < 4 else "Halstead" if index < 12 else "Code counts"
    feature["column"] = DATASET_COLUMNS[index]
    feature["observed_min"] = feature.pop("min")
    feature["observed_max"] = feature.pop("max")
    feature["min"] = 0
    feature["step"] = "any"

def default_metrics():
    return {f["key"]: f["default"] for f in FEATURES}
