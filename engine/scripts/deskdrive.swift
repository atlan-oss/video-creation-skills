// Desktop app demo driver (Video Creation Skills): drives a Tauri / WKWebView / native macOS app through Accessibility
// on the narration clock, records ONLY that app's window with ScreenCaptureKit in the same process (one host clock, so no
// sync flash), and writes the shot log camera.py reads plus the boxes to blur. The cursor is drawn in post
// (assemble_live.py "cursor": "post"); the real pointer is never shown and never clicks.
//
// usage (compile once via deskdrive.sh, which caches the binary):
//   deskdrive.sh windows   --bundle B                     list the app's AX windows; marks the one holding an AXWebArea
//   deskdrive.sh dump      --bundle B [--all] [--depth N]   labelled elements of the web-area window, window-local px
//   deskdrive.sh press     <AXRole|*> "<label>" [--exact] --bundle B   one guarded, verified AXPress (exploration)
//   B = the target app's bundle id (com.example.app) or its name as macOS shows it ("Example"); --app is an alias.
//   rehearse / take read it from the steps file's "bundle" field. There is no default app.
//   deskdrive.sh rehearse  <steps.json> [--press] [--gap 1.2]   resolve every target; --press also presses (verified) and
//                                                               projects LATE onto the narration clock from measured timings
//   deskdrive.sh take      <steps.json> <out.mp4> [--tail 4] [--lead 2]  record the window and run the steps on the clock
//
// steps.json:
// { "bundle": "com.example.app",                        // the target app: bundle id or app name (required)
//   "prep":  [ steps run before recording starts, no clock: navigate, reset, open tabs once so they render instantly ],
//   "steps": [ { "t": 4.645, "do": "move"|"click"|"scroll"|"key"|"wait"|"type"|"ensure",   // type: "text", "by" s per key;
//               // ensure: press only if not already open/selected; "fast": true skips a click's 0.7 s after-shot
//               "role": "AXButton", "label": "When to use", "match": "prefix"|"exact"|"contains", "nth": 0,
//               "within": {"role": "AXHeading", "label": "Capabilities"},   // optional: search below that element only
//               "fx": 0.3, "fy": 0.5, "dy": 0,           // aim inside the target (fx capped at 240 px, like choreo_lib)
//               "key": 53,                               // key: virtual key code (53 Escape)
//               "by": 300 } ],                           // scroll: pixels (positive = down); or scroll a target into view
//   "redact": [ { "role": "AXPopUpButton", "label": "Workspace:", "card": false, "pad": 4 } ],   // blurred in post
//   "view": [0, 0, 1280, 660],   // window-local px the video keeps (= live.json "crop"): rehearse/take report OFFSCREEN for
//                                // any move/click target outside it, and scroll targets into its middle; rehearsal fails on it
//   "allow_press": ["Copy agent prompt"],   // menu items are never pressed unless their exact label is listed here
//   "deny": "regex"   // extra labels never to press (built-in: delete|remove|publish|release|save|archive|...)
// }
// t is narration seconds after the sync point t0. A click step starts the (post-drawn) cursor's travel at t and presses
// 0.75 s later, as choreo_lib does; the shot log records the press time.
// Outputs next to <out.mp4>: <out>.shots.json (choreo_lib format: t, kind move|click|after, nav, target, card, others,
// plus pt = cursor tip), <out>.sync.json (t0_in_video: seconds into the mp4 where narration t = 0),
// <out>.redact.json ([{t, boxes}] window-local px), <out>.log.
//
// Safety: every input (press, key, scroll) re-checks that the app is frontmost, the window is the one being recorded,
// and the label is not destructive; any doubt aborts the take (exit 4) before input is sent. Clicks are AXPress with
// effect verification (the web area's tree, or the target's expanded/selected/value state, must change), retried once,
// then a focus+Space fallback; no effect -> abort (exit 6). Keyboard events are only posted while the app is frontmost.
import AppKit
import ApplicationServices
import AVFoundation
import CoreMedia
import ScreenCaptureKit

setvbuf(stdout, nil, _IOLBF, 0)
var args = Array(CommandLine.arguments.dropFirst())
func flag(_ n: String) -> Bool { if let i = args.firstIndex(of: n) { args.remove(at: i); return true }; return false }
func opt(_ n: String, _ d: String) -> String { if let i = args.firstIndex(of: n), i + 1 < args.count { let v = args[i + 1]; args.removeSubrange(i...i + 1); return v }; return d }
func die(_ m: String, _ code: Int32) -> Never { print(m); exit(code) }

// ---------- plan
struct Within: Codable { var role: String; var label: String; var match: String? }
struct Step: Codable { var t: Double?; var `do`: String; var role: String?; var label: String?; var match: String?; var nth: Int?
                       var within: Within?; var fx: Double?; var fy: Double?; var dy: Double?; var key: Int?; var by: Double?; var note: String?; var text: String?
                       var fast: Bool? }   // fast: skip the 0.7 s after-shot (type straight after opening a picker)
struct Red: Codable { var role: String; var label: String; var match: String?; var card: Bool?; var pad: Double?
                      var grow: [Double]?; var down: Bool? }   // grow: [left, top, right, bottom] px; down: extend to the window bottom
struct Plan: Codable { var bundle: String; var prep: [Step]?; var steps: [Step]; var redact: [Red]?; var deny: String?; var cursor_start: [Double]?
                       var view: [Double]?
                       var allow_press: [String]? }   // exact labels of menu items that may be pressed (benign: copy to clipboard)   // [x, y, w, h] window-local px the VIDEO shows (live.json "crop"); default: whole window

let cmd = args.isEmpty ? "help" : args.removeFirst()
var bundle = opt("--bundle", opt("--app", ""))
var plan: Plan? = nil
if ["rehearse", "take"].contains(cmd) {
    guard !args.isEmpty else { die("usage: deskdrive \(cmd) <steps.json> ...", 2) }
    do { plan = try JSONDecoder().decode(Plan.self, from: Data(contentsOf: URL(fileURLWithPath: args[0]))) } catch { die("bad steps json: \(error)", 2) }
    bundle = plan!.bundle
}
if cmd == "help" || bundle.isEmpty {
    print("usage: deskdrive.sh windows|dump|press ... --bundle <bundleId|appName>   or   deskdrive.sh rehearse|take <steps.json> ...")
    print("commands: windows | dump | press | rehearse | take (see the header of deskdrive.swift); the target app is required (no default)")
    exit(cmd == "help" ? 0 : 2) }
