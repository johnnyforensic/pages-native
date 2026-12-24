// SPDX-License-Identifier: MPL-2.0
// Assemble a local, reduced proof sheet from synthetic PDF renders for visual review.
import Foundation
import AppKit
guard CommandLine.arguments.count > 4,
      let columns = Int(CommandLine.arguments[1]), let width = Int(CommandLine.arguments[2]),
      (1...8).contains(columns), (60...1400).contains(width)
else { fatalError("contact.swift columns width fresh.png input1.png ...") }
let out = URL(fileURLWithPath: CommandLine.arguments[3])
let names = Array(CommandLine.arguments.dropFirst(4))
guard !names.isEmpty, names.count <= 80, out.pathExtension == "png" else { fatalError() }
let initial = NSImage(contentsOfFile: names[0])!
let height = Int(ceil(CGFloat(width) / initial.size.width * initial.size.height))
let rows = (names.count + columns - 1) / columns
let w = columns * (width + 3) + 3, h = rows * (height + 3) + 3
guard w*h < 50000000, let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: w,
       pixelsHigh: h, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
       colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)
else { fatalError("excessive size") }
let context = NSGraphicsContext(bitmapImageRep: bitmap)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = context
context.imageInterpolation = .high
NSColor.gray.setFill()
NSRect(x: 0, y: 0, width: w, height: h).fill()
for (n,name) in names.enumerated() {
    let image = NSImage(contentsOfFile:name)!
    let target = NSRect(x: 3 + n % columns * (width + 3), y: h - (1 + n / columns) * (height + 3),
                        width: width, height: height)
    image.draw(in:target,from:.zero,operation:.sourceOver,fraction:1)
}
NSGraphicsContext.restoreGraphicsState()
let bytes = bitmap.representation(using: .png, properties: [:])!
try bytes.write(to: out, options: .withoutOverwriting)

