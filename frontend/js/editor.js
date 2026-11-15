// Code editor: CodeMirror 5 when the CDN loaded, a plain textarea otherwise.

const CURRENT = "cv-current-line";
const ERROR = "cv-error-line";

export function createEditor(textarea, { initialCode, onEdit }) {
  textarea.value = initialCode;
  const CodeMirror = window.CodeMirror;

  if (!CodeMirror) {
    textarea.addEventListener("input", onEdit);
    return {
      highlightsLines: false,
      getCode: () => textarea.value,
      setCurrentLine() {},
      setErrorLine() {},
    };
  }

  const cm = CodeMirror.fromTextArea(textarea, {
    mode: "python",
    lineNumbers: true,
    indentUnit: 4,
    tabSize: 4,
    extraKeys: {
      Tab(editor) {
        if (editor.somethingSelected()) editor.indentSelection("add");
        else editor.replaceSelection(" ".repeat(editor.getOption("indentUnit")), "end");
      },
    },
  });
  cm.on("change", (_, change) => {
    if (change.origin !== "setValue") onEdit();
  });

  const handles = { [CURRENT]: null, [ERROR]: null };

  function mark(cls, line, scroll) {
    if (handles[cls] !== null) {
      cm.removeLineClass(handles[cls], "background", cls);
      handles[cls] = null;
    }
    if (line == null || line < 1 || line > cm.lineCount()) return;
    handles[cls] = cm.addLineClass(line - 1, "background", cls);
    if (scroll) cm.scrollIntoView({ line: line - 1, ch: 0 }, 60);
  }

  return {
    highlightsLines: true,
    getCode: () => cm.getValue(),
    setCurrentLine: (line) => mark(CURRENT, line, true),
    setErrorLine: (line) => mark(ERROR, line, false),
  };
}
