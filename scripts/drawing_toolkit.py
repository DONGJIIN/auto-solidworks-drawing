"""Verified 2D primitives, sorted baseline dimensions, review and physical-size PDF."""
import argparse
import collections
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import sys

import ezdxf
from ezdxf import bbox

ASSET = Path(__file__).resolve().parents[1] / 'assets/a2-template.json'


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def sorted_baselines(origin, points, axis, side, first_offset=12, spacing=10):
    """Merge hole/slot coordinates, rejecting ambiguous mixed-sign datum groups."""
    if axis not in ('x', 'y') or side not in ({'below', 'above'} if axis == 'x' else {'left', 'right'}):
        raise ValueError('Invalid baseline axis/side')
    if first_offset <= 0 or spacing < 6:
        raise ValueError('Positive offset and spacing >= 6 mm required')
    index = 0 if axis == 'x' else 1
    merged = {}
    signs = set()
    for point in points:
        delta = float(point[index]) - origin[index]
        if abs(delta) < 1e-7:
            continue
        signs.add(1 if delta > 0 else -1)
        merged.setdefault(round(abs(delta), 5), list(point))
    if len(signs) > 1:
        raise ValueError('Split positive/negative coordinates into separate datum groups')
    result = []
    for j, (value, point) in enumerate(sorted(merged.items())):
        distance = first_offset + spacing * j
        base = [(origin[0] + point[0]) / 2, (origin[1] + point[1]) / 2]
        if axis == 'x':
            base[1] = origin[1] + (distance if side == 'above' else -distance)
        else:
            base[0] = origin[0] + (distance if side == 'right' else -distance)
        result.append(dict(p1=list(origin), p2=point, base=base, angle=0 if axis == 'x' else 90, value_mm=value))
    return result


def flat_entities(layout):
    for entity in layout:
        if entity.dxftype() == 'LWPOLYLINE':
            yield from entity.virtual_entities()
        else:
            yield entity


def target_layout(doc):
    return max(doc.layouts, key=lambda layout: len(layout.query('DIMENSION')))


def normalize_text(doc):
    # SW mixes literal CJK with escaped DXF Unicode; raw escape lengths give false collisions.
    for block in doc.blocks:
        for entity in list(block):
            if entity.dxftype() in ('TEXT', 'MTEXT'):
                entity.dxf.text = re.sub(r'\\U\+([0-9a-fA-F]{4})', lambda m: chr(int(m[1], 16)), entity.dxf.text)
            # SW writes simple unwrapped notes as zero-width MTEXT. ezdxf can wrap
            # their space-separated words; render/review them as equivalent single
            # TEXT runs in memory. Never rewrite the deliverable file here.
            if entity.dxftype() == 'MTEXT':
                plain = entity.plain_text()
                if (entity.dxf.width == 0 and entity.dxf.attachment_point == 1
                        and ' ' in plain and '\n' not in plain and entity.dxf.text == plain
                        and abs(entity.dxf.get('rotation', 0)) < 1e-8
                        and tuple(entity.dxf.get('text_direction', (1, 0, 0))) == (1, 0, 0)):
                    p = entity.dxf.insert; height = entity.dxf.char_height
                    block.add_text(plain, dxfattribs={'insert': (p.x, p.y-height, p.z),
                        'height': height, 'style': entity.dxf.style, 'layer': entity.dxf.layer,
                        'color': entity.dxf.color, 'paperspace': entity.dxf.paperspace})
                    block.delete_entity(entity)
    for style in doc.styles:
        if 'fang' in str(style.dxf.font).lower() or '仿宋' in str(style.dxf.font):
            style.dxf.font = 'simfang.ttf'


def infer_shift(layout, manifest):
    width = manifest['sheets'][0]['size'][0]
    related = [s for s in manifest['sheets'] if abs(s['size'][0] - width) < .001]
    edges = [e for e in flat_entities(layout) if e.dxftype() == 'LINE' and e.dxf.layer == 'TEXT'
             and abs(e.dxf.start.y - e.dxf.end.y) < .001
             and abs(abs(e.dxf.start.x - e.dxf.end.x) - width) < .001]
    if not edges:
        raise ValueError('Cannot infer native translation from the actual outer frames')
    return (min(min(e.dxf.start.x, e.dxf.end.x) for e in edges) - min(s['origin'][0] for s in related),
            min(e.dxf.start.y for e in edges) - min(s['origin'][1] for s in related))


