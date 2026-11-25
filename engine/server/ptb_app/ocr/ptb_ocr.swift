// ptb_ocr: reads the WORDS in a picture or in the pages of a PDF with Apple's Vision framework.
//
// It runs on this Mac only. No network, nothing is written to disk, nothing is logged, and no word of the file is ever printed except in the JSON on standard output.
// PTB compiles this file once (swiftc, see server/ptb_app/ocr.py) and runs it once per file.
//
//   ptb_ocr --check                       what this Mac can do: {"t":"check","ok":true,"revision":3,"languages":[...]}
//   ptb_ocr --stdin [options]             the file is read from standard input (what PTB does: the picture never touches the disk)
//   ptb_ocr FILE [options]                the file is read from a path (for trying it by hand)
//   options:  --max-pages N   (default 60)  a file with more pages is refused before anything is read
//             --dpi N         (default 220) how large a PDF page is drawn before it is read
//             --max-side N    (default 20000) the longest side of a picture or page; a larger one (or one of more than 80 million pixels) is scaled down
//             --lang-mode both|auto|list|first   how the languages are chosen (default both; see recogniseOptions)
//
// Output: one JSON document per line on standard output (and nothing else):
//   {"t":"start","pages":N}
//   {"t":"page","page":1,"width":1170,"height":2532,"lines":[{"text":"...","confidence":0.5,"x":0.1,"y":0.2,"w":0.3,"h":0.02}, ...]}      x, y, w, h are fractions of the page, origin at the top left
//   {"t":"done"}
//   {"t":"error","error":"<code>"}       codes: bad_input, no_pages, pdf_locked, too_many_pages (with "pages"), vision_failed, no_vision
// Exit code 0 when done, 2 after an error.

import Foundation
import Vision
import PDFKit
import AppKit
import ImageIO
import CoreGraphics

// ---- output -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

func emit(_ obj: [String: Any]) {
    guard JSONSerialization.isValidJSONObject(obj),
          let data = try? JSONSerialization.data(withJSONObject: obj, options: [.withoutEscapingSlashes]) else { return }
    var line = data; line.append(0x0A)
    FileHandle.standardOutput.write(line)
}

func fail(_ code: String, _ extra: [String: Any] = [:]) -> Never {
    var o: [String: Any] = ["t": "error", "error": code]
    for (k, v) in extra { o[k] = v }
    emit(o)
    exit(2)
}

func round5(_ v: Double) -> Double { return (v * 100000).rounded() / 100000 }

// ---- arguments ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

var useStdin = false
var inputPath: String? = nil
var maxPages = 60
var dpi = 220.0
var maxSide = 20000
let maxPixels = 80_000_000.0
var langMode = "both"
var checkOnly = false

var argv = Array(CommandLine.arguments.dropFirst())
var ai = 0
while ai < argv.count {
    let a = argv[ai]
    func next() -> String { ai += 1; return ai < argv.count ? argv[ai] : "" }
    switch a {
    case "--check": checkOnly = true
    case "--stdin": useStdin = true
    case "--max-pages": maxPages = Int(next()) ?? 60
    case "--dpi": dpi = Double(next()) ?? 220.0
    case "--max-side": maxSide = Int(next()) ?? 6500
    case "--lang-mode": langMode = next()
    default: if !a.hasPrefix("--") { inputPath = a }
    }
    ai += 1
}

// ---- Vision -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

// The languages PTB asks for, most likely first. Only those this Mac supports are used.
let wantedLanguages = ["en-US", "pl-PL", "es-ES", "fr-FR", "de-DE", "ru-RU", "uk-UA", "pt-BR", "it-IT"]

func makeRequest() -> VNRecognizeTextRequest {
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = true
    if #available(macOS 13.0, *) { req.revision = VNRecognizeTextRequestRevision3 }
    let supported = (try? req.supportedRecognitionLanguages()) ?? []
    let chosen = wantedLanguages.filter { supported.contains($0) }
    // langMode: "both" = the languages are listed and Vision may also detect the language; "auto" = only detection; "list" = only the list, no detection; "first" = English only.
    switch langMode {
    case "auto":
        if #available(macOS 13.0, *) { req.automaticallyDetectsLanguage = true }
    case "list":
        if !chosen.isEmpty { req.recognitionLanguages = chosen }
        if #available(macOS 13.0, *) { req.automaticallyDetectsLanguage = false }
    case "first":
        req.recognitionLanguages = ["en-US"]
        if #available(macOS 13.0, *) { req.automaticallyDetectsLanguage = false }
    default:
        if !chosen.isEmpty { req.recognitionLanguages = chosen }
        if #available(macOS 13.0, *) { req.automaticallyDetectsLanguage = true }
    }
    return req
}

