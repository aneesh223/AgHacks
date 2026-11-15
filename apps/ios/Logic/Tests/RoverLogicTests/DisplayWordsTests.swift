// New for OpenRover (clarity pass). Pins DisplayWords.swift: the words the four tabs share, so one
// quantity has one name and one state has one word wherever it shows.

import Testing
@testable import RoverLogic

private func reading(_ d: Float) -> LaneReading {
    d.isNaN ? .noData : LaneReading(distance: d)
}

/// The advisory RoverLogic gives for three lane distances (SYNTHETIC inputs; `.nan` is no data).
private func advisory(_ l: Float, _ c: Float, _ r: Float) -> ObstacleAdvisory {
    let report = LaneReport(grid: LaneGrid(left: reading(l), center: reading(c), right: reading(r)),
                            timestamp: 0, depthAvailable: true)
    return ObstacleAdvisory.evaluate(report: report, readiness: .ready)
}

@Suite("Display words shared by the tabs")
struct DisplayWordsTests {

    // MARK: Hero names (C1)

    @Test func heroNamesSayWhatIsMeasured() {
        #expect(QuantityName.positionUncertainty == "Position uncertainty")
        #expect(QuantityName.nearestObstacle == "Nearest obstacle")
        let run = QuantityName.positionUncertainty.lowercased().split(separator: " ")
        let sense = QuantityName.nearestObstacle.lowercased().split(separator: " ")
        #expect(run.count == 2)
        #expect(sense.count == 2)
        // Two quantities never share a word, so the two big numbers cannot read as one measurement.
        #expect(Set(run).isDisjoint(with: Set(sense)))
    }

    // MARK: UWB (C2)

    /// The 14 state strings `UWBRangingManager` sets (COMPUTED count, apps/ios/uwb/UWBRanging.swift).
    static let uwbStates: [(state: String, status: UWBStatus)] = [
        ("idle", .idle),
        ("stopped", .idle),
        ("no relay host", .noRelay),
        ("relay unreachable", .noRelay),
        ("posting token", .waitingForPeer),
        ("waiting for peer token", .waitingForPeer),
        ("session running, waiting for distance", .waitingForDistance),
        ("resumed, waiting for distance", .waitingForDistance),
        ("ranging", .ranging),
        ("suspended", .paused),
        ("unsupported: no UWB ranging", .unsupported),
        ("peer ended session", .lost),
        ("peer lost (timeout), waiting", .lost),
        ("invalidated: The operation could not be completed", .lost),
    ]

    @Test func uwbStatusTable() {
        #expect(Self.uwbStates.count == 14)
        for (state, status) in Self.uwbStates {
            #expect(UWBStatus(state: state) == status, "\(state)")
        }
        #expect(UWBStatus(state: "a state nobody wrote yet") == .lost)

        let words: [UWBStatus: String] = [
            .idle: "Idle", .noRelay: "No relay", .waitingForPeer: "Waiting", .waitingForDistance: "Waiting",
            .ranging: "Ranging", .paused: "Paused", .unsupported: "No UWB", .lost: "Lost",
        ]
        let tones: [UWBStatus: StatusTone] = [
            .idle: .neutral, .noRelay: .caution, .waitingForPeer: .caution, .waitingForDistance: .caution,
            .ranging: .good, .paused: .caution, .unsupported: .neutral, .lost: .caution,
        ]
        #expect(words.count == UWBStatus.allCases.count)
        for status in UWBStatus.allCases {
            #expect(status.word == words[status], "\(status)")
            #expect(status.tone == tones[status], "\(status)")
        }
        #expect(UWBStatus.allCases.filter { $0.tone == .good } == [.ranging])
    }

    /// Run shows UWB only once a peer phone has answered.
    @Test func uwbShowsOnRunOnlyAfterAPeerAnswered() {
        let hidden = ["idle", "stopped", "unsupported: no UWB ranging", "posting token", "waiting for peer token",
                      "no relay host", "relay unreachable"]
        for (state, _) in Self.uwbStates {
            #expect(UWBStatus(state: state).showsOnRun == !hidden.contains(state), "\(state)")
        }
        #expect(UWBStatus(state: "a state nobody wrote yet").showsOnRun)
    }

    // MARK: Sense instruction (C3)

