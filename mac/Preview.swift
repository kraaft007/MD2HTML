import AppKit
import PDFKit
import WebKit

// Keep a single immutable copy of the bytes shared by PDFView, Save and Print.
struct Preview {
    let bytes: Data
    let document: PDFDocument
    let name: String
    let fileVersion: Int
    let saveDirectory: URL?

    init(raw: Data, request: [String: Any]) throws {
        guard let source = PDFDocument(data: raw), source.pageCount > 0,
              let labels = request["labels"] as? [String: Any],
              let name = request["name"] as? String,
              let fileVersion = request["fileVersion"] as? Int else { throw CocoaError(.fileReadCorruptFile) }
        let output = try Self.addLabels(to: source, labels: labels) ?? raw
        guard let pdf = PDFDocument(data: output), pdf.pageCount == source.pageCount else {
            throw CocoaError(.fileReadCorruptFile)
        }
        self.bytes = output
        self.document = pdf
        self.name = (name as NSString).deletingPathExtension + ".pdf"
        self.fileVersion = fileVersion
        // Carry the original absolute path with the rendered revision, independent
        // of the abbreviated label printed on page one.
        if let path = request["sourcePath"] as? String, path.hasPrefix("/") {
            self.saveDirectory = URL(fileURLWithPath: path).deletingLastPathComponent()
        } else {
            self.saveDirectory = nil
        }
    }

    // Draw labels in the already reserved @page margins, preserving vector text.
    private static func addLabels(to source: PDFDocument, labels: [String: Any]) throws -> Data? {
        let filename = labels["filename"] as? String ?? ""
        let date = labels["date"] as? String ?? ""
        let numbered = labels["numbered"] as? Bool == true
        let logo = labels["logo"] as? String ?? ""
        if filename.isEmpty && date.isEmpty && !numbered && logo.isEmpty { return nil }
        var image: NSImage?
        if !logo.isEmpty {
            guard let encoded = logo.split(separator: ",").last,
                  let data = Data(base64Encoded: String(encoded)), let loaded = NSImage(data: data),
                  loaded.size.height > 0, loaded.size.width > 0 else { throw CocoaError(.fileReadCorruptFile) }
            image = loaded
        }
        func margin(_ key: String) -> CGFloat { CGFloat(labels[key] as? Double ?? 0) * 72 }
        let bytes = NSMutableData()
        guard let consumer = CGDataConsumer(data: bytes),
              let context = CGContext(consumer: consumer, mediaBox: nil, nil) else { throw CocoaError(.fileWriteUnknown) }
        let style: [NSAttributedString.Key: Any] = [.font: NSFont.systemFont(ofSize: 9), .foregroundColor: NSColor.darkGray]
        for i in 0..<source.pageCount {
            guard let page = source.page(at: i)?.pageRef else { throw CocoaError(.fileReadCorruptFile) }
            var box = page.getBoxRect(.mediaBox)
            context.beginPage(mediaBox: &box)
            context.drawPDFPage(page)
            NSGraphicsContext.saveGraphicsState()
            NSGraphicsContext.current = NSGraphicsContext(cgContext: context, flipped: false)
            let top = box.height - margin("top") / 2, bottom = margin("bottom") / 2
            let left = margin("left"), right = box.width - margin("right")
            func label(_ text: String, at y: CGFloat, trailing: Bool) {
                let size = (text as NSString).size(withAttributes: style)
                let x = trailing ? right - size.width : left
                (text as NSString).draw(at: NSPoint(x: x, y: y - size.height/2), withAttributes: style)
            }
            if let image = image {
                let height = min(14, margin("top"), (right-left)/3 * image.size.height/image.size.width)
                image.draw(in: NSRect(x: left, y: top - height/2, width: height * image.size.width/image.size.height, height: height))
            }
            label(filename, at: top, trailing: true)
            label(date, at: bottom, trailing: false)
            if numbered { label("Page \(i+1) of \(source.pageCount)", at: bottom, trailing: true) }
            NSGraphicsContext.restoreGraphicsState()
            context.endPage()
        }
        context.closePDF()
        return bytes as Data
    }
}

// Serialize print operations. A superseded job can finish but can never replace
// the preview or enable Save after settings or the source have changed.
final class Renderer: NSObject {
    private(set) var version = 0
    private var active: [String: Any]?
    private var pending: [String: Any]?
    private var target: URL?
    let web: WKWebView
    var completed: ((Result<Preview, Error>) -> Void)?

    init(_ web: WKWebView) { self.web = web }

    func invalidate(_ version: Int) {
        self.version = version
        pending = nil
    }

    func render(_ request: [String: Any]) {
        guard request["version"] as? Int == version, let window = web.window else { return }
        if active != nil { pending = request; return }
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        do {
            try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: false,
                                                    attributes: [.posixPermissions: 0o700])
        } catch { completed?(.failure(error)); return }
        let url = directory.appendingPathComponent("proof.pdf")
        active = request
        target = url
        let info = NSPrintInfo.shared.copy() as! NSPrintInfo
        info.paperSize = NSSize(width: 612, height: 792)
        info.orientation = .portrait
        info.scalingFactor = 1
        info.topMargin = 0
        info.bottomMargin = 0
        info.leftMargin = 0
        info.rightMargin = 0
        info.horizontalPagination = .fit
        info.verticalPagination = .automatic
        info.jobDisposition = .save
        info.dictionary()[NSPrintInfo.AttributeKey.jobSavingURL] = url
        info.dictionary()[NSPrintInfo.AttributeKey.headerAndFooter] = false
        let op = web.printOperation(with: info)
        op.showsPrintPanel = false
        op.showsProgressPanel = false
        op.view?.frame = web.bounds
        op.runModal(for: window, delegate: self, didRun: #selector(finished), contextInfo: nil)
    }

    @objc private func finished(_ op: NSPrintOperation, success: Bool, context: UnsafeMutableRawPointer?) {
        // AppKit can finish a background print job on its own worker thread.
        DispatchQueue.main.async { self.deliver(success) }
    }

    private func deliver(_ success: Bool) {
        guard let url = target, let request = active else { return }
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
        active = nil
        target = nil
        if request["version"] as? Int == version {
            completed?(Result {
                guard success else { throw CocoaError(.fileWriteUnknown) }
                return try Preview(raw: Data(contentsOf: url), request: request)
            })
        }
        if let next = pending {
            pending = nil
            render(next)
        }
    }
}
