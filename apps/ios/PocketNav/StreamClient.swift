// StreamClient.swift
// PocketNav iOS demo app
//
// Live stream to the laptop over a local WebSocket
// (URLSessionWebSocketTask, ws://<laptop-ip>:8765). The laptop runs
// receiver.py, which writes the same JSONL records the local log holds.
//
// Transport choice: WebSocket, not MultipeerConnectivity. Reasons:
// - receiver.py is stdlib-only Python, so the laptop needs no extra
//   install and no Apple hardware on the receiving side.
// - A plain ws:// URL is trivial to type into the app and to debug with
//   curl or a browser. MultipeerConnectivity is peer discovery magic
//   that fails silently on event Wi-Fi with client isolation.
// - The local JSONL log is the backup, so a dropped socket loses the
//   live view only, never the run data.
//
// NOTE: ws:// is cleartext. That is fine on a local demo network and is
// allowed by the NSAllowsLocalNetworking key in Info.plist. Never point
// this at a public server.
//
// Reconnect policy: exponential backoff 1s, 2s, 4s, 8s, capped at 10s,
// forever, until the user taps Stop. Messages sent while disconnected
// are dropped from the stream (they are still in the local log).

import Foundation

final class StreamClient: ObservableObject {

    enum ConnectionState: String {
        case disconnected
        case connecting
        case connected
    }

    @Published private(set) var state: ConnectionState = .disconnected
    @Published private(set) var messagesSent: Int = 0
    @Published private(set) var lastError: String?

    private var webSocketTask: URLSessionWebSocketTask?
    private var session: URLSession?
    private var url: URL?
    private var shouldStayConnected = false
    private var reconnectDelay: TimeInterval = 1.0
    private var reconnectWorkItem: DispatchWorkItem?
    private let queue = DispatchQueue(label: "com.pocketnav.stream", qos: .userInitiated)
    private let encoder: JSONEncoder = {
        let enc = JSONEncoder()
        enc.outputFormatting = []
        return enc
    }()

    /// Connect to ws://host:port. Call from the Start button.
    /// host is the laptop LAN IP shown by receiver.py at startup.
    func connect(host: String, port: Int) {
        let trimmed = host.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty,
              let url = URL(string: "ws://\(trimmed):\(port)") else {
            DispatchQueue.main.async { self.lastError = "Bad host: \(host)" }
            return
        }
        queue.async { [weak self] in
            guard let self else { return }
            self.url = url
            self.shouldStayConnected = true
            self.reconnectDelay = 1.0
            self.openSocket()
        }
    }

    /// Disconnect and stop reconnecting. Call from the Stop button.
    func disconnect() {
        queue.async { [weak self] in
            guard let self else { return }
            self.shouldStayConnected = false
            self.reconnectWorkItem?.cancel()
            self.reconnectWorkItem = nil
            self.webSocketTask?.cancel(with: .goingAway, reason: nil)
            self.webSocketTask = nil
            self.session?.invalidateAndCancel()
            self.session = nil
            DispatchQueue.main.async { self.state = .disconnected }
        }
    }

    /// Send one Codable record as a single WebSocket text message.
    /// Drops silently while disconnected; the local log is the record.
    /// `completion` (optional, main queue) reports whether the transport finished the send:
    /// false when there is no socket, the record cannot be encoded, or the send failed.
    func send<T: Encodable>(_ record: T, completion: ((Bool) -> Void)? = nil) {
        guard let data = try? encoder.encode(record),
              let text = String(data: data, encoding: .utf8) else {
            if let completion { DispatchQueue.main.async { completion(false) } }
            return
        }
        sendText(text, completion: completion)
    }

    /// Send pre-encoded JSON text as one message. See `send` for `completion`.
    func sendText(_ text: String, completion: ((Bool) -> Void)? = nil) {
        queue.async { [weak self] in
            guard let self, let task = self.webSocketTask else {
                if let completion { DispatchQueue.main.async { completion(false) } }
                return
            }
            task.send(.string(text)) { [weak self] error in
                if let error {
                    DispatchQueue.main.async {
                        self?.lastError = error.localizedDescription
                        completion?(false)
                    }
                    self?.scheduleReconnect()
                } else {
                    DispatchQueue.main.async {
                        self?.messagesSent += 1
                        completion?(true)
                    }
                }
            }
        }
    }

    // MARK: - Private

    private func openSocket() {
        guard let url else { return }
        DispatchQueue.main.async { self.state = .connecting }
        let session = URLSession(configuration: .default)
        self.session = session
        let task = session.webSocketTask(with: url)
        self.webSocketTask = task
        task.resume()
        DispatchQueue.main.async {
            self.state = .connected
            self.lastError = nil
        }
        // URLSessionWebSocketTask answers ping frames automatically.
        // The receive loop only needs to stay alive so a server-side
        // close or error surfaces promptly instead of on the next send.
        receiveLoop()
    }

    private func receiveLoop() {
        webSocketTask?.receive { [weak self] result in
            guard let self else { return }
            switch result {
            case .success:
                // Server messages (acks) are informational only; keep
                // listening. receiver.py currently sends none.
                self.receiveLoop()
            case .failure(let error):
                DispatchQueue.main.async {
                    self.lastError = error.localizedDescription
                }
                self.scheduleReconnect()
            }
        }
    }

    private func scheduleReconnect() {
        queue.async { [weak self] in
            guard let self, self.shouldStayConnected else { return }
            // Tear down the dead task before reconnecting.
            self.webSocketTask?.cancel(with: .goingAway, reason: nil)
            self.webSocketTask = nil
            self.session?.invalidateAndCancel()
            self.session = nil
            DispatchQueue.main.async { self.state = .disconnected }
            self.reconnectWorkItem?.cancel()
            let delay = self.reconnectDelay
            self.reconnectDelay = min(self.reconnectDelay * 2, 10.0)
            let work = DispatchWorkItem { [weak self] in
                guard let self, self.shouldStayConnected else { return }
                self.openSocket()
            }
            self.reconnectWorkItem = work
            self.queue.asyncAfter(deadline: .now() + delay, execute: work)
        }
    }
}
