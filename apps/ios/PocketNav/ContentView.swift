//
//  ContentView.swift
//  OpenRover
//
//  New for OpenRover, composed the way OpenCane's root screen is (aritroBh/OpenCane, commit
//  fe86e10, ios/CaneKit/UI/ContentView.swift, author Aritro Bhattacharjee; that repository
//  predates this hackathon): one navigation stack, the selected page fading in, the bars pinned
//  at the bottom. Spec: docs/design/OPENROVER-DESIGN-SPEC.md section 4.1.
//
//  The shell owns the chrome only: the one navigation stack, title, `ORCaptureBar` and `CKTabBar`.
//  Pages push inside this stack (Listen and Tools push the assistant); the bars are attached to
//  the root page, so a pushed page is drawn without them.
//  Controllers own capture, role locks and model policy.
//
//  Launch arguments (debug and UI test aids):
//    --initial-tab <run|sense|listen|tools>   first selected tab (default Run)
//    --auto-start-capture                     starts a real capture shortly after launch
//    --assistant-smoke                        selects Tools; ToolsPage pushes the assistant
//    --reset-laptop                           simulator only: clears the stored laptop address and port
//

import RoverLogic
import SwiftUI
import UIKit

/// Shared navigation state so any page can switch tabs.
final class AppRouter: ObservableObject {
    @Published var tab: RootTab

    init(arguments: [String] = ProcessInfo.processInfo.arguments) {
        tab = AppRouter.initialTab(arguments)
    }

    /// `--initial-tab run|sense|listen|tools`.
    static func initialTab(_ arguments: [String]) -> RootTab {
        guard let index = arguments.firstIndex(of: "--initial-tab"),
              arguments.indices.contains(index + 1) else { return .run }
        switch arguments[index + 1] {
        case "sense": return .sense
        case "listen": return .listen
        case "tools": return .tools
        default: return .run
        }
    }
}

struct ContentView: View {
    /// Page fade-in; the tab capsule lands in the same time (`CKTabBar.pillTravel`).
    static let pageFade: TimeInterval = 0.16

    @EnvironmentObject var controller: DemoController
    @EnvironmentObject var bench: AudioBench
    @StateObject private var router = AppRouter()
    /// The last Listen result offered to the laptop (`AudioBench.resultSerial`), so each is sent once.
    @State private var offeredSerial = 0
    @State private var keyboardUp = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase

    private var title: String {
        switch router.tab {
        case .run: "OpenRover"
        case .sense: "Sense"
        case .listen: "Listen"
        case .tools: "Tools"
        }
    }

    /// Start capture shows on Run only; Stop capture shows on every tab while recording.
    private var showsCaptureBar: Bool { controller.isRecording || router.tab == .run }