def add_frame(model, template, sheet):
    ox, oy = sheet['origin']; width, height = sheet['size']
    def rect(x, y, w, h, layer):
        model.add_lwpolyline([(x, y), (x+w, y), (x+w, y+h), (x, y+h)], close=True, dxfattribs={'layer': layer})
    rect(ox, oy, width, height, 'TEXT')
    rect(ox+10, oy+10, width-20, height-20, 'FRAME')
    shift = width - template['width']
    for a, b, c, d in template['title_lines']:
        model.add_line((ox+shift+a, oy+b), (ox+shift+c, oy+d), dxfattribs={'layer': 'FRAME'})
    for item in template['texts']:
        field = item.get('field')
        content = str(sheet[field]) if field else item['text']
        x = ox + item['x'] + (shift if item['x'] > 150 else 0)
        entity = model.add_mtext(content, dxfattribs={'insert': (x, oy+item['y']), 'char_height': item['height'],
             'attachment_point': item['attachment'], 'width': item['width'], 'style': 'CN', 'layer': 'TEXT'})
        if field:
            maximum = ox+shift+(542 if field in ('title', 'material') else 582)
            bounds = bbox.extents([entity])
            if bounds.extmax.x > maximum:
                ratio = (maximum-x) / (bounds.extmax.x-x)
                entity.dxf.char_height *= ratio * .98
                if entity.dxf.char_height < 2.5:
                    raise ValueError(f'{field} is too long for the title block; use an approved abbreviation')


def build(job_path, output, manifest_path):
    job = read_json(job_path); template = read_json(ASSET)
    doc = ezdxf.new('R2010'); doc.units = 4
    doc.linetypes.new('CENTER_TASK', dxfattribs={'pattern': [20, 12, -3, 2, -3]})
    for name, color in [('OUTLINE', 3), ('FRAME', 3), ('DIM', 254), ('TEXT', 254), ('CENTER', 1)]:
        doc.layers.new(name, dxfattribs={'color': color, 'linetype': 'CENTER_TASK' if name == 'CENTER' else 'CONTINUOUS'})
    doc.styles.new('CN', dxfattribs={'font': 'simfang.ttf'})
    doc.styles.new('LATIN', dxfattribs={'font': 'arial.ttf'})
    model = doc.modelspace(); manifest = {'units': 'mm', 'sheets': [], 'groups': [], 'dimensions': []}
    if not job.get('sheets'):
        raise ValueError('At least one sheet required')
    for i, raw in enumerate(job['sheets']):
        sheet = dict(raw); sheet.setdefault('origin', [0, 0]); sheet.setdefault('size', [594, 420])
        for key in ('title', 'number', 'material', 'quantity', 'scale', 'date', 'tolerance'):
            if key not in sheet:
                raise ValueError(f'Explicit sheet field required: {key}')
        if sheet['scale'] != '1:1':
            raise ValueError('Toolkit supports physical 1:1 only; use native drawings for other scales')
        if sheet['size'][0] < 594 or sheet['size'][1] < 420 or type(sheet['quantity']) is not int or sheet['quantity'] < 1:
            raise ValueError('Unsupported frame size or quantity')
        tolerance = sheet['tolerance']
        if tolerance is not None and (not math.isfinite(tolerance) or tolerance < 0):
            raise ValueError('Tolerance must be null or a finite nonnegative number')
        tol_decimals = max(0, -Decimal(str(tolerance or 0)).normalize().as_tuple().exponent)
        if tol_decimals > 8:
            raise ValueError('Tolerance exceeds DXF supported display precision')
        ox, oy = sheet['origin']
        def pos(point):
            return (point[0]+ox, point[1]+oy)
        style = 'TASK_'+str(i)
        doc.dimstyles.new(style, dxfattribs={'dimtxt': 3., 'dimasz': 4.08, 'dimexo': 1., 'dimexe': 1.5,
            'dimgap': 1., 'dimtad': 1, 'dimdec': 4, 'dimdsep': 46, 'dimzin': 8, 'dimtxsty': 'LATIN',
            'dimclrd': 254, 'dimclre': 254, 'dimclrt': 254, 'dimtol': int(tolerance is not None),
            'dimtp': tolerance or 0., 'dimtm': tolerance or 0., 'dimtfac': .65, 'dimtdec': tol_decimals})
        add_frame(model, template, sheet)
        for e in sheet.get('entities', []):
            kind = e['type'].upper(); attr = {'layer': e.get('layer', 'OUTLINE')}
            if kind == 'LINE': model.add_line(pos(e['start']), pos(e['end']), dxfattribs=attr)
            elif kind == 'CIRCLE': model.add_circle(pos(e['center']), e['radius'], dxfattribs=attr)
            elif kind == 'ARC': model.add_arc(pos(e['center']), e['radius'], e['start_angle'], e['end_angle'], dxfattribs=attr)
            elif kind == 'RECT':
                x, y = pos(e['origin']); w, h = e['size']
                model.add_lwpolyline([(x,y),(x+w,y),(x+w,y+h),(x,y+h)], close=True, dxfattribs=attr)
            else: raise ValueError('Unsupported geometry: '+kind)
        def dimension(spec):
            kind = spec.get('kind', 'linear'); attr = {'layer': 'DIM'}
            if kind == 'linear':
                obj = model.add_linear_dim(base=pos(spec['base']), p1=pos(spec['p1']), p2=pos(spec['p2']),
                    angle=spec.get('angle', 0), dimstyle=style, dxfattribs=attr)
            elif kind in ('diameter', 'radius'):
                method = model.add_diameter_dim if kind == 'diameter' else model.add_radius_dim
                obj = method(center=pos(spec['center']), radius=spec['radius'], location=pos(spec['location']),
                    text=spec.get('text', '<>'), dimstyle=style, dxfattribs=attr)
            else: raise ValueError('Unsupported dimension kind: '+kind)
            obj.render(); entity = obj.dimension
            manifest['dimensions'].append({'handle': entity.dxf.handle, 'value_mm': float(entity.get_measurement()),
                'sheet': i, 'tolerance': tolerance})
            return entity.dxf.handle
        for group in sheet.get('baselines', []):
            specs = sorted_baselines(group['origin'], group['points'], group['axis'], group['side'],
                group.get('first_offset', 12), group.get('spacing', 10))
            handles = [dimension(spec) for spec in specs]
            manifest['groups'].append({'handles': handles, 'axis': group['axis'], 'side': group['side'], 'sheet': i})
        for spec in sheet.get('dimensions', []): dimension(spec)
        for note in sheet.get('notes', []):
            model.add_text(note['text'], dxfattribs={'height': note.get('height', 3.5), 'insert': pos(note['position']),
                'style': 'CN', 'layer': 'TEXT'})
        manifest['sheets'].append({key: sheet[key] for key in ('origin', 'size', 'title', 'number', 'material', 'quantity', 'scale', 'date')})
    for block in doc.blocks:
        for entity in block:
            if entity.dxftype() in ('TEXT', 'MTEXT'):
                entity.dxf.text = entity.dxf.text.replace('%%c', 'Ø')
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(output); write_json(manifest_path, manifest)
    return manifest


