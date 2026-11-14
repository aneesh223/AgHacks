// COMPUTED macOS Vision check of SYNTHETIC PNGs. No phone scanning proof.
import Foundation
import Vision

do {
    for path in CommandLine.arguments.dropFirst() {
        let request = VNDetectBarcodesRequest()
        request.symbologies = [.qr]
        let handler = VNImageRequestHandler(url: URL(fileURLWithPath: path), options: [:])
        try handler.perform([request])
        guard let results = request.results, results.count == 1,
              let payload = results.first?.payloadStringValue else {
            throw NSError(domain: "PairingQRCheck", code: 1,
                          userInfo: [NSLocalizedDescriptionKey: "Expected one QR payload in \(path)"])
        }
        print(payload)
    }
} catch {
    FileHandle.standardError.write(Data("\(error)\n".utf8))
    exit(1)
}
