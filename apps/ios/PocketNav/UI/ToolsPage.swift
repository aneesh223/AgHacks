// Tools tab: laptop link, local assistant, log, then folded this phone, diagnostics, rehearsal faults, about.
import SwiftUI

struct ToolsPage: View {
    @EnvironmentObject var controller: DemoController
    @State private var assistantPushed = false
    /// One focus value per field. Both fields used to share one Bool, so with Port focused both
    /// claimed focus at once (undefined in SwiftUI, and the suspect for QA's never-idle runs).
    @FocusState private var fieldFocused: ToolsField?
    @State private var capabilities = PhoneHardware.current()

    var body: some View {
        ORPage {
                ToolsLaptopCard(controller: controller, stream: controller.stream, focus: $fieldFocused)
                assistantRow
                if let url = controller.logFileURL { ToolsLogCard(controller: controller, url: url) }
                CKCard {
                    ToolsPhoneRows(capabilities: capabilities)
                    CKRowDivider()
                    ToolsDiagnosticsRows(ar: controller.arManager, motion: controller.motionManager,
                                         uwb: controller.uwb, stream: controller.stream)
                    CKRowDivider()
                    ToolsFaultsRows(health: controller.health)
                    CKRowDivider()
                    ToolsAboutRows()
                }
        }
        .toolbar {
            ToolbarItemGroup(placement: .keyboard) {
                Spacer()
                Button("Done") { fieldFocused = nil }
            }
        }
        .navigationDestination(isPresented: $assistantPushed) { LocalAssistantView() }
        .task {
            if ProcessInfo.processInfo.arguments.contains("--assistant-smoke") { assistantPushed = true }
        }
    }

    private var assistantRow: some View {
        VStack(alignment: .leading, spacing: CKSpacing.sm) {
            CKBigButton(title: "Open assistant", systemImage: "text.bubble",
                        hint: "Opens the local text assistant, which explains observations on this phone") {
                assistantPushed = true
            }
            .accessibilityIdentifier("openAssistant")
            .disabled(controller.isRecording)
            if controller.isRecording {
                Text("Stop capture first.")
                    .font(CKFont.qualifier).foregroundStyle(CKColor.textSecondary)
                    .accessibilityLabel("Stop capture to load the assistant.")
            }
        }
    }
}
