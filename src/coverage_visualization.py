"""Week 2 coverage tables and standalone PNG/SVG figures for 2024 and 2025.

Reuse unchanged Task 1/2 classifiers; reconcile actual-use counts with W1-01.
Existing actual-use heatmaps are referenced, not redrawn. Only planned use,
conditional profiles and an availability-count summary receive new figures.

python -B -m src.coverage_visualization --source-root /path/to/R2 \
  --w1-reference validation_inputs/w1_01_2024_2025.json

Matplotlib 3.10.7 is required for rendering and figure-export tests.
Install with: python -m pip install -r src/requirements_coverage.txt
Test with: python -B -m unittest discover -s tests -v
For Task 2 reconciliation, additionally pass --quality-reference followed by
outputs/tables/data_quality/data_quality_summary.csv from the reviewed run.
The shared repository's W1-01 JSON and visual standards v0.2 are default inputs.
Dependency order is Task 1 (audit), Task 2 (quality), then Task 3 (coverage).
All supplied dependency snapshots are unchanged; integrate only the files listed
in review_manifest.json, never overwrite the shared audit/quality modules.
"""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
from contextlib import contextmanager
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import textwrap
import xml.etree.ElementTree as ET

if __package__:
    from . import data_audit as audit
    from . import data_quality as quality
else:
    import data_audit as audit
    import data_quality as quality

ROOT=Path(__file__).resolve().parents[1]
YEARS=('2024','2025')
INDUSTRIES=('11','21','23','31-33','41','44-45','48-49','51','52','53','54','56','62','71','72','81')
FAMILIES=('actual','planned','reasons','changes')
STYLE_SHA256='c493692ab374c59d0f0d13add39857aaf70c47ccafbd8316eba7f6ff0064770f'
REFERENCE_PINS={'fcb9df2e51ac9e651efb5aa40031794a5e82941f4861aeb2c96547becf6f1f99',
                'f5a568e9c640a1713f345d945099aa68e074818d9d4cd4970d634d7e4049745d'}
COLORS={'AD':'#b9dfce','E':'#f5d68a','F':'#deb7c7','..':'#d6dde4',
        'X':'#ffffff','x':'#ffffff','...':'#ffffff','U':'#ffffff'}
CLASS_LABELS={'AD':'A-D: excellent to acceptable quality','E':'E: use with caution',
    'F':'F: too unreliable to publish','..':'..: unavailable','X':'X: source row absent',
    'x':'x: confidentiality suppression','...':'...: not applicable','U':'U: grade not reported'}


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_dependencies(path):
    manifest=json.loads(Path(path).read_text(encoding='utf-8'))
    for relative,expected in manifest.items():
        p=ROOT/relative
        if digest(p)!=expected:raise ValueError('Review changed dependency before running: '+relative)
    required={'src/data_audit.py','src/data_quality.py'}
    if not required<=set(manifest):raise ValueError('Both Task 1 and Task 2 hashes are required')
    return manifest


def read_reference(path):
    if digest(path) not in REFERENCE_PINS:raise ValueError('W1-01 reference fingerprint changed; review required')
    data=json.loads(Path(path).read_text(encoding='utf-8'))
    if not data.get('validation_passed') or data.get('annual_denominator')!=208:
        raise ValueError('W1-01 reference validation/denominator mismatch')
    return {year:data['by_year'][year] for year in YEARS}


def _coverage_class(flag,numeric,present=True):
    if not present:return 'X'
    if numeric and flag in ('A','B','C','D'):return 'AD'
    if numeric and flag=='E':return 'E'
    if flag in ('F','..','x','...'):return flag
    return 'U'


class CoverageCollector:
    """Retain only scoped quality/availability metadata, never source rates."""
    def __init__(self,contract,metadata):
        self.contract=contract;self.metadata=metadata;self.records={}
        self.response_ids=set(metadata['members']['3'])
        self.year=contract['reference_years'][0]

    def observe(self,row):
        if row['REF_DATE']!=self.year:raise ValueError('Unexpected survey year')
        classification,members=quality._scope_metadata(row,self.metadata,self.contract)
        if classification[4]!='in_scope':return
        geo,industry,response=members
        key=(quality.GEO_CODES[audit.normalize_label(geo['name'])],industry['classification_code'].strip('[]'),
             response['member_id'] if self.contract['family'] in ('reasons','changes') else 'overall_yes')
        if key in self.records:raise ValueError('Duplicate scoped source cell/category')
        v=quality.classify_observation(row['VALUE'],row['STATUS'],row['TERMINATED'],self.contract['family'],row['UOM'])
        flag=row['STATUS'].strip()
        effective_flag=flag or {'unavailable':'..','confidential_x':'x',
            'not_applicable':'...'}.get(v['value_category'],'')
        self.records[key]={'flag':flag,'numeric':v['numeric_available'],
            'zero':v['valid_published_zero'],'class':_coverage_class(effective_flag,v['numeric_available'])}