    @Test func senseInstructionLines() {
        let clear = advisory(4, 4, 4)
        #expect(clear == .pathClear)
        #expect(SenseInstruction.line(readiness: .off, advisory: clear) == nil)
        #expect(SenseInstruction.line(readiness: .unsupported, advisory: clear) == nil)
        #expect(SenseInstruction.line(readiness: .warmingUp, advisory: clear) == "Move the cart slowly.")
        #expect(SenseInstruction.line(readiness: .timedOut, advisory: clear) == "Move the cart slowly.")
        #expect(SenseInstruction.line(readiness: .stale, advisory: clear) == "Hold steady.")
        #expect(SenseInstruction.line(readiness: .interrupted, advisory: clear) == "Resumes on its own.")

        // Ready: the line says the reason, then the action.
        #expect(SenseInstruction.line(readiness: .ready, advisory: advisory(4, 1.1, 4)) == "Obstacle near. Slow down.")
        #expect(SenseInstruction.line(readiness: .ready, advisory: advisory(0.5, 4, 4)) == "Too close. Stop the cart.")
        #expect(SenseInstruction.line(readiness: .ready, advisory: advisory(2.4, 4, 4)) == nil)
        #expect(SenseInstruction.line(readiness: .ready, advisory: .pathBlocked(distance: 1.0)) == "Path blocked. Slow down.")
        #expect(SenseInstruction.line(readiness: .ready, advisory: .pathBlocked(distance: 0.5)) == "Path blocked. Stop the cart.")
        #expect(SenseInstruction.line(readiness: .ready, advisory: .noDepth(.untrusted)) == "Turn slower.")
        #expect(SenseInstruction.line(readiness: .ready, advisory: .noDepth(.trackingLimited)) == "Tracking limited. Hold steady.")
        #expect(SenseInstruction.line(readiness: .ready, advisory: clear) == nil)
        #expect(SenseInstruction.line(readiness: .ready, advisory: .noDepth(.noFrame)) == nil)
        #expect(SenseInstruction.line(readiness: .ready, advisory: .noDepth(.laneNotSeen(.right))) == nil)
    }

    /// Every line names its reason and fits one row (30 characters, DESIGN bound).
    @Test func senseInstructionNeverGivesABareOrder() {
        let advisories: [ObstacleAdvisory] = [
            .pathClear, advisory(2.4, 4, 4), advisory(4, 1.1, 4), advisory(0.5, 4, 4),
            .pathBlocked(distance: 1.0), .pathBlocked(distance: 0.5),
            .noDepth(.untrusted), .noDepth(.trackingLimited), .noDepth(.noFrame), .noDepth(.laneNotSeen(.left)),
        ]
        var lines = Set<String>()
        for readiness in DepthReadinessState.allCases {
            for advisory in advisories {
                if let line = SenseInstruction.line(readiness: readiness, advisory: advisory) { lines.insert(line) }
            }
        }
        #expect(lines.count == 9)
        for line in lines {
            #expect(line != "Slow down.")
            #expect(line != "Stop the cart.")
            #expect(line.count <= 30, "\(line)")
        }
    }

    // MARK: Assistant note (C7)

    @Test func assistantNoteIsAStatement() {
        #expect(AssistantWords.availableAfterCapture == "Available after the capture stops.")
        #expect(!AssistantWords.availableAfterCapture.hasPrefix("Stop"))
        #expect(AssistantWords.availableAfterCapture.hasSuffix("."))
    }

    // MARK: Listen stop button (C8)

    /// The word recording and the word capture belong to the capture bar.
    @Test func listenStopTitles() {
        #expect(ListenWords.stopTitle(chirp: false) == "Stop listening")
        #expect(ListenWords.stopTitle(chirp: true) == "Stop chirp")
        for title in [ListenWords.stopTitle(chirp: false), ListenWords.stopTitle(chirp: true)] {
            #expect(title.hasPrefix("Stop "))
            #expect(!title.lowercased().contains("recording"))
            #expect(!title.lowercased().contains("capture"))
        }
    }

    // MARK: Laptop link (C9)

    @Test func laptopLinkTable() {
        let links = LaptopLinkStatus.Link.allCases
        #expect(links.map(\.rawValue) == ["disconnected", "connecting", "connected"])

        // No address: local log, capture or not, whatever the link says.
        for host in ["", "   ", " \n"] {
            for recording in [false, true] {
                for link in links {
                    #expect(LaptopLinkStatus(host: host, recording: recording, link: link) == .localLog)
                }
            }
        }
        // An address and no capture: set, whatever the link says.
        for link in links {
            #expect(LaptopLinkStatus(host: "192.168.1.20", recording: false, link: link) == .set)
        }
        // An address and a capture: the link.
        #expect(LaptopLinkStatus(host: "192.168.1.20", recording: true, link: .connecting) == .connecting)
        #expect(LaptopLinkStatus(host: " 192.168.1.20 ", recording: true, link: .connected) == .connected)
        #expect(LaptopLinkStatus(host: "192.168.1.20", recording: true, link: .disconnected) == .off)

        let rows: [(LaptopLinkStatus, run: String, tools: String, spoken: String, tone: StatusTone)] = [
            (.localLog, "Local log", "Local log", "Local log only, no laptop set", .neutral),
            (.set, "Laptop set", "Set", "Laptop set", .neutral),
            (.connecting, "Laptop connecting", "Connecting", "Laptop connecting", .caution),
            (.connected, "Laptop connected", "Connected", "Laptop connected", .good),
            (.off, "Laptop off", "Off", "Laptop off", .neutral),
        ]
        #expect(rows.count == LaptopLinkStatus.allCases.count)
        for row in rows {
            #expect(row.0.runText == row.run, "\(row.0)")
            #expect(row.0.toolsWord == row.tools, "\(row.0)")
            #expect(row.0.spoken == row.spoken, "\(row.0)")
            #expect(row.0.tone == row.tone, "\(row.0)")
        }
        #expect(LaptopLinkStatus.allCases.filter { $0.tone == .good } == [.connected])
        #expect(LaptopLinkStatus.allCases.filter { $0.tone == .caution } == [.connecting])
    }
}
