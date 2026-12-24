// Read-only: dump the target app's windows and labelled AX elements (role, label, frame).
// usage: swift axdump.swift <bundleId|appName> [maxDepth]
import ApplicationServices; import AppKit
guard CommandLine.arguments.count > 1 else { print("usage: swift axdump.swift <bundleId|appName> [maxDepth]"); exit(2) }
// scope lock: run from the demo folder; its scope.json must have recording "on" for exactly this app (new_demo.sh --app)
func scopeLock(_ target: String) {
  guard let d = FileManager.default.contents(atPath: "scope.json"), let s = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any],
        s["recording"] as? String == "on", s["surface"] as? String == "desktop", let p = s["product"] as? String, !p.isEmpty, p.lowercased() == target.lowercased()
  else { print("refused: no scope.json here with recording on for \(target)"); exit(4) }
}
scopeLock(CommandLine.arguments[1])
func findApp(_ id: String) -> NSRunningApplication? { NSRunningApplication.runningApplications(withBundleIdentifier: id).first ?? NSWorkspace.shared.runningApplications.first { $0.localizedName == id } }
let maxDepth = CommandLine.arguments.count > 2 ? Int(CommandLine.arguments[2])! : 40
guard let app = findApp(CommandLine.arguments[1]) else { print("not running"); exit(1) }
let ax = AXUIElementCreateApplication(app.processIdentifier)
func attr(_ e: AXUIElement, _ a: String) -> AnyObject? { var v: AnyObject?; AXUIElementCopyAttributeValue(e, a as CFString, &v); return v }
func frame(_ e: AXUIElement) -> CGRect { var p = CGPoint.zero, s = CGSize.zero
  if let v = attr(e, kAXPositionAttribute) { AXValueGetValue(v as! AXValue, .cgPoint, &p) }
  if let v = attr(e, kAXSizeAttribute) { AXValueGetValue(v as! AXValue, .cgSize, &s) }; return CGRect(origin: p, size: s) }
var n = 0
func walk(_ e: AXUIElement, _ d: Int) {
  if d > maxDepth || n > 400 { return }
  let role = attr(e, kAXRoleAttribute) as? String ?? ""
  let label = [attr(e, kAXTitleAttribute), attr(e, kAXDescriptionAttribute), attr(e, kAXValueAttribute)].compactMap { $0 as? String }.first { !$0.isEmpty } ?? ""
  let interesting = ["AXButton", "AXLink", "AXTab", "AXRadioButton", "AXHeading", "AXMenuItem", "AXWindow", "AXWebArea", "AXStaticText"].contains(role)
  if interesting && (!label.isEmpty || role == "AXWindow" || role == "AXWebArea") && !(role == "AXStaticText" && label.count < 3) {
    let f = frame(e); print(String(repeating: " ", count: min(d, 12)) + "\(role) \"\(label.prefix(60))\" @\(Int(f.minX)),\(Int(f.minY)) \(Int(f.width))x\(Int(f.height))"); n += 1 }
  for c in (attr(e, kAXChildrenAttribute) as? [AXUIElement] ?? []) { walk(c, d + 1) }
}
for w in (attr(ax, kAXWindowsAttribute) as? [AXUIElement] ?? []) { walk(w, 0) }
