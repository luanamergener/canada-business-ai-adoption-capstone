"""Account for a declared development grid without choosing cleaning rules."""
from dataclasses import asdict
import hashlib
import itertools
import json
if __package__:
    from .data_preprocessing import PanelContract, prepare_analytical_dataset, validate_state_panel
else:
    from data_preprocessing import PanelContract, prepare_analytical_dataset, validate_state_panel


def validate_analytical_sample(frame, contract: PanelContract, *, retained_quality):
    """Return aggregate accounting; missing grid cells never disappear silently.

    This is segment-grid coverage, not survey response or representativeness.
    An exclusion uses one ordered reason: absent row, unavailable estimate, or
    outside the caller's retained-quality rule. No excluded outcome is invented.
    """
    panel = prepare_analytical_dataset(frame, contract)
    retained_quality = tuple(retained_quality)
    if not retained_quality or not set(retained_quality) <= set(contract.numeric_quality):
        raise ValueError('Retained quality must be explicitly supplied and numeric-compatible')
    geos = sorted(set(dict(contract.geography_mapping).values()))
    industries = sorted(set(dict(contract.industry_mapping).values()))
    expected = set(itertools.product(geos, industries, contract.years))
    keys = [contract.geography, contract.industry, contract.year]
    rows = {tuple(row[k] for k in keys): row for row in panel.to_dict('records')}
    counts = dict(structurally_absent=0, unavailable_estimate=0, outside_quality_rule=0, retained=0)
    import pandas as pd
    for key in expected:
        row = rows.get(key)
        if row is None:
            counts['structurally_absent'] += 1
        elif pd.isna(row[contract.estimate]):
            counts['unavailable_estimate'] += 1
        elif row[contract.quality] not in retained_quality:
            counts['outside_quality_rule'] += 1
        else:
            counts['retained'] += 1
    # Hash only identifiers and the explicit contract; do not serialize outcomes.
    serialized_keys = json.dumps(sorted(rows), separators=(',', ':'))
    return dict(candidate_segment_years=len(expected), observed_segment_years=len(rows),
                counts=counts, valid_zero_estimates=int(panel[contract.estimate].eq(0).sum()),
                source_version=contract.source_version, population_id=contract.population_id,
                rate_unit=contract.rate_unit, retained_quality=list(retained_quality),
                key_sha256=hashlib.sha256(serialized_keys.encode()).hexdigest(),
                contract_sha256=hashlib.sha256(json.dumps(asdict(contract), sort_keys=True).encode()).hexdigest(),
                independent_acceptance=False, dataset_frozen=False)


def validate_state_sample(frame, *, geography_keys, industry_keys, years,
                          state_quality_rules, retained_quality):
    """Account for the explicit grid without collapsing state distinctions.

    Numeric rows with caution or unknown-quality treatment remain observable,
    but enter retained counts only under the caller's declared quality rule.
    """
    panel = validate_state_panel(frame, geography_keys=geography_keys,
        industry_keys=industry_keys, years=years, state_quality_rules=state_quality_rules)
    if not retained_quality or not set(retained_quality) <= set(state_quality_rules['numeric']):
        raise ValueError('Explicit compatible retained-quality rule required')
    candidates = len(geography_keys) * len(industry_keys) * len(years)
    states = panel.actual_value_state.value_counts().to_dict()
    numeric = panel.actual_value_state.eq('numeric')
    retained = numeric & panel.actual_quality.isin(retained_quality)
    return dict(candidate_segment_years=candidates, explicit_rows=len(panel),
        unrepresented_candidates=candidates-len(panel),
        explicit_state_counts=states, numeric_rows=int(numeric.sum()),
        retained_rows=int(retained.sum()), numeric_outside_retained_rule=int((numeric & ~retained).sum()),
        valid_zero_estimates=int((numeric & panel.actual_use_pct.eq(0)).sum()),
        independent_acceptance=False, dataset_frozen=False)
