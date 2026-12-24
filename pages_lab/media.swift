// SPDX-License-Identifier: MPL-2.0
// Only inspect the validated self-contained ISO file in a private temporary directory.
// No playback, device input, contacts, network paths or embedding of source paths.
import Foundation
import AVFoundation
import ImageIO
import UniformTypeIdentifiers

func fail(_ why:String) -> Never {
    FileHandle.standardError.write(Data((why+"\n").utf8))
    exit(2)
}
func inspect(_ input:URL,_ requested:Double?) async throws {
    let asset = AVURLAsset(url:input, options:[
        AVURLAssetAllowsCellularAccessKey:false,
        AVURLAssetAllowsExpensiveNetworkAccessKey:false,
        AVURLAssetAllowsConstrainedNetworkAccessKey:false])
    guard try await asset.load(.isPlayable), try await !asset.load(.hasProtectedContent) else {
        fail("Unsupported local media")
    }
    let length = try await asset.load(.duration).seconds
    guard length.isFinite, length>0, length<=3600 else { fail("Invalid duration") }
    var info:[[String:Any]]=[]
    for track in try await asset.load(.tracks) {
        let t = try await track.load(.timeRange)
        let size = try await track.load(.naturalSize)
        let matrix = try await track.load(.preferredTransform)
        let name = track.mediaType.rawValue
        let volume = try await track.load(.preferredVolume)
        let language = try await track.load(.languageCode) ?? "und"
        guard (name=="vide" || name=="soun"), t.start.seconds==0, matrix.isIdentity,
              try await track.load(.isEnabled), volume==(name=="soun" ? 1 : 0),
              t.duration.seconds.isFinite, t.duration.seconds>0,
              size.width<=4096, size.height<=4096 else { fail("Unsupported track") }
        info.append(["media":name,"bytes":try await track.load(.totalSampleDataLength),
                     "width":size.width,"height":size.height,"ticks":t.duration.value,
                     "timescale":t.duration.timescale,"language":language])
    }
    var out:[String:Any] = ["seconds":length,"tracks":info]
    if let s=requested {
        guard s.isFinite,s>=0,s<length else { fail("Frame outside the movie") }
        let generator=AVAssetImageGenerator(asset:asset)
        generator.appliesPreferredTrackTransform=true
        generator.requestedTimeToleranceBefore = .zero
        generator.requestedTimeToleranceAfter = .zero
        let (frame,actual)=try await generator.image(at:CMTime(seconds:s,preferredTimescale:600000))
        guard frame.width<=4096,frame.height<=4096 else { fail("Oversized poster") }
        let raw=NSMutableData()
        guard let target=CGImageDestinationCreateWithData(raw,UTType.png.identifier as CFString,1,nil) else {
            fail("PNG encoder unavailable")
        }
        CGImageDestinationAddImage(target,frame,nil)
        guard CGImageDestinationFinalize(target) else { fail("PNG conversion failed") }
        try (raw as Data).write(to:input.deletingLastPathComponent().appendingPathComponent("poster.png"),
                                options:.withoutOverwriting)
        out["frame_time"]=actual.seconds
    }
    FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject:out,options:.sortedKeys))
}
guard [2,3].contains(CommandLine.arguments.count) else { fail("input [poster seconds]") }
do {
    try await inspect(URL(fileURLWithPath:CommandLine.arguments[1]),
                      CommandLine.arguments.count==3 ? Double(CommandLine.arguments[2]) : nil)
} catch {
    fail("Apple AVFoundation could not inspect this media asset")
}