def text_collisions(layout):
    items = []
    for e in layout:
        if e.dxftype() == 'DIMENSION':
            candidates = e.virtual_entities()
        elif e.dxftype() in ('TEXT', 'MTEXT') and e.dxf.layer == 'TEXT':
            candidates = [e]
        else: continue
        for text in candidates:
            if text.dxftype() not in ('TEXT', 'MTEXT') or not text.dxf.text.strip(): continue
            bounds = bbox.extents([text])
            if bounds.has_data: items.append((e.dxf.handle, text.dxf.text, bounds))
    found = []
    for i, (owner, content, a) in enumerate(items):
        for other, content_b, b in items[i+1:]:
            if owner == other: continue  # symbol/value/tolerance inside the same dimension
            w = min(a.extmax.x,b.extmax.x)-max(a.extmin.x,b.extmin.x)
            h = min(a.extmax.y,b.extmax.y)-max(a.extmin.y,b.extmin.y)
            if w>.2 and h>.2:
                found.append({'a': content, 'b': content_b, 'overlap_mm': [w,h]})
    return found


def geometry_counter(layout, shift=(0,0)):
    result = collections.Counter()
    def point(v): return (round(v[0]-shift[0],4), round(v[1]-shift[1],4))
    for e in flat_entities(layout):
        if e.dxf.layer != 'OUTLINE': continue
        kind = e.dxftype()
        if kind == 'LINE': key = ('LINE',)+tuple(sorted((point(e.dxf.start), point(e.dxf.end))))
        elif kind == 'CIRCLE': key = ('CIRCLE',point(e.dxf.center),round(e.dxf.radius,4))
        elif kind == 'ARC': key = ('ARC',point(e.dxf.center),round(e.dxf.radius,4),round(e.dxf.start_angle%360,4)%360,round(e.dxf.end_angle%360,4)%360)
        else: raise ValueError('Unsupported outline in review: '+kind)
        result[key] += 1
    return result


