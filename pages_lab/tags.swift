// SPDX-License-Identifier: MPL-2.0
// Read the structure tree only. Never resolve annotations or load URLs.
import Foundation
import CoreGraphics
typealias Dict = CGPDFDictionaryRef
typealias Obj = CGPDFObjectRef

func fail(_ message:String) -> Never {
    FileHandle.standardError.write(Data((message+"\n").utf8))
    exit(2)
}
func text(_ dict:Dict, _ key:String) -> String? {
    var s:CGPDFStringRef?
    guard CGPDFDictionaryGetString(dict,key,&s),let s=s else {return nil}
    guard CGPDFStringGetLength(s)<=16384 else {fail("Oversized PDF label")}
    return CGPDFStringCopyTextString(s) as String?
}
func name(_ dict:Dict,_ key:String) -> String? {
    var value:UnsafePointer<CChar>?
    guard CGPDFDictionaryGetName(dict,key,&value),let value=value else {return nil}
    let str=String(cString:value)
    guard str.utf8.count<=512 else {fail("Oversized PDF name")}
    return str
}
func boolean(_ dict:Dict,_ key:String) -> Bool {
    var value:CGPDFBoolean=0
    return CGPDFDictionaryGetBoolean(dict,key,&value) && value != 0
}
func obj(_ dict:Dict,_ key:String) -> Obj? {
    var value:Obj?
    return CGPDFDictionaryGetObject(dict,key,&value) ? value : nil
}
func dictionary(_ dict:Dict,_ key:String) -> Dict? {
    var value:Dict?
    return CGPDFDictionaryGetDictionary(dict,key,&value) ? value : nil
}

final class Tree {
    var roles:Dict?
    var nodes=[[String:Any]]()
    var pages=[Dict:Int]()
    var seen=Set<Dict>()
    var content=0, others=0, total=0, bytes=0
    func walk(_ item:Obj,depth:Int,page:Int,parent:Int) {
        total+=1
        guard depth<=128 && total<=300000 else {fail("Structure tree limit")}
        switch CGPDFObjectGetType(item) {
        case .array:
            var a:CGPDFArrayRef?
            guard CGPDFObjectGetValue(item,.array,&a),let a=a else {fail("Invalid PDF array")}
            for i in 0..<CGPDFArrayGetCount(a) {
                var x:Obj?
                guard CGPDFArrayGetObject(a,i,&x),let x=x else {fail("Invalid PDF array element")}
                walk(x,depth:depth+1,page:page,parent:parent)
            }
        case .dictionary:
            var d:Dict?
            guard CGPDFObjectGetValue(item,.dictionary,&d),let d=d else {fail("Invalid dictionary")}
            if !seen.insert(d).inserted {fail("Reused structure node")}
            let p=dictionary(d,"Pg").flatMap {pages[$0]} ?? page
            let type=name(d,"Type")
            if type=="MCR" || type=="OBJR" {content+=1;return}
            guard let kind=name(d,"S") else {others+=1;return}
            let role=roles.flatMap {name($0,kind)} ?? kind
            var record:[String:Any]=["role":role,"page":p,"parent":parent]
            if let label=text(d,"Alt") {bytes+=label.utf8.count; record["alt"]=label}
            if let lang=text(d,"Lang") {bytes+=lang.utf8.count;record["language"]=lang}
            if obj(d,"ActualText") != nil {record["actual"]=true}
            if let attr=dictionary(d,"A"),let scope=name(attr,"Scope") {record["scope"]=scope}
            guard nodes.count<150000 && bytes<8000000 else {fail("Excessive element count or labels")}
            let index=nodes.count
            nodes.append(record)
            if let children=obj(d,"K") {walk(children,depth:depth+1,page:p,parent:index)}
        case .integer: content+=1
        default:others+=1
        }
    }
}

func inspect(_ path:String) throws {
    guard let doc=CGPDFDocument(URL(fileURLWithPath:path) as CFURL), !doc.isEncrypted,
          doc.numberOfPages>0,doc.numberOfPages<=500,let catalog=doc.catalog else {fail("Unsupported local PDF")}
    let tree=Tree()
    var indexed=0
    for i in 1...doc.numberOfPages {
        guard let p=doc.page(at:i),let ref=p.dictionary else {fail("Missing page dictionary")}
        tree.pages[ref]=i
        if obj(ref,"StructParents") != nil {indexed+=1}
    }
    let root=dictionary(catalog,"StructTreeRoot")
    let mark=dictionary(catalog,"MarkInfo")
    if let root=root {
        tree.roles=dictionary(root,"RoleMap")
        if let children=obj(root,"K") {tree.walk(children,depth:0,page:0,parent:-1)}
    }
    let result:[String:Any]=[
        "pages":doc.numberOfPages, "indexed_pages":indexed,
        "marked":mark.map {boolean($0,"Marked")} ?? false,
        "suspects":mark.map {boolean($0,"Suspects")} ?? false,
        "language":text(catalog,"Lang") ?? "",
        "structure_tree":root != nil,
        "parent_tree":root.map {obj($0,"ParentTree") != nil} ?? false,
        "content_refs":tree.content,"unrecognized":tree.others,"nodes":tree.nodes]
    let out=try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys])
    FileHandle.standardOutput.write(out)
    FileHandle.standardOutput.write(Data([10]))
}
let files=CommandLine.arguments.dropFirst()
guard files.count>0 && files.count<=200 else {fail("Supply 1–200 synthetic local PDFs")}
for file in files {try autoreleasepool {try inspect(file)}}