guard let app = NSRunningApplication.runningApplications(withBundleIdentifier: bundle).first
        ?? NSWorkspace.shared.runningApplications.first(where: { $0.localizedName == bundle }) else { die("\(bundle) is not running", 1) }
if let id = app.bundleIdentifier { bundle = id }   // an app name resolves to its bundle id (frontmost checks and capture use it)
let axApp = AXUIElementCreateApplication(app.processIdentifier)
AXUIElementSetMessagingTimeout(axApp, 2.0)

// ---------- AX helpers
func attr(_ e: AXUIElement, _ a: String) -> AnyObject? { var v: AnyObject?; return AXUIElementCopyAttributeValue(e, a as CFString, &v) == .success ? v : nil }
func frame(_ e: AXUIElement) -> CGRect { var p = CGPoint.zero, s = CGSize.zero
    if let v = attr(e, kAXPositionAttribute) { AXValueGetValue(v as! AXValue, .cgPoint, &p) }
    if let v = attr(e, kAXSizeAttribute) { AXValueGetValue(v as! AXValue, .cgSize, &s) }; return CGRect(origin: p, size: s) }
struct Node { let e: AXUIElement; let role: String; let label: String; let f: CGRect; let parent: Int; let depth: Int; let state: String
               var name: String = "" }   // the control's own visible name: its first text child, else its label (deny list judges this)
let ATTRS = [kAXRoleAttribute, kAXTitleAttribute, kAXDescriptionAttribute, kAXValueAttribute, kAXPositionAttribute, kAXSizeAttribute,
             kAXChildrenAttribute, kAXExpandedAttribute, kAXSelectedAttribute] as [CFString]
// One IPC per node (AXUIElementCopyMultipleAttributeValues): a 1500-node web page snapshots in ~0.2 s.
func snapshot(_ root: AXUIElement, maxDepth: Int = 80) -> [Node] {
    var out: [Node] = []
    func walk(_ e: AXUIElement, _ parent: Int, _ d: Int) {
        if d > maxDepth || out.count > 6000 { return }
        var vals: CFArray?
        guard AXUIElementCopyMultipleAttributeValues(e, ATTRS as CFArray, AXCopyMultipleAttributeOptions(rawValue: 0), &vals) == .success,
              let v = vals as? [AnyObject], v.count == ATTRS.count else { return }
        let str: (Int) -> String? = { (v[$0] as? String).flatMap { $0.isEmpty ? nil : $0 } }
        let role = str(0) ?? ""
        var p = CGPoint.zero, s = CGSize.zero
        if CFGetTypeID(v[4]) == AXValueGetTypeID() { AXValueGetValue(v[4] as! AXValue, .cgPoint, &p) }
        if CFGetTypeID(v[5]) == AXValueGetTypeID() { AXValueGetValue(v[5] as! AXValue, .cgSize, &s) }
        var label = str(1) ?? str(2) ?? ((role == "AXStaticText" || role == "AXTextField" || role == "AXHeading") ? (str(3) ?? "") : "")
        let kids = (v[6] as? [AXUIElement]) ?? []
        let num: (Int) -> String = { (v[$0] as? NSNumber).map { "\($0.intValue)" } ?? "-" }
        let state = num(7) + num(8) + ((role == "AXRadioButton" || role == "AXCheckBox" || role == "AXTab") ? ((v[3] as? NSNumber).map { "\($0.intValue)" } ?? "-") : "")
        let me = out.count
        out.append(Node(e: e, role: role, label: label, f: CGRect(origin: p, size: s), parent: parent, depth: d, state: state))
        for c in kids { walk(c, me, d + 1) }
        if label.isEmpty && ["AXButton", "AXLink", "AXHeading", "AXRadioButton", "AXTab", "AXMenuItem", "AXPopUpButton", "AXRow", "AXCell"].contains(role) {
            // a control whose name lives in its children's text (common in web views)
            label = out[(me + 1)...].prefix(12).filter { $0.role == "AXStaticText" && !$0.label.isEmpty }.map { $0.label }.joined(separator: " ")
            out[me] = Node(e: e, role: role, label: label, f: out[me].f, parent: parent, depth: d, state: state)
        }
        // own name: a row link's label carries its whole description ("weekly-report Item · ... publish ..."),
        // so the destructive-word list tripped on description words. The first text inside the control is its name.
        var nm = label
        if me + 1 < out.count { for j in (me + 1)..<out.count { if out[j].depth <= d { break }; if out[j].role == "AXStaticText" && !out[j].label.isEmpty { nm = out[j].label; break } } }
        out[me].name = nm
    }
    walk(root, -1, 0); return out
}
func appWindows() -> [AXUIElement] { (attr(axApp, kAXWindowsAttribute) as? [AXUIElement]) ?? [] }
func webArea(_ w: AXUIElement) -> AXUIElement? {
    func find(_ e: AXUIElement, _ d: Int) -> AXUIElement? { if d > 6 { return nil }
        if (attr(e, kAXRoleAttribute) as? String) == "AXWebArea" { return e }
        for c in (attr(e, kAXChildrenAttribute) as? [AXUIElement] ?? []) { if let f = find(c, d + 1) { return f } }; return nil }
    return find(w, 0) }
// The demo window is the largest window that holds an AXWebArea (a second, smaller app window appeared mid-take on
// 2026-10-15 and windows[0] pointed at it). Native apps without a web area: the largest window.
func pickWindow() -> (AXUIElement, AXUIElement, CGRect)? {
    let ws = appWindows().map { ($0, webArea($0), frame($0)) }
    let withWeb = ws.filter { $0.1 != nil }.sorted { $0.2.width * $0.2.height > $1.2.width * $1.2.height }
    if let w = withWeb.first { return (w.0, w.1!, w.2) }
    if let w = ws.sorted(by: { $0.2.width * $0.2.height > $1.2.width * $1.2.height }).first { return (w.0, w.0, w.2) }
    return nil }
