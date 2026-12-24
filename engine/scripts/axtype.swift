// Activate the app, focus the first element matching role+label, type text with real key events.
// usage: swift axtype.swift <bundleId|appName> <AXRole> "<label>" "<text>" [enter]
import ApplicationServices; import AppKit
let a = CommandLine.arguments
guard a.count > 4 else { print("usage: swift axtype.swift <bundleId|appName> <AXRole> \"<label>\" \"<text>\" [enter]"); exit(2) }
// scope lock: run from the demo folder; its scope.json must have recording "on" for exactly this app (new_demo.sh --app)
func scopeLock(_ target: String) {
  guard let d = FileManager.default.contents(atPath: "scope.json"), let s = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any],
        s["recording"] as? String == "on", s["surface"] as? String == "desktop", let p = s["product"] as? String, !p.isEmpty, p.lowercased() == target.lowercased()
  else { print("refused: no scope.json here with recording on for \(target)"); exit(4) }
}
scopeLock(CommandLine.arguments[1])
let role = a[2], label = a[3], text = a[4], enter = a.count > 5
func findApp(_ id: String) -> NSRunningApplication? { NSRunningApplication.runningApplications(withBundleIdentifier: id).first ?? NSWorkspace.shared.runningApplications.first { $0.localizedName == id } }
guard let app = findApp(a[1]) else { exit(1) }
app.activate(); for _ in 0..<20 { if NSWorkspace.shared.frontmostApplication?.processIdentifier == app.processIdentifier { break }; usleep(100_000) }
guard NSWorkspace.shared.frontmostApplication?.processIdentifier == app.processIdentifier else { print("\(app.localizedName ?? "the app") is not frontmost; not typing"); exit(3) }
let ax = AXUIElementCreateApplication(app.processIdentifier)
func attr(_ e: AXUIElement, _ a: String) -> AnyObject? { var v: AnyObject?; AXUIElementCopyAttributeValue(e, a as CFString, &v); return v }
func find(_ e: AXUIElement, _ d: Int) -> AXUIElement? { if d > 60 { return nil }
  let r = attr(e, kAXRoleAttribute) as? String ?? ""
  let l = [attr(e, kAXTitleAttribute), attr(e, kAXDescriptionAttribute), attr(e, kAXValueAttribute)].compactMap { $0 as? String }.first { !$0.isEmpty } ?? ""
  if r == role && l.hasPrefix(label) { return e }
  for c in (attr(e, kAXChildrenAttribute) as? [AXUIElement] ?? []) { if let f = find(c, d + 1) { return f } }; return nil }
guard let w = (attr(ax, kAXWindowsAttribute) as? [AXUIElement])?.first, let el = find(w, 0) else { print("not found"); exit(2) }
AXUIElementSetAttributeValue(el, kAXFocusedAttribute as CFString, kCFBooleanTrue); usleep(200_000)
let src = CGEventSource(stateID: .hidSystemState)
for ch in text.utf16 { var c = ch
  let d = CGEvent(keyboardEventSource: src, virtualKey: 0, keyDown: true)!; d.keyboardSetUnicodeString(stringLength: 1, unicodeString: &c); d.post(tap: .cghidEventTap)
  let u = CGEvent(keyboardEventSource: src, virtualKey: 0, keyDown: false)!; u.keyboardSetUnicodeString(stringLength: 1, unicodeString: &c); u.post(tap: .cghidEventTap); usleep(35_000) }
if enter { usleep(300_000); for down in [true, false] { CGEvent(keyboardEventSource: src, virtualKey: 36, keyDown: down)!.post(tap: .cghidEventTap) } }
print("typed")
