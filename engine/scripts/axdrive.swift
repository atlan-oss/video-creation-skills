// SUPERSEDED by deskdrive.swift (AXPress with verification, window capture, cursor in post). Kept for reference only.
// Desktop demo driver (Video Creation Skills): drives a native/Tauri/WKWebView app through macOS Accessibility on the
// narration clock, moving the REAL cursor along eased paths, with a click pulse in the brand's primary colour and a
// magenta sync flash.
// usage: swift axdrive.swift <steps.json>       (needs Accessibility + Screen Recording for the terminal; see desktop-demo.md)
//
// steps.json: { "bundle": "com.example.app", "delay": 8.0, "accent": "#0F766E",   // bundle id or app name (required);
//                                                                             // accent = click-pulse colour (brand primary)
//   "steps": [ { "t": 4.645, "do": "move"|"click"|"scroll"|"key", "role": "AXButton", "label": "When to use",
//                "match": "prefix"|"exact", "fx": 0.3, "fy": 0.5, "dy": 0, "key": 53 } ] }
// t is narration seconds; the flash fires at delay-0.5 s and step t fires at delay+t (same contract as choreo_lib.js).
// Safety: every action re-checks that the target app is frontmost and aborts the take otherwise, so input can never
// land in another app (a stray Return once went to the terminal during exploration).
import AppKit
import ApplicationServices

struct Step: Codable { var t: Double; var `do`: String; var role: String?; var label: String?; var match: String?
                       var fx: Double?; var fy: Double?; var dy: Double?; var key: Int? }
struct Red: Codable { var role: String; var label: String; var card: Bool? }
struct Plan: Codable { var bundle: String; var delay: Double; var steps: [Step]; var redact: [Red]?; var log: String?; var accent: String? }

let plan = try! JSONDecoder().decode(Plan.self, from: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])))
// scope lock: run from the demo folder; its scope.json must have recording "on" for exactly this app (new_demo.sh --app)
func scopeLock(_ target: String) {
  guard let d = FileManager.default.contents(atPath: "scope.json"), let s = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any],
        s["recording"] as? String == "on", s["surface"] as? String == "desktop", let p = s["product"] as? String, !p.isEmpty, p.lowercased() == target.lowercased()
  else { print("refused: no scope.json here with recording on for \(target)"); exit(4) }
}
scopeLock(plan.bundle)
guard let app = NSRunningApplication.runningApplications(withBundleIdentifier: plan.bundle).first
        ?? NSWorkspace.shared.runningApplications.first(where: { $0.localizedName == plan.bundle }) else { print("app not running"); exit(1) }
// click-pulse colour: plan "accent" (#RRGGBB), default the neutral house primary
let accent: NSColor = { let h = (plan.accent ?? "#0F766E").trimmingCharacters(in: CharacterSet(charactersIn: "#")); let v = UInt32(h, radix: 16) ?? 0x0F766E
    return NSColor(red: CGFloat((v >> 16) & 0xFF) / 255, green: CGFloat((v >> 8) & 0xFF) / 255, blue: CGFloat(v & 0xFF) / 255, alpha: 0.18) }()
let axApp = AXUIElementCreateApplication(app.processIdentifier)

func attr(_ e: AXUIElement, _ a: String) -> AnyObject? { var v: AnyObject?; AXUIElementCopyAttributeValue(e, a as CFString, &v); return v }
func label(_ e: AXUIElement) -> String { [attr(e, kAXTitleAttribute), attr(e, kAXDescriptionAttribute), attr(e, kAXValueAttribute)]
    .compactMap { $0 as? String }.first { !$0.isEmpty } ?? "" }
func frame(_ e: AXUIElement) -> CGRect { var p = CGPoint.zero, s = CGSize.zero
    if let v = attr(e, kAXPositionAttribute) { AXValueGetValue(v as! AXValue, .cgPoint, &p) }
    if let v = attr(e, kAXSizeAttribute) { AXValueGetValue(v as! AXValue, .cgSize, &s) }; return CGRect(origin: p, size: s) }
func window() -> AXUIElement? { (attr(axApp, kAXWindowsAttribute) as? [AXUIElement])?.first }
func find(_ role: String, _ text: String, _ exact: Bool) -> AXUIElement? {
    func walk(_ e: AXUIElement, _ d: Int) -> AXUIElement? { if d > 60 { return nil }
        let r = attr(e, kAXRoleAttribute) as? String ?? "", l = label(e)
        if (role == "*" || r == role) && !l.isEmpty && (exact ? l == text : l.hasPrefix(text)) { return e }
        for c in (attr(e, kAXChildrenAttribute) as? [AXUIElement] ?? []) { if let f = walk(c, d + 1) { return f } }; return nil }
    return window().flatMap { walk($0, 0) } }
func frontmostOrAbort() { if NSWorkspace.shared.frontmostApplication?.processIdentifier != app.processIdentifier {
    print("ABORT: \(plan.bundle) is not frontmost; no input sent"); exit(4) } }

// --- cursor: the real OS cursor, eased (cubic ease-out, 0.7 s at 120 Hz), so the recording shows the system arrow
let src = CGEventSource(stateID: .hidSystemState)
func cursorPos() -> CGPoint { CGEvent(source: nil)!.location }
func glide(to p: CGPoint, _ dur: Double = 0.7) {
    let a = cursorPos(); let n = max(1, Int(dur * 120))
    for i in 1...n { let u = Double(i) / Double(n); let e = 1 - pow(1 - u, 3)
        let q = CGPoint(x: a.x + (p.x - a.x) * e, y: a.y + (p.y - a.y) * e)
        CGEvent(mouseEventSource: src, mouseType: .mouseMoved, mouseCursorPosition: q, mouseButton: .left)?.post(tap: .cghidEventTap)
        usleep(useconds_t(1_000_000 / 120)) } }

