// Guarded key press: activates the target app and refuses to send unless it is frontmost.
// usage: swift axkey.swift <bundleId|appName> <keycode> (36 = Return, 53 = Escape)
import AppKit
guard CommandLine.arguments.count > 2 else { print("usage: swift axkey.swift <bundleId|appName> <keycode>"); exit(2) }
func findApp(_ id: String) -> NSRunningApplication? { NSRunningApplication.runningApplications(withBundleIdentifier: id).first ?? NSWorkspace.shared.runningApplications.first { $0.localizedName == id } }
guard let app = findApp(CommandLine.arguments[1]) else { exit(1) }
app.activate(); for _ in 0..<20 { if NSWorkspace.shared.frontmostApplication?.processIdentifier == app.processIdentifier { break }; usleep(100_000) }
guard NSWorkspace.shared.frontmostApplication?.processIdentifier == app.processIdentifier else { print("\(app.localizedName ?? "the app") is not frontmost; not sending"); exit(3) }
let s = CGEventSource(stateID: .hidSystemState); let k = CGKeyCode(Int(CommandLine.arguments[2])!)
for d in [true, false] { CGEvent(keyboardEventSource: s, virtualKey: k, keyDown: d)!.post(tap: .cghidEventTap) }; print("sent")
