// SPDX-License-Identifier: MPL-2.0
// A synthetic two-color compass on transparent pixels for native image bullets.
import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers
guard CommandLine.arguments.count==2 else { exit(2) }
let out=URL(fileURLWithPath:CommandLine.arguments[1])
guard out.pathExtension=="png", !FileManager.default.fileExists(atPath:out.path) else {exit(2)}
let ctx=CGContext(data:nil,width:144,height:144,bitsPerComponent:8,bytesPerRow:576,space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
ctx.clear(CGRect(x:0,y:0,width:144,height:144))
ctx.setFillColor(red:0.035,green:0.39,blue:0.37,alpha:1)
ctx.fillEllipse(in:CGRect(x:4,y:4,width:136,height:136))
func needle(_ coords:[Int],_ c:CGColor){
    ctx.setFillColor(c)
    ctx.beginPath()
    ctx.move(to:CGPoint(x:coords[0],y:coords[1]))
    for i in stride(from:2,to:coords.count,by:2){ctx.addLine(to:CGPoint(x:coords[i],y:coords[i+1]))}
    ctx.closePath()
    ctx.fillPath()
}
needle([52,90,110,116,92,54],CGColor(red:1,green:0.98,blue:0.91,alpha:1))
needle([52,90,34,28,92,54],CGColor(red:1,green:0.66,blue:0.27,alpha:1))
guard let dest=CGImageDestinationCreateWithURL(out as CFURL, UTType.png.identifier as CFString,1,nil) else {exit(3)}
CGImageDestinationAddImage(dest,ctx.makeImage()!,nil)
guard CGImageDestinationFinalize(dest) else {exit(4)}
