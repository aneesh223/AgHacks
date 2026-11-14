//
//  LaptopScannerSheet.swift
//  OpenRover
//
//  New for OpenRover. Reads the laptop's pairing QR code with VisionKit. The first code that
//  parses is handed back and the sheet closes; a code that does not parse shows one sentence and
//  scanning goes on. Where the scanner is unavailable (simulator, camera denied) it says so.
//

import RoverLogic
import SwiftUI
import VisionKit

struct LaptopScannerSheet: View {
    /// Called once with a link that `PairingLink.parse` accepts.
    let onFound: (URL) -> Void
    let onCancel: () -> Void
    @State private var sawInvalid = false

    var body: some View {
        ORPage {
            CKCard(title: "Laptop code", systemImage: "qrcode.viewfinder") {
                if DataScannerViewController.isSupported && DataScannerViewController.isAvailable {
                    QRScanner { payload in
                        if let url = URL(string: payload), PairingLink.parse(url) != nil {
                            onFound(url)
                        } else {
                            sawInvalid = true
                        }
                    }
                    .aspectRatio(CKMetrics.previewAspect, contentMode: .fit)
                    .background(CKColor.previewGround)
                    .clipShape(RoundedRectangle(cornerRadius: CKRadius.button, style: .continuous))
                    .accessibilityElement()
                    .accessibilityLabel("Camera")
                    .accessibilityHint("Point it at the code receiver.py shows on the laptop")
                    if sawInvalid {
                        ORNotice(systemImage: "qrcode", text: "Not an OpenRover code.")
                    }
                } else {
                    ORNotice(systemImage: "camera",
                             text: "No scanner here. Use the Camera app or type the address.")
                }
                CKBigButton(title: "Cancel", systemImage: "xmark", role: .secondary,
                            hint: "Closes the scanner") { onCancel() }
            }
        }
    }
}

/// `DataScannerViewController` limited to QR codes; reports each newly seen payload string.
private struct QRScanner: UIViewControllerRepresentable {
    let onPayload: (String) -> Void

    func makeUIViewController(context: Context) -> DataScannerViewController {
        let scanner = DataScannerViewController(recognizedDataTypes: [.barcode(symbologies: [.qr])],
                                                isHighlightingEnabled: true)
        scanner.delegate = context.coordinator
        return scanner
    }

    func updateUIViewController(_ scanner: DataScannerViewController, context: Context) {
        context.coordinator.onPayload = onPayload
        if !scanner.isScanning { try? scanner.startScanning() }
    }

    static func dismantleUIViewController(_ scanner: DataScannerViewController, coordinator: Coordinator) {
        scanner.stopScanning()
    }

    func makeCoordinator() -> Coordinator { Coordinator(onPayload: onPayload) }

    @MainActor final class Coordinator: NSObject, DataScannerViewControllerDelegate {
        var onPayload: (String) -> Void

        init(onPayload: @escaping (String) -> Void) { self.onPayload = onPayload }

        func dataScanner(_ dataScanner: DataScannerViewController, didAdd addedItems: [RecognizedItem],
                         allItems: [RecognizedItem]) {
            for case .barcode(let code) in addedItems {
                if let payload = code.payloadStringValue { onPayload(payload) }
            }
        }
    }
}
