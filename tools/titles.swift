// swift tools/titles.swift story.json output-directory width height
import AppKit
import CoreText
import ImageIO
import UniformTypeIdentifiers

struct Story: Decodable {
    let channel: String
    let episode: String
    let series: String
    let style: String?
    var usesNeon: Bool { style == "neon" }
    let captions: [Caption]
}

struct Caption: Decodable {
    let text: String
    let accent: String?
    let y: Double?
}

struct TitleError: LocalizedError {
    let message: String
    var errorDescription: String? { message }
    init(_ message: String) { self.message = message }
}

func color(_ red: CGFloat, _ green: CGFloat, _ blue: CGFloat, _ alpha: CGFloat = 1) -> CGColor {
    CGColor(srgbRed: red, green: green, blue: blue, alpha: alpha)
}

let ink = color(0.12, 0.085, 0.075)
let white = color(1, 0.995, 0.975)
let yellow = color(1, 0.84, 0.32)
let neonInk = color(0.115, 0.045, 0.20)
let aqua = color(0.45, 1, 0.93)
let neonPink = color(1, 0.15, 0.62)
let fontName = "AppleSDGothicNeo-Heavy" as CFString

struct Lettering {
    let outline: CGPath
    let accent: CGPath
    var bounds: CGRect { outline.boundingBoxOfPath }

    init(_ string: String, size: CGFloat, emphasis: String? = nil, tracking: CGFloat = 0) {
        let whole = CGMutablePath()
        let highlight = CGMutablePath()
        let text = string as NSString
        var ranges = [NSRange]()
        if let emphasis, !emphasis.isEmpty {
            var location = 0
            while location < text.length {
                let remaining = NSRange(location: location, length: text.length - location)
                let match = text.range(of: emphasis, options: [], range: remaining)
                if match.location == NSNotFound { break }
                ranges.append(match)
                location = NSMaxRange(match)
            }
        }
        let font = CTFontCreateWithName(fontName, size, nil)
        let attributes = [kCTFontAttributeName as NSAttributedString.Key: font,
                          kCTKernAttributeName as NSAttributedString.Key: tracking] as [NSAttributedString.Key: Any]
        let line = CTLineCreateWithAttributedString(NSAttributedString(string: string, attributes: attributes))
        for run in CTLineGetGlyphRuns(line) as! [CTRun] {
            let count = CTRunGetGlyphCount(run)
            var glyphs = [CGGlyph](repeating: 0, count: count)
            var positions = [CGPoint](repeating: .zero, count: count)
            var indices = [CFIndex](repeating: 0, count: count)
            let all = CFRange(location: 0, length: 0)
            CTRunGetGlyphs(run, all, &glyphs)
            CTRunGetPositions(run, all, &positions)
            CTRunGetStringIndices(run, all, &indices)
            let actualFont = (CTRunGetAttributes(run) as NSDictionary)[kCTFontAttributeName] as! CTFont
            for i in glyphs.indices {
                guard let glyph = CTFontCreatePathForGlyph(actualFont, glyphs[i], nil) else { continue }
                let position = CGAffineTransform(translationX: positions[i].x, y: positions[i].y)
                whole.addPath(glyph, transform: position)
                if ranges.contains(where: { NSLocationInRange(indices[i], $0) }) {
                    highlight.addPath(glyph, transform: position)
                }
            }
        }
        outline = whole
        accent = highlight
    }
}

func drawLetters(_ letters: Lettering, in ctx: CGContext, center: CGPoint,
                 stroke: CGFloat, shadow: CGFloat, verticalOffset: CGFloat, neon: Bool = false) {
    let bounds = letters.bounds
    guard !bounds.isNull else { return }
    ctx.saveGState()
    defer { ctx.restoreGState() }
    ctx.translateBy(x: center.x - bounds.midX, y: center.y - bounds.midY)
    ctx.setLineJoin(.round)
    ctx.setLineCap(.round)
    ctx.setStrokeColor(neon ? neonInk : ink)
    ctx.setFillColor(neon ? neonInk : ink)
    ctx.setLineWidth(stroke)
    ctx.setShadow(offset: CGSize(width: 0, height: -verticalOffset), blur: shadow,
                  color: color(0.04, 0.025, 0.015, 0.50))
    ctx.addPath(letters.outline)
    ctx.drawPath(using: .fillStroke)
    ctx.setShadow(offset: .zero, blur: 0, color: nil)
    ctx.addPath(letters.outline)
    ctx.setFillColor(white)
    ctx.fillPath()
    if neon {
        ctx.setShadow(offset: .zero, blur: stroke * 0.95, color: color(0.15, 1, 0.92, 0.37))
    }
    ctx.addPath(letters.accent)
    ctx.setFillColor(neon ? aqua : yellow)
    ctx.fillPath()
}

