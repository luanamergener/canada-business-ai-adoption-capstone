"""Current paths for preserved analysis exports; no analytics or model fitting.

Logical old keys identify historical evidence. Files live at the explicit new
locations below. No other paths, including archived upstream data, are remapped.
"""
from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS_PATHS = {'outputs/analysis/o1_4_adjusted_associations.csv': 'outputs/tables/o1_4_adjusted_associations.csv', 'outputs/analysis/o1_4_diagnostic_summary.csv': 'outputs/tables/o1_4_diagnostic_summary.csv', 'outputs/analysis/o1_4_incremental_r2.csv': 'outputs/tables/o1_4_incremental_r2.csv', 'outputs/analysis/o1_4_nested_model_metrics.csv': 'outputs/tables/o1_4_nested_model_metrics.csv', 'outputs/analysis/o1_4_nested_provenance.json': 'outputs/validation/o1_4_nested_provenance.json', 'outputs/analysis/o1_4_provenance.json': 'outputs/validation/o1_4_provenance.json', 'outputs/analysis/o1_4_sensitivity.csv': 'outputs/tables/o1_4_sensitivity.csv', 'outputs/analysis/provisional_descriptive_geography_primary_AD.csv': 'outputs/tables/provisional_descriptive_geography_primary_AD.csv', 'outputs/analysis/provisional_descriptive_geography_sensitivity_AE.csv': 'outputs/tables/provisional_descriptive_geography_sensitivity_AE.csv', 'outputs/analysis/provisional_descriptive_industry_primary_AD.csv': 'outputs/tables/provisional_descriptive_industry_primary_AD.csv', 'outputs/analysis/provisional_descriptive_industry_sensitivity_AE.csv': 'outputs/tables/provisional_descriptive_industry_sensitivity_AE.csv', 'outputs/analysis/provisional_descriptive_year_primary_AD.csv': 'outputs/tables/provisional_descriptive_year_primary_AD.csv', 'outputs/analysis/provisional_descriptive_year_sensitivity_AE.csv': 'outputs/tables/provisional_descriptive_year_sensitivity_AE.csv', 'outputs/analysis/provisional_statistical_value_accounting.csv': 'outputs/tables/provisional_statistical_value_accounting.csv', 'outputs/analysis/provisional_validation_summary.csv': 'outputs/tables/provisional_validation_summary.csv', 'outputs/analysis/statistical_findings.csv': 'outputs/tables/statistical_findings.csv', 'outputs/analysis/statistical_panel_checks.json': 'outputs/validation/statistical_panel_checks.json'}
HISTORICAL_PROCESSORS = {'o1_4_evidence.py': ('data/reference/output_layout/legacy_sources/o1_4_evidence.py', 'a3ff3a99210b41401f2989b3a490a09504e396559ab1d5e3a9ce8f1e90b943e7'), 'o1_4_nested_models.py': ('data/reference/output_layout/legacy_sources/o1_4_nested_models.py', '784e3eb54803e4efc22d71503d37f887ae5f5635ae421c856d3c31f8bd7bca73')}


def output_path(root, relative):
    key = Path(relative).as_posix()
    return Path(root) / ANALYSIS_PATHS.get(key, key)


def historical_processor_sha256(module_path):
    """Reproduce ORIGINAL provenance metadata, not a current execution claim.

    Routing changes do not rewrite the saved provenance. The separately recorded
    current source hashes are in data/reference/output_layout/analysis_migration.json.
    """
    module = Path(module_path)
    if module.name not in HISTORICAL_PROCESSORS:
        raise ValueError("No preserved historical processor: " + module.name)
    relative, expected = HISTORICAL_PROCESSORS[module.name]
    raw = (ROOT / relative).read_bytes()
    observed = hashlib.sha256(raw).hexdigest()
    if observed != expected:
        raise ValueError("Historical processor snapshot changed: " + module.name)
    return observed