func isFront() -> Bool { NSWorkspace.shared.frontmostApplication?.bundleIdentifier == bundle }
func activate() -> Bool {
    if isFront() { return true }
    NSWorkspace.shared.open(app.bundleURL!)      // activates the existing instance (Tauri apps ignore activate() at times)
    for _ in 0..<40 { if isFront() { usleep(400_000); return true }; usleep(100_000) }; return false }
func norm(_ s: String) -> String { s.replacingOccurrences(of: "\u{00a0}", with: " ").trimmingCharacters(in: .whitespacesAndNewlines) }
func matches(_ n: Node, _ role: String, _ text: String, _ how: String) -> Bool {
    if role != "*" && n.role != role { return false }
    let l = norm(n.label), t = norm(text); if l.isEmpty { return false }
    switch how { case "exact": return l == t; case "contains": return l.localizedCaseInsensitiveContains(t); default: return l.hasPrefix(t) } }
func isDescendant(_ nodes: [Node], _ i: Int, of a: Int) -> Bool { var p = nodes[i].parent; while p >= 0 { if p == a { return true }; p = nodes[p].parent }; return false }
func resolve(_ nodes: [Node], _ s: Step) -> Int? {
    guard let role = s.role, let label = s.label else { return nil }
    var cands = nodes.indices.filter { matches(nodes[$0], role, label, s.match ?? "prefix") && nodes[$0].f.width > 0 && nodes[$0].f.height > 0 }
    if let w = s.within {
        guard let a = nodes.indices.first(where: { matches(nodes[$0], w.role, w.label, w.match ?? "prefix") }) else { return nil }
        // the section: the ancestor of the anchor that also holds the content below it (accordion item, card)
        var sec = a; for _ in 0..<4 { let p = nodes[sec].parent; if p < 0 { break }; sec = p; if nodes[sec].f.height > nodes[a].f.height * 2.5 { break } }
        cands = cands.filter { isDescendant(nodes, $0, of: sec) && $0 != a && !isDescendant(nodes, $0, of: a) }
    }
    // prefer the innermost match (a label repeated by its container would otherwise win)
    cands = cands.filter { c in !cands.contains { $0 != c && isDescendant(nodes, $0, of: c) } }
    // with no nth, skip tiny matches when a full-size one exists: "Agents" also matched a 36x15 breadcrumb link in the
    // title bar, and the cursor flew to the window's top edge for no visible reason (seen in an earlier desktop take)
    if s.nth == nil && cands.count > 1 { let big = cands.filter { nodes[$0].f.height >= 20 }; if !big.isEmpty { cands = big } }
    let k = s.nth ?? 0; return k < cands.count ? cands[k] : nil }
func cardBox(_ nodes: [Node], _ i: Int) -> CGRect {      // the first ancestor big enough to be a card / panel / menu
    var p = nodes[i].parent; var n = 0
    while p >= 0 && n < 8 { let f = nodes[p].f; if f.height > 80 && f.width > 200 && ["AXGroup", "AXList", "AXMenu", "AXTable", "AXSection", "AXDialog"].contains(nodes[p].role) { return f }
        p = nodes[p].parent; n += 1 }
    return nodes[i].f }
let LANDMARK = Set(["AXHeading", "AXButton", "AXLink", "AXRadioButton", "AXTab", "AXMenuItem", "AXPopUpButton", "AXStaticText", "AXCheckBox", "AXTextField"])
func landmarks(_ nodes: [Node], _ wf: CGRect) -> [[Int]] {
    nodes.filter { LANDMARK.contains($0.role) && $0.f.width > 4 && $0.f.height > 4 && $0.f.width < 900 && $0.f.height < 140 &&
                   $0.f.maxY > wf.minY && $0.f.minY < wf.maxY && $0.f.maxX > wf.minX && $0.f.minX < wf.maxX && !($0.role == "AXStaticText" && $0.label.count < 3) }
        .prefix(160).map { box($0.f, wf) } }
func box(_ r: CGRect, _ wf: CGRect) -> [Int] { [Int((r.minX - wf.minX).rounded()), Int((r.minY - wf.minY).rounded()), Int(r.width.rounded()), Int(r.height.rounded())] }
func signature(_ nodes: [Node]) -> Int { var h = Hasher(); h.combine(nodes.count); for n in nodes { h.combine(n.role); h.combine(n.label); h.combine(n.state) }; return h.finalize() }

// ---------- guarded input
let DENY = try! NSRegularExpression(pattern: "\\b(delete|remove|publish|release|save|archive|discard|revoke|rotate|upload|import|submit|send|deploy|install|uninstall|sign ?out|log ?out|approve|reject|merge|create|new)\\b" + (plan?.deny.map { "|" + $0 } ?? ""), options: [.caseInsensitive])
var lockedWindow: CGRect? = nil
func guardInput(_ what: String) {
    if !isFront() { die("ABORT: \(bundle) is not frontmost before \(what); no input sent", 4) }
    if let lw = lockedWindow, let (_, _, wf) = pickWindow(), wf != lw { die("ABORT: the window moved or changed (\(wf) != \(lw)) before \(what)", 4) } }
func refusePress(_ n: Node) -> String? {
    let l = n.label; let own = n.name.isEmpty ? l : n.name
    if DENY.firstMatch(in: own, range: NSRange(own.startIndex..., in: own)) != nil { return "its name \"\(own.prefix(40))\" matches the destructive-control deny list" }
    // menu items can launch other apps or act on data: refused unless the plan names this exact label in "allow_press"
    // (e.g. "Copy agent prompt", which only writes the clipboard); the deny list above still applies
    if n.role == "AXMenuItem" && !(plan?.allow_press ?? []).contains(where: { norm($0) == norm(l) }) { return "menu items can launch other apps or act on data: move to them, or list the exact label in \"allow_press\"" }
    return nil }
