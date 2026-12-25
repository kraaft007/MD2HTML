import AppKit

final class App: NSObject, NSApplicationDelegate {
    var windows: [Formatter] = []
    var current: Formatter? { windows.first { $0.window == NSApp.mainWindow } }
    let template: URL
    init(template: URL) { self.template = template }

    func create(_ source: URL? = nil) {
        let editor = Formatter(template: template, file: source)
        editor.onClose = { [weak editor] in self.windows.removeAll { $0 === editor } }
        if let last = windows.last {
            editor.window.cascadeTopLeft(from: NSPoint(x:last.window.frame.minX+24, y:last.window.frame.maxY-24))
        }
        windows.append(editor)
        editor.window.makeKeyAndOrderFront(nil)
    }

    func application(_ sender: NSApplication, openFiles files: [String]) {
        for path in files { create(URL(fileURLWithPath: path)) }
        sender.reply(toOpenOrPrint: .success)
    }
    func applicationDidFinishLaunching(_ notification: Notification) {
        let bar = NSMenu()
        func menu(_ name: String, _ commands: [(String,Selector,String)]) {
            let sub = NSMenu(title: name)
            bar.addItem(withTitle: name, action: nil, keyEquivalent: "").submenu = sub
            for (title, action, key) in commands {
                sub.addItem(withTitle: title, action: action, keyEquivalent: key)
            }
        }
        menu("MD2Print", [("Hide MD2Print",#selector(NSApp.hide(_:)),"h"),
                          ("Quit MD2Print",#selector(NSApp.terminate(_:)),"q")])
        menu("File", [("New Window",#selector(newWindow),"n"), ("Open…",#selector(choose),"o"),
                      ("Save PDF…",#selector(savePDF),"s"), ("Print…",#selector(showPrint),"p"),
                      ("Close",#selector(NSWindow.performClose(_:)),"w")])
        menu("Edit", [("Undo",Selector(("undo:")),"z"), ("Cut",#selector(NSText.cut(_:)),"x"),
                      ("Copy",#selector(NSText.copy(_:)),"c"), ("Paste",#selector(NSText.paste(_:)),"v"),
                      ("Select All",#selector(NSText.selectAll(_:)),"a")])
        NSApp.mainMenu = bar
        if windows.isEmpty { create(CommandLine.arguments.dropFirst().first.flatMap {
            $0.hasPrefix("/") ? URL(fileURLWithPath:$0) : nil
        }) }
        NSApp.activate(ignoringOtherApps: true)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    @objc func newWindow() { create() }
    @objc func choose() {
        let panel = NSOpenPanel()
        guard let editor = current else { return }
        panel.beginSheetModal(for: editor.window) { response in
            if response == .OK, let file = panel.url { editor.load(file) }
        }
    }
    @objc func savePDF() { current?.save() }
    @objc func showPrint() { current?.printPDF() }
}

let application = NSApplication.shared
#if PREVIEW_TEST
let template = URL(fileURLWithPath: FileManager.default.currentDirectoryPath).appendingPathComponent("web/index.html")
DispatchQueue.main.asyncAfter(deadline: .now()+30) { fputs("Preview test timed out\n",stderr); exit(2) }
#else
let template = Bundle.main.url(forResource: "index", withExtension: "html")!
#endif
let delegate = App(template: template)
application.delegate = delegate
application.setActivationPolicy(.regular)
application.run()