def review(source_path, manifest_path, native_path=None):
    source = ezdxf.readfile(source_path); manifest = read_json(manifest_path); layout = target_layout(source)
    normalize_text(source)
    order_errors = []
    for group in manifest['groups']:
        dims = [source.entitydb.get(h) for h in group['handles']]
        if any(e is None or e.dxftype()!='DIMENSION' for e in dims):
            order_errors.append('Missing baseline entity'); continue
        reverse = group['side'] in ('below','left')
        index = 1 if group['axis']=='x' else 0
        actual = sorted(dims, key=lambda e:e.dxf.defpoint[index], reverse=reverse)
        values = [round(e.get_measurement(),5) for e in actual]
        if values != sorted(values): order_errors.append(values)
    missing = []
    for spec in manifest['dimensions']:
        e = source.entitydb.get(spec['handle'])
        if e is None or abs(e.get_measurement()-spec['value_mm'])>1e-4:
            missing.append(spec)
            continue
        if 'tolerance' in spec:
            style = source.dimstyles.get(e.dxf.dimstyle); tolerance = spec['tolerance']
            wrong = style.dxf.dimtol != int(tolerance is not None)
            if tolerance is not None:
                wrong = wrong or abs(style.dxf.dimtp-tolerance)>1e-9 or abs(style.dxf.dimtm-tolerance)>1e-9
            if wrong: missing.append(dict(spec, reason='tolerance_changed'))
    collisions = text_collisions(layout)
    result = {'order_errors':order_errors, 'missing_or_changed_dimensions':missing, 'text_collisions':collisions,
              'dimension_count':len(layout.query('DIMENSION'))}
    if native_path:
        native = ezdxf.readfile(native_path); normalize_text(native); nl = target_layout(native); shift = infer_shift(nl,manifest)
        expected = collections.Counter(round(e.get_measurement(),4) for e in layout.query('DIMENSION'))
        actual = collections.Counter(round(e.get_measurement(),4) for e in nl.query('DIMENSION'))
        result['dimension_roundtrip_matches'] = expected == actual
        result['outline_roundtrip_matches'] = geometry_counter(layout) == geometry_counter(nl,shift)
        def tolerances(doc, ls):
            return collections.Counter((round(e.get_measurement(),4), int(doc.dimstyles.get(e.dxf.dimstyle).dxf.dimtol),
                round(doc.dimstyles.get(e.dxf.dimstyle).dxf.dimtp,6),round(doc.dimstyles.get(e.dxf.dimstyle).dxf.dimtm,6)) for e in ls.query('DIMENSION'))
        result['tolerance_roundtrip_matches'] = tolerances(source,layout)==tolerances(native,nl)
        result['native_text_collisions'] = text_collisions(nl)
        result['native_translation_mm'] = shift
    result['pass'] = not (order_errors or missing or collisions or result.get('native_text_collisions')) and all(
        result.get(k,True) for k in ('dimension_roundtrip_matches','outline_roundtrip_matches','tolerance_roundtrip_matches'))
    return result


def render(path, manifest_path, pdf_path, previews=None, native=False):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    doc = ezdxf.readfile(path); manifest = read_json(manifest_path); layout = target_layout(doc)
    shift = infer_shift(layout,manifest) if native else (0,0)
    normalize_text(doc)
    fig = plt.figure(); ax = fig.add_axes([0,0,1,1])
    Frontend(RenderContext(doc),MatplotlibBackend(ax)).draw_layout(layout,finalize=True)
    ax.set_aspect('equal',adjustable='box'); ax.set_autoscale_on(False)
    ax.set_facecolor('#212830'); fig.patch.set_facecolor('#212830')
    Path(pdf_path).parent.mkdir(parents=True, exist_ok=True)
    if previews: Path(previews).mkdir(parents=True,exist_ok=True)
    with PdfPages(pdf_path) as pdf:
        for i,sheet in enumerate(manifest['sheets']):
            x,y=sheet['origin'];w,h=sheet['size']; fig.set_size_inches(w/25.4,h/25.4)
            ax.set_xlim(x+shift[0],x+shift[0]+w);ax.set_ylim(y+shift[1],y+shift[1]+h)
            pdf.savefig(fig,facecolor='#212830')
            if previews:fig.savefig(Path(previews)/f'page_{i+1:02}.png',dpi=65,facecolor='#212830')
    plt.close(fig)


def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(); sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('build');p.add_argument('job');p.add_argument('--dxf',required=True);p.add_argument('--manifest',required=True)
    p=sub.add_parser('review');p.add_argument('source');p.add_argument('--manifest',required=True);p.add_argument('--native');p.add_argument('--report',required=True)
    p=sub.add_parser('render');p.add_argument('source');p.add_argument('--manifest',required=True);p.add_argument('--native',action='store_true');p.add_argument('--pdf',required=True);p.add_argument('--previews')
    args=parser.parse_args()
    if args.command=='build':
        result=build(args.job,args.dxf,args.manifest);print('Built',len(result['sheets']),'sheets and',len(result['dimensions']),'dimensions')
    elif args.command=='review':
        result=review(args.source,args.manifest,args.native);write_json(args.report,result);print(json.dumps(result,ensure_ascii=True))
        if not result['pass']: raise SystemExit(2)
    else: render(args.source,args.manifest,args.pdf,args.previews,args.native)


if __name__=='__main__': main()
