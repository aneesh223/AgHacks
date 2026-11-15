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
// Reconnect policy (RoverLogic StreamLink, DESIGN): retry after 1 s, then
// every 2 s, until the user taps Stop; it resets once a handshake completes. Each socket has a task number and callbacks from an old socket
// are ignored, so a late send completion cannot tear down its replacement.
// The link reads connected only after the WebSocket open callback. Records
// sent before that, or while reconnecting, are dropped from the stream
// (they are still in the local log). A ping every 2 s must answer within
// 5 s (DESIGN) or the link counts as dead and reconnects.

import Foundation
import RoverLogic

final class StreamClient: NSObject, ObservableObject, URLSessionWebSocketDelegate {

    enum ConnectionState: String {
        case disconnected
        case connecting
        case connected
    }

    @Published private(set) var state: ConnectionState = .disconnected
    @Published private(set) var messagesSent: Int = 0
    @Published private(set) var lastError: String?

    // Everything below is touched on `queue` only.
    private var link = StreamLink()
    private var url: URL?
    private var session: URLSession?
    private var webSocketTask: URLSessionWebSocketTask?
    /// Task number of each live socket, so a callback can be checked against the current one.
    private var taskNumbers: [ObjectIdentifier: Int] = [:]
    private var reconnectWorkItem: DispatchWorkItem?
    /// The session bootstrap (session_start) sent first on every socket that opens.
    private var bootstrapText: String?
    private var pingWorkItem: DispatchWorkItem?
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
            self.tearDown()
            self.perform(self.link.start())
        }
    }

    /// The record every socket sends first when it opens, before any other record (session_start,
    /// same seq each time). Call right after `connect`; nil clears it.
    func setBootstrap<T: Encodable>(_ record: T?) {
        let text = record.flatMap { try? encoder.encode($0) }.flatMap { String(data: $0, encoding: .utf8) }
        queue.async { [weak self] in self?.bootstrapText = text }
    }

    /// Disconnect and stop reconnecting. Call from the Stop button.
    func disconnect() {
        queue.async { [weak self] in
            guard let self else { return }
            self.link.stop()
            self.bootstrapText = nil
            self.tearDown()
            self.publish()
        }
    }

    /// The app became active while recording: reconnect now if a retry is waiting, or check that
    /// a connected link is still alive.
    func appBecameActive() {
        queue.async { [weak self] in
            guard let self else { return }
            self.perform(self.link.becameActive())
        }
    }

    /// Send one Codable record as a single WebSocket text message.
    /// Dropped unless the link is connected; the local log is the record.
    /// `completion` (optional, main queue) reports whether the transport finished the send on a
    /// connected socket: false when dropped, not encodable, or the send failed.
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
            guard let self, self.link.acceptsSends, let task = self.webSocketTask else {
                if let completion { DispatchQueue.main.async { completion(false) } }
                return
            }
            let number = self.link.task
            task.send(.string(text)) { [weak self] error in
                guard let self else { return }
                self.queue.async {
                    if let error {
                        DispatchQueue.main.async { completion?(false) }
                        self.fail(number, error.localizedDescription)
                    } else {
                        DispatchQueue.main.async {
                            self.messagesSent += 1
                            completion?(true)
                        }
                    }
                }
            }
        }
    }

    // MARK: - URLSessionWebSocketDelegate (delegate queue; hop to `queue`)

    func urlSession(_ session: URLSession, webSocketTask: URLSessionWebSocketTask,
                    didOpenWithProtocol protocol: String?) {
        queue.async { [weak self] in
            guard let self, let number = self.taskNumbers[ObjectIdentifier(webSocketTask)] else { return }
            guard self.link.opened(task: number) else { return }
            // The bootstrap goes on the socket before the link accepts any other record, all on
            // this queue, so the laptop's file always opens with session_start.
            if let text = self.bootstrapText {
                webSocketTask.send(.string(text)) { [weak self] error in
                    guard let self else { return }
                    self.queue.async {
                        if let error { self.fail(number, error.localizedDescription) }
                        else { DispatchQueue.main.async { self.messagesSent += 1 } }
                    }
                }
            }
            self.link.bootstrapHandedOff(task: number)
            DispatchQueue.main.async { self.lastError = nil }
            self.publish()
            self.receiveLoop(webSocketTask, number)
            self.schedulePing(number)
        }
    }

    func urlSession(_ session: URLSession, webSocketTask: URLSessionWebSocketTask,
                    didCloseWith closeCode: URLSessionWebSocketTask.CloseCode, reason: Data?) {
        queue.async { [weak self] in
            guard let self, let number = self.taskNumbers[ObjectIdentifier(webSocketTask)] else { return }
            self.fail(number, "Laptop closed the connection")
        }
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        queue.async { [weak self] in
            guard let self, let number = self.taskNumbers[ObjectIdentifier(task)] else { return }
            self.fail(number, error?.localizedDescription ?? "Connection ended")
        }
    }

    // MARK: - Private (on `queue`)

    private func perform(_ action: StreamLink.Action) {
        switch action {
        case .none:
            break
        case .open(let number):
            openSocket(number)
        case .retry(let delay):
            reconnectWorkItem?.cancel()
            let work = DispatchWorkItem { [weak self] in
                guard let self else { return }
                self.perform(self.link.retryFired())
            }
            reconnectWorkItem = work
            queue.asyncAfter(deadline: .now() + delay, execute: work)
        case .ping(let number):
            ping(number)
        }
        publish()
    }

    private func openSocket(_ number: Int) {
        tearDown()
        guard let url else { return }
        let session = URLSession(configuration: .default, delegate: self, delegateQueue: nil)
        let task = session.webSocketTask(with: url)
        self.session = session
        webSocketTask = task
        taskNumbers[ObjectIdentifier(task)] = number
        task.resume()
    }

    /// A failure on socket `number`; ignored unless it is the current socket.
    private func fail(_ number: Int, _ message: String) {
        let action = link.failed(task: number)
        guard action != .none else { return }
        DispatchQueue.main.async { self.lastError = message }
        tearDown()
        perform(action)
    }

    private func receiveLoop(_ task: URLSessionWebSocketTask, _ number: Int) {
        task.receive { [weak self] result in
            guard let self else { return }
            self.queue.async {
                switch result {
                case .success:
                    // Server messages are informational; receiver.py sends none. Keep listening.
                    if self.link.isCurrent(number) { self.receiveLoop(task, number) }
                case .failure(let error):
                    self.fail(number, error.localizedDescription)
                }
            }
        }
    }

    private func schedulePing(_ number: Int) {
        pingWorkItem?.cancel()
        let work = DispatchWorkItem { [weak self] in
            guard let self, self.link.isCurrent(number), self.link.acceptsSends else { return }
            self.ping(number)
        }
        pingWorkItem = work
        queue.asyncAfter(deadline: .now() + StreamLink.pingIntervalSeconds, execute: work)
    }

    /// One ping with a bounded deadline; a late or failed pong marks the socket dead.
    private func ping(_ number: Int) {
        guard link.isCurrent(number), let task = webSocketTask else { return }
        var answered = false
        let deadline = DispatchWorkItem { [weak self] in
            guard let self, !answered else { return }
            self.fail(number, "Laptop did not answer for \(Int(StreamLink.pingDeadlineSeconds)) s")
        }
        queue.asyncAfter(deadline: .now() + StreamLink.pingDeadlineSeconds, execute: deadline)
        task.sendPing { [weak self] error in
            guard let self else { return }
            self.queue.async {
                answered = true
                deadline.cancel()
                if let error { self.fail(number, error.localizedDescription) }
                else if self.link.pongArrived(task: number) { self.schedulePing(number) }
            }
        }
    }

    /// Close the current socket (its later callbacks are ignored: its number is no longer current).
    private func tearDown() {
        pingWorkItem?.cancel()
        pingWorkItem = nil
        if link.phase == .idle || link.phase == .connecting { reconnectWorkItem?.cancel() }
        if let task = webSocketTask {
            taskNumbers[ObjectIdentifier(task)] = nil
            task.cancel(with: .goingAway, reason: nil)
        }
        webSocketTask = nil
        session?.invalidateAndCancel()
        session = nil
    }

    private func publish() {
        let next: ConnectionState
        switch link.phase {
        case .idle: next = .disconnected
        case .connected: next = .connected
        case .connecting, .retryPending: next = .connecting
        }
        DispatchQueue.main.async { if self.state != next { self.state = next } }
    }
}
