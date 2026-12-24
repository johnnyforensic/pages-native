// SPDX-License-Identifier: MPL-2.0
// Original synthetic vector drawing. The PNG doubles as a geometric/color test target.
import Foundation
import AppKit
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers
let args = CommandLine.arguments
guard args.count == 3, ["night","dawn"].contains(args[1]),
      ["jpg","png"].contains(URL(fileURLWithPath:args[2]).pathExtension),
      !FileManager.default.fileExists(atPath: args[2]) else { exit(2) }
let dawn=args[1]=="dawn"
let w=1200,h=720
let ctx = CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:4*w,space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)!
ctx.translateBy(x:0,y:CGFloat(h))
ctx.scaleBy(x:1,y:-1)
let ink=0x122E3F, paper=0xFFF4D7, amber=0xFFB752, lake=0x296C70, jade=0x7BC4AD, leaf=0xD2DE98
let bg = dawn ? 0xF0B381 : ink
let sun = dawn ? paper : amber
func color(_ hex:Int)->CGColor { CGColor(srgbRed:CGFloat((hex>>16)&255)/255,green:CGFloat((hex>>8)&255)/255,blue:CGFloat(hex&255)/255,alpha:1) }
func oval(_ x:CGFloat,_ y:CGFloat,_ rx:CGFloat,_ ry:CGFloat,_ c:Int){
    ctx.setFillColor(color(c));ctx.fillEllipse(in:CGRect(x:x-rx,y:y-ry,width:2*rx,height:2*ry))
}
func line(_ pts:[(CGFloat,CGFloat)],_ width:CGFloat,_ c:Int){
    ctx.setStrokeColor(color(c));ctx.setLineWidth(width);ctx.setLineCap(.round)
    ctx.beginPath();ctx.move(to:CGPoint(x:pts[0].0,y:pts[0].1))
    for v in pts.dropFirst(){ctx.addLine(to:CGPoint(x:v.0,y:v.1))}
    ctx.strokePath()
}
func curve(_ start:(CGFloat,CGFloat),_ pts:[[CGFloat]],_ c:Int) {
    ctx.beginPath(); ctx.move(to:CGPoint(x:start.0,y:start.1))
    for p in pts {ctx.addCurve(to:CGPoint(x:p[4],y:p[5]),control1:CGPoint(x:p[0],y:p[1]),control2:CGPoint(x:p[2],y:p[3]))}
    ctx.closePath();ctx.setFillColor(color(c));ctx.fillPath()
}
ctx.setFillColor(color(bg));ctx.fill(CGRect(x:0,y:0,width:w,height:h))
for i in 1...43{
    let x=CGFloat((i*173+33)%1110+45),y=CGFloat((i*i*21+11*i)%642+39)
    let r=CGFloat((i*7)%4+1)
    oval(x,y,r,r,dawn ? ink : paper)
}
oval(600,318,251,251,sun)
if !dawn { oval(679,265,208,208,bg) }
for side in [1.0,-1.0] {
    ctx.saveGState();ctx.translateBy(x:600,y:0);ctx.scaleBy(x:CGFloat(side),y:1)
    // Flower spikes just inside the edge give asymmetric crop checks.
    let dh:CGFloat = side>0 ? 52 : 0
    line([(518,720),(491,570-dh),(502,392-dh),(482,255-dh)],6,dawn ? lake:jade)
    for j in 0..<5 {
        let dy=CGFloat(j*48)-dh
        ctx.saveGState();ctx.translateBy(x:492,y:231+dy);ctx.rotate(by:-0.65)
        oval(0,0,13,31,side>0 ? paper:amber);ctx.restoreGState()
        ctx.saveGState();ctx.translateBy(x:516,y:247+dy);ctx.rotate(by:0.7)
        oval(0,0,12,30,side>0 ? amber:paper);ctx.restoreGState()
    }
    curve((519,720),[[425,675,409,548,307,542],[417,516,475,608,519,720]],lake)
    curve((517,720),[[480,590,584,543,574,445],[625,534,530,643,517,720]],dawn ? ink:jade)
    // Tails, forewings, veins, bands and ocelli.
    curve((9,353),[[120,307,254,358,204,447],[162,509,204,571,273,640],[177,617,130,538,105,491],[57,498,12,435,9,353]],lake)
    curve((18,352),[[147,316,217,377,171,451],[139,494,175,548,218,598],[159,543,151,475,100,468],[62,463,21,410,18,352]],jade)
    curve((10,334),[[89,229,186,155,375,171],[342,243,318,334,250,377],[173,416,59,389,10,356]],leaf)
    curve((21,334),[[137,198,241,183,348,183],[291,222,295,310,228,355],[143,409,43,364,21,347]],jade)
    curve((63,300),[[163,187,294,164,375,171],[297,184,248,208,226,226],[160,237,108,267,63,300]],paper)
    line([(15,345),(142,291),(263,246)],4,lake)
    line([(98,313),(190,327),(248,352)],3,lake)
    line([(142,291),(167,245)],3,lake)
    oval(207,292,30,27,ink);oval(207,292,19,17,amber);oval(202,287,8,7,paper)
    oval(119,429,18,17,ink);oval(119,429,10,10,amber)
    line([(9,303),(26,259),(58,224),(85,213)],5,paper)
    oval(85,213,6,6,paper)
    ctx.restoreGState()
}
oval(600,384,25,105,paper);oval(600,341,34,48,ink);oval(600,331,23,34,paper)
oval(600,294,23,18,paper)
for y in stride(from:392,through:462,by:17){line([(585,CGFloat(y)),(615,CGFloat(y))],4,lake)}
let image=ctx.makeImage()!
let out=URL(fileURLWithPath:args[2])
let fileType: UTType = out.pathExtension == "jpg" ? .jpeg : .png
guard let dest=CGImageDestinationCreateWithURL(out as CFURL,fileType.identifier as CFString,1,nil) else {exit(3)}
CGImageDestinationAddImage(dest,image,nil)
guard CGImageDestinationFinalize(dest) else {exit(4)}
