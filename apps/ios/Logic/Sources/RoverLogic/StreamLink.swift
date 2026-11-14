// New for OpenRover: the decision logic of the phone's WebSocket link to the laptop, kept pure so
// it can be tested. StreamClient owns the sockets and timers and asks this type what to do.
//
// Rules (a phone run showed about 7 s of silence after Start, consistent with late callbacks from
// an old socket tearing down its replacement):
// - Every socket gets a task number; a callback from a task that is not current is ignored.
// - "Connected" means the WebSocket open callback arrived for the current task, not that the
//   task was resumed. Before that the link accepts no sends (they are dropped; the local log has
//   every record).
// - One reconnect is pending at a time; the backoff is 1 s, then 2 s (DESIGN), and resets on
//   a completed handshake.
// - Becoming active while a retry waits reconnects at once; while connected it checks liveness.

public struct StreamLink: Sendable, Equatable {
    public enum Phase: Sendable, Equatable { case idle, connecting, connected, retryPending }

    public enum Action: Sendable, Equatable {
        case none
        /// Open a new socket tagged with this task number.
        case open(task: Int)
        /// Schedule one reconnect after this many seconds (cancel any earlier timer).
        case retry(after: Double)
        /// Send a ping on the current socket, with `pingDeadlineSeconds` to answer.
        case ping(task: Int)
    }

    /// DESIGN. Reconnect delays in seconds; the last repeats. Capped at 2 s so a laptop that comes
    /// up is reached within about 2 s (a refused local connect costs almost nothing).
    public static let backoffSeconds: [Double] = [1, 2]
    /// DESIGN. Seconds between liveness pings on a connected link.
    public static let pingIntervalSeconds: Double = 2
    /// DESIGN. Seconds a ping may take before the link counts as dead.
    public static let pingDeadlineSeconds: Double = 5

    public private(set) var phase: Phase = .idle
    /// The current socket's task number; 0 before the first start.
    public private(set) var task = 0
    /// Failed attempts since the last completed handshake.
    public private(set) var failures = 0

    public init() {}

    /// Sends may go on the wire only on a connected link.
    public var acceptsSends: Bool { phase == .connected }

    public func isCurrent(_ task: Int) -> Bool { phase != .idle && task == self.task }

    /// The operator started a capture with a laptop address.
    public mutating func start() -> Action {
        failures = 0
        return openNew()
    }

    /// The capture stopped: nothing from any earlier socket or timer counts any more.
    public mutating func stop() {
        phase = .idle
        task += 1
        failures = 0
    }

    /// The WebSocket open callback for `task`. Returns true when the link is now connected.
    public mutating func opened(task: Int) -> Bool {
        guard phase == .connecting, task == self.task else { return false }
        phase = .connected
        failures = 0
        return true
    }

    /// A send, receive, ping or close failure on `task`.
    public mutating func failed(task: Int) -> Action {
        guard task == self.task, phase == .connecting || phase == .connected else { return .none }
        let delay = Self.backoffSeconds[min(failures, Self.backoffSeconds.count - 1)]
        failures += 1
        phase = .retryPending
        return .retry(after: delay)
    }

    /// The reconnect timer fired.
    public mutating func retryFired() -> Action {
        guard phase == .retryPending else { return .none }
        return openNew()
    }

    /// The app became active while recording.
    public mutating func becameActive() -> Action {
        switch phase {
        case .retryPending: return openNew()
        case .connected: return .ping(task: task)
        case .idle, .connecting: return .none
        }
    }

    private mutating func openNew() -> Action {
        task += 1
        phase = .connecting
        return .open(task: task)
    }
}