let src = CGEventSource(stateID: .hidSystemState)
func postKey(_ code: Int, _ what: String) {
    guardInput("key \(code) (\(what))")
    for d in [true, false] { CGEvent(keyboardEventSource: src, virtualKey: CGKeyCode(code), keyDown: d)?.post(tap: .cghidEventTap); usleep(30_000) } }
// Press and verify. Returns how it took effect ("press", "press-retry", "focus+space") or nil.
func pressVerified(_ root: AXUIElement, _ nodes: [Node], _ i: Int) -> String? {
    let target = nodes[i]
    if let why = refusePress(target) { die("ABORT: refusing to press \(target.role) \"\(target.label)\": \(why)", 4) }
    // text inputs: a press changes nothing in the tree, so the press/retry/space ladder waited ~5 s (desyncing the take)
    // and then typed a stray space into the field. Focus it directly and verify focus instead.
    if ["AXTextField", "AXSearchField", "AXTextArea", "AXComboBox"].contains(target.role) {
        guardInput("focus \"\(target.label)\"")
        AXUIElementSetAttributeValue(target.e, kAXFocusedAttribute as CFString, kCFBooleanTrue); usleep(120_000)
        if (attr(target.e, kAXFocusedAttribute) as? Bool) == true { return "focus" }
        _ = AXUIElementPerformAction(target.e, kAXPressAction as CFString); usleep(150_000)
        return (attr(target.e, kAXFocusedAttribute) as? Bool) == true ? "press-focus" : nil }
    let sig0 = signature(nodes)
    func changed(_ secs: Double) -> Bool {
        let end = Date().addingTimeInterval(secs)
        while Date() < end { usleep(120_000); if signature(snapshot(root)) != sig0 { return true } }
        return false }
    for (k, how) in ["press", "press-retry", "focus+space"].enumerated() {
        guardInput("\(how) on \"\(target.label)\"")
        if k < 2 { let r = AXUIElementPerformAction(target.e, kAXPressAction as CFString); if r != .success { print("  AXPress returned \(r.rawValue)") } }
        else { AXUIElementSetAttributeValue(target.e, kAXFocusedAttribute as CFString, kCFBooleanTrue); usleep(150_000); postKey(49, "space on focused \"\(target.label)\"") }
        if changed(k == 0 ? 2.0 : 1.6) {
            // AXPress focuses the control, and the page then draws a keyboard focus ring a mouse click never shows: hand
            // focus back to the document. Not for pop-up triggers: moving focus out of an open menu closes it.
            if !["AXPopUpButton", "AXComboBox", "AXMenuButton"].contains(target.role) { AXUIElementSetAttributeValue(root, kAXFocusedAttribute as CFString, kCFBooleanTrue) }
            return how }
        print("  no effect after \(how) on \(target.role) \"\(target.label)\"")
    }
    return nil }
// Smooth wheel scroll of the content under the window centre (or the target column), only inside the recorded window.
// Eased (in-out cubic) at ~750 px/s, 0.35-1.4 s (cursor.md): a constant-speed 0.6 s wheel burst read as a jump.
func smoothScroll(_ dy: Double, at p: CGPoint, _ durIn: Double? = nil) {
    guardInput("scroll")
    let dur = durIn ?? min(1.4, max(0.35, abs(dy) / 750))
    let n = max(6, Int(dur * 60)); var left = dy; var done = 0.0
    func ease(_ u: Double) -> Double { u < 0.5 ? 4 * u * u * u : 1 - pow(-2 * u + 2, 3) / 2 }
    for i in 0..<n { let target = dy * ease(Double(i + 1) / Double(n)); let step = i == n - 1 ? left : (target - done); done += step; left -= step
        if let ev = CGEvent(scrollWheelEvent2Source: src, units: .pixel, wheelCount: 1, wheel1: Int32(-step.rounded()), wheel2: 0, wheel3: 0) {
            ev.location = p; ev.post(tap: .cghidEventTap) }
        usleep(useconds_t(dur / Double(n) * 1_000_000)) } }

// ---------- commands without a plan
func header(_ wf: CGRect) -> String { "window \(Int(wf.minX)),\(Int(wf.minY)) \(Int(wf.width))x\(Int(wf.height)) (boxes below are window-local px)" }
if cmd == "windows" {
    for (k, w) in appWindows().enumerated() { let f = frame(w); print(k, "\"\(attr(w, kAXTitleAttribute) as? String ?? "")\"", "\(Int(f.minX)),\(Int(f.minY)) \(Int(f.width))x\(Int(f.height))", webArea(w) != nil ? "<- web area" : "") }
    if appWindows().isEmpty { print("no AX windows: the app is hidden (bring it front) or its AX server is down (an updated-on-disk app must be relaunched)") }
    exit(0)
}
if cmd == "dump" {
    let all = flag("--all"); let depth = Int(opt("--depth", "80"))!
    _ = activate()
    guard let (_, root, wf) = pickWindow() else { die("no window (hidden? see windows)", 5) }
    print(header(wf))
    for n in snapshot(root, maxDepth: depth) where all || (LANDMARK.contains(n.role) && !n.label.isEmpty) || ["AXWebArea", "AXMenu", "AXGroup"].contains(n.role) && !n.label.isEmpty {
        let b = box(n.f, wf); print(String(repeating: " ", count: min(n.depth, 14)) + "\(n.role) \"\(n.label.prefix(70))\" \(b[0]),\(b[1]) \(b[2])x\(b[3])" + (n.state.contains("1") ? " [\(n.state)]" : "")) }
    exit(0)
}
if cmd == "press" {
    guard args.count >= 2 else { die("usage: press <AXRole|*> <label> [--exact]", 2) }
    let exact = flag("--exact"); guard activate() else { die("ABORT: could not bring \(bundle) front", 4) }
    guard let (_, root, _) = pickWindow() else { die("no window", 5) }
    let nodes = snapshot(root); let s = Step(t: 0, do: "click", role: args[0], label: args[1], match: exact ? "exact" : "prefix")
    guard let i = resolve(nodes, s) else { die("MISSING \(args[0]) \"\(args[1])\"", 3) }
    if let how = pressVerified(root, nodes, i) { print("pressed \(nodes[i].role) \"\(nodes[i].label)\" (\(how))"); exit(0) }
    die("press had no visible effect on \(nodes[i].role) \"\(nodes[i].label)\"", 6)
}
guard let P = plan else { print("commands: windows | dump | press | rehearse | take (see the header of deskdrive.swift)"); exit(cmd == "help" ? 0 : 2) }

