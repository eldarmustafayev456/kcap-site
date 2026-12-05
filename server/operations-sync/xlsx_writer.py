"""Fill the Artifact-authored template on aHost without additional packages."""
import datetime as dt
import math
import pathlib
import re
import zipfile
import xml.etree.ElementTree as ET
from reporting import HEADERS, TZ, iso, ReportError

NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKGREL = 'http://schemas.openxmlformats.org/package/2006/relationships'
ET.register_namespace('', NS)
ET.register_namespace('r', REL)


def tag(name): return '{'+NS+'}'+name


def column(index):
    value=''
    while index:
        index, rest=divmod(index-1,26); value=chr(65+rest)+value
    return value


def serial(value):
    if len(value)==10:
        parsed=dt.datetime.combine(dt.date.fromisoformat(value),dt.time())
    else:
        parsed=iso(value).astimezone(TZ).replace(tzinfo=None)
    return (parsed-dt.datetime(1899,12,30)).total_seconds()/86400


def clean(value):
    text=str(value)
    text=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]','',text)
    if len(text)>32767: raise ReportError('export_cell_too_large')
    return text


def fill(template, output, data, snapshot):
    if list(data)!=list(HEADERS): raise ReportError('register_sheet_mismatch')
    with zipfile.ZipFile(template) as original:
        parts={name:original.read(name) for name in original.namelist()}
    styles_root=ET.fromstring(parts['xl/styles.xml']);xfs=styles_root.find(tag('cellXfs'));fonts=styles_root.find(tag('fonts'));style_cache={}
    def decorated_style(base,kind):
        key=(str(base),kind)
        if key in style_cache:return style_cache[key]
        xf=ET.fromstring(ET.tostring(xfs[int(base)]));alignment=xf.find(tag('alignment'))
        if alignment is None:alignment=ET.SubElement(xf,tag('alignment'))
        alignment.set('horizontal','center' if kind=='date' else 'right' if kind=='count' else 'left')
        if kind in {'link','count'}:alignment.set('indent','1')
        xf.set('applyAlignment','1')
        if kind=='link':
            font=ET.fromstring(ET.tostring(fonts[int(xf.get('fontId','0'))]));color=font.find(tag('color'))
            if color is None:color=ET.SubElement(font,tag('color'))
            color.attrib.clear();color.set('rgb','FF006F75')
            underline=font.find(tag('u'))
            if underline is None:underline=ET.SubElement(font,tag('u'))
            underline.set('val','single');xf.set('fontId',str(len(fonts)));xf.set('applyFont','1');fonts.append(font);fonts.set('count',str(len(fonts)))
        index=str(len(xfs));xfs.append(xf);xfs.set('count',str(len(xfs)));style_cache[key]=index;return index
    # Drop any template shared-string cells only in replaced rows; retained headers
    # keep their original shared string table. All client strings are inline text.
    for index,(name,headers) in enumerate(HEADERS.items(),1):
        part='xl/worksheets/sheet'+str(index)+'.xml';root=ET.fromstring(parts[part]);body=root.find(tag('sheetData'))
        if body is None:raise ReportError('template_sheet_missing')
        styles={c.get('r')[:-1]:c.get('s','0') for row in body if row.get('r')=='6' for c in row}
        date_only=next((c.get('s','0') for row in body if row.get('r')=='7' for c in row if c.get('r')=='S7'),styles.get('S','0'))
        for row in list(body):
            if int(row.get('r','0'))>=6:body.remove(row)
        # Refresh capture metadata in the existing, visible cells.
        for row in body:
            for c in list(row):
                if c.get('r') in {'B3','D3'}:
                    address=c.get('r');style=c.get('s','0');c.clear();c.set('r',address);c.set('s',style)
                    if address=='B3':
                        c.set('t','inlineStr');ET.SubElement(ET.SubElement(c,tag('is')),tag('t')).text='TEST only' if snapshot['mode']=='test' else 'Production'
                    else:
                        c.set('s',decorated_style(style,'date'));ET.SubElement(c,tag('v')).text=str(serial(snapshot['snapshot_at']))
        hyperlinks=[]
        widths={}
        for col in root.findall(tag('cols')+'/'+tag('col')):
            for j in range(int(col.get('min')),int(col.get('max'))+1):widths[j]=float(col.get('width','20'))
        for rindex,values in enumerate(data[name],6):
            row=ET.SubElement(body,tag('row'),{'r':str(rindex),'ht':'14','customHeight':'1'});lines=1
            for cindex,value in enumerate(values,1):
                col=column(cindex);style=styles.get(col,'0');attrs={'r':col+str(rindex),'s':style};cell=ET.SubElement(row,tag('c'),attrs)
                if value is None or value=='':continue
                is_date=(name=='Requests' and cindex in {4,19,20}) or (name=='Communications' and cindex==2)
                if is_date:
                    if cindex==19 and len(str(value))==10:cell.set('s',date_only)
                    cell.set('s',decorated_style(cell.get('s'),'date'))
                    ET.SubElement(cell,tag('v')).text=str(serial(value))
                elif name=='Companies' and cindex==5:
                    if not isinstance(value,int) or value<0:raise ReportError('invalid_request_count')
                    cell.set('s',decorated_style(style,'count'))
                    ET.SubElement(cell,tag('v')).text=str(value)
                else:
                    text=clean(value);cell.set('t','inlineStr');node=ET.SubElement(ET.SubElement(cell,tag('is')),tag('t'));node.set('{http://www.w3.org/XML/1998/namespace}space','preserve');node.text=text
                    width=max(6,widths.get(cindex,20)-1);lines=max(lines,sum(max(1,math.ceil(len(s)/width)) for s in text.split('\n')))
                    if (name=='Companies' and cindex in {4,6}) or (name=='Requests' and cindex in {14,22}) or (name=='Communications' and cindex==6):
                        if re.match(r'^https://[^\s]+$',text):
                            cell.set('s',decorated_style(style,'link'));hyperlinks.append((attrs['r'],text))
            row.set('ht',str(max(14,14*lines+2 if lines>1 else 14)))
        last=max(6,5+len(data[name]));end=column(len(headers));ref='A5:'+end+str(last)
        dimension=root.find(tag('dimension'))
        if dimension is None:
            dimension=ET.Element(tag('dimension'));root.insert(1 if root.find(tag('sheetPr')) is not None else 0,dimension)
        dimension.set('ref','A1:'+end+str(last))
        old_links=root.find(tag('hyperlinks'))
        if old_links is not None:root.remove(old_links)
        relationship_path='xl/worksheets/_rels/sheet'+str(index)+'.xml.rels'
        rels=ET.fromstring(parts[relationship_path]) if relationship_path in parts else ET.Element('{'+PKGREL+'}Relationships')
        for old in list(rels):
            if old.get('Type','').endswith('/hyperlink'):rels.remove(old)
        if hyperlinks:
            container=ET.Element(tag('hyperlinks'));used={r.get('Id') for r in rels};counter=1
            for address,url in hyperlinks:
                while 'rIdKCAP'+str(counter) in used:counter+=1
                rid='rIdKCAP'+str(counter);used.add(rid)
                ET.SubElement(container,tag('hyperlink'),{'ref':address,'{'+REL+'}id':rid})
                ET.SubElement(rels,'{'+PKGREL+'}Relationship',{'Id':rid,'Type':REL+'/hyperlink','Target':url,'TargetMode':'External'})
            before={tag(n) for n in ['printOptions','pageMargins','pageSetup','headerFooter','drawing','legacyDrawing','tableParts','extLst']}
            position=next((i for i,e in enumerate(root) if e.tag in before),len(root));root.insert(position,container)
        parts[relationship_path]=ET.tostring(rels,encoding='utf-8',xml_declaration=True)
        parts[part]=ET.tostring(root,encoding='utf-8',xml_declaration=True)
        # Artifact's native tables remain filterable after replacing the rows.
        for table_path,content in list(parts.items()):
            if table_path.startswith('xl/tables/') and table_path.endswith('.xml'):
                table=ET.fromstring(content)
                if table.get('name')=='KCAP'+name:
                    table.set('ref',ref);auto=table.find(tag('autoFilter'))
                    if auto is not None:auto.set('ref',ref)
                    parts[table_path]=ET.tostring(table,encoding='utf-8',xml_declaration=True)
    parts['xl/styles.xml']=ET.tostring(styles_root,encoding='utf-8',xml_declaration=True)
    target=pathlib.Path(output);target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    temp=target.with_suffix('.xlsx.pending')
    with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as result:
        for path,content in parts.items():result.writestr(path,content)
    temp.chmod(0o600)
    with zipfile.ZipFile(temp) as saved:
        if saved.testzip() is not None:raise ReportError('xlsx_integrity_failed')
        for i,(name,expected) in enumerate(HEADERS.items(),1):
            root=ET.fromstring(saved.read('xl/worksheets/sheet'+str(i)+'.xml'))
            if root.findall('.//'+tag('f')):raise ReportError('unexpected_export_formula')
            if len(root.findall(tag('sheetData')+'/'+tag('row')))<3:raise ReportError('xlsx_header_missing')
    temp.replace(target)
    return target
