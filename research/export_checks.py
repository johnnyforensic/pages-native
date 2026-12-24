# SPDX-License-Identifier: MPL-2.0
"""Replay native, local auxiliary export and custom template experiments on synthetic files only."""
from __future__ import annotations
from io import BytesIO
from pathlib import Path
import plistlib
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image,ImageChops,ImageCms,ImageStat

from pages_lab.archive import Document
from pages_lab.check import structural
from pages_lab.compare import compare
from pages_lab.exports import check_export
from pages_lab.proof import inspect_pdf,proof
from pages_lab.snapshot import fingerprint
from pages_lab.util import load,require

BASE=Path('examples/Garden.pages')
ROOT=Path('evidence/exports')


def page_image(p):
    with Image.open(p) as img:
        icc=img.info.get('icc_profile')
        rgb=img.convert('RGB')
        if not icc:return rgb
        source=ImageCms.ImageCmsProfile(BytesIO(icc))
        return ImageCms.profileToProfile(rgb,source,ImageCms.createProfile('sRGB'))


def image_errors(pdf,images,reference_pages=None):
    with TemporaryDirectory(prefix='pages-images-') as tmp:
        tmp=Path(tmp)
        pages=inspect_pdf(pdf,tmp,2)
        refs=reference_pages if reference_pages is not None else list(range(1,len(pages)+1))
        require(len(refs)==len(images),'unexpected exported image count')
        metrics=[]
        for p,i in zip(images,refs,strict=True):
            actual=page_image(p)
            reference=page_image(tmp/f'page-{i:03}.png')
            # The native page-image exporter floors A4 extents. PDFKit rounds them up.
            fractional=actual.size!=reference.size
            if fractional:
                w,h=pages[i-1]['size']
                require(actual.size==(int(2*w),int(2*h)) and
                        all(0<=x-y<=1 for x,y in zip(reference.size,actual.size)),'unexpected image dimensions')
                reference=reference.resize(actual.size,Image.Resampling.LANCZOS,
                                            box=(0,reference.height-2*h,2*w,reference.height))
            diff=ImageStat.Stat(ImageChops.difference(reference,actual))
            mae,rms=(5.5,20) if fractional else (1,4)
            require(max(diff.mean)<mae and max(diff.rms)<rms,'image export visibly changed')
            item=dict(page=i,max_channel_mae=round(max(diff.mean),4),max_channel_rms=round(max(diff.rms),4),
                      fractional_extent=fractional)
            if fractional:
                reduced=tuple(x//6 for x in actual.size)
                small=ImageStat.Stat(ImageChops.difference(*[x.resize(reduced,Image.Resampling.LANCZOS)
                                                             for x in (reference,actual)]))
                require(max(small.mean)<1.6 and max(small.rms)<4,'page image composition changed')
                item['reduced_mae']=round(max(small.mean),4)
            metrics.append(item)
        return metrics


def identity(path):
    with ZipFile(path) as z:
        p=plistlib.loads(z.read('Metadata/Properties.plist'))
        return tuple(p[name] for name in ('documentUUID','privateUUID','stableDocumentUUID','shareUUID','versionUUID'))


def native(scale):
    stats={}
    identities=[identity(BASE)]
    for name in ('Work.pages','Work.template','Instance.pages','Reduced.pages'):
        path=ROOT/name
        result=compare(BASE,path,native_save=True)
        info=fingerprint(path)
        row=stats[name]=dict(sha256=info['sha256'],bytes=info['bytes'],semantic_match=result['semantic_match'])
        with Document(path) as d:
            row['records']=structural(d)['records']
            if name=='Reduced.pages':
                expected={'document_model.media.'+k for k in ('24','25','26')}
                expected.update('document_model.objects.1737653.'+k for k in (
                    'assets.image','assets.thumbnail','source_size[0]','source_size[1]'))
                require(set(result['differences'])==expected,'unexpected differences in reduced document')
                row['media_differences']=sorted(expected)
                with ZipFile(path) as z:
                    sizes=[]
                    for n in ('Data/Image-25.png','Data/Image-small-26.png'):
                        with Image.open(BytesIO(z.read(n))) as im:sizes.append(list(im.size))
                    require(sizes==[[937,562],[256,154]],'unexpected reduction dimensions')
                    row['pixel_sizes']=sizes
                row['shares_source_stable_id']=identity(path)[2]==identities[0][2]
                require(row['shares_source_stable_id'],'recheck stable identity')
            else:
                require(result['ok'],'native content changed')
                if name in ('Work.template','Instance.pages'):
                    token=identity(path)
                    require(all(token[0]!=other[0] and token[2]!=other[2] for other in identities),
                            'identity reused across template instances')
                    identities.append(token)
                    row['fresh_identity']=True
            if name in ('Instance.pages','Reduced.pages'):
                plan=load(BASE.with_suffix('.proof.json'))
                if name=='Reduced.pages':plan['differences']=[dict(page=1,box=[71,193,470,285])]
                row['proof']=proof(d,path.with_suffix('.pdf'),plan,reference=BASE.with_suffix('.pdf'),scale=scale)
                require([z['identical'] for z in row['proof']['comparison']]==[name=='Instance.pages',True,True],
                        'template or reduction raster mismatch')
    atlas=Path('examples/Atlas.pages')
    path=ROOT/'AtlasFlow.pages'
    diffs=compare(atlas,path,native_save=True)['differences']
    require(set(diffs)=={'document_model.document.mode','document_model.sections[0].template_id',
                         'document_model.sections[1].template_id'},'unexpected mode change')
    with Document(path) as d:
        require(d.body(d.body(1).rid(7),10012).get(1)==1,'expected flow mode')
        result=proof(d,path.with_suffix('.pdf'),load(atlas.with_suffix('.proof.json')),
                     reference=atlas.with_suffix('.pdf'),scale=scale)
        require(all(x['identical'] for x in result['comparison']),'layout conversion changed page render')
        stats[path.name]=dict(sha256=fingerprint(path)['sha256'],records=structural(d)['records'],
                              mode='flow',projected_differences=diffs,proof=result)
    return stats


def checks(scale=2):
    manifest=load(ROOT/'checks.json')
    results={}
    for name,entry in manifest.items():
        source=Path('examples')/entry['source']
        path=ROOT/name
        with Document(source) as d:
            report=check_export(d,path,entry['plan'])
        require(report['export_sha256']==entry['sha256'],'export bytes changed')
        require(report['text'].get('missing_body_words')==entry.get('missing'),'unexpected body word coverage')
        require(report['review']==entry['review'],'unexpected review diagnostic')
        report['observed_conversion_notes']=entry['notes']
        if 'page_images' in entry:
            report['image_comparison']=image_errors(source.with_suffix('.pdf'),[path/n for n in entry['page_images']],entry.get('reference_pages'))
        results[name]=report
    return dict(exports=results,documents=native(scale))


if __name__=='__main__':
    report=checks()
    print(len(report['exports']),'supplemental exports and',len(report['documents']),'native copies checked')