// ---------- recorder: ScreenCaptureKit, the one window, complete frames only, host-clock timestamps
final class Recorder: NSObject, SCStreamOutput {
    let writer: AVAssetWriter; let input: AVAssetWriterInput; var firstPTS: CMTime? = nil; var lastPTS = CMTime.zero; var frames = 0
    var stream: SCStream? = nil; let q = DispatchQueue(label: "rec")
    init(url: URL, w: Int, h: Int) throws {
        writer = try AVAssetWriter(outputURL: url, fileType: .mp4)
        input = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h,
            AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 24_000_000, AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel]])
        input.expectsMediaDataInRealTime = true; writer.add(input) }
    func stream(_ s: SCStream, didOutputSampleBuffer sb: CMSampleBuffer, of type: SCStreamOutputType) {
        guard type == .screen, sb.isValid,
              let att = (CMSampleBufferGetSampleAttachmentsArray(sb, createIfNecessary: false) as? [[SCStreamFrameInfo: Any]])?.first,
              let raw = att[.status] as? Int, SCFrameStatus(rawValue: raw) == .complete else { return }
        let pts = CMSampleBufferGetPresentationTimeStamp(sb)
        if firstPTS == nil { firstPTS = pts; writer.startWriting(); writer.startSession(atSourceTime: pts) }
        if input.isReadyForMoreMediaData { input.append(sb); lastPTS = pts; frames += 1 } }
    func stop(at end: CMTime) {
        let sem = DispatchSemaphore(value: 0)
        Task.detached { try? await self.stream?.stopCapture(); sem.signal() }; sem.wait()
        q.sync {}
        guard firstPTS != nil else { return }
        input.markAsFinished(); writer.endSession(atSourceTime: CMTimeMaximum(end, lastPTS))   // the last frame holds to the end
        let s2 = DispatchSemaphore(value: 0); writer.finishWriting { s2.signal() }; s2.wait() }
}
func hostNow() -> Double { CMClockGetTime(CMClockGetHostTimeClock()).seconds }
func startRecorder(_ wf: CGRect, _ url: URL) -> Recorder {
    _ = NSApplication.shared; NSApplication.shared.setActivationPolicy(.prohibited)   // never takes focus from the app
    var content: SCShareableContent? = nil; let sem = DispatchSemaphore(value: 0)
    Task.detached { content = try? await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true); sem.signal() }; sem.wait()
    guard let c = content else { die("ScreenCaptureKit unavailable (Screen Recording permission for the terminal?)", 7) }
    guard let w = c.windows.first(where: { $0.owningApplication?.bundleIdentifier == bundle && $0.windowLayer == 0 &&
        abs($0.frame.minX - wf.minX) < 2 && abs($0.frame.minY - wf.minY) < 2 && abs($0.frame.width - wf.width) < 2 && abs($0.frame.height - wf.height) < 2 })
    else { die("ScreenCaptureKit: no on-screen window of \(bundle) at \(wf)", 7) }
    let scale = Double(NSScreen.screens.first { $0.frame.contains(CGPoint(x: wf.midX, y: wf.midY)) }?.backingScaleFactor ?? 2)
    let W = Int(wf.width * scale) / 2 * 2, H = Int(wf.height * scale) / 2 * 2
    let cfg = SCStreamConfiguration(); cfg.width = W; cfg.height = H; cfg.minimumFrameInterval = CMTime(value: 1, timescale: 60)
    cfg.queueDepth = 8; cfg.showsCursor = false; cfg.scalesToFit = true; cfg.ignoreShadowsSingleWindow = true; cfg.pixelFormat = kCVPixelFormatType_32BGRA
    cfg.capturesAudio = false
    try? FileManager.default.removeItem(at: url)
    let rec = try! Recorder(url: url, w: W, h: H)
    let stream = SCStream(filter: SCContentFilter(desktopIndependentWindow: w), configuration: cfg, delegate: nil)
    try! stream.addStreamOutput(rec, type: .screen, sampleHandlerQueue: rec.q); rec.stream = stream
    var err: Error? = nil; let s2 = DispatchSemaphore(value: 0)
    Task.detached { do { try await stream.startCapture() } catch { err = error }; s2.signal() }; s2.wait()
    if let e = err { die("capture failed to start: \(e)", 7) }
    print("recording window \(w.windowID) \(Int(wf.width))x\(Int(wf.height)) pt at \(W)x\(H) px")
    return rec }

// ---------- run the plan
let rehearse = cmd == "rehearse"; let doPress = !rehearse || flag("--press")
let gap = Double(opt("--gap", "1.2"))!; let tail = Double(opt("--tail", "4"))!; let lead = Double(opt("--lead", "2"))!
if cmd == "take" && args.count < 2 { die("usage: take <steps.json> <out.mp4>", 2) }
let outURL: URL? = cmd == "take" ? URL(fileURLWithPath: args[1]) : nil
guard activate() else { die("ABORT: could not bring \(bundle) front", 4) }
guard let (_, root0, wf0) = pickWindow() else { die("no window holding a web area (hidden?)", 5) }
var root = root0; var wf = wf0
print(header(wf))
var shots: [[String: Any]] = []; var logging = false; var missing = 0; var t0: Double = hostNow() + 1e9; var log: [String] = []
func say(_ s: String) { print(s); log.append(s) }
func nowT() -> Double { hostNow() - t0 }
func refresh() { if let (_, r, f) = pickWindow() { root = r; if lockedWindow == nil { wf = f } } }
func find(_ s: Step, tries: Int = 10) -> ([Node], Int)? {      // the AX tree rebuilds after tab switches: retry
    for k in 0..<tries { refresh(); let nodes = snapshot(root); if let i = resolve(nodes, s) { return (nodes, i) }; if k < tries - 1 { usleep(200_000) } }
    return nil }
