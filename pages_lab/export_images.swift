// SPDX-License-Identifier: MPL-2.0
// ImageIO metadata only. Never resolve sidecars or follow links.
import Foundation
import ImageIO
import UniformTypeIdentifiers
func fail() -> Never { exit(2) }
for path in CommandLine.arguments.dropFirst() {
    try autoreleasepool {
        let opts = [kCGImageSourceShouldCache:false] as CFDictionary
        guard let source=CGImageSourceCreateWithURL(URL(fileURLWithPath:path) as CFURL,opts),
              CGImageSourceGetCount(source)==1,
              CGImageSourceGetStatus(source) == .statusComplete,
              let key=CGImageSourceGetType(source) as String?,
              let type=UTType(key)?.preferredFilenameExtension,
              ["png","jpeg","jpg","tiff","tif","heic","heif","gif","webp"].contains(type),
              let info=CGImageSourceCopyPropertiesAtIndex(source,0,opts) as? [CFString:Any],
              let w=info[kCGImagePropertyPixelWidth] as? Int, let h=info[kCGImagePropertyPixelHeight] as? Int,
              w>0, h>0, w<=50000, h<=50000, w*h<=120000000 else {fail()}
        let item:[String:Any]=["format":type,"width":w,"height":h,
           "orientation":info[kCGImagePropertyOrientation] as? Int ?? 1]
        FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject:item))
        FileHandle.standardOutput.write(Data([10]))
    }
}
