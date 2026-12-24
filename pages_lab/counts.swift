// SPDX-License-Identifier: MPL-2.0
// Count with local Foundation segmentation. Input stays on stdin, output is numeric.
import Foundation
let raw=FileHandle.standardInput.readDataToEndOfFile()
guard raw.count<=96*1024*1024, let strings=(try? JSONSerialization.jsonObject(with:raw)) as? [String],
      strings.count<=40000 else {exit(2)}
var result=[[String:Int]]()
for text in strings {
    var words=0
    text.enumerateSubstrings(in:text.startIndex..<text.endIndex,options:[.byWords,.substringNotRequired]) {
        _,_,_,_ in words+=1
    }
    var space=0,visible=0,total=0
    for ch in text {
        total+=1
        if ch.isNewline {continue}
        space+=1
        if !ch.isWhitespace {visible+=1}
    }
    result.append(["foundation_words":words,"characters_including_breaks":total,
                   "characters_with_spaces":space,"characters_without_spaces":visible])
}
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject:result))
