"""Contract-driven development-panel preparation; no loaders, fitting or exports.

This local candidate does not define approved scientific cleaning rules. Callers
must supply source-specific identifier crosswalks and published-quality rules.
"""
from dataclasses import dataclass
import math
import numbers
import pandas as pd


@dataclass(frozen=True)
class PanelContract:
    """Explicit interface proposal, not a team-approved source crosswalk.

    Identity mappings must also be supplied: an unknown identifier must never
    silently pass through as though it had been harmonized. Quality sets and
    units are supplied separately for each compatible source population.
    """
    geography: str
    industry: str
    year: str
    estimate: str
    quality: str
    years: tuple[int, ...]
    geography_mapping: tuple[tuple[str, str], ...]
    industry_mapping: tuple[tuple[str, str], ...]
    allowed_quality: tuple[str, ...]
    numeric_quality: tuple[str, ...]
    strip_identifiers: bool
    source_version: str
    population_id: str
    rate_unit: str

    @property
    def columns(self):
        return [self.geography, self.industry, self.year, self.estimate, self.quality]

    def check(self):
        """Reject ambiguous or unsupported specifications before touching data."""
        if len(set(self.columns)) != 5 or any(not x for x in self.columns):
            raise ValueError('Contract needs five distinct column names')
        if not self.years or any(type(y) is not int or y not in (2024, 2025) for y in self.years):
            raise ValueError('Only explicitly declared 2024/2025 development years are supported')
        if len(set(self.years)) != len(self.years):
            raise ValueError('Duplicate contract years')
        if self.rate_unit != 'percent_0_100' or not self.source_version or not self.population_id:
            raise ValueError('Explicit source, population and percent_0_100 units required')
        if type(self.strip_identifiers) is not bool:
            raise ValueError('Whitespace policy must be explicit')
        if not self.allowed_quality or not set(self.numeric_quality) <= set(self.allowed_quality):
            raise ValueError('Numeric-quality rules must be a subset of declared quality codes')
        for pairs in (self.geography_mapping, self.industry_mapping):
            if not pairs or len(dict(pairs)) != len(pairs):
                raise ValueError('Explicit, unique source mapping required')
            if any(not isinstance(x, str) or not x.strip() for pair in pairs for x in pair):
                raise ValueError('Mapping identifiers must be nonblank strings')


def prepare_analytical_dataset(frame: pd.DataFrame, contract: PanelContract) -> pd.DataFrame:
    """Return a copy with explicit identifier mappings and validated estimates.

    No rows are dropped, averaged or imputed. Missing estimates stay missing.
    Reject years before inspecting estimates, including unparseable sentinels.
    The caller must perform safe input loading outside this pure function.
    """
    contract.check()
    if frame.empty or frame.columns.duplicated().any() or set(frame.columns) != set(contract.columns):
        raise ValueError('Nonempty exact input schema required; extra columns are prohibited')
    years = frame[contract.year]
    if not years.map(lambda y: isinstance(y, numbers.Integral) and not isinstance(y, bool)).all():
        raise ValueError('Year values must be explicit integers')
    if not years.isin(contract.years).all():
        raise ValueError('Unsupported or protected year rejected before estimate processing')
    result = frame.copy(deep=True)
    for column, pairs in [(contract.geography, contract.geography_mapping),
                          (contract.industry, contract.industry_mapping)]:
        values = result[column]
        if not values.map(lambda x: isinstance(x, str) and bool(x.strip())).all():
            raise ValueError('Identifiers must be nonblank strings')
        if contract.strip_identifiers:
            values = values.str.strip()
        mapping = dict(pairs)
        if not values.isin(mapping).all():
            raise ValueError('Unmapped identifier: obtain a reviewed source-specific crosswalk')
        result[column] = values.map(mapping)
    keys = [contract.geography, contract.industry, contract.year]
    if result.duplicated(keys).any():
        raise ValueError('Duplicate harmonized key; no automatic aggregation or deletion')
    if not result[contract.quality].isin(contract.allowed_quality).all():
        raise ValueError('Unknown quality flag')
    for value, flag in zip(result[contract.estimate], result[contract.quality]):
        missing = pd.isna(value)
        if not isinstance(missing, (bool,)):
            # Reject non-scalar estimates rather than accepting array truth values.
            if getattr(missing, 'ndim', 0) != 0:
                raise ValueError('Estimate must be scalar')
        if bool(missing):
            continue
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise ValueError('Estimates must be numeric or missing; source tokens need explicit handling')
        if not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError('Published percentage outside the declared range')
        if flag not in contract.numeric_quality:
            raise ValueError('Numeric estimate conflicts with the supplied quality contract')
    return result


