// Guarded key press: activates the target app and refuses to send unless it is frontmost.
// usage: swift axkey.swift <bundleId|appName> <keycode> (36 = Return, 53 = Escape)
import AppKit
guard CommandLine.arguments.count > 2 else { print("usage: swift axkey.swift <bundleId|appName> <keycode>"); exit(2) }
// scope lock: run from the demo folder; its scope.json must have recording "on" for exactly this app (new_demo.sh --app)
func scopeLock(_ target: String) {
  guard let d = FileManager.default.contents(atPath: "scope.json"), let s = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any],
        s["recording"] as? String == "on", s["surface"] as? String == "desktop", let p = s["product"] as? String, !p.isEmpty, p.lowercased() == target.lowercased()
  else { print("refused: no scope.json here with recording on for \(target)"); exit(4) }
}
scopeLock(CommandLine.arguments[1])
func findApp(_ id: String) -> NSRunningApplication? { NSRunningApplication.runningApplications(withBundleIdentifier: id).first ?? NSWorkspace.shared.runningApplications.first { $0.localizedName == id } }
guard let app = findApp(CommandLine.arguments[1]) else { exit(1) }
app.activate(); for _ in 0..<20 { if NSWorkspace.shared.frontmostApplication?.processIdentifier == app.processIdentifier { break }; usleep(100_000) }
guard NSWorkspace.shared.frontmostApplication?.processIdentifier == app.processIdentifier else { print("\(app.localizedName ?? "the app") is not frontmost; not sending"); exit(3) }
let s = CGEventSource(stateID: .hidSystemState); let k = CGKeyCode(Int(CommandLine.arguments[2])!)
for d in [true, false] { CGEvent(keyboardEventSource: s, virtualKey: k, keyDown: d)!.post(tap: .cghidEventTap) }; print("sent")