// What the viewer sees: the part of the window the video keeps (plan "view" = the assembler's crop). A target that exists in
// the AX tree but sits below the crop is invisible in the video (an earlier desktop take: "version by version" pointed at
// a Versions list at y 769 under a 660 px crop), so visibility is judged against this, not the whole window.
func viewRect() -> CGRect { if let v = P.view, v.count == 4 { return CGRect(x: wf.minX + v[0], y: wf.minY + v[1], width: v[2], height: v[3]) }; return wf }
func visible(_ r: CGRect) -> Bool { let v = viewRect(); return r.minY >= v.minY && r.maxY <= v.maxY - 8 }   // fixed headers count as visible
// vertically whole and horizontally at least partly in view: a menu's AX frame can run past the window edge (the Open in
// menu's "Copy agent prompt" reports 864 px wide from x 848 in a 1280 px window) while the item itself is on screen
func seen(_ r: CGRect) -> Bool { let v = viewRect(); let x = r.intersection(v)
    return r.width >= 4 && r.height >= 4 && r.minY >= v.minY - 1 && r.maxY <= v.maxY + 1 && !x.isNull && x.width >= min(r.width, 40) }
var offscreen = 0; var lateClicks: [String] = []
var stepStart = 0.0; var curStep = 0; var clickEffect: [Int: (Double, Double)] = [:]   // rehearsal: per click, effect offset and planned lead
func bringIntoView(_ s: Step, _ nodes: [Node], _ i: Int) -> ([Node], Int) {
    var r = nodes[i].f; if visible(r) || !doPress { return (nodes, i) }
    let dy = r.midY - (viewRect().minY + viewRect().height * 0.42)
    smoothScroll(dy, at: CGPoint(x: min(max(r.midX, wf.minX + 340), wf.maxX - 60), y: wf.midY))
    usleep(250_000)
    if let (n2, j) = find(s, tries: 3) { r = n2[j].f; if !visible(r) {
        AXUIElementPerformAction(n2[j].e, "AXScrollToVisible" as CFString); usleep(300_000); if let (n3, k) = find(s, tries: 3) { return (n3, k) } }
        return (n2, j) }
    return (nodes, i) }
// The real pointer follows the post-drawn cursor's path (same 0.7 s ease-out), so the page shows the hover states a real
// recording would (row highlights, menu items). It is never captured (showsCursor = false) and never clicks.
let glideQ = DispatchQueue(label: "glide"); var pointer = CGPoint.zero
// move duration from distance (cursor.md, same rule as choreo_lib and post_layers): 0.4 s + 1 s per 1400 pt, 0.45-1.1 s
func moveDur(_ d: Double) -> Double { min(1.1, max(0.45, 0.4 + d / 1400)) }
func glide(to p: CGPoint, _ durIn: Double? = nil) {
    let a = pointer; pointer = p
    let dx = Double(p.x - a.x), dy = Double(p.y - a.y), dist = hypot(dx, dy); let dur = durIn ?? moveDur(dist)
    let bulge = min(40, dist * 0.08) * (dx >= 0 ? -1 : 1); let nx = dist > 0 ? -dy / dist : 0, ny = dist > 0 ? dx / dist : 0
    glideQ.async { let n = max(1, Int(dur * 60)); let t0g = hostNow()
        for i in 1...n { let u = Double(i) / Double(n); let e = u < 0.5 ? 4 * u * u * u : 1 - pow(-2 * u + 2, 3) / 2; let b = bulge * sin(Double.pi * u)
            let q = CGPoint(x: Double(a.x) + dx * e + nx * b, y: Double(a.y) + dy * e + ny * b)
            if !isFront() || !(lockedWindow ?? wf).contains(q) { return }
            CGEvent(mouseEventSource: src, mouseType: .mouseMoved, mouseCursorPosition: q, mouseButton: .left)?.post(tap: .cghidEventTap)
            let next = t0g + dur * u; while hostNow() < next { usleep(2_000) } } } }
func aim(_ r: CGRect, _ s: Step, click: Bool) -> CGPoint {
    if click { return CGPoint(x: r.minX + min(40, r.width / 2), y: r.midY) }
    let fx = s.fx ?? 0.5, fy = s.fy ?? 0.5
    return CGPoint(x: r.minX + min(r.width * min(fx, 1), 240), y: r.minY + min(fy, 1) * r.height + (fy > 1 ? (fy - 1) * 24 : 0) + (s.dy ?? 0)) }
func navLike(_ n: Node) -> Bool { ["AXLink", "AXRadioButton", "AXTab", "AXMenuItem", "AXRow", "AXPopUpButton"].contains(n.role) }
let DWELL = 0.3
func logShot(_ kind: String, _ nodes: [Node], _ i: Int, _ p: CGPoint, nav: Bool = false, dur: Double? = nil) {
    var e: [String: Any] = ["t": nowT(), "kind": kind, "nav": nav, "target": box(nodes[i].f, wf), "card": box(cardBox(nodes, i), wf),
                            "others": landmarks(nodes, wf), "pt": [Double(p.x - wf.minX), Double(p.y - wf.minY)], "label": nodes[i].label]
    if let d = dur { e["dur"] = d }
    if !rehearse && logging { shots.append(e) } }
