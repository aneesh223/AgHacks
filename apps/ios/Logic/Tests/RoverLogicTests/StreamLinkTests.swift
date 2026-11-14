// New for OpenRover: the laptop link's decision logic. Callbacks from a socket that is no longer
// current are ignored, one reconnect is pending at a time, the backoff resets on a completed
// handshake, and "connected" means the WebSocket open callback arrived.

import Testing
@testable import RoverLogic

@Suite("Stream link")
struct StreamLinkTests {

    @Test func connectedOnlyAfterTheOpenCallback() {
        var link = StreamLink()
        guard case .open(let t) = link.start() else { Issue.record("start opens a socket"); return }
        #expect(link.phase == .connecting)
        #expect(!link.acceptsSends)
        do { let r = link.opened(task: t); #expect(r) }
        #expect(link.phase == .connected)
        // Ordinary records wait until the session bootstrap has gone to the transport.
        #expect(!link.acceptsSends)
        #expect(link.acceptsBootstrap)
        link.bootstrapHandedOff(task: t)
        #expect(link.acceptsSends)
        #expect(!link.acceptsBootstrap)
    }

    @Test func bootstrapFromAnOldSocketChangesNothing() {
        var link = StreamLink()
        guard case .open(let first) = link.start() else { return }
        do { let r = link.failed(task: first); #expect(r == .retry(after: 1)) }
        guard case .open(let second) = link.retryFired() else { return }
        do { let r = link.opened(task: second); #expect(r) }
        link.bootstrapHandedOff(task: first)
        #expect(!link.acceptsSends)
        link.bootstrapHandedOff(task: second)
        #expect(link.acceptsSends)
    }

    @Test func pongFromAnOldSocketSchedulesNothing() {
        var link = StreamLink()
        guard case .open(let first) = link.start() else { return }
        do { let r = link.opened(task: first); #expect(r) }
        do { let r = link.failed(task: first); #expect(r == .retry(after: 1)) }
        guard case .open(let second) = link.retryFired() else { return }
        do { let r = link.opened(task: second); #expect(r) }
        do { let r = link.pongArrived(task: first); #expect(!r) }
        do { let r = link.pongArrived(task: second); #expect(r) }
        link.stop()
        do { let r = link.pongArrived(task: second); #expect(!r) }
    }

    @Test func staleCallbacksAreIgnored() {
        var link = StreamLink()
        guard case .open(let first) = link.start() else { return }
        do { let r = link.failed(task: first); #expect(r == .retry(after: 1)) }
        guard case .open(let second) = link.retryFired() else { Issue.record("retry opens"); return }
        #expect(second != first)
        // A late send completion or close from the first socket must not tear down the second.
        do { let r = link.failed(task: first); #expect(r == StreamLink.Action.none) }
        do { let r = link.opened(task: first); #expect(!r) }
        #expect(link.phase == .connecting)
        do { let r = link.opened(task: second); #expect(r) }
        do { let r = link.failed(task: first); #expect(r == StreamLink.Action.none) }
        #expect(link.phase == .connected)
        #expect(link.isCurrent(second) && !link.isCurrent(first))
    }

    @Test func backoffGrowsCapsAndResetsOnHandshake() {
        var link = StreamLink()
        var delays: [Double] = []
        guard case .open(var t) = link.start() else { return }
        for _ in 0..<7 {
            guard case .retry(let d) = link.failed(task: t) else { Issue.record("failure retries"); return }
            delays.append(d)
            guard case .open(let next) = link.retryFired() else { return }
            t = next
        }
        #expect(delays == [1, 2, 2, 2, 2, 2, 2])
        do { let r = link.opened(task: t); #expect(r) }
        do { let r = link.failed(task: t); #expect(r == .retry(after: 1)) }
    }

    @Test func onePendingReconnectAtATime() {
        var link = StreamLink()
        guard case .open(let t) = link.start() else { return }
        do { let r = link.failed(task: t); #expect(r == .retry(after: 1)) }
        // A second failure report while a retry is pending schedules nothing more.
        do { let r = link.failed(task: t); #expect(r == StreamLink.Action.none) }
        guard case .open = link.retryFired() else { Issue.record("retry opens"); return }
        // A stale timer firing after the reconnect already started does nothing.
        do { let r = link.retryFired(); #expect(r == StreamLink.Action.none) }
    }

    @Test func becomingActiveRetriesNowOrChecksLiveness() {
        var link = StreamLink()
        guard case .open(let t) = link.start() else { return }
        do { let r = link.failed(task: t); #expect(r == .retry(after: 1)) }
        guard case .open(let t2) = link.becameActive() else { Issue.record("active reconnects now"); return }
        do { let r = link.opened(task: t2); #expect(r) }
        do { let r = link.becameActive(); #expect(r == .ping(task: t2)) }
        link.stop()
        do { let r = link.becameActive(); #expect(r == StreamLink.Action.none) }
    }

    @Test func stopInvalidatesEverything() {
        var link = StreamLink()
        guard case .open(let t) = link.start() else { return }
        do { let r = link.opened(task: t); #expect(r) }
        link.stop()
        #expect(link.phase == .idle)
        #expect(!link.acceptsSends)
        do { let r = link.failed(task: t); #expect(r == StreamLink.Action.none) }
        do { let r = link.retryFired(); #expect(r == StreamLink.Action.none) }
    }

    @Test func designTimings() {
        #expect(StreamLink.backoffSeconds == [1, 2])
        #expect(StreamLink.pingIntervalSeconds == 2)
        #expect(StreamLink.pingDeadlineSeconds == 5)
    }
}
