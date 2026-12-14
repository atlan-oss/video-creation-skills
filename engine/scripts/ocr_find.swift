// Find text on a frame with macOS Vision OCR (no installs): prints JSON boxes in image pixels (top-left origin).
// usage: swift ocr_find.swift <image.png> "<first line contains>" ["<last line contains>"]
//        ocr_find <image.png> --all      every recognised line (rejoined rows): {"size": [w, h], "lines": [{"text", "box"}]}
//                                        (review.py measures on-screen text height with it: the Legibility numbers)
// One query: the box of the first recognised line containing it ("matches" lists every hit, top to bottom). Two queries: the union of every line from the first
// match down to the first later line containing the second (a multi-line block such as a reply paragraph); no later line
// containing the second is an error ("last not found"), never a box to the bottom of the frame.
// Used by assemble_live.py "spotlights" to place a highlight on exactly the text the narration is talking about.
import Foundation
import Vision
import AppKit

let args = CommandLine.arguments
guard args.count >= 3 || (args.count == 3 && args[2] == "--all"), let img = NSImage(contentsOfFile: args[1]), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    print("{\"error\": \"usage: ocr_find.swift <image> <first> [last]\"}"); exit(1) }
let W = Double(cg.width), H = Double(cg.height)
let req = VNRecognizeTextRequest(); req.recognitionLevel = .accurate; req.usesLanguageCorrection = false
try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
let frags: [(String, CGRect)] = (req.results ?? []).compactMap { o in
    guard let s = o.topCandidates(1).first?.string else { return nil }
    let b = o.boundingBox
    return (s, CGRect(x: b.minX * W, y: (1 - b.maxY) * H, width: b.width * W, height: b.height * H)) }
// lines top to bottom, then left to right
let sortedFrags = frags.sorted { (p: (String, CGRect), q: (String, CGRect)) -> Bool in
    abs(p.1.minY - q.1.minY) > 4 ? p.1.minY < q.1.minY : p.1.minX < q.1.minX }
// Vision splits one visual row into fragments ("It follows the house-style" + "guide:"): rejoin each row
func last_h(_ a: CGRect?, _ b: CGRect) -> CGFloat { a?.height ?? b.height }
var lines: [(String, CGRect)] = []
for l in sortedFrags {
    // only rejoin fragments that sit next to each other: a sidebar label on the same row as a code line is a different
    // column, and merging them made a spotlight start in the sidebar (A1 "The exact formula", 2026-10-18)
    let h = min(last_h(lines.last?.1, l.1), l.1.height)
    if let last = lines.last, abs(last.1.midY - l.1.midY) < min(last.1.height, l.1.height) / 2,
       l.1.minX - last.1.maxX < 2.5 * h {
        lines[lines.count - 1] = (last.0 + " " + l.0, last.1.union(l.1))
    } else { lines.append(l) } }
if args[2] == "--all" {
    let all: [[String: Any]] = lines.map { ["text": $0.0, "box": [Int($0.1.minX), Int($0.1.minY), Int($0.1.width), Int($0.1.height)]] }
    print(String(data: try JSONSerialization.data(withJSONObject: ["size": [Int(W), Int(H)], "lines": all]), encoding: .utf8)!); exit(0) }
func norm(_ s: String) -> String { String(s.lowercased().unicodeScalars.filter { CharacterSet.alphanumerics.contains($0) }.map(Character.init)) }
let q1 = norm(args[2]), q2 = args.count > 3 ? norm(args[3]) : nil
// every match (top to bottom): assemble_live picks the one nearest the cursor or a "near" hint (V1: the table name also
// appeared inside the formula above it, and the first match put the spotlight on the formula)
// A second query that never matches below the first is an error, not "every line to the bottom of the screen" (a menu
// spotlight once landed "off-aligned": the take said "70 times", the find said "51 times")
func block(_ i: Int) -> (CGRect, [String])? {
    var r = lines[i].1; var text = [lines[i].0]
    if let q2 = q2, !norm(lines[i].0).contains(q2) {
        var found = false
        // a block = the lines in the FIRST match's column: rows between the two matches also hold other columns (a nav
        // rail, a sidebar) and unioning them stretched the box to the window edge (V4 "In plain words", 2026-10-19)
        let col = lines[i].1
        for j in (i + 1)..<lines.count {
            let b = lines[j].1
            let inCol = b.maxX > col.minX - 2 * col.height && b.minX < col.maxX + 2 * col.height
            if inCol { r = r.union(b); text.append(lines[j].0) }
            if inCol && norm(lines[j].0).contains(q2) { found = true; break } }
        if !found { return nil } }
    return (r, text) }
let first = lines.indices.filter { norm(lines[$0].0).contains(q1) }
guard !first.isEmpty else { print("{\"error\": \"not found\", \"query\": \"\(args[2])\"}"); exit(2) }
let hits = first.filter { block($0) != nil }
guard let i = hits.first else { print("{\"error\": \"last not found\", \"query\": \"\(args[3])\"}"); exit(2) }
func js(_ b: (CGRect, [String])) -> [String: Any] { ["box": [Int(b.0.minX), Int(b.0.minY), Int(b.0.width), Int(b.0.height)], "lines": b.1.count, "text": b.1.joined(separator: " ").prefix(160).description] }
var out = js(block(i)!); out["size"] = [Int(W), Int(H)]; out["matches"] = hits.map { js(block($0)!) }
print(String(data: try JSONSerialization.data(withJSONObject: out), encoding: .utf8)!)