STATE_COLUMNS = ('GEO', 'NAICS', 'Year', 'actual_use_pct', 'actual_quality',
                 'actual_value_state', 'source_row_present')
VALUE_STATES = frozenset(('numeric', 'quality_unpublished', 'confidentiality_suppressed',
                          'unavailable', 'not_applicable', 'structurally_absent'))


def validate_state_panel(frame, *, geography_keys, industry_keys, years, state_quality_rules):
    """Validate the proposed seven-column interface without approving its rules.

    Inputs are already canonical; raw-source mapping/lineage remain upstream.
    The caller supplies every allowed quality code for each state, including
    an empty-string sentinel for a genuinely absent quality code if approved.
    This function never expands a grid or synthesizes a source row.
    """
    if tuple(frame.columns) != STATE_COLUMNS or frame.empty:
        raise ValueError('Exact ordered seven-column nonempty panel required')
    if not years or len(set(years)) != len(years) or any(type(y) is not int or y not in (2024, 2025) for y in years):
        raise ValueError('Explicit development-only year contract required')
    if not frame.Year.map(lambda x: isinstance(x, numbers.Integral) and not isinstance(x, bool)).all() or not frame.Year.isin(years).all():
        raise ValueError('Protected or invalid year rejected before estimate processing')
    if set(state_quality_rules) != VALUE_STATES:
        raise ValueError('Explicit quality rules for every value state required')
    for state, rules in state_quality_rules.items():
        if not isinstance(rules, (tuple, list)) or not rules or any(not isinstance(q, str) for q in rules) or len(set(rules)) != len(rules):
            raise ValueError('Each value state requires explicit unique string quality codes')
    for keys in (geography_keys, industry_keys):
        if not keys or len(set(keys)) != len(keys) or any(not isinstance(k, str) or not k.strip() for k in keys):
            raise ValueError('Unique canonical string keys required')
    for column, allowed in [('GEO', geography_keys), ('NAICS', industry_keys)]:
        if not frame[column].map(lambda x: isinstance(x, str) and bool(x.strip())).all() or not frame[column].isin(allowed).all():
            raise ValueError('Unknown canonical identifier')
    if frame.duplicated(['GEO', 'NAICS', 'Year']).any():
        raise ValueError('Duplicate panel key')
    for row in frame.to_dict('records'):
        state = row['actual_value_state']; quality = row['actual_quality']
        present = row['source_row_present']; value = row['actual_use_pct']
        if not isinstance(state, str) or state not in VALUE_STATES or not isinstance(quality, str) or quality not in state_quality_rules[state]:
            raise ValueError('Unapproved value-state/quality combination')
        if type(present) is not bool or present == (state == 'structurally_absent'):
            raise ValueError('Source-row presence conflicts with value state')
        missing = pd.isna(value)
        if getattr(missing, 'ndim', 0) != 0:
            raise ValueError('Scalar estimate required')
        if state == 'numeric':
            if bool(missing) or isinstance(value, bool) or not isinstance(value, numbers.Real) or not math.isfinite(value) or not 0 <= value <= 100:
                raise ValueError('Numeric state requires a finite 0–100 estimate')
        elif not bool(missing):
            raise ValueError('Nonnumeric state must not contain an estimate')
    return frame.copy(deep=True)


def prepare_development_panel(*, years, load_endpoint, adapt_endpoint,
                              geography_keys, industry_keys, state_quality_rules):
    """Inject reviewed source loading and mapping instead of guessing them.

    load_endpoint(year) must be a separately approved pre-2026 loader adapter.
    adapt_endpoint(raw, year) must return the proposed seven-column projection;
    preserve source lineage separately. Callers own those scientific adapters.
    This scaffolding performs no filesystem/network IO itself and does not
    establish that an arbitrary supplied callback is safe or team-approved.
    """
    if not years or len(set(years)) != len(years) or any(type(y) is not int or y not in (2024, 2025) for y in years):
        raise ValueError('Reject unsupported years before invoking source callbacks')
    if not callable(load_endpoint) or not callable(adapt_endpoint):
        raise ValueError('Explicit loader and scientific adapter callbacks required')
    frames = []
    for year in years:
        frame = adapt_endpoint(load_endpoint(year), year)
        # Validate each endpoint against its requested year to prevent a loader
        # returning an extra cycle or silently substituting a different source.
        frames.append(validate_state_panel(frame, geography_keys=geography_keys,
            industry_keys=industry_keys, years=(year,), state_quality_rules=state_quality_rules))
    return validate_state_panel(pd.concat(frames, ignore_index=True),
        geography_keys=geography_keys, industry_keys=industry_keys, years=years,
        state_quality_rules=state_quality_rules)