def build_coverage_cells(collectors):
    adoption=[];profiles=[]
    for collector in collectors:
        c=collector.contract;family=c['family'];year=collector.year
        industry_names={m['classification_code'].strip('[]'):m['name']
            for m in collector.metadata['members']['2'].values() if m['classification_code'].strip('[]') in INDUSTRIES}
        if set(industry_names)!=set(INDUSTRIES):raise ValueError('Incomplete study-industry definitions')
        for geography,g in quality.GEO_CODES.items():
            for i in INDUSTRIES:
                common={'table_id':c['table_id'],'family':family,'year':year,
                    'geography_code':g,'geography':geography,'industry_code':i,'industry':industry_names[i]}
                if family in ('actual','planned'):
                    r=collector.records.get((g,i,'overall_yes'))
                    adoption.append({**common,'response_role':'overall_yes','source_row_present':r is not None,
                        'source_quality_flag':r['flag'] if r else '',
                        'coverage_class':r['class'] if r else 'X',
                        'numeric_available':r['numeric'] if r else False,
                        'published_zero':r['zero'] if r else False,
                        'denominator_rows':1,'denominator_basis':'one_overall_yes_estimate_per_study_segment_year'})
                else:
                    records=[collector.records.get((g,i,k)) for k in sorted(collector.response_ids,key=int)]
                    n=len(records);present=[r for r in records if r is not None]
                    classes=Counter(r['class'] for r in present)
                    numeric=sum(r['numeric'] for r in present);ad=sum(r['class']=='AD' for r in present)
                    profiles.append({**common,'population_role':'non_planners' if family=='reasons' else 'AI_planners',
                        'defined_response_categories':n,'observed_category_rows':len(present),
                        'missing_category_rows':n-len(present),'numeric_categories':numeric,
                        'AD_categories':ad,'E_categories':classes['E'],'F_categories':classes['F'],
                        'unavailable_categories':classes['..'],'confidential_categories':classes['x'],
                        'not_applicable_categories':classes['...'],'unclassified_categories':classes['U'],
                        'published_zero_categories':sum(r['zero'] for r in present),
                        'numeric_complete_profile':numeric==n,'AD_complete_profile':ad==n,
                        'denominator_rows':n,'denominator_basis':'metadata_defined_response_categories_for_this_source'})
    return adoption,profiles


def summarize_coverage(adoption,profiles):
    rows=[]
    for family in FAMILIES:
        for year in YEARS:
            cells=[r for r in (adoption if family in ('actual','planned') else profiles)
                   if r['family']==family and r['year']==year]
            if len(cells)!=208 or len({(r['geography_code'],r['industry_code']) for r in cells})!=208:
                raise ValueError('Expected exactly 208 unique study segments per family/year')
            groups=[('overall','all','All study segments',cells)]
            groups.extend(('geography',g,name,[r for r in cells if r['geography_code']==g]) for name,g in quality.GEO_CODES.items())
            groups.extend(('industry',i,next(r['industry'] for r in cells if r['industry_code']==i),
                           [r for r in cells if r['industry_code']==i]) for i in INDUSTRIES)
            for level,code,label,part in groups:
                rate=family in ('actual','planned');n=len(part)
                expected=n if rate else sum(r['defined_response_categories'] for r in part)
                present=sum(r['source_row_present'] if rate else r['observed_category_rows'] for r in part)
                numeric=sum(r['numeric_available'] if rate else r['numeric_categories'] for r in part)
                ad=sum(r['coverage_class']=='AD' if rate else r['AD_categories'] for r in part)
                e=sum(r['coverage_class']=='E' if rate else r['E_categories'] for r in part)
                f=sum(r['coverage_class']=='F' if rate else r['F_categories'] for r in part)
                complete=sum(r['numeric_available'] if rate else r['numeric_complete_profile'] for r in part)
                rows.append({'family':family,'year':year,'table_id':cells[0]['table_id'],
                    'grouping_level':level,'group_code':code,'group_label':label,
                    'candidate_segments':n,'expected_estimate_rows':expected,'present_estimate_rows':present,
                    'missing_estimate_rows':expected-present,'numeric_estimate_rows':numeric,
                    'AD_estimate_rows':ad,'E_estimate_rows':e,'F_estimate_rows':f,
                    'segments_with_complete_numeric_data':complete,
                    'numeric_estimates_pct':round(100*numeric/expected,6),
                    'complete_numeric_segments_pct':round(100*complete/n,6),
                    'denominator_segments':n,'denominator_estimate_rows':expected,
                    'denominator_basis':'one_overall_yes_rate_per_segment' if rate else 'source_specific_conditional_categories_per_segment'})
                if not 0<=numeric<=present<=expected:raise ValueError('Coverage counts inconsistent')
                if numeric!=ad+e:raise ValueError('Review numeric estimates without A-E quality before plotting')
    return rows