    var body: some View {
        NavigationStack {
            page
                .id(router.tab)
                // The incoming page fades in; the outgoing one goes instantly. Pages never slide:
                // direction carries no meaning here.
                .transition(.asymmetric(insertion: .opacity, removal: .identity))
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(CKColor.background.ignoresSafeArea())
                .navigationTitle(title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbarBackground(CKColor.background, for: .navigationBar)
                .toolbarBackground(.visible, for: .navigationBar)
                .toolbar {
                    ToolbarItem(placement: .principal) {
                        Text(title)
                            .font(.title2.weight(.bold))
                            .foregroundStyle(CKColor.textPrimary)
                            .accessibilityHidden(true)
                    }
                }
                .safeAreaInset(edge: .bottom, spacing: 0) { bottomBars }
                .animation(reduceMotion ? nil : .easeOut(duration: Self.pageFade), value: router.tab)
        }
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillShowNotification)) { _ in keyboardUp = true }
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillHideNotification)) { _ in keyboardUp = false }
        .sensoryFeedback(.selection, trigger: controller.role)
        .sensoryFeedback(.start, trigger: controller.isRecording) { _, recording in recording }
        .sensoryFeedback(.stop, trigger: controller.isRecording) { _, recording in !recording }
        .task { await handleLaunchArguments() }
        // Back in the foreground during a capture: check the laptop link at once.
        .onChange(of: scenePhase) { _, phase in if phase == .active { controller.appBecameActive() } }
        // Every finished Listen classification is offered to the laptop once, from the shell, so it
        // goes out whichever tab is showing.
        .onAppear { offerListenResult() }
        .onChange(of: bench.resultSerial) { _, _ in offerListenResult() }
        .environmentObject(router)
    }

    /// Capture bar over the tab bar. Both collapse while the keyboard is up (nobody switches tabs
    /// mid-typing, and the laptop fields are locked while recording, so Stop is never hidden by
    /// it). The capture bar appears and goes instantly: nothing that carries meaning animates.
    private var bottomBars: some View {
        VStack(spacing: 0) {
            if showsCaptureBar && !keyboardUp {
                ORCaptureBar(isRecording: controller.isRecording,
                             startedAt: controller.runStartedAt,
                             records: controller.recordsWritten,
                             onStart: { controller.startRun() },
                             onStop: { controller.stopRun() })
                    .transaction { $0.animation = nil }
            }
            if !keyboardUp {
                CKTabBar(selection: $router.tab)
            }
        }
    }

    @ViewBuilder private var page: some View {
        switch router.tab {
        case .run: RunPage()
        case .sense: SensePage()
        case .listen: ListenPage()
        case .tools: ToolsPage()
        }
    }

    private func handleLaunchArguments() async {
        let arguments = ProcessInfo.processInfo.arguments
        if arguments.contains("--assistant-smoke") {
            // Tools only: ToolsPage pushes the assistant itself, so one model loads.
            router.tab = .tools
        }
        if arguments.contains("--auto-start-capture") {
            // Give the first frame a moment so the start lands on a settled screen.
            try? await Task.sleep(nanoseconds: 1_000_000_000)
            controller.startRun()
#if targetEnvironment(simulator)
            // --classify-file with a capture: classify once the laptop link is up (at most 10 s,
            // DESIGN), so the result is offered to a connected laptop.
            for _ in 0..<100 where controller.stream.state != .connected {
                try? await Task.sleep(nanoseconds: 100_000_000)
            }
            bench.classifyPendingFile()
#endif
        }
    }

    /// Sends the current Listen result as one `listen_result` event when a capture is running and
    /// the laptop link is up; otherwise sends nothing. The card says "Sending to laptop" while the
    /// send is pending, "Sent to laptop" only once the transport reports it completed, and
    /// "Not sent: laptop not connected" when nothing was attempted or the send failed.
    private func offerListenResult() {
        guard let result = bench.result, bench.resultSerial != offeredSerial else { return }
        let serial = bench.resultSerial
        offeredSerial = serial
        let attempted = controller.sendEventToLaptop(name: ListenResultEvent.name,
                                                     message: Self.listenEventMessage(result)) { delivered in
            // A later result owns the caption; a late completion must not overwrite it.
            guard bench.resultSerial == serial else { return }
            bench.laptopNote = delivered ? "Sent to laptop" : "Not sent: laptop not connected"
        }
        bench.laptopNote = attempted ? "Sending to laptop" : "Not sent: laptop not connected"
    }

    /// The `listen_result` message (RoverLogic `ListenResultEvent`) for a result: the top shown
    /// class or No call, with only bundled, never-name-free names and closed-set reasons. Kept here
    /// so ListenModel.swift stays free of the RoverLogic package (the classifier check compiles it
    /// alone).
    static func listenEventMessage(_ result: ORAudioResult) -> String {
        var source = ListenSource.microphone
#if targetEnvironment(simulator)
        if result.fileSource != nil { source = .file }
#endif
        if result.simulated { source = .simulated }
        let top = result.isConfident ? result.displayedClasses.first : nil
        return ListenResultEvent.message(topName: top?.displayName, probability: top?.probability,
                                         reason: result.reason, integrityFlagged: result.integrityFlagged,
                                         source: source, allowedNames: ORAudioResult.allowedNames(),
                                         neverNames: ORAudioResult.neverNames(),
                                         knownReasons: LocalAssistantPolicy.knownReasons)
    }
}