func run(_ s: Step, _ idx: String) {
    switch s.do {
    case "move", "click":
        guard let (n0, i0) = find(s) else { missing += 1; say("MISSING \(idx) \(s.role ?? "?") \"\(s.label ?? "")\"" + (s.within.map { " within \"\($0.label)\"" } ?? "")); return }
        let (nodes, i) = bringIntoView(s, n0, i0); let n = nodes[i]
        // the viewer must SEE what the cursor goes to (and what the voice names at this word): inside the cropped view
        if doPress && !seen(n.f) { offscreen += 1; say("OFFSCREEN \(idx) \(n.role) \"\(n.label.prefix(50))\" \(box(n.f, wf)) outside the view \(box(viewRect(), wf))") }
        let p = aim(n.f, s, click: s.do == "click")
        let travel = moveDur(hypot(Double(p.x - pointer.x), Double(p.y - pointer.y)))
        logShot(s.do == "click" ? "aim" : "move", nodes, i, p, dur: travel); if !rehearse { glide(to: p, travel) } else { pointer = p }   // aim: travel before a press (cursor only; the camera ignores it, as choreo_lib logs no move for a click)
        if s.do == "move" || !doPress { say("\(idx) \(s.do) -> \(n.role) \"\(n.label.prefix(50))\" \(box(n.f, wf))" + (s.do == "click" && !doPress ? " (not pressed)" : "")); return }
        if let why = refusePress(n) { die("ABORT: refusing to press \(n.role) \"\(n.label)\": \(why)", 4) }
        // the post-drawn cursor travels `travel` s, then rests DWELL s on the target so the viewer sees where it will click
        // (cursor.md); press then, re-reading the target in case it moved
        let land = hostNow() + travel + DWELL; while hostNow() < land { usleep(10_000) }
        let (n2, j) = find(s, tries: 3) ?? (nodes, i); let p2 = aim(n2[j].f, s, click: true)
        let tc = nowT()
        guard let how = pressVerified(root, n2, j) else { die("ABORT: \(idx) click on \(n.role) \"\(n.label)\" had no effect (press, retry and focus+space); take stopped", 6) }
        if !rehearse && hypot(p2.x - p.x, p2.y - p.y) > 4 { glide(to: p2, 0.3); usleep(320_000) }
        if !rehearse && logging { var e: [String: Any] = ["t": tc, "kind": "click", "nav": navLike(n2[j]), "target": box(n2[j].f, wf), "card": box(cardBox(n2, j), wf),
                                               "others": landmarks(n2, wf), "pt": [Double(p2.x - wf.minX), Double(p2.y - wf.minY)], "label": n2[j].label, "how": how]
            if hypot(p2.x - p.x, p2.y - p.y) > 4 { e["moved"] = true }; shots.append(e) }
        say("\(idx) click -> \(n.role) \"\(n.label.prefix(50))\" took effect (\(how))" + (tc < -1e6 ? " (prep)" : " at t=\(String(format: "%.2f", tc))"))
        if rehearse { clickEffect[curStep] = (hostNow() - stepStart, travel + DWELL) }
        // lateness against the plan: a chain of navigation clicks in a gap compounds (travel 0.75 s + after-shot 0.7 s + page
        // load each), so the page lands seconds into the line it was meant to precede (an earlier desktop take: +3.1 s)
        if !rehearse, let st = s.t, tc - (st + travel + DWELL) > 0.5 { lateClicks.append(String(format: "LATE %@ %@ \"%@\" +%.2f s", idx, n.role, String(n.label.prefix(30)), tc - (st + travel + DWELL))) }
        if s.fast == true { return }
        // 'after' snapshot 0.7 s on (camera.py and the after-click sheet use it)
        let ta = hostNow() + 0.7; while hostNow() < ta { usleep(10_000) }
        refresh(); let na = snapshot(root); if let k = resolve(na, s) { logShot("after", na, k, p2) }
    case "ensure":     // press only when the target is not already open / selected (accordion, tab, toggle): idempotent prep
        guard let (nodes, i) = find(s) else { missing += 1; say("MISSING \(idx) \(s.role ?? "?") \"\(s.label ?? "")\""); return }
        let st = nodes[i].state
        if st.hasPrefix("1") || st.dropFirst().hasPrefix("1") || st.hasSuffix("1") { say("\(idx) ensure \"\(nodes[i].label.prefix(40))\": already on"); return }
        if !doPress { say("\(idx) ensure \"\(nodes[i].label.prefix(40))\" (would press)"); return }
        guard let how = pressVerified(root, nodes, i) else { die("ABORT: \(idx) ensure \"\(nodes[i].label)\" had no effect", 6) }
        say("\(idx) ensure \"\(nodes[i].label.prefix(40))\" pressed (\(how))")
    case "scroll":
        if !doPress { say("\(idx) scroll (skipped in a dry rehearsal)"); return }
        if s.label != nil, let (nodes, i) = find(s) { _ = bringIntoView(s, nodes, i) }
        else { smoothScroll(s.by ?? 300, at: CGPoint(x: wf.minX + wf.width * 0.6, y: wf.midY)) }
        say("\(idx) scroll \(s.by ?? 0)")
    case "key":
        if !doPress { say("\(idx) key \(s.key ?? 53) (skipped in a dry rehearsal)"); return }
        postKey(s.key ?? 53, s.note ?? "step \(idx)"); say("\(idx) key \(s.key ?? 53)")
    case "type":       // type text into the focused field (or focus the target first); unicode key events, guarded per key
        if !doPress { say("\(idx) type \"\(s.text ?? "")\" (skipped in a dry rehearsal)"); return }
        if s.label != nil { guard let (nodes, i) = find(s) else { missing += 1; say("MISSING \(idx) \(s.role ?? "?") \"\(s.label ?? "")\""); return }
            AXUIElementSetAttributeValue(nodes[i].e, kAXFocusedAttribute as CFString, kCFBooleanTrue); usleep(80_000) }
        for ch in (s.text ?? "") { guardInput("type")
            var u = Array(String(ch).utf16)
            for d in [true, false] { if let ev = CGEvent(keyboardEventSource: src, virtualKey: 0, keyDown: d) { ev.keyboardSetUnicodeString(stringLength: u.count, unicodeString: &u); ev.post(tap: .cghidEventTap) } }
            usleep(useconds_t((s.by ?? 0.07) * 1_000_000)) }
        say("\(idx) typed \"\(s.text ?? "")\"")
    case "wait": usleep(useconds_t((s.by ?? 1) * 1_000_000))
    default: say("\(idx) unknown step '\(s.do)'") } }