func wrap(_ caption: Caption, capacity: CGFloat) -> [String] {
    let explicit = caption.text.split(separator: "\n", omittingEmptySubsequences: true)
        .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }.filter { !$0.isEmpty }
    guard explicit.count == 1, let line = explicit.first,
          Lettering(line, size: 73).bounds.width > capacity else { return explicit }
    let characters = Array(line)
    guard characters.count > 3 else { return explicit }
    let middle = CGFloat(characters.count) / 2
    let spaces = characters.indices.filter { characters[$0].isWhitespace }
    let options = spaces.isEmpty ? Array(1..<characters.count) : spaces
    let emphasized = caption.accent.flatMap { $0.isEmpty ? nil : line.range(of: $0) }
    let emphasisBounds = emphasized.map { range in
        line.distance(from: line.startIndex, to: range.lowerBound)..<line.distance(from: line.startIndex, to: range.upperBound)
    }
    let valid = options.filter { cut in
        guard let r = emphasisBounds else { return true }
        return cut <= r.lowerBound || cut >= r.upperBound
    }
    let cut = (valid.isEmpty ? options : valid).min { abs(CGFloat($0) - middle) < abs(CGFloat($1) - middle) }!
    return [String(characters[..<cut]), String(characters[cut...])]
        .map { $0.trimmingCharacters(in: .whitespaces) }
}

func drawCaption(_ caption: Caption, in ctx: CGContext, h: CGFloat, neon: Bool) throws {
    let available: CGFloat = 838
    let lines = wrap(caption, capacity: available)
    guard !lines.isEmpty, lines.count <= 2 else {
        throw TitleError("Caption must contain one or two nonempty lines: \(caption.text)")
    }
    let at = caption.y ?? 0.72
    guard at.isFinite, at >= 0, at <= 1 else { throw TitleError("Caption y must be between 0 and 1") }
    let base: CGFloat = 84
    let width = lines.map { Lettering($0, size: base, tracking: -1.25).bounds.width }.max() ?? 1
    let size = min(base, base * available / max(1, width))
    let shapes = lines.map { Lettering($0, size: size, emphasis: caption.accent, tracking: -1.25 * size / base) }
    guard shapes.allSatisfy({ !$0.bounds.isNull }) else {
        throw TitleError("Caption contains no drawable letters: \(caption.text)")
    }
    let gap = size * 0.25
    let blockHeight = shapes.reduce(CGFloat(0)) { $0 + $1.bounds.height } + CGFloat(shapes.count - 1) * gap
    let padding: CGFloat = 10
    let centerY = min(h - blockHeight / 2 - padding, max(blockHeight / 2 + padding, h * (1 - at)))
    var top = centerY + blockHeight / 2
    for shape in shapes {
        drawLetters(shape, in: ctx, center: CGPoint(x: 506, y: top - shape.bounds.height / 2),
                    stroke: size * 0.092, shadow: 6, verticalOffset: 4.5, neon: neon)
        top -= shape.bounds.height + gap
    }
}

