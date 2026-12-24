// SPDX-License-Identifier: MPL-2.0
// Offline Apple PDFKit inspector. Only called on a local PDF supplied to the CLI.
// JSON goes through a private pipe. Optional raster pages go into a new directory.
import Foundation
import AppKit
import PDFKit
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

func fail(_ reason:String) -> Never {
    FileHandle.standardError.write(Data((reason + "\n").utf8))
    exit(2)
}
func frame(_ r:CGRect, _ b:CGRect) -> [Double] {
    [r.minX-b.minX,b.maxY-r.maxY,r.width,r.height]
}
func png(_ page:PDFPage, _ b:CGRect, _ scale:Int, _ url:URL) throws {
    let s=Double(scale), w=Int(ceil(b.width*s)), h=Int(ceil(b.height*s))
    guard w*h<=32000000,
          let space=CGColorSpace(name:CGColorSpace.sRGB),
          let c=CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,
                          space:space,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)
    else { fail("Cannot allocate a safe page raster") }
    c.setFillColor(CGColor(gray:1,alpha:1))
    c.fill(CGRect(x:0,y:0,width:w,height:h))
    c.scaleBy(x:s,y:s)
    c.translateBy(x:-b.minX,y:-b.minY)
    page.draw(with:.mediaBox,to:c)
    c.flush()
    let data=NSMutableData()
    guard let img=c.makeImage(),
          let dest=CGImageDestinationCreateWithData(data,UTType.png.identifier as CFString,1,nil)
    else { fail("Cannot encode a page raster") }
    CGImageDestinationAddImage(dest,img,nil)
    guard CGImageDestinationFinalize(dest) else { fail("Cannot finish a page raster") }
    try (data as Data).write(to:url,options:.withoutOverwriting)
}

let args=CommandLine.arguments
guard args.count==4,let scale=Int(args[3]),(1...3).contains(scale),
      let pdf=PDFDocument(url:URL(fileURLWithPath:args[1])),
      !pdf.isLocked,!pdf.isEncrypted,pdf.pageCount>0,pdf.pageCount<=500
else { fail("Expected an unencrypted PDF of 1–500 pages") }
var total=0
for index in 0..<pdf.pageCount {
    try autoreleasepool {
        guard let p=pdf.page(at:index),p.rotation==0 else { fail("Unsupported rotated PDF page") }
        let b=p.bounds(for:.mediaBox)
        guard b.width>0,b.height>0,b.width<=8192,b.height<=8192,
              b.equalTo(p.bounds(for:.cropBox)) else { fail("Unsupported PDF crop or media box") }
        let attributed=p.attributedString ?? NSAttributedString(string:"")
        let text=(p.string ?? "") as NSString
        total+=text.length
        guard text.length<=120000,total<=1000000,text.length==p.numberOfCharacters,
              (text as String)==attributed.string else { fail("Cannot safely map PDF text offsets") }
        var fonts=[[String:Any]]()
        attributed.enumerateAttributes(in:NSRange(location:0,length:attributed.length)) { attrs,span,_ in
            var row:[String:Any]=["at":span.location,"length":span.length]
            if let f=attrs[.font] as? NSFont {
                row["font"]=f.fontName
                row["size"]=f.pointSize
            }
            if let c=(attrs[.foregroundColor] as? NSColor)?.usingColorSpace(.sRGB) {
                row["color"]=String(format:"#%02X%02X%02X",Int(round(c.redComponent*255)),
                                    Int(round(c.greenComponent*255)),Int(round(c.blueComponent*255)))
            }
            fonts.append(row)
        }
        var bounds=[[Double]]()
        for j in 0..<text.length {
            // characterBounds(at:) indexes the PDF content stream, which can
            // diverge from reading order. Select in the NSString instead.
            let code=text.character(at:j)
            if (0xDC00...0xDFFF).contains(code) || code==10 || code==13 || code==0xFFFC {
                bounds.append([])
                continue
            }
            let length=(0xD800...0xDBFF).contains(code) ? 2 : 1
            let selection=p.selection(for:NSRange(location:j,length:length))
            let r=selection?.bounds(for:p) ?? .null
            if r.isEmpty || r.isNull || r.isInfinite { bounds.append([]) }
            else { bounds.append(frame(r,b)) }
        }
        var links=[[String:Any]]()
        var destinations=[[String:Any]]()
        for a in p.annotations where a.type=="Link" {
            if let u=a.url ?? (a.action as? PDFActionURL)?.url {
                links.append(["url":u.absoluteString,"box":frame(a.bounds,b)])
            } else if let destination = a.destination ?? (a.action as? PDFActionGoTo)?.destination,
                      let target = destination.page {
                let n = pdf.index(for:target)
                if n >= 0 && n < pdf.pageCount {
                    destinations.append(["page":n+1,"box":frame(a.bounds,b)])
                }
            }
        }
        if args[2] != "-" {
            let out=URL(fileURLWithPath:args[2],isDirectory:true)
                .appendingPathComponent(String(format:"page-%03d.png",index+1))
            try png(p,b,scale,out)
        }
        let result:[String:Any]=["page":index+1,"size":[b.width,b.height],"text":text,
                                  "bounds":bounds,"links":links,"destinations":destinations,"fonts":fonts]
        FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject:result,options:[]))
        FileHandle.standardOutput.write(Data([10]))
    }
}

