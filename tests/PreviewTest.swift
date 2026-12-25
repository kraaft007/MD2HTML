import AppKit
import PDFKit

private var step = 0
extension Formatter {
    func testReady(_ value: Preview) {
        precondition(pdf.document === value.document && value.document.pageCount > 0)
        if step < 3 {
            let folder = URL(fileURLWithPath: CommandLine.arguments[1]).deletingLastPathComponent()
            precondition(value.saveDirectory?.path == folder.path, "Save must start beside the source file")
        } else {
            precondition(value.saveDirectory == nil, "Pasted content must not inherit the prior document path")
        }
        let target = URL(fileURLWithPath:CommandLine.arguments[2],isDirectory:true)
            .appendingPathComponent("preview-\(step).pdf")
        try! value.bytes.write(to:target)
        print(value.name, step, value.document.pageCount, status.stringValue)
        step += 1
        switch step {
        case 1:
            web.evaluateJavaScript("document.getElementById('splitDiagrams').click()")
        case 2:
            web.evaluateJavaScript("""
                setVal('bodySize', '13');updateStyles();
                setVal('bodySize', '15');setVal('marginLeft', '1');
                setVal('headerRight','filename');setVal('footerRight','pagenum');
                setVal('footerLeft','date');updateStyles();
                """)
        case 3:
            web.evaluateJavaScript("displayFile('note.md','', '# Sample heading\\n\\nGood morning.')")
        case 4:
            precondition(value.name == "note.pdf" && value.document.pageCount == 1)
            exit(0)
        default: fatalError("Unexpected revision")
        }
    }
}
