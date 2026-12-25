import AppKit
import PDFKit
import WebKit

private func droppedFile(_ sender: NSDraggingInfo) -> URL? {
    guard let path = sender.draggingPasteboard.string(forType: .fileURL),
          let url = URL(string: path), url.isFileURL else { return nil }
    return url
}

// A DOM drop gives the formatter only a basename. Capture the local file URL
// on the initial drop zone just as we do on the PDF once a file is open.
final class EditorView: WKWebView {
    var openFile: ((URL) -> Void)?
    override func performDragOperation(_ sender: NSDraggingInfo) -> Bool {
        let point = convert(sender.draggingLocation, from: nil)
        if point.x >= 320, let file = droppedFile(sender), let openFile = openFile {
            openFile(file)
            return true
        }
        return super.performDragOperation(sender)
    }
}

final class PaperView: PDFView {
    var openFile: ((URL) -> Void)?
    override func draggingEntered(_ sender: NSDraggingInfo) -> NSDragOperation {
        droppedFile(sender) == nil ? [] : .copy
    }
    override func performDragOperation(_ sender: NSDraggingInfo) -> Bool {
        guard let url = droppedFile(sender) else { return false }
        openFile?(url)
        return true
    }
}

final class Formatter: NSObject, WKUIDelegate, WKNavigationDelegate, WKScriptMessageHandler, NSWindowDelegate {
    let window: NSWindow
    let web: EditorView
    let pdf = PaperView()
    let status = NSTextField(labelWithString: "")
    let toolbar = NSStackView()
    private let renderer: Renderer
    private var preview: Preview?
    private var initial: URL?
    private var editorReady = false
    var onClose: (() -> Void)?
    let template: URL

