// LocalLogger.swift
// PocketNav iOS demo app
//
// Local JSONL backup log. Every record the app produces is written to a
// local file in the app Documents directory, at full rate, whether or not
// the laptop stream is connected. If Wi-Fi dies mid-demo, the run is still
// recorded and can be replayed through the Python integrity layer later.
//
// File: Documents/pocketnav-<run_id>.jsonl, one JSON object per line.
// The file can be shared from the app (Share button) or pulled off the
// phone in Xcode via Window > Devices and Simulators > Installed Apps.

import Foundation

/// Thread-safe append-only JSONL writer plus the per-run sequence counter.
/// All writes go through one serial queue so records from the AR session,
/// CoreMotion, and CoreLocation callbacks never interleave mid-line.
final class LocalLogger {

    private let queue = DispatchQueue(label: "com.pocketnav.logger", qos: .utility)
    private let encoder: JSONEncoder = {
        let enc = JSONEncoder()
        enc.outputFormatting = []  // single line per record, no pretty print
        return enc
    }()

    private var fileHandle: FileHandle?
    private(set) var fileURL: URL?
    private(set) var runID: String = ""
    private var seq: Int = 0
    private(set) var recordsWritten: Int = 0

    /// Monotonic clock shared by all timestamps (seconds since boot).
    static func nowMono() -> Double {
        ProcessInfo.processInfo.systemUptime
    }

    /// Wall clock time (Unix epoch seconds) for the t field.
    static func nowEpoch() -> Double {
        Date().timeIntervalSince1970
    }

    /// Start a new run: create the log file and return the run id.
    /// Returns nil only if the Documents directory is unreachable.
    func startRun() -> String? {
        let runID = RunIdentity.makeRunID()
        let fileName = "\(runID).jsonl"
        guard let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first else {
            return nil
        }
        let url = docs.appendingPathComponent(fileName)
        // Create an empty file if needed, then open for appending.
        if !FileManager.default.fileExists(atPath: url.path) {
            FileManager.default.createFile(atPath: url.path, contents: nil)
        }
        guard let handle = try? FileHandle(forWritingTo: url) else {
            return nil
        }
        do {
            try handle.seekToEnd()
        } catch {
            return nil
        }
        queue.sync {
            self.fileHandle = handle
            self.fileURL = url
            self.runID = runID
            self.seq = 0
            self.recordsWritten = 0
        }
        return runID
    }

    /// Next per-run sequence number. Call once per record, on any thread.
    func nextSeq() -> Int {
        queue.sync {
            let s = seq
            seq += 1
            return s
        }
    }

    /// Encode one Codable record and append it as a single JSON line.
    /// Encoding happens on the caller thread; the file write is queued.
    func append<T: Encodable>(_ record: T) {
        guard let data = try? encoder.encode(record) else { return }
        appendData(data)
    }

    /// Append pre-encoded JSON data as one line (adds the newline).
    func appendData(_ data: Data) {
        queue.async { [weak self] in
            guard let self, let handle = self.fileHandle else { return }
            do {
                try handle.write(contentsOf: data)
                try handle.write(contentsOf: Data([0x0A]))  // newline
                self.recordsWritten += 1
            } catch {
                // Disk errors are not fatal to the demo; the stream may
                // still be live. The failure is visible because
                // recordsWritten stops increasing on the UI.
            }
        }
    }

    /// Flush and close the current run file. Safe to call when idle.
    func endRun() {
        queue.sync {
            try? fileHandle?.synchronize()
            try? fileHandle?.close()
            fileHandle = nil
        }
    }
}