// redaction sampler: a background thread logs the boxes to blur every 0.25 s (they move when the page scrolls)
var redLog: [[String: Any]] = []; let redLock = NSLock(); var sampling = false
func sampleRedactions() -> [[Int]] {
    guard let reds = P.redact, !reds.isEmpty, let (_, r, f) = pickWindow() else { return [] }
    let nodes = snapshot(r); var boxes: [[Int]] = []
    for rd in reds { for i in nodes.indices where matches(nodes[i], rd.role, rd.label, rd.match ?? "prefix") {
        var b = nodes[i].f; if rd.card == true { b = cardBox(nodes, i) }
        let pad = CGFloat(rd.pad ?? 4); b = b.insetBy(dx: -pad, dy: -pad)
        if let g = rd.grow, g.count == 4 { b = CGRect(x: b.minX - g[0], y: b.minY - g[1], width: b.width + g[0] + g[2], height: b.height + g[1] + g[3]) }
        if rd.down == true { b.size.height = max(b.height, f.maxY - b.minY) }
        if b.width > 0 && b.maxY > f.minY && b.minY < f.maxY { boxes.append(box(b, f)) } } }
    return boxes }
func startSampler() { sampling = true; Thread.detachNewThread { while sampling { let t = nowT(); let b = sampleRedactions()
    redLock.lock(); redLog.append(["t": t, "boxes": b]); redLock.unlock(); usleep(330_000) } } }

// prep: no clock, input still guarded (navigate to the page, reset, warm tabs)
for (k, s) in (P.prep ?? []).enumerated() { run(s, "prep\(k)"); usleep(useconds_t((s.do == "click" ? 1.2 : 0.4) * 1_000_000)) }
if rehearse {
    t0 = hostNow()
    var durs: [Double] = []
    for (k, s) in P.steps.enumerated() { curStep = k; stepStart = hostNow(); run(s, String(format: "%2d %6.2f", k, s.t ?? 0)); durs.append(hostNow() - stepStart); usleep(useconds_t(gap * 1_000_000)) }
    // LATE, projected onto the narration clock (V3 F5/F13/F19: lateness was only visible after a take). Steps run serially:
    // each starts at max(its t, the previous step's end), and a click takes effect its measured offset after its start.
    var projEnd = -1e9; var projLate = 0
    if doPress { for (k, s) in P.steps.enumerated() { let st = max(s.t ?? 0, projEnd)
        if let (eff, lead) = clickEffect[k] { let late = st + eff - ((s.t ?? 0) + lead)
            if late > 0.5 { projLate += 1; say(String(format: "LATE %2d %6.2f %@ \"%@\" +%.2f s (projected: start this click %.1f s earlier)", k, s.t ?? 0, s.role ?? "", String((s.label ?? "").prefix(30)), late, late)) } }
        projEnd = st + durs[k] } }
    if let reds = P.redact { refresh(); let nodes = snapshot(root)
        for rd in reds { let hits = nodes.indices.filter { matches(nodes[$0], rd.role, rd.label, rd.match ?? "prefix") }
            say("redact \(rd.role) \"\(rd.label)\": \(hits.count) on this view" + (hits.isEmpty ? " (none visible now: check the views where it appears)" : "")) } }
    say("rehearsal: \(P.steps.count) steps, \(missing) missing, \(offscreen) offscreen\(doPress ? ", every click verified, \(projLate) projected LATE" : " (dry: clicks resolved, not pressed; targets inside closed sections may show MISSING; --press also projects LATE)")")
    exit(missing + offscreen > 0 ? 1 : 0)
}
// take
refresh(); lockedWindow = wf
// the real pointer starts where the drawn cursor starts (it shows hover states only; see glide)
let cs = CGPoint(x: wf.minX + (P.cursor_start?.first ?? Double(wf.width) * 0.55), y: wf.minY + (P.cursor_start?.last ?? Double(wf.height) * 0.5))
guardInput("pointer start"); CGWarpMouseCursorPosition(cs); pointer = cs
CGEvent(mouseEventSource: src, mouseType: .mouseMoved, mouseCursorPosition: cs, mouseButton: .left)?.post(tap: .cghidEventTap); usleep(400_000)
let rec = startRecorder(wf, outURL!)
t0 = hostNow() + lead; logging = true; startSampler()
say("t0 set \(lead) s after the capture started; \(P.steps.count) steps")
for (k, s) in P.steps.enumerated() {
    let at = t0 + (s.t ?? 0); while hostNow() < at { usleep(5_000) }
    guardInput("step \(k)"); run(s, String(format: "%2d %6.2f", k, s.t ?? 0)) }
let endAt = hostNow() + tail; while hostNow() < endAt { usleep(20_000); if !isFront() { say("WARN: app lost focus during the tail") ; break } }
sampling = false; usleep(300_000)
let endT = CMClockGetTime(CMClockGetHostTimeClock()); rec.stop(at: endT)
guard let first = rec.firstPTS else { die("no frames captured", 7) }
let base = outURL!.deletingPathExtension().path
let sync: [String: Any] = ["t0_in_video": t0 - first.seconds, "cursor_start": [Double(cs.x - wf.minX), Double(cs.y - wf.minY)], "frames": rec.frames, "window": box(wf, CGRect.zero), "scale": 2, "missing": missing, "offscreen": offscreen,
                           "t0_epoch": Date().timeIntervalSince1970 - (hostNow() - t0)]
func write(_ o: Any, _ p: String) { try! JSONSerialization.data(withJSONObject: o, options: [.prettyPrinted]).write(to: URL(fileURLWithPath: p)) }
write(shots, base + ".shots.json"); write(sync, base + ".sync.json"); redLock.lock(); write(redLog, base + ".redact.json"); redLock.unlock()
try? log.joined(separator: "\n").write(toFile: base + ".log", atomically: true, encoding: .utf8)
for l in lateClicks { print(l) }
print(String(format: "take done: %d frames, narration t=0 at %.3f s into the video, %d missing, %d offscreen, %d clicks > 0.5 s late", rec.frames, t0 - first.seconds, missing, offscreen, lateClicks.count))
exit(missing > 0 ? 1 : 0)
