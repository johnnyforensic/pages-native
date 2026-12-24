// SPDX-License-Identifier: MPL-2.0
// Ask Core Text only for already available, local font descriptors.
// Never register fonts, fetch on demand, or provide a substitute face.
import Foundation
import CoreText

let collection = CTFontCollectionCreateFromAvailableFonts(nil)
guard let descriptors = CTFontCollectionCreateMatchingFontDescriptors(collection) as? [CTFontDescriptor] else { exit(2) }
var faces=[[String:Any]]()
var sources=descriptors.map{ ($0, "collection") }
let supplemental=URL(fileURLWithPath:"/System/Library/Fonts/Supplemental")
let extras=(try? FileManager.default.contentsOfDirectory(at:supplemental,includingPropertiesForKeys:nil)) ?? []
for item in extras where ["ttf","otf","ttc"].contains(item.pathExtension.lowercased()) {
    let other=CTFontManagerCreateFontDescriptorsFromURL(item as CFURL) as? [CTFontDescriptor] ?? []
    sources.append(contentsOf:other.map{($0, "supplemental")})
}
for (descriptor,source) in sources {
    func str(_ value:CFString) -> String? {
        return CTFontDescriptorCopyAttribute(descriptor,value) as? String
    }
    guard let url = CTFontDescriptorCopyAttribute(descriptor,kCTFontURLAttribute) as? URL,
          url.isFileURL,
          let ps=str(kCTFontNameAttribute), let family=str(kCTFontFamilyNameAttribute),
          !ps.isEmpty, !ps.hasPrefix("."), !family.hasPrefix("."), ps.utf8.count<256,
          let traits = CTFontDescriptorCopyAttribute(descriptor,kCTFontTraitsAttribute) as? [CFString:Any],
          let mask = traits[kCTFontSymbolicTrait] as? NSNumber else { continue }
    let allowed=["/System/Library/","/Library/Fonts/",NSHomeDirectory()+"/Library/Fonts/",
                 "/System/Volumes/Preboot/Cryptexes/OS/System/Library/"]
    guard allowed.contains(where:{url.path.hasPrefix($0)}) else { continue }
    // A shipped supplemental face may report downloadable even with its TTC present.
    // Restrict selection to regular, readable local files, never descriptors with only a URL hint.
    guard FileManager.default.isReadableFile(atPath:url.path),
          let attrs=try? url.resourceValues(forKeys:[.isRegularFileKey,.isUbiquitousItemKey,.isSymbolicLinkKey]),
          attrs.isRegularFile==true, attrs.isSymbolicLink != true, attrs.isUbiquitousItem != true else { continue }
    let t=CTFontSymbolicTraits(rawValue:mask.uint32Value)
    faces.append(["source":source,"family":family, "postscript":ps, "style":str(kCTFontStyleNameAttribute) ?? "",
                  "bold":t.contains(.boldTrait), "italic":t.contains(.italicTrait),
                  "monospace":t.contains(.monoSpaceTrait), "color":t.contains(.colorGlyphsTrait),
                  "weight":(traits[kCTFontWeightTrait] as? NSNumber)?.doubleValue ?? 0,
                  "width":(traits[kCTFontWidthTrait] as? NSNumber)?.doubleValue ?? 0])
}
let out=try JSONSerialization.data(withJSONObject:faces,options:[.sortedKeys])
FileHandle.standardOutput.write(out)
