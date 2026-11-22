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
      setCode(code) {
        textarea.value = code;
      },
      setCurrentLine() {},
      setErrorLine() {},
    };
  }

  const cm = CodeMirror.fromTextArea(textarea, {
    mode: "python",
    lineNumbers: true,
    indentUnit: 4,
    tabSize: 4,
    indentWithTabs: false,
    smartIndent: true, // Enter after a colon indents, `else:` and `return` dedent
    electricChars: true,
    extraKeys: {
      Tab(editor) {
        if (editor.somethingSelected()) {
          editor.indentSelection("add");
          return;
        }
        // Move to the next indent stop, not a fixed four spaces, so Tab after
        // two spaces lines up with the block above.
        const unit = editor.getOption("indentUnit");
        const { ch } = editor.getCursor();
        editor.replaceSelection(" ".repeat(unit - (ch % unit)), "end");
      },
      // The default Shift-Tab re-guesses the indent. Python editors dedent one level.
      "Shift-Tab": (editor) => editor.execCommand("indentLess"),
      Backspace(editor) {
        if (editor.somethingSelected()) return CodeMirror.Pass;
        const { line, ch } = editor.getCursor();
        // Inside leading spaces, delete back to the previous indent stop.
        if (ch > 0 && /^ +$/.test(editor.getLine(line).slice(0, ch))) {
          const unit = editor.getOption("indentUnit");
          editor.replaceRange("", { line, ch: ch - (ch % unit || unit) }, { line, ch }, "+delete");
          return undefined;
        }
        return CodeMirror.Pass;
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
    setCode(code) {
      cm.setValue(code); // origin "setValue", so it does not count as an edit
      cm.clearHistory();
      handles[CURRENT] = null;
      handles[ERROR] = null;
    },
    setCurrentLine: (line) => mark(CURRENT, line, true),
    setErrorLine: (line) => mark(ERROR, line, false),
  };
}