    init(template: URL, file: URL?) {
        self.template = template
        initial = file
        let config = WKWebViewConfiguration()
        config.preferences.shouldPrintBackgrounds = true
        let frame = NSRect(x: 0, y: 0, width: 1180, height: 850)
        web = EditorView(frame: frame, configuration: config)
        renderer = Renderer(web)
        window = NSWindow(contentRect: frame, styleMask: [.titled,.closable,.resizable,.miniaturizable],
                          backing: .buffered, defer: false)
        super.init()
        window.isReleasedWhenClosed = false
        window.delegate = self
        window.title = "MD2Print"
        window.minSize = NSSize(width: 940, height: 500)
        window.center()
        let root = window.contentView!
        root.addSubview(web)
        web.openFile = { [weak self] in self?.load($0) }
        web.autoresizingMask = [.width,.height]
        web.uiDelegate = self
        web.navigationDelegate = self
        web.configuration.userContentController.add(self, name: "md2print")

        status.font = .monospacedDigitSystemFont(ofSize: 13, weight: .medium)
        toolbar.addArrangedSubview(status)
        toolbar.addArrangedSubview(NSView())
        for (title, action) in [("Previous", #selector(previous)), ("Next", #selector(next)),
                                ("−", #selector(smaller)), ("Fit Page", #selector(fit)), ("Width", #selector(width)), ("+", #selector(larger))] {
            let button = NSButton(title: title, target: self, action: action)
            button.bezelStyle = .rounded
            toolbar.addArrangedSubview(button)
        }
        toolbar.orientation = .horizontal
        toolbar.distribution = .fill
        toolbar.spacing = 6
        toolbar.edgeInsets = NSEdgeInsets(top: 5, left: 16, bottom: 5, right: 16)
        toolbar.wantsLayer = true
        toolbar.layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor
        pdf.displayMode = .singlePageContinuous
        pdf.displaysPageBreaks = true
        pdf.pageBreakMargins = NSEdgeInsets(top: 10, left: 14, bottom: 10, right: 14)
        pdf.autoScales = false
        pdf.registerForDraggedTypes([.fileURL])
        pdf.openFile = { [weak self] in self?.load($0) }
        for v in [pdf as NSView, toolbar] {
            v.isHidden = true
            root.addSubview(v)
            v.translatesAutoresizingMaskIntoConstraints = false
            v.leadingAnchor.constraint(equalTo: root.leadingAnchor, constant: 320).isActive = true
            v.trailingAnchor.constraint(equalTo: root.trailingAnchor).isActive = true
        }
        NSLayoutConstraint.activate([
            toolbar.topAnchor.constraint(equalTo: root.topAnchor),
            toolbar.heightAnchor.constraint(equalToConstant: 44),
            pdf.topAnchor.constraint(equalTo: toolbar.bottomAnchor),
            pdf.bottomAnchor.constraint(equalTo: root.bottomAnchor)
        ])
        NotificationCenter.default.addObserver(self, selector: #selector(pageChanged),
            name: .PDFViewPageChanged, object: pdf)
        renderer.completed = { [weak self] result in self?.show(result) }
        web.loadFileURL(template, allowingReadAccessTo: template)
    }

    func windowWillClose(_ notification: Notification) {
        web.configuration.userContentController.removeScriptMessageHandler(forName: "md2print")
        onClose?()
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        decisionHandler(action.request.url == template && action.targetFrame?.isMainFrame == true ? .allow : .cancel)
    }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        editorReady = true
        if let file = initial { initial = nil; load(file) }
    }

    func chooseFile() {
        let panel = NSOpenPanel()
        panel.beginSheetModal(for: window) { response in
            if response == .OK, let file = panel.url { self.load(file) }
        }
    }

    func load(_ file: URL) {
        if !editorReady { initial = file; return }
        do {
            guard file.isFileURL, ["html","htm","txt","markdown","md"].contains(file.pathExtension.lowercased()) else {
                throw CocoaError(.fileReadUnsupportedScheme)
            }
            let text = try String(contentsOf: file, encoding: .utf8)
            web.callAsyncJavaScript("fileRequest++; displayFile(name, path, text)",
                arguments: ["name":file.lastPathComponent,"path":file.path,"text":text],
                in: nil, in: .page) { [weak self] result in
                if case let .failure(error) = result { self?.alert(error.localizedDescription) }
            }
        } catch { alert(error.localizedDescription) }
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, message.webView === web, web.url == template,
              let body = message.body as? [String: Any] else { return }
        switch body["action"] as? String {
        case "changed":
            guard let version = body["version"] as? Int else { return }
            renderer.invalidate(version)
            preview = nil
            toolbar.isHidden = false
            pdf.isHidden = false
            pdf.alphaValue = 0.45
            status.stringValue = "Updating pages…"
        case "render": renderer.render(body)
        case "appearance":
            window.appearance = NSAppearance(named: body["dark"] as? Bool == true ? .darkAqua : .aqua)
            window.effectiveAppearance.performAsCurrentDrawingAppearance {
                toolbar.layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor
            }
        case "open": chooseFile()
        case "save": save()
        case "print": printPDF()
        case "themes":
            if let json = body["json"] as? String { saveData(Data(json.utf8), name:"md2print-themes.json") }
        default: break
        }
    }

    private var shownFile = 0
    private func show(_ result: Result<Preview, Error>) {
        switch result {
        case .failure(let error):
            status.stringValue = "Preview failed"
            pdf.document = nil
            alert("Could not prepare the PDF. Change a setting to retry.\n" + error.localizedDescription)
        case .success(let value):
            let same = shownFile == value.fileVersion
            let index = same ? (pdf.currentPage?.pageRef?.pageNumber ?? 1) - 1 : 0
            shownFile = value.fileVersion
            pdf.document = value.document
            if !same { zoom = .page }
            resizePage()
            if let page = value.document.page(at: min(index, value.document.pageCount - 1)) { pdf.go(to: page) }
            pdf.alphaValue = 1
            preview = value
            pageChanged()
            window.title = value.name + " — MD2Print"
            web.evaluateJavaScript("if (revision === \(renderer.version)) setOutputReady(true)")
            #if PREVIEW_TEST
            testReady(value)
            #endif
        }
    }

    @objc private func pageChanged() {
        guard let preview = preview else { return }
        let page = pdf.currentPage?.pageRef?.pageNumber ?? 1
        status.stringValue = "Page \(page) of \(preview.document.pageCount)   ·   US Letter"
    }
    private enum Zoom { case page, width, custom }
    private var zoom = Zoom.page
    private func resizePage() {
        guard let page = pdf.document?.page(at: 0), pdf.bounds.height > 40 else { return }
        let box = page.bounds(for: .mediaBox)
        let widthScale = (pdf.bounds.width - 40) / box.width
        switch zoom {
        case .page: pdf.scaleFactor = min(widthScale, (pdf.bounds.height - 28) / box.height)
        case .width: pdf.scaleFactor = widthScale
        case .custom: return
        }
    }
    func windowDidResize(_ notification: Notification) { resizePage() }
    private func turn(_ delta: Int) {
        guard let doc = pdf.document, let current = pdf.currentPage else { return }
        let index = doc.index(for: current) + delta
        if index >= 0, index < doc.pageCount, let page = doc.page(at: index) { pdf.go(to: page) }
    }
    @objc private func previous() { turn(-1) }
    @objc private func next() { turn(1) }
    @objc private func smaller() { zoom = .custom; pdf.zoomOut(nil) }
    @objc private func larger() { zoom = .custom; pdf.zoomIn(nil) }
    @objc private func fit() { zoom = .page; resizePage() }
    @objc private func width() { zoom = .width; resizePage() }

    func save() {
        guard let preview = preview else { NSSound.beep(); return }
        saveData(preview.bytes, name: preview.name, directory: preview.saveDirectory)
    }
    private func saveData(_ bytes: Data, name: String, directory: URL? = nil) {
        let panel = NSSavePanel()
        if let directory = directory { panel.directoryURL = directory }
        panel.nameFieldStringValue = name
        panel.allowedContentTypes = name.hasSuffix(".pdf") ? [.pdf] : [.json]
        panel.beginSheetModal(for: window) { response in
            guard response == .OK, let url = panel.url else { return }
            do { try bytes.write(to: url, options: .atomic) }
            catch { self.alert(error.localizedDescription) }
        }
    }
    func printPDF() {
        guard let preview = preview else { NSSound.beep(); return }
        let info = NSPrintInfo.shared.copy() as! NSPrintInfo
        info.paperSize = NSSize(width: 612, height: 792)
        info.orientation = .portrait
        info.scalingFactor = 1
        guard let op = preview.document.printOperation(for: info, scalingMode: .pageScaleNone, autoRotate: false)
        else { alert("Could not open the print dialog."); return }
        op.jobTitle = preview.name
        op.runModal(for: window, delegate: nil, didRun: nil, contextInfo: nil)
    }

    private func alert(_ message: String) {
        let panel = NSAlert()
        panel.messageText = message
        panel.beginSheetModal(for: window)
    }
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let dialog = NSOpenPanel()
        dialog.beginSheetModal(for: window) { result in completionHandler(result == .OK ? dialog.urls : nil) }
    }
    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let dialog = NSAlert()
        dialog.messageText = message
        dialog.beginSheetModal(for: window) { _ in completionHandler() }
    }
    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let dialog = NSAlert()
        dialog.messageText = message
        dialog.addButton(withTitle: "OK")
        dialog.addButton(withTitle: "Cancel")
        dialog.beginSheetModal(for: window) { completionHandler($0 == .alertFirstButtonReturn) }
    }
    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String, defaultText: String?,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (String?) -> Void) {
        let dialog = NSAlert()
        dialog.messageText = prompt
        let field = NSTextField(frame: NSRect(x: 0, y: 0, width: 270, height: 24))
        field.stringValue = defaultText ?? ""
        dialog.accessoryView = field
        dialog.window.initialFirstResponder = field
        dialog.addButton(withTitle: "Save")
        dialog.addButton(withTitle: "Cancel")
        dialog.beginSheetModal(for: window) { completionHandler($0 == .alertFirstButtonReturn ? field.stringValue : nil) }
    }
}
