# 🧪 代码实验室

> 在浏览器中直接运行本书的所有 Python 示例代码，无需安装任何环境。
> 代码使用 [Pyodide](https://pyodide.org/)（WebAssembly Python）在浏览器本地执行，**不会上传你的任何数据**。

---

<div id="code-lab-app">

<div class="code-lab-controls">
  <label for="cl-category">📂 章节：</label>
  <select id="cl-category"></select>

  <label for="cl-file">📄 文件：</label>
  <select id="cl-file"></select>

  <button id="cl-run" class="btn-run">
    <span class="spinner"></span>
    <span class="btn-text">▶ 运行代码</span>
  </button>

  <span class="loading-status">
    <span id="cl-status-dot" class="dot"></span>
    <span id="cl-status-text">就绪</span>
  </span>
</div>

<div class="code-lab-viewer">
  <div class="file-path" id="cl-file-path">选择代码文件...</div>
  <pre><code id="cl-code" class="language-python"></code></pre>
</div>

<div class="code-lab-output">
  <div class="output-header">
    <span class="output-title">
      <span id="cl-status-dot" class="dot"></span>
      输出结果
    </span>
    <button id="cl-clear" class="btn-clear">清空</button>
  </div>
  <div id="cl-output" class="output-content"></div>
</div>

<div id="cl-loader" class="pyodide-loader" style="display:none;">
  <div class="progress-bar">
    <div class="progress-fill"></div>
  </div>
</div>

</div>

---

## 💡 使用说明

| 操作 | 说明 |
|------|------|
| **选择章节** | 从下拉菜单选择核心概念、Agent 模式等章节分类 |
| **选择文件** | 选择该章节下的具体代码示例 |
| **查看代码** | 代码自动显示在编辑区，支持语法高亮 |
| **运行** | 点击"运行代码"按钮，首次运行会加载 Python 运行时（约 10MB，需等待 5-15 秒） |
| **查看输出** | 运行结果实时显示在输出区域 |

## ⚠️ 注意事项

- **首次运行需要加载 Pyodide 运行时**（约 10MB），加载完成后所有代码都在浏览器本地执行
- 代码中的 `time.sleep()` 会在浏览器主线程执行，少量延迟不会影响体验
- 所有代码仅使用 Python 标准库，无需额外安装包
- 如果运行出错，请检查浏览器控制台（F12）查看更多错误信息
- 部分代码使用了中文字符和模拟 LLM 调用，运行时会显示模拟的交互过程