if checkOnly {
    let req = VNRecognizeTextRequest()
    if #available(macOS 13.0, *) { req.revision = VNRecognizeTextRequestRevision3 }
    guard let langs = try? req.supportedRecognitionLanguages() else { emit(["t": "check", "ok": false, "error": "no_vision"]); exit(2) }
    emit(["t": "check", "ok": true, "revision": req.revision, "languages": langs, "wanted": wantedLanguages.filter { langs.contains($0) }])
    exit(0)
}

/// Recognise one upright bitmap. Returns lines in fractions of the bitmap, origin at the top left.
func recogniseOne(_ cg: CGImage, orientation: CGImagePropertyOrientation) -> [[String: Any]]? {
    if cg.width < 3 || cg.height < 3 { return [] }                  // Vision stops (it throws) on a bitmap with a side of fewer than 3 pixels: such a picture, or such a slice of a tall one, has no words
    let req = makeRequest()
    let handler = VNImageRequestHandler(cgImage: cg, orientation: orientation, options: [:])
    do { try handler.perform([req]) } catch { return nil }
    var out: [[String: Any]] = []
    for obs in (req.results ?? []) {
        guard let cand = obs.topCandidates(1).first else { continue }
        let text = cand.string.trimmingCharacters(in: .whitespacesAndNewlines)
        if text.isEmpty { continue }
        let b = obs.boundingBox                     // fractions, origin at the bottom left
        out.append(["text": text, "confidence": round5(Double(cand.confidence)),
                    "x": round5(Double(b.minX)), "y": round5(1.0 - Double(b.maxY)), "w": round5(Double(b.width)), "h": round5(Double(b.height))])
    }
    // reading order: top to bottom, then left to right
    out.sort { (a, b) -> Bool in
        let ay = a["y"] as! Double, by = b["y"] as! Double
        if abs(ay - by) > 0.004 { return ay < by }
        return (a["x"] as! Double) < (b["x"] as! Double)
    }
    return out
}

/// A tall picture is read in overlapping slices so the text keeps its size. Each line is kept from the slice that owns its middle.
/// Vision drops or garbles lines of small text on a tall picture that is mostly empty (measured on 750 x 3000 and 1080 x 4000 pictures: whole lines of a short chat at the top were missing), while the same
/// picture read in slices is complete. A phone is at most about 2.4 times as tall as it is wide (1170 x 2532, 1080 x 2400), so only what is taller than 2.5 times its width is cut.
func recogniseTall(_ cg: CGImage, orientation: CGImagePropertyOrientation) -> [[String: Any]]? {
    let W = cg.width, H = cg.height
    let tileH = Int(Double(W) * 2.2), overlap = Int(Double(W) * 0.25)
    if Double(H) <= 2.5 * Double(W) || orientation != .up { return recogniseOne(cg, orientation: orientation) }       // a picture that has to be turned is read whole, so that it is turned
    var out: [[String: Any]] = []
    var y0 = 0
    let step = tileH - overlap
    while y0 < H {
        let h = min(tileH, H - y0)
        let last = y0 + h >= H
        guard let tile = cg.cropping(to: CGRect(x: 0, y: y0, width: W, height: h)) else { return nil }
        guard let lines = recogniseOne(tile, orientation: .up) else { return nil }
        let ownStart = y0 == 0 ? 0.0 : Double(y0 + overlap / 2)
        let ownEnd = last ? Double(H) : Double(y0 + h - overlap / 2)
        for var l in lines {
            let ty = l["y"] as! Double, th = l["h"] as! Double
            let top = Double(y0) + ty * Double(h), height = th * Double(h)
            let mid = top + height / 2
            if mid < ownStart || mid >= ownEnd { continue }
            l["y"] = round5(top / Double(H)); l["h"] = round5(height / Double(H))
            out.append(l)
        }
        if last { break }
        y0 += step
    }
    return out
}

// ---- pictures and PDFs --------------------------------------------------------------------------------------------------------------------------------------------------------------------

func isPDF(_ d: Data) -> Bool {
    var i = 0
    let skip: Set<UInt8> = [0xEF, 0xBB, 0xBF, 0x00, 0x20, 0x09, 0x0D, 0x0A, 0x0C]
    while i < min(d.count, 1024), skip.contains(d[i]) { i += 1 }
    let sig = Array("%PDF-".utf8)
    if d.count < i + sig.count { return false }
    return Array(d[i..<(i + sig.count)]) == sig
}

func swapped(_ o: CGImagePropertyOrientation) -> Bool {
    switch o { case .left, .leftMirrored, .right, .rightMirrored: return true; default: return false }
}

