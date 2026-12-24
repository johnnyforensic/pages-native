// SPDX-License-Identifier: MPL-2.0
// Four-second local H.264 source. Orthographic disk lit by a moving sun.
// RGB frames only. Send the result to the video encoder in research/media.sh.
import Foundation
let w=640, h=360, count=96
let sink=FileHandle.standardOutput
func byte(_ n:Double)->UInt8 { UInt8(clamping:Int(n.rounded())) }
var backdrop=[UInt8](repeating:0,count:w*h*3)
for y in 0..<h {
    let weight=Double(y)/Double(h)
    for x in 0..<w {
        let offset=3*(w*y+x)
        let star=((x*72343+y*39217+(((x+323)*6425)^(y*192438)))%1613==0)
        backdrop[offset]=star ? 245:byte(10+weight*6)
        backdrop[offset+1]=star ? 218:byte(29+weight*23)
        backdrop[offset+2]=star ? 172:byte(45+weight*22)
    }
}
struct Facet {
    let offset:Int
    let x:Double
    let z:Double
    let albedo:Double
}
var surface=[Facet]()
for y in 0..<h {
    for x in 0..<w {
        let a=(Double(x)+0.5-320)/121, b=(Double(y)+0.5-180)/121
        let s=1-a*a-b*b
        if s<=0 { continue }
        let c=s.squareRoot()
        let maria=sin(5*a+2*b-1.8*c)+cos(13*b-7*a)+sin(9*a*b+7*c)
        let grain=cos(37*a-28*b)+sin(53*b)+sin(a*87+b*21)
        let reflect=1.0-0.19*max(0,min(1,maria))+0.019*grain
        surface.append(Facet(offset:3*(y*w+x),x:a,z:c,albedo:reflect))
    }
}
for frame in 0..<count {
    var pix=backdrop
    let phase=(0.125+Double(frame)/Double(count))*2*Double.pi
    let sunX=sin(phase),sunZ=cos(phase)
    for v in surface {
        let light=max(0,v.x*sunX+v.z*sunZ)
        let reflection=light/(light+v.z)
        let energy=(0.75*reflection+0.25*light).squareRoot()*v.albedo
        pix[v.offset]=byte(23+energy*271)
        pix[v.offset+1]=byte(56+energy*208)
        pix[v.offset+2]=byte(71+energy*149)
    }
    try sink.write(contentsOf:Data(pix))
}

