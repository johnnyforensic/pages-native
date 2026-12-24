# SPDX-License-Identifier: MPL-2.0
"""Create a private, deterministic, self-contained USDZ mineral specimen."""
from math import pi,cos,sin
from struct import pack
from io import BytesIO
from zipfile import ZipFile,ZipInfo
from pages_lab.archive import write_new

def crystal(name,center,radius,height,off,spin,tint):
    points=[]
    rings=7
    for y,r in [(0,.82),(height*.14,1),(height*.73,.95)]:
        for k in range(rings):
            a=spin+k*2*pi/rings
            x=center[0]+radius*r*cos(a)+off[0]*y/height
            z=center[1]+radius*r*sin(a)+off[1]*y/height
            points.append((x,y,z))
    points.append((center[0]+off[0],height,center[1]+off[1]))
    vertices=[]
    counts=[]
    for i in range(rings):
        j=(i+1)%rings
        for q in (0,rings):
            vertices += [q+i,q+i+rings,q+j+rings,q+j]
            counts.append(4)
        vertices += [rings*2+i,rings*3,rings*2+j]
        counts.append(3)
    vertices.extend(range(rings))
    counts.append(rings)
    pts=', '.join('(%0.5f, %0.5f, %0.5f)'%p for p in points)
    return f"""
    def Mesh "{name}" (
        prepend apiSchemas = ["MaterialBindingAPI"]
    ) {{
        uniform token subdivisionScheme = "none"
        point3f[] points = [{pts}]
        int[] faceVertexCounts = {counts}
        int[] faceVertexIndices = {vertices}
        color3f[] primvars:displayColor = [{tint}] (
            interpolation = "constant"
        )
        rel material:binding = </Stone/{name}Surface>
    }}
    def Material "{name}Surface" {{
        token outputs:surface.connect = </Stone/{name}Surface/Preview.outputs:surface>
        def Shader "Preview" {{
            uniform token info:id = "UsdPreviewSurface"
            color3f inputs:diffuseColor = {tint}
            float inputs:metallic = 0.20
            float inputs:roughness = 0.31
            token outputs:surface
        }}
    }}
"""
def model():
    header='''#usda 1.0
(
    defaultPrim = "Stone"
    metersPerUnit = 0.01
    upAxis = "Y"
)

def Xform "Stone" {
'''
    meshes=[('Quartz',(0,0),.88,4.6,(.27,-.2),.1,(.03,.39,.36)),
            ('Aqua',(-.7,.28),.61,3.45,(-.78,.08),.28,(.13,.64,.54)),
            ('Ochre',(.75,.24),.48,2.73,(.54,.34),.48,(.89,.41,.065)),
            ('Blue',(-.09,.71),.62,2.2,(-.26,.42),.06,(.025,.17,.29)),
            ('Amber',(.41,.81),.37,1.6,(.51,.22),.19,(.93,.56,.12))]
    return (header+''.join(crystal(*m) for m in meshes)+'}\n').encode()

def usdz():
    f=BytesIO()
    with ZipFile(f,'w') as z:
        member=ZipInfo('Stone.usda')
        n=(-(30+len(member.filename)+4))%64
        member.extra=pack('<HH',0x1986,n)+bytes(n)
        z.writestr(member,model())
    raw=f.getvalue()
    assert raw[64:69]==b'#usda'
    return raw

if __name__=='__main__':
    import sys
    write_new(sys.argv[1],usdz())

