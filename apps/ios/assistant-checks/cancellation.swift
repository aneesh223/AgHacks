import Foundation

@main struct CancellationCheck {
    static func main() async throws {
        let source = try String(contentsOfFile: "apps/ios/PocketNav/LocalAssistant.swift", encoding: .utf8)
        precondition(source.range(of: #"\}\s*try Task\.checkCancellation\(\)\s*metrics \+="#,
                                  options: .regularExpression) != nil,
                     "Generation must check cancellation after the AsyncStream loop")
        let stream = AsyncStream<Int> { _ in }
        let task = Task { () throws -> String in
            for await _ in stream { try Task.checkCancellation() }
            try Task.checkCancellation()
            return "incorrect normal completion"
        }
        task.cancel()
        do { _ = try await task.value; preconditionFailure("Cancelled stream returned normally") }
        catch is CancellationError { print("COMPUTED SYNTHETIC AsyncStream cancellation check passes") }
    }
}