def reconcile_actual(adoption,reference):
    result={}
    for year in YEARS:
        rows=[r for r in adoption if r['family']=='actual' and r['year']==year]
        actual_flags=Counter(r['source_quality_flag'] for r in rows if r['source_row_present'])
        expected=reference[year]
        flags=set(actual_flags)|set(expected['quality_flags'])
        if any(actual_flags[k]!=expected['quality_flags'].get(k,0) for k in flags):
            raise ValueError('Actual-use flags differ from W1-01 for '+year)
        counts={'candidate_keys':len(rows),'source_rows':sum(r['source_row_present'] for r in rows),
            'numeric_available':sum(r['numeric_available'] for r in rows),
            'published_zeros':sum(r['published_zero'] for r in rows)}
        if any(counts[k]!=expected[k] for k in counts):raise ValueError('Actual-use counts differ from W1-01 for '+year)
        result[year]={**counts,'quality_flags':dict(sorted(actual_flags.items())),'status':'MATCHED_W1_01'}
    return result


def reconcile_quality(summary,path):
    with Path(path).open(encoding='utf-8-sig',newline='') as fh:
        ref=[r for r in csv.DictReader(fh) if r['aggregation_level']=='scope_partition' and r['scope_status']=='in_scope']
    for row in summary:
        if row['grouping_level']!='overall':continue
        matches=[r for r in ref if r['family']==row['family'] and r['year']==row['year']]
        if len(matches)!=1:raise ValueError('Missing/ambiguous Task 2 scope reference')
        r=matches[0]
        if int(r['denominator_rows'])!=row['present_estimate_rows'] or int(r['numeric_available_rows'])!=row['numeric_estimate_rows']:
            raise ValueError('Coverage differs from Task 2 quality summaries')
    return {'status':'MATCHED','comparison_scope':'in_scope_present_and_numeric_estimate_counts',
            'reference_sha256':digest(path)}


def _contrast_text(color):
    rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
    lum=sum(w*(c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4) for w,c in zip((.2126,.7152,.0722),rgb))
    # Choose the higher-contrast of black/white, including midrange blues.
    return '#ffffff' if 1.05/(lum+.05) >= (lum+.05)/.05 else '#000000'


def _finish_figure(fig,stem,alt_text,output,record):
    """Verify final-size text and bounds, then export deterministic standalone assets."""
    import matplotlib
    from matplotlib.text import Text
    fig.canvas.draw();renderer=fig.canvas.get_renderer();width,height=fig.canvas.get_width_height()
    fonts=[]
    for text in fig.findobj(Text):
        if not text.get_visible() or not text.get_text():continue
        fonts.append(text.get_fontsize())
        if text.get_fontsize()<8:raise ValueError('Figure text below 8 pt at final size')
        box=text.get_window_extent(renderer)
        if box.x0<-.5 or box.y0<-.5 or box.x1>width+.5 or box.y1>height+.5:
            raise ValueError('Figure text clipped: '+text.get_text())
    output.mkdir(parents=True,exist_ok=True)
    png=output/(stem+'.png');svg=output/(stem+'.svg')
    fig.savefig(png,dpi=300,metadata={'Software':'Week 2 coverage visualization'})
    fig.savefig(svg,metadata={'Date':None,'Creator':'Week 2 coverage visualization'})
    ET.register_namespace('','http://www.w3.org/2000/svg')
    tree=ET.parse(svg);root=tree.getroot();root.set('role','img');root.set('aria-labelledby','coverage-title coverage-desc')
    title=ET.Element('{http://www.w3.org/2000/svg}title',{'id':'coverage-title'});title.text=record['title']
    desc=ET.Element('{http://www.w3.org/2000/svg}desc',{'id':'coverage-desc'});desc.text=alt_text
    root.insert(0,title);root.insert(1,desc);tree.write(svg,encoding='utf-8',xml_declaration=True)
    record.update(png=png.name,svg=svg.name,width_inches=fig.get_figwidth(),height_inches=fig.get_figheight(),
        dpi=300,minimum_text_pt=min(fonts),font='DejaVu Sans (guide fallback)',
        matplotlib_version=matplotlib.__version__,alt_text=alt_text,
        output_sha256={png.name:digest(png),svg.name:digest(svg)})
    return record


