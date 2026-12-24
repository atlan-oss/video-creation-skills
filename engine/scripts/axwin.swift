// Set the target app's front window position and size via AX. usage: swift axwin.swift <bundleId|appName> x y w h
import ApplicationServices; import AppKit
guard CommandLine.arguments.count > 5 else { print("usage: swift axwin.swift <bundleId|appName> x y w h"); exit(2) }
// scope lock: run from the demo folder; its scope.json must have recording "on" for exactly this app (new_demo.sh --app)
func scopeLock(_ target: String) {
  guard let d = FileManager.default.contents(atPath: "scope.json"), let s = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any],
        s["recording"] as? String == "on", s["surface"] as? String == "desktop", let p = s["product"] as? String, !p.isEmpty, p.lowercased() == target.lowercased()
  else { print("refused: no scope.json here with recording on for \(target)"); exit(4) }
}
scopeLock(CommandLine.arguments[1])
func findApp(_ id: String) -> NSRunningApplication? { NSRunningApplication.runningApplications(withBundleIdentifier: id).first ?? NSWorkspace.shared.runningApplications.first { $0.localizedName == id } }
let a = CommandLine.arguments.dropFirst(2).map { CGFloat(Double($0)!) }
guard let app = findApp(CommandLine.arguments[1]) else { print("not running"); exit(1) }
let ax = AXUIElementCreateApplication(app.processIdentifier); var v: AnyObject?
AXUIElementCopyAttributeValue(ax, kAXWindowsAttribute as CFString, &v); let w = (v as! [AXUIElement])[0]
var p = CGPoint(x: a[0], y: a[1]), s = CGSize(width: a[2], height: a[3])
AXUIElementSetAttributeValue(w, kAXPositionAttribute as CFString, AXValueCreate(.cgPoint, &p)!)
AXUIElementSetAttributeValue(w, kAXSizeAttribute as CFString, AXValueCreate(.cgSize, &s)!)
var fv: AnyObject?; AXUIElementCopyAttributeValue(w, kAXSizeAttribute as CFString, &fv); var got = CGSize.zero; AXValueGetValue(fv as! AXValue, .cgSize, &got); print("size now", got)