func drawBrand(_ story: Story, in ctx: CGContext, h: CGFloat) {
    // Place the entire lockup as a group. The paw is an original vector path.
    let label = story.series + "  ·  " + story.episode
    let natural = Lettering(label, size: 31, tracking: 0.28)
    let letters = natural.bounds.width > 490 ? Lettering(label, size: 31 * 490 / natural.bounds.width) : natural
    let width = letters.bounds.width + 58
    let x: CGFloat = story.usesNeon ? min(548, 947-width) : 60
    let y = h * (story.usesNeon ? 0.92 : 0.895)
    if story.usesNeon {
        ctx.saveGState()
        ctx.setFillColor(color(0.035, 0.009, 0.09, 0.53))
        ctx.addPath(CGPath(roundedRect: CGRect(x:x-12,y:y-34,width:width+31,height:68),
                           cornerWidth: 21, cornerHeight: 21, transform:nil))
        ctx.fillPath()
        ctx.restoreGState()
    }
    let box = CGRect(x: x, y: y - 23, width: 46, height: 46)
    ctx.saveGState()
    if story.usesNeon {
        ctx.translateBy(x: box.midX, y: box.midY)
        ctx.rotate(by: .pi / 16)
        let tube = CGPath(roundedRect: CGRect(x: -20, y: -20, width: 40, height: 40),
                          cornerWidth: 10, cornerHeight: 10, transform: nil)
        ctx.addPath(tube)
        ctx.setFillColor(color(0.12, 0.02, 0.14, 0.66))
        ctx.fillPath()
        ctx.setStrokeColor(neonPink)
        ctx.setLineWidth(4.4)
        ctx.setShadow(offset: .zero, blur: 7.5, color: neonPink)
        ctx.addPath(tube)
        ctx.strokePath()
        ctx.setShadow(offset: .zero, blur: 0, color: nil)
        ctx.setStrokeColor(color(1, 0.72, 0.87))
        ctx.setLineWidth(1.35)
        ctx.addPath(tube)
        ctx.strokePath()
    } else {
        ctx.setShadow(offset: CGSize(width: 0, height: -2), blur: 5, color: color(0.08, 0.04, 0.03, 0.35))
        ctx.setFillColor(color(0.83, 0.18, 0.13))
        ctx.addPath(CGPath(roundedRect: box, cornerWidth: 14, cornerHeight: 14, transform: nil))
        ctx.fillPath()
    }
    ctx.restoreGState()
    ctx.saveGState()
    ctx.translateBy(x: box.midX, y: box.midY)
    ctx.setFillColor(white)
    for (dx, dy, tilt) in [(-10.0, 3.0, 0.45), (-4.1, 9.0, 0.12), (4.1, 9.0, -0.12), (10.0, 3.0, -0.45)] {
        ctx.saveGState()
        ctx.translateBy(x: dx, y: dy)
        ctx.rotate(by: tilt)
        ctx.fillEllipse(in: CGRect(x: -2.75, y: -4.0, width: 5.5, height: 8))
        ctx.restoreGState()
    }
    ctx.move(to: CGPoint(x: -9, y: -6))
    ctx.addCurve(to: CGPoint(x: 0, y: 3), control1: CGPoint(x: -9, y: -2), control2: CGPoint(x: -3, y: 3))
    ctx.addCurve(to: CGPoint(x: 9, y: -6), control1: CGPoint(x: 3, y: 3), control2: CGPoint(x: 9, y: -2))
    ctx.addCurve(to: CGPoint(x: 0, y: -9), control1: CGPoint(x: 9, y: -12), control2: CGPoint(x: 3, y: -10))
    ctx.addCurve(to: CGPoint(x: -9, y: -6), control1: CGPoint(x: -3, y: -10), control2: CGPoint(x: -9, y: -12))
    ctx.fillPath()
    ctx.restoreGState()
    drawLetters(letters, in: ctx, center: CGPoint(x: box.maxX + 12 + letters.bounds.width / 2, y: y),
                stroke: 2, shadow: 4, verticalOffset: 2, neon: story.usesNeon)
}

func run() throws {
    let args = CommandLine.arguments
    guard args.count == 5, let w = Int(args[3]), let h = Int(args[4]), w > 0, h > 0 else {
        throw TitleError("Usage: swift tools/titles.swift story.json output-directory width height")
    }
    let story = try JSONDecoder().decode(Story.self, from: Data(contentsOf: URL(fileURLWithPath: args[1])))
    let directory = URL(fileURLWithPath: args[2], isDirectory: true)
    try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
    let cs = CGColorSpace(name: CGColorSpace.sRGB)!
    let scale = CGFloat(w) / 1080
    let designHeight = CGFloat(h) / scale
    func save(_ name: String, _ draw: (CGContext) throws -> Void) throws {
        guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                                  space: cs, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else {
            throw TitleError("Cannot allocate \(w) × \(h) image")
        }
        ctx.clear(CGRect(x: 0, y: 0, width: w, height: h))
        ctx.scaleBy(x: scale, y: scale)
        try draw(ctx)
        guard let image = ctx.makeImage(), let bytes = CFDataCreateMutable(nil, 0),
              let writer = CGImageDestinationCreateWithData(bytes, UTType.png.identifier as CFString, 1, nil) else {
            throw TitleError("Cannot encode \(name)")
        }
        let props = [kCGImagePropertyPNGDictionary: [kCGImagePropertyPNGAuthor: story.channel]] as CFDictionary
        CGImageDestinationAddImage(writer, image, props)
        guard CGImageDestinationFinalize(writer) else { throw TitleError("Failed to encode \(name)") }
        try (bytes as Data).write(to: directory.appendingPathComponent(name), options: .atomic)
    }
    for (index, caption) in story.captions.enumerated() {
        try save(String(format: "%03d.png", index)) { ctx in try drawCaption(caption, in: ctx, h: designHeight, neon: story.usesNeon) }
    }
    try save("brand.png") { ctx in drawBrand(story, in: ctx, h: designHeight) }
}

do {
    try run()
} catch {
    FileHandle.standardError.write(Data(("titles: \(error.localizedDescription)\n").utf8))
    exit(1)
}