def render_figures(adoption,profiles,summary,output):
    """Render without changing the caller's style, backend or open figures."""
    import matplotlib
    with matplotlib.rc_context():
        matplotlib.rcdefaults()
        matplotlib.rcParams.update({'font.family':'DejaVu Sans','font.size':8.5,
            'svg.fonttype':'none','svg.hashsalt':'week1-coverage-v1','axes.unicode_minus':False})
        return _render_figures(adoption,profiles,summary,output)


def _render_figures(adoption,profiles,summary,output):
    from matplotlib import colormaps
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.colors import ListedColormap,BoundaryNorm,to_hex
    from matplotlib.patches import Patch,Rectangle
    def new_figure(size):
        figure=Figure(figsize=size)
        FigureCanvasAgg(figure)
        return figure
    figures=[];geos=list(quality.GEO_CODES.items())
    def decorate(fig,title,subtitle,note):
        fig.text(.03,.975,'\n'.join(textwrap.wrap(title,78)),fontsize=10,va='top')
        fig.text(.03,.875,subtitle,fontsize=8.5,va='top')
        fig.text(.03,.125,'\n'.join(textwrap.wrap(note,100)),fontsize=8.5,va='top',linespacing=1.15)
    for family in ('planned','reasons','changes'):
        for year in YEARS:
            rate=family=='planned'
            cells=[r for r in (adoption if rate else profiles) if r['family']==family and r['year']==year]
            lookup={(r['geography_code'],r['industry_code']):r for r in cells}
            table=cells[0]['table_id'];table_label=table[:2]+'-'+table[2:4]+'-'+table[4:]+'-01'
            if rate:
                title=f'Quality and Availability of Planned AI Use Estimates, {year}'
                note=(f'Note. Q3 overall Yes plans for the next 12 months; 208 segments (13 provinces/territories × 16 industries). '
                    f'Cells show single-year quality classes, not transition eligibility. Published zeros remain available. '
                    f'Source: Statistics Canada, Table {table_label}. Visual standards v0.2; provisional.')
                grid=[[lookup[g,i]['coverage_class'] for i in INDUSTRIES] for _,g in geos]
            else:
                n=cells[0]['defined_response_categories']
                if any(r['defined_response_categories']!=n for r in cells):raise ValueError('Profile denominator differs within source')
                title=(f'Coverage of Reasons for Not Planning AI Use, {year}' if family=='reasons'
                       else f'Coverage of Intended Changes Among AI Planners, {year}')
                population='businesses not planning AI use' if family=='reasons' else 'businesses planning AI use'
                note=(f'Note. Q3 conditional population: {population}. Each cell shows n published numeric categories of {n} '
                    f'metadata-defined categories (A-E numeric, including E: use with caution), not a business percentage. '
                    f'0 means no published numeric categories, not zero businesses. X denotes a wholly absent profile. '
                    f'Published zeros count as available. No cross-year category harmonization. '
                    f'Source: Statistics Canada, Table {table_label}. Provisional.')
                grid=[[lookup[g,i]['numeric_categories'] if lookup[g,i]['observed_category_rows'] else 'X' for i in INDUSTRIES] for _,g in geos]
            fig=new_figure((6.5,7.8));ax=fig.add_axes([.33,.36,.65,.45])
            if rate:
                for y,line in enumerate(grid):
                    for x,label in enumerate(line):
                        hatch='//' if label in ('x','...','U') else None
                        ax.add_patch(Rectangle((x-.5,y-.5),1,1,facecolor=COLORS[label],edgecolor='#74818b',linewidth=.6,hatch=hatch))
                        ax.text(x,y,label,ha='center',va='center',fontsize=8.5,color='#172a3a')
                classes=[k for k in COLORS if any(k in line for line in grid)]
                handles=[Patch(facecolor=COLORS[k],edgecolor='#74818b',label=CLASS_LABELS[k]) for k in classes]
                fig.legend(handles=handles,loc='center left',bbox_to_anchor=(.03,.215),ncol=2,
                           frameon=False,fontsize=8.5,columnspacing=1.2)
            else:
                cmap=ListedColormap([colormaps['Blues'](.15+.75*j/n) for j in range(n+1)])
                norm=BoundaryNorm([v-.5 for v in range(n+2)],cmap.N)
                array=[[float('nan') if v=='X' else v for v in line] for line in grid]
                image=ax.imshow(array,cmap=cmap,norm=norm,aspect='auto')
                for y,line in enumerate(grid):
                    for x,value in enumerate(line):
                        color='#ffffff' if value=='X' else to_hex(cmap(norm(value)))
                        ax.add_patch(Rectangle((x-.5,y-.5),1,1,fill=False,edgecolor='#74818b',linewidth=.6))
                        ax.text(x,y,str(value),ha='center',va='center',fontsize=8.5,color=_contrast_text(color))
                cbax=fig.add_axes([.33,.23,.65,.018]);cb=fig.colorbar(image,cax=cbax,orientation='horizontal',ticks=[0,n//2,n])
                cb.ax.tick_params(labelsize=8.5);cb.set_label(f'Published categories: n of {n} per segment',fontsize=8.5)
            ax.set_xlim(-.5,15.5);ax.set_ylim(12.5,-.5)
            ax.set_xticks(range(16),INDUSTRIES,rotation=90,fontsize=8.5)
            ax.set_yticks(range(13),[name for name,_ in geos],fontsize=8.5)
            ax.tick_params(length=0);ax.set_xlabel('CSBC industry (NAICS code)',fontsize=9)
            decorate(fig,title,'Provisional · Q3 '+year+' · n = 208 study segments',note)
            record={'family':family,'year':year,'title':title,'note':note,
                'backing_table':'adoption_coverage_cells.csv' if rate else 'conditional_profile_coverage.csv',
                'cell_labels':grid,'source_table':table,'figure_role':'standalone_review_asset',
                'scale':'categorical_quality' if rate else 'sequential_published_category_count',
                'denominator_segments':208,'denominator_categories':1 if rate else n}
            figures.append(_finish_figure(fig,f'{family}_coverage_{year}',note,output,record));fig.clear()
    part=[r for r in summary if r['grouping_level']=='overall' and r['family'] in ('actual','planned')]
    part.sort(key=lambda r:(('actual','planned').index(r['family']),r['year']))
    fig=new_figure((6.5,4.8));ax=fig.add_axes([.28,.35,.69,.42])
    labels=[('Actual Q2 ' if r['family']=='actual' else 'Planned Q3 ')+r['year'] for r in part]
    values=[r['numeric_estimate_rows'] for r in part]
    ax.barh(range(4),values,color='#2171b5',height=.62)
    label_placements=[]
    for y,value in enumerate(values):
        inside=value>=50
        label_placements.append('inside' if inside else 'outside')
        ax.text(value-3 if inside else value+3,y,f'{value}/208',
                ha='right' if inside else 'left',va='center',
                color='white' if inside else '#172a3a',fontsize=9)
    ax.set_yticks(range(4),labels,fontsize=8.5);ax.invert_yaxis();ax.set_xlim(0,208)
    ax.set_xticks([0,52,104,156,208]);ax.tick_params(axis='x',labelsize=8.5)
    ax.set_xlabel('Segments with a published numeric estimate (n of 208)',fontsize=8.5)
    title='Availability of Overall Actual and Planned AI Use: n of 208 Segments'
    note=('Note. Counts describe published numeric overall Yes estimates, including A-E quality, not adoption rates or businesses. '
        'Actual and planned use are different measures. Published zeros remain available. '
        'Sources: Statistics Canada, Tables 33-10-0825-01, 33-10-1004-01, 33-10-0878-01 and 33-10-1045-01. Provisional.')
    fig.text(.03,.97,'\n'.join(textwrap.wrap(title,78)),fontsize=10,va='top')
    fig.text(.03,.17,'\n'.join(textwrap.wrap(note,100)),fontsize=8.5,va='top',linespacing=1.15)
    figures.append(_finish_figure(fig,'adoption_availability_summary',note,output,
        {'family':'actual_and_planned','year':'2024_2025','title':title,'note':note,
         'backing_table':'coverage_summary.csv','bar_labels':labels,'bar_values':values,
         'bar_label_placements':label_placements,
         'denominator_segments':208,'scale':'availability_counts_zero_based',
         'figure_role':'standalone_review_asset'}));fig.clear()
    return figures


def _write_csv(path,rows):
    with path.open('w',encoding='utf-8',newline='') as fh:
        writer=csv.DictWriter(fh,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)


def _publish_outputs(staged,destination):
    """The final manifest is the completion marker, published after every asset.

    Generation failures leave the previous reviewed result intact. A publication
    failure may leave partial assets but never a stale completed manifest. Only
    files generated by this run are replaced; unrelated files are preserved.
    """
    marker=Path('tables/coverage_manifest.json')
    files=sorted(p.relative_to(staged) for p in staged.rglob('*') if p.is_file())
    if marker not in files:raise ValueError('Staged coverage completion manifest missing')
    for relative in files:(destination/relative).parent.mkdir(parents=True,exist_ok=True)
    (destination/marker).unlink(missing_ok=True)
    for relative in files:
        if relative!=marker:(staged/relative).replace(destination/relative)
    (staged/marker).replace(destination/marker)


@contextmanager
def _staged_outputs(destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.coverage_build_',dir=destination.parent) as directory:
        staged=Path(directory)
        yield staged
        _publish_outputs(staged,destination)


def run_coverage_visualization(*,source_root,w1_reference=None,quality_reference=None,
        dependency_manifest=None,visual_standards=None,output_root=None):
    dependencies=validate_dependencies(dependency_manifest or ROOT/'dependency_manifest.json')
    style=Path(visual_standards) if visual_standards else ROOT/'docs/visual_standards.md'
    if digest(style)!=STYLE_SHA256:raise ValueError('Review changed visual standards before plotting')
    reference_path=Path(w1_reference) if w1_reference else ROOT/'outputs/validation/q2_coverage_reconciliation.json'
    reference=read_reference(reference_path)
    registry=audit.source_registry();collectors=[];sources=[]
    for table,c in sorted(registry.items()):
        if c['family'] not in FAMILIES or c['reference_years'] not in (['2024'],['2025']):continue
        if table not in audit.PRE2026_IDS:raise ValueError('Protected coverage source request')
        metadata=audit.read_member_definitions(source_root,c)
        collector=CoverageCollector(c,metadata)
        with audit.load_table(table,source_root=source_root,registry=registry) as reader:
            def observed():
                for row in reader:collector.observe(row);yield row
            result=audit.audit_source_rows(observed(),reader.fieldnames,c)
        if result['status']!='PASSED_STRUCTURAL':raise ValueError('Coverage source failed structural audit: '+table)
        collectors.append(collector)
        sources.append({'table_id':table,'family':c['family'],'year':collector.year,
            'source_rows_checked':result['row_count'],'scoped_rows_present':len(collector.records),
            'csv_sha256':c['csv_sha256'],'metadata_sha256':c['metadata_sha256']})
    if len(collectors)!=8:raise ValueError('Expected eight permitted survey sources')
    adoption,profiles=build_coverage_cells(collectors);summary=summarize_coverage(adoption,profiles)
    actual_check=reconcile_actual(adoption,reference)
    quality_check=reconcile_quality(summary,quality_reference) if quality_reference else {'status':'NOT_REQUESTED'}
    output=Path(output_root) if output_root else ROOT/'outputs'
    with _staged_outputs(output) as staged:
        return _write_coverage_outputs(staged,adoption,profiles,summary,dependencies,sources,
            style,reference_path,actual_check,quality_check)


def _write_coverage_outputs(output,adoption,profiles,summary,dependencies,sources,
        style,reference_path,actual_check,quality_check):
    tables=output/'tables';images=output/'figures';tables.mkdir(parents=True,exist_ok=True)
    products={'adoption_coverage_cells.csv':adoption,'conditional_profile_coverage.csv':profiles,'coverage_summary.csv':summary}
    for name,rows in products.items():_write_csv(tables/name,rows)
    figures=render_figures(adoption,profiles,summary,images)
    missing=sum(not r['source_row_present'] for r in adoption)+sum(r['missing_category_rows'] for r in profiles)
    changes={r['year']:r for r in summary if r['family']=='changes' and r['grouping_level']=='overall'}
    change_2024,change_2025=changes['2024'],changes['2025']
    note=(
        '# Week 2 coverage findings\n\n'
        'The eight 2024–2025 survey sources cover 208 study segments each. Actual/planned overall Yes measures '
        'have 208 expected estimate rows per source; reasons have 2,288 and intended changes 2,080 because their '
        'source-specific profiles contain 11 and 10 categories respectively. '
        f'{missing} structurally absent estimate rows were found in this scope. Published zero estimates remain available.\n\n'
        'Actual-use counts reconcile with W1-01 separately for 2024 and 2025. Its existing 2024–2026 heatmap and '
        'W1-07 compilation are referenced, not redrawn. This task creates planned-use and conditional-profile figures '
        'for 2024–2025 only. No 2026 observation file was read.\n\n'
        'Profile cell numbers describe published categories, not percentages of businesses. Conditional populations '
        'remain separate; A-E numeric completeness is distinct from A-D completeness. Cross-year category '
        'harmonization remains pending for Week 2. Annual coverage is not transition eligibility.\n\n'
        f'Only {change_2024["segments_with_complete_numeric_data"]}/{change_2024["denominator_segments"]} (2024) '
        f'and {change_2025["segments_with_complete_numeric_data"]}/{change_2025["denominator_segments"]} (2025) '
        'intended-change profiles have all 10 numeric categories (A-E); '
        f'{change_2024["F_estimate_rows"]:,}/{change_2024["denominator_estimate_rows"]:,} and '
        f'{change_2025["F_estimate_rows"]:,}/{change_2025["denominator_estimate_rows"]:,} estimates are F. '
        'Any later clustering would need explicit feature/segment eligibility and missingness rules; '
        'these are not final clustering sample sizes.\n\n'
        'Figures follow the team’s visual standards (docs/visual_standards.md, v0.2), whose header remains draft. '
        'Class palettes encode quality; sequential blues encode category counts. Assets are provisional standalone '
        'PNG/SVGs at 6.5-inch width, at least 8-point text and 300-dpi PNG resolution. '
        'APA numbering and PDF compilation are reserved for report integration.\n')
    (tables/'coverage_findings.md').write_text(note,encoding='utf-8')
    manifest={'status':'COMPLETED_PERMITTED_SCOPE','dependency_sha256':dependencies,'sources':sources,
        'visual_standards_version':'v0.2 draft header retained','visual_standards_sha256':digest(style),
        'w1_reference_sha256':digest(reference_path),'actual_use_reconciliation':actual_check,
        'quality_reconciliation':quality_check,'figures':figures,'missing_estimate_rows':missing,
        'actual_use_heatmap_redrawn':False,'PDF_generated':False,'protected_observation_files_opened':0,
        'source_rates_exported':False,'category_harmonization_performed':False,
        'existing_artifacts':['outputs/figures/coverage_heatmap.svg','outputs/figures/coverage_figures.pdf'],
        'existing_artifact_repository':'https://github.com/luanamergener/canada-business-ai-adoption-capstone',
        'module_sha256':digest(__file__),'table_sha256':{name:digest(tables/name) for name in list(products)+['coverage_findings.md']}}
    (tables/'coverage_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--w1-reference',type=Path)
    parser.add_argument('--quality-reference',type=Path)
    parser.add_argument('--output-root',type=Path)
    args=parser.parse_args()
    try:report=run_coverage_visualization(source_root=args.source_root,w1_reference=args.w1_reference,
        quality_reference=args.quality_reference,output_root=args.output_root)
    except (ValueError,OSError,KeyError) as exc:parser.exit(1,f'Coverage assessment stopped: {exc}\n')
    print(json.dumps({'status':report['status'],'figures':len(report['figures']),'missing_rows':report['missing_estimate_rows']}))
    return 0


if __name__=='__main__':raise SystemExit(main())
