"""Import a task DXF as a new drawing and export DWG plus native read-back DXF.

Runtime validated on SolidWorks 2024; never modifies source parts or exits SW.
"""
import argparse
import os
from pathlib import Path
import sys
import uuid


def export(pid, source, dwg, roundtrip, automation_scripts, overwrite=False):
    import pythoncom
    import win32com.client
    from win32com.client import VARIANT
    automation_scripts = Path(automation_scripts).resolve()
    if not (automation_scripts/'sw_connect.py').is_file():
        raise FileNotFoundError('Installed solidworks-automation/scripts required')
    sys.path.insert(0,str(automation_scripts))
    from sw_connect import get_com_member as g, create_empty_dispatch_variant
    import sw_drawing

    source=Path(source).resolve();dwg=Path(dwg).resolve();roundtrip=Path(roundtrip).resolve()
    if not source.is_file() or source.suffix.lower()!='.dxf' or dwg.suffix.lower()!='.dwg' or roundtrip.suffix.lower()!='.dxf':
        raise ValueError('Input DXF, output DWG and separate roundtrip DXF required')
    if len({str(p).casefold() for p in (source,dwg,roundtrip)})!=3:
        raise ValueError('Input/output paths must differ')
    for path in (dwg,roundtrip):
        if path.exists() and not overwrite:raise FileExistsError(str(path)+'; use --overwrite only for authorized working outputs')
        path.parent.mkdir(parents=True,exist_ok=True)
    rot=pythoncom.GetRunningObjectTable();ctx=pythoncom.CreateBindCtx(0);matches=[]
    for moniker in rot.EnumRunning():
        if moniker.GetDisplayName(ctx,None)==f'SolidWorks_PID_{pid}':
            matches.append(win32com.client.Dispatch(rot.GetObject(moniker).QueryInterface(pythoncom.IID_IDispatch)))
    if len(matches)!=1:raise RuntimeError('Requested running SolidWorks instance not found')
    app=matches[0]
    if int(g(app,'GetProcessID'))!=pid:raise RuntimeError('Process mismatch')
    if str(g(app,'RevisionNumber')).split('.')[0]!='32':
        raise RuntimeError('This exporter was validated on SW2024; use the parent skill for this version')
    before={str(g(d,'GetTitle')) for d in (g(app,'GetDocuments') or [])}
    import_data=app.GetImportFileData(str(source))
    import_data._oleobj_.InvokeTypes(import_data._oleobj_.GetIDsOfNames('ImportMethod'),0,
        pythoncom.DISPATCH_PROPERTYPUT,(pythoncom.VT_VOID,0),((pythoncom.VT_BSTR,1),(pythoncom.VT_I4,1)),'',1)
    errors=VARIANT(pythoncom.VT_BYREF|pythoncom.VT_I4,0)
    drawing=app.LoadFile4(str(source),'',import_data,errors)
    if drawing is None or g(drawing,'GetType')!=3 or str(g(drawing,'GetTitle')) in before:
        raise RuntimeError('Import did not yield a fresh task drawing; no existing document changed')
    if not drawing.ActivateSheet('Model'):raise RuntimeError('Expected imported Model sheet missing')
    view=g(drawing,'GetFirstView')
    while view:
        for note in g(view,'GetNotes') or []:
            annotation=g(note,'GetAnnotation');fmt=annotation.GetTextFormat(0)
            fmt.TypeFaceName='仿宋';fmt.WidthFactor=1.;annotation.SetTextFormat(0,False,fmt)
        for dimension in sw_drawing._MODULE._view_display_dimensions(view):
            annotation=g(dimension,'GetAnnotation');fmt=annotation.GetTextFormat(0)
            fmt.TypeFaceName='Arial';fmt.WidthFactor=1.;fmt.CharHeight=.003;annotation.SetTextFormat(0,False,fmt)
            prefix=str(dimension.GetText(1) or '')
            clean=prefix.replace('Ø','').replace('Φ','').replace('⌀','').replace('%%c','')
            if clean!=prefix:dimension.SetText(1,clean)
        view=g(view,'GetNextView')
    previous_font=app.GetUserPreferenceIntegerValue(1)
    temps=[];success=False
    try:
        if not app.SetUserPreferenceIntegerValue(1,1):raise RuntimeError('Cannot enable TrueType export')
        for final in (dwg,roundtrip):
            temp=final.with_name(final.stem+'.building-'+uuid.uuid4().hex[:8]+final.suffix);temps.append((temp,final))
            activation_error=VARIANT(pythoncom.VT_BYREF|pythoncom.VT_I4,0)
            active=app.ActivateDoc3(g(drawing,'GetTitle'),False,0,activation_error)
            if active is None or g(active,'GetType')!=3:raise RuntimeError('Task drawing could not be activated')
            err=VARIANT(pythoncom.VT_BYREF|pythoncom.VT_I4,0);warning=VARIANT(pythoncom.VT_BYREF|pythoncom.VT_I4,0)
            ok=drawing.Extension.SaveAs(str(temp),0,1,create_empty_dispatch_variant(),err,warning)
            if not ok or not temp.is_file() or temp.stat().st_size==0:
                raise RuntimeError(f'Native export failed: errors={err.value}, warnings={warning.value}, path={temp}')
        if not temps[0][0].read_bytes().startswith(b'AC10'):raise RuntimeError('Invalid native DWG header')
        for temp,final in temps:os.replace(temp,final)
        success=True
    finally:
        app.SetUserPreferenceIntegerValue(1,previous_font)
        if success:app.CloseDoc(g(drawing,'GetTitle'))
        else:print('Task drawing retained for diagnosis; user documents were not closed',file=sys.stderr)
    return {'dwg':str(dwg),'roundtrip':str(roundtrip),'pid':pid}


def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser()
    parser.add_argument('--pid',type=int,required=True);parser.add_argument('--input',required=True)
    parser.add_argument('--dwg',required=True);parser.add_argument('--roundtrip',required=True)
    parser.add_argument('--automation-scripts',default=str(Path.home()/'.codex/skills/solidworks-automation/scripts'))
    parser.add_argument('--overwrite',action='store_true')
    args=parser.parse_args();print(export(args.pid,args.input,args.dwg,args.roundtrip,args.automation_scripts,args.overwrite))


if __name__=='__main__':main()
