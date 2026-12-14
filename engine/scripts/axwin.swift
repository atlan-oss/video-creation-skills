// Set the target app's front window position and size via AX. usage: swift axwin.swift <bundleId|appName> x y w h
import ApplicationServices; import AppKit
guard CommandLine.arguments.count > 5 else { print("usage: swift axwin.swift <bundleId|appName> x y w h"); exit(2) }
func findApp(_ id: String) -> NSRunningApplication? { NSRunningApplication.runningApplications(withBundleIdentifier: id).first ?? NSWorkspace.shared.runningApplications.first { $0.localizedName == id } }
let a = CommandLine.arguments.dropFirst(2).map { CGFloat(Double($0)!) }
guard let app = findApp(CommandLine.arguments[1]) else { print("not running"); exit(1) }
let ax = AXUIElementCreateApplication(app.processIdentifier); var v: AnyObject?
AXUIElementCopyAttributeValue(ax, kAXWindowsAttribute as CFString, &v); let w = (v as! [AXUIElement])[0]
var p = CGPoint(x: a[0], y: a[1]), s = CGSize(width: a[2], height: a[3])
AXUIElementSetAttributeValue(w, kAXPositionAttribute as CFString, AXValueCreate(.cgPoint, &p)!)
AXUIElementSetAttributeValue(w, kAXSizeAttribute as CFString, AXValueCreate(.cgSize, &s)!)
var fv: AnyObject?; AXUIElementCopyAttributeValue(w, kAXSizeAttribute as CFString, &fv); var got = CGSize.zero; AXValueGetValue(fv as! AXValue, .cgSize, &got); print("size now", got)
