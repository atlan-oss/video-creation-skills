// Press (AXPress) the first element whose role and label match; no cursor movement.
// usage: swift axpress.swift <bundleId|appName> <AXRole> "<label prefix>"
import ApplicationServices; import AppKit
guard CommandLine.arguments.count > 3 else { print("usage: swift axpress.swift <bundleId|appName> <AXRole> \"<label prefix>\""); exit(2) }
// scope lock: run from the demo folder; its scope.json must have recording "on" for exactly this app (new_demo.sh --app)
func scopeLock(_ target: String) {
  guard let d = FileManager.default.contents(atPath: "scope.json"), let s = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any],
        s["recording"] as? String == "on", s["surface"] as? String == "desktop", let p = s["product"] as? String, !p.isEmpty, p.lowercased() == target.lowercased()
  else { print("refused: no scope.json here with recording on for \(target)"); exit(4) }
}
scopeLock(CommandLine.arguments[1])
func findApp(_ id: String) -> NSRunningApplication? { NSRunningApplication.runningApplications(withBundleIdentifier: id).first ?? NSWorkspace.shared.runningApplications.first { $0.localizedName == id } }
let role = CommandLine.arguments[2], label = CommandLine.arguments[3]
guard let app = findApp(CommandLine.arguments[1]) else { exit(1) }
let ax = AXUIElementCreateApplication(app.processIdentifier)
func attr(_ e: AXUIElement, _ a: String) -> AnyObject? { var v: AnyObject?; AXUIElementCopyAttributeValue(e, a as CFString, &v); return v }
func find(_ e: AXUIElement, _ d: Int) -> AXUIElement? {
  if d > 60 { return nil }
  let r = attr(e, kAXRoleAttribute) as? String ?? ""
  let l = [attr(e, kAXTitleAttribute), attr(e, kAXDescriptionAttribute), attr(e, kAXValueAttribute)].compactMap { $0 as? String }.first { !$0.isEmpty } ?? ""
  if r == role && l.hasPrefix(label) { return e }
  for c in (attr(e, kAXChildrenAttribute) as? [AXUIElement] ?? []) { if let f = find(c, d + 1) { return f } }
  return nil }
for w in (attr(ax, kAXWindowsAttribute) as? [AXUIElement] ?? []) { if let e = find(w, 0) { print(AXUIElementPerformAction(e, kAXPressAction as CFString) == .success ? "pressed" : "press failed"); exit(0) } }
print("not found"); exit(2)