func readPicture(_ data: Data) {
    let opts: [CFString: Any] = [kCGImageSourceShouldCache: false]
    guard let src = CGImageSourceCreateWithData(data as CFData, opts as CFDictionary) else { fail("bad_input") }
    let type = (CGImageSourceGetType(src) as String?) ?? ""
    var frames = CGImageSourceGetCount(src)
    if frames < 1 { fail("bad_input") }
    if !type.lowercased().contains("tiff") { frames = 1 }               // a TIFF can hold many pages; an animated GIF or WebP is read as its first picture only
    if frames > maxPages { fail("too_many_pages", ["pages": frames]) }
    emit(["t": "start", "pages": frames])
    for i in 0..<frames {
        let props = (CGImageSourceCopyPropertiesAtIndex(src, i, nil) as? [CFString: Any]) ?? [:]
        let ow = (props[kCGImagePropertyPixelWidth] as? Int) ?? 0, oh = (props[kCGImagePropertyPixelHeight] as? Int) ?? 0
        let rawOrient = (props[kCGImagePropertyOrientation] as? UInt32) ?? 1
        var orientation = CGImagePropertyOrientation(rawValue: rawOrient) ?? .up
        var cg: CGImage?
        let pixels = Double(ow) * Double(oh)
        if max(ow, oh) > maxSide || pixels > maxPixels {                  // too big: scaled down while it is decoded (and turned upright, so the orientation is not applied twice)
            let f = min(Double(maxSide) / Double(max(ow, oh)), (maxPixels / max(pixels, 1.0)).squareRoot(), 1.0)
            let t: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceCreateThumbnailWithTransform: true, kCGImageSourceThumbnailMaxPixelSize: max(64, Int(Double(max(ow, oh)) * f)), kCGImageSourceShouldCache: false]
            cg = CGImageSourceCreateThumbnailAtIndex(src, i, t as CFDictionary)
            orientation = .up
        } else {
            cg = CGImageSourceCreateImageAtIndex(src, i, opts as CFDictionary)
        }
        guard let image = cg else { fail("bad_input") }
        guard let lines = recogniseTall(image, orientation: orientation) else { fail("vision_failed") }
        let w = swapped(orientation) ? image.height : image.width, h = swapped(orientation) ? image.width : image.height
        emit(["t": "page", "page": i + 1, "width": w, "height": h, "lines": lines])
    }
    emit(["t": "done"])
}

func renderPage(_ page: PDFPage) -> CGImage? {
    let box = page.bounds(for: .cropBox)                                 // not turned by the page rotation; the thumbnail is
    let rot = ((page.rotation % 360) + 360) % 360
    let turned = rot == 90 || rot == 270
    var pw = (turned ? box.height : box.width) * CGFloat(dpi / 72.0)
    var ph = (turned ? box.width : box.height) * CGFloat(dpi / 72.0)
    if pw < 1 || ph < 1 { return nil }
    let big = max(pw, ph)
    if big > CGFloat(maxSide) { let f = CGFloat(maxSide) / big; pw *= f; ph *= f }
    if Double(pw * ph) > maxPixels { let f = CGFloat((maxPixels / Double(pw * ph)).squareRoot()); pw *= f; ph *= f }          // a page of a huge size is drawn smaller, not into a bitmap that fills the memory
    let img = page.thumbnail(of: NSSize(width: pw.rounded(), height: ph.rounded()), for: .cropBox)
    var rect = CGRect(origin: .zero, size: img.size)
    guard let drawn = img.cgImage(forProposedRect: &rect, context: nil, hints: nil) else { return nil }
    // the thumbnail can have a transparent background: put it on white
    let cs = CGColorSpaceCreateDeviceRGB()
    guard let ctx = CGContext(data: nil, width: drawn.width, height: drawn.height, bitsPerComponent: 8, bytesPerRow: 0, space: cs, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return drawn }
    ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: drawn.width, height: drawn.height))
    ctx.draw(drawn, in: CGRect(x: 0, y: 0, width: drawn.width, height: drawn.height))
    return ctx.makeImage() ?? drawn
}

func readPDF(_ data: Data) {
    guard let doc = PDFDocument(data: data) else { fail("bad_input") }
    if doc.isLocked && !doc.unlock(withPassword: "") { fail("pdf_locked") }
    let n = doc.pageCount
    if n < 1 { fail("no_pages") }
    if n > maxPages { fail("too_many_pages", ["pages": n]) }
    emit(["t": "start", "pages": n])
    for i in 0..<n {
        guard let page = doc.page(at: i), let image = renderPage(page) else { fail("bad_input") }
        guard let lines = recogniseTall(image, orientation: .up) else { fail("vision_failed") }
        emit(["t": "page", "page": i + 1, "width": image.width, "height": image.height, "lines": lines])
    }
    emit(["t": "done"])
}

// ---- main ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

var input: Data
if useStdin { input = FileHandle.standardInput.readDataToEndOfFile() }
else if let p = inputPath, let d = FileManager.default.contents(atPath: p) { input = d }
else { fail("bad_input") }
if input.isEmpty { fail("bad_input") }

autoreleasepool {
    if isPDF(input) { readPDF(input) } else { readPicture(input) }
}
exit(0)
