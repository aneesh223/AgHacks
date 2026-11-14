import Foundation
import CryptoKit

let source = try String(contentsOfFile: "apps/ios/PocketNav/LocalAssistant.swift", encoding: .utf8)
precondition(source.contains("while try autoreleasepool(invoking:"), "File hash reads need per-chunk autorelease pools")
let path = CommandLine.arguments[1]
let handle = try FileHandle(forReadingFrom: URL(fileURLWithPath: path))
var digest = SHA256()
while try autoreleasepool(invoking: {
    guard let bytes = try handle.read(upToCount: 1 << 20), !bytes.isEmpty else { return false }
    digest.update(data: bytes)
    return true
}) {}
let hash = digest.finalize().map { String(format: "%02x", $0) }.joined()
precondition(hash == "713fe7e5d3c3965f7106b0d0ee17615f7869c23c8d327996df8c1196fbcf07d5", "Pinned weights hash changed")
var usage = rusage()
precondition(getrusage(RUSAGE_SELF, &usage) == 0)
precondition(usage.ru_maxrss < 64 * 1024 * 1024, "Streaming hash exceeded DESIGN RSS bound")
print("COMPUTED on Mac: exact pinned hash verified; peak RSS \(usage.ru_maxrss) bytes below DESIGN 64 MiB check")
