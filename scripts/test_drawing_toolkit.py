"""Regression checks for mixed datum ordering and meaningful review failures."""
import json
from pathlib import Path
import tempfile
import unittest

import ezdxf
from drawing_toolkit import build, review, sorted_baselines, normalize_text


def smoke_job():
    # Fictitious validation geometry; never a manufacturing deliverable.
    values = [45,95,145,20,57.5,132.5,170]
    entities = [{'type':'RECT','origin':[200,200],'size':[190,100]}]
    entities += [{'type':'CIRCLE','center':[200+v,210],'radius':1.8} for v in values]
    entities += [{'type':'CIRCLE','center':[250,280],'radius':9}]
    return {'sheets':[{'origin':[0,0],'size':[594,420],'title':'自动出图验证件','number':'TEST-01',
        'material':'测试材料','quantity':1,'scale':'1:1','date':'2026.11.27','tolerance':.005,
        'entities':entities,'baselines':[{'origin':[200,200],'axis':'x','side':'below','spacing':10,
        'points':[[200+v,210] for v in values]+[[295,250]]}],
        'dimensions':[{'kind':'linear','p1':[200,300],'p2':[390,300],'base':[295,360]},
        {'kind':'linear','p1':[390,200],'p2':[390,300],'base':[430,250],'angle':90},
        {'kind':'diameter','center':[370,210],'radius':1.8,'location':[420,320],'text':'7x<>'},
        {'kind':'radius','center':[250,280],'radius':9,'location':[275,330]}],
        'notes':[{'text':'测试样例，不用于加工','position':[68,60]}]}]}


class DrawingTests(unittest.TestCase):
    def test_merges_holes_slots_and_duplicate_columns(self):
        result=sorted_baselines([0,0],[[45,7],[95,7],[145,7],[20,50],[57.5,50],[95,50],[132.5,50],[170,50]],'x','below')
        self.assertEqual([x['value_mm'] for x in result],[20,45,57.5,95,132.5,145,170])
        self.assertTrue(all(a['base'][1]>b['base'][1] for a,b in zip(result,result[1:])))
        vertical=sorted_baselines([0,0],[[1,227.5],[2,7.5],[3,32.5]],'y','left')
        self.assertEqual([x['value_mm'] for x in vertical],[7.5,32.5,227.5])

    def test_rejects_ambiguous_datum(self):
        with self.assertRaises(ValueError):sorted_baselines([0,0],[[-1,0],[2,0]],'x','below')

    def test_native_zero_width_single_line_note_is_not_wrapped(self):
        doc=ezdxf.new();m=doc.modelspace()
        m.add_mtext('Material 5052 thickness 2 mm', dxfattribs={'insert':(50,100),'char_height':3.5,'width':0})
        normalize_text(doc)
        self.assertEqual(len(m.query('MTEXT')),0)
        note=m.query('TEXT').first
        self.assertEqual(note.dxf.text,'Material 5052 thickness 2 mm')
        self.assertAlmostEqual(note.dxf.insert.y,96.5)

    def test_build_review_detects_order_and_geometry_change(self):
        with tempfile.TemporaryDirectory(prefix='drawing-skill-test-') as temp:
            root=Path(temp);job=root/'job.json';source=root/'source.dxf';manifest=root/'manifest.json'
            job.write_text(json.dumps(smoke_job(),ensure_ascii=False),encoding='utf-8')
            evidence=build(job,source,manifest)
            self.assertEqual(len(evidence['dimensions']),11)
            self.assertTrue(review(source,manifest)['pass'])
            doc=ezdxf.readfile(source)
            self.assertEqual(doc.dimstyles.get('TASK_0').dxf.dimtdec,3)
            handles=evidence['groups'][0]['handles']
            dim=doc.entitydb[handles[0]];point=list(dim.dxf.defpoint);point[1]-=100;dim.dxf.defpoint=point
            wrong=root/'wrong-order.dxf';doc.saveas(wrong)
            self.assertTrue(review(wrong,manifest)['order_errors'])
            self.assertFalse(review(wrong,manifest)['pass'])
            doc=ezdxf.readfile(source);dim=doc.entitydb[handles[0]]
            point=list(dim.dxf.defpoint3);point[0]+=1;dim.dxf.defpoint3=point
            wrong=root/'wrong-value.dxf';doc.saveas(wrong)
            self.assertTrue(review(wrong,manifest)['missing_or_changed_dimensions'])
            doc=ezdxf.readfile(source);doc.dimstyles.get('TASK_0').dxf.dimtp=.02
            wrong=root/'wrong-tolerance.dxf';doc.saveas(wrong)
            self.assertTrue(any(x.get('reason')=='tolerance_changed' for x in review(wrong,manifest)['missing_or_changed_dimensions']))


if __name__=='__main__':unittest.main()
