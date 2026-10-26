"""Validate approved visualization arithmetic, exports and deterministic reruns.

Run from the repository with DAMO699_SOURCE_ARCHIVE configured. Only the fixed
development loader and metadata-only inherited projection are used. This does
not test population representativeness, statistical significance or acceptance.
"""
from pathlib import Path
import hashlib,json,subprocess,sys,xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
NAMES=('industry_eda_report','industry_eda_presentation','selection_sensitivity_report',
       'selection_sensitivity_presentation','geographic_selection_report','industry_selection_report')

def sha(path):
    """Fingerprint an explicitly selected local deliverable, never raw outcomes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()

def validate():
    """Compare every trace record with its source table and re-export unchanged data."""
    folder=ROOT/'outputs/validation/visualization'
    evidence=json.loads((folder/'execution_checks.json').read_text())
    assert evidence['script_sha256']==sha(ROOT/'src/visualization_workflow.py')
    assert len(evidence['figures']) == 6
    assert all(not fig['text_outside_canvas'] and not fig['text_overlap_candidates'] for fig in evidence['figures'])
    assert evidence['recomputed_W2_tables']==7 and evidence['reconciled_W1_group_tables']==2
    assert not evidence['temporal_numeric_outcome_files_opened'] and not evidence['models_fitted']
    assert not {'target_actual','lag_actual'} & set(evidence['local_table_reads']['metadata_pairs_columns'])
    trace=pd.read_csv(ROOT/'outputs/tables/visualization_plotted_values.csv',dtype={'source_key':str})
    assert len(trace)==154 and not trace.duplicated(['figure','variant','category','series']).any()
    for row in trace.itertuples():
        table=pd.read_csv(ROOT/f'outputs/tables/{row.source_table}.csv',dtype={'NAICS':str})
        if row.source_table in ('selection_geography','selection_industry'):
            year,key=row.source_key.split('|');dim='GEO' if row.source_table=='selection_geography' else 'NAICS'
            expected=table.loc[table.target_year.eq(int(year)) & table[dim].eq(key),row.source_column].item()
        elif row.source_table=='industry_eda_matched':
            expected=table.loc[table.NAICS.eq(row.source_key),row.source_column].item()
        elif row.source_table=='selection_sensitivity_distances':
            rule,dim=row.source_key.split('|');expected=table.loc[table.regime.eq(rule)&table.dimension.eq(dim),row.source_column].item()
        elif row.series=='additional E':
            t=table.set_index('regime');expected=t.loc['A-E','retained_n']-t.loc['A-D','retained_n']
        else:expected=table.loc[table.regime.eq(row.source_key),row.source_column].item()
        assert np.isclose(row.value,expected,atol=1e-8,rtol=1e-9)
    paths=[ROOT/f'outputs/figures/{n}.{ext}' for n in NAMES for ext in ('png','svg')]
    before={p.name:sha(p) for p in paths}
    for name in NAMES:
        with Image.open(ROOT/f'outputs/figures/{name}.png') as im:
            assert im.info['dpi'][0]>299
            assert im.width== (4800 if name.endswith('presentation') else 1950)
        svg=ET.parse(ROOT/f'outputs/figures/{name}.svg').getroot();ns={'s':'http://www.w3.org/2000/svg'}
        assert svg.find('s:title',ns) is not None and svg.find('s:desc',ns) is not None
        assert svg.findall('.//s:text',ns)
    review=json.loads((folder/'visual_review.json').read_text())
    assert review['image_sha256']==before and review['all_six_inspected']
    run=subprocess.run([sys.executable,str(ROOT/'src/visualization_workflow.py')],capture_output=True,text=True)
    assert run.returncode==0,run.stdout+run.stderr
    assert before=={p.name:sha(p) for p in paths},'Nondeterministic images'
    result={'passed':True,'plotted_values_checked':len(trace),'deterministic_exports':len(paths),
            'fresh_environment_install':False,'independent_acceptance':False,'held_out_outcomes_accessed':False,
            'renderer_sha256':sha(ROOT/'src/visualization_workflow.py'),'validator_sha256':sha(Path(__file__))}
    # Keep one mutable execution record separate from the immutable input baseline.
    evidence=json.loads((folder/'execution_checks.json').read_text());evidence['validation']=result
    (folder/'execution_checks.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':validate()