// --- overlays: borderless, click-through windows above the app (sync flash, click pulse)
let overlayApp = NSApplication.shared; overlayApp.setActivationPolicy(.accessory)
func overlay(_ r: CGRect, _ color: NSColor, round: Bool) -> NSWindow {
    let scr = NSScreen.screens[0].frame   // AX is top-left origin; AppKit is bottom-left
    let w = NSWindow(contentRect: NSRect(x: r.minX, y: scr.height - r.maxY, width: r.width, height: r.height), styleMask: .borderless, backing: .buffered, defer: false)
    w.level = .screenSaver; w.ignoresMouseEvents = true; w.isOpaque = false; w.backgroundColor = .clear; w.hasShadow = false
    let v = NSView(frame: NSRect(origin: .zero, size: r.size)); v.wantsLayer = true; v.layer?.backgroundColor = color.cgColor
    if round { v.layer?.cornerRadius = r.width / 2; v.layer?.borderWidth = 2; v.layer?.borderColor = accent.withAlphaComponent(0.55).cgColor }
    w.contentView = v; w.orderFrontRegardless(); return w }
var t0Ref: Date? = nil; var redLog: [[String: Any]] = []; var lastSample = Date.distantPast
func sampleRedactions() {
    guard let t0 = t0Ref, let reds = plan.redact, let wf = window().map(frame) else { return }
    var boxes: [[Int]] = []
    for r in reds { guard var e = find(r.role, r.label, false) else { continue }
        if r.card == true { for _ in 0..<6 { guard let p = attr(e, kAXParentAttribute) else { break }; let pe = p as! AXUIElement
            let f = frame(pe); if f.height > 80 && f.width > 150 { e = pe; break }; e = pe } }
        let f = frame(e); if f.width > 0 && f.maxY > wf.minY && f.minY < wf.maxY {
            boxes.append([Int(f.minX - wf.minX), Int(f.minY - wf.minY), Int(f.width), Int(f.height)]) } }
    redLog.append(["t": -t0.timeIntervalSinceNow, "boxes": boxes])
}
func pump(_ s: Double) { let end = Date().addingTimeInterval(s)
    while Date() < end { RunLoop.current.run(until: min(end, Date().addingTimeInterval(0.05)))
        if t0Ref != nil && -lastSample.timeIntervalSinceNow > 0.2 { lastSample = Date(); sampleRedactions() } } }
func pulse(at p: CGPoint) {   // 10 -> 34 px pulse in the accent colour over ~450 ms (cursor.md)
    let w = overlay(CGRect(x: p.x - 17, y: p.y - 17, width: 34, height: 34), accent, round: true)
    w.alphaValue = 1; for i in 0..<9 { w.alphaValue = 1 - Double(i) / 9; pump(0.05) }; w.close() }

func target(_ s: Step) -> (AXUIElement, CGRect)? {
    var found: AXUIElement? = nil
    for _ in 0..<8 { if let role = s.role, let l = s.label, let e = find(role, l, s.match == "exact") { found = e; break }; pump(0.2) }   // the AX tree rebuilds after tab switches
    guard let e = found else { print("MISSING \(s.role ?? "?") \"\(s.label ?? "")\" at t=\(s.t)"); return nil }
    var r = frame(e)
    if let wf = window().map(frame), r.maxY > wf.maxY - 60 || r.minY < wf.minY + 60 {   // scroll it into view, smoothly
        let dy = Int32((r.midY - (wf.minY + wf.height * 0.4)))
        for _ in 0..<12 { CGEvent(scrollWheelEvent2Source: src, units: .pixel, wheelCount: 1, wheel1: -dy / 12, wheel2: 0, wheel3: 0)?.post(tap: .cghidEventTap); usleep(25_000) }
        usleep(250_000); r = frame(e) }
    return (e, r) }

// --- run
NSWorkspace.shared.open(URL(fileURLWithPath: app.bundleURL!.path)); pump(1.0); frontmostOrAbort()
guard let wf = window().map(frame) else { print("no window"); exit(5) }
let t0 = Date().addingTimeInterval(plan.delay); t0Ref = t0
pump(max(0, plan.delay - 0.5)); let f = overlay(wf, NSColor(red: 1, green: 0, blue: 1, alpha: 1), round: false); pump(0.15); f.close()
for s in plan.steps {
    let wait = t0.addingTimeInterval(s.t).timeIntervalSinceNow; if wait > 0 { pump(wait) }
    frontmostOrAbort()
    switch s.do {
    case "move", "click":
        guard let (_, r) = target(s) else { continue }
        let p = CGPoint(x: r.minX + min(r.width * (s.fx ?? 0.5), 240), y: r.minY + r.height * (s.fy ?? 0.5) + (s.dy ?? 0))
        glide(to: p)
        if s.do == "click" { pump(0.25); frontmostOrAbort()
            for t in [CGEventType.leftMouseDown, .leftMouseUp] { CGEvent(mouseEventSource: src, mouseType: t, mouseCursorPosition: p, mouseButton: .left)?.post(tap: .cghidEventTap); usleep(60_000) }
            pulse(at: p) }
    case "key":
        for d in [true, false] { CGEvent(keyboardEventSource: src, virtualKey: CGKeyCode(s.key ?? 53), keyDown: d)?.post(tap: .cghidEventTap) }
    default: print("unknown step \(s.do)") }
}
pump(3.0)
if let out = plan.log { try! JSONSerialization.data(withJSONObject: redLog).write(to: URL(fileURLWithPath: out)) }
print("take finished at narration t=\(String(format: "%.1f", -t0.timeIntervalSinceNow))s")
