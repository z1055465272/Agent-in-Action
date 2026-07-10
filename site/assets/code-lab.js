/**
 * 代码实验室 - Python 在线运行器
 * 使用 Pyodide (WebAssembly Python) 在浏览器中执行代码
 */

(function () {
    'use strict';

    // ============================================================
    // 状态
    // ============================================================
    let pyodide = null;
    let pyodideLoading = false;
    let codeIndex = [];
    let currentFilePath = '';

    // DOM 引用
    let dom = {};

    // ============================================================
    // 初始化
    // ============================================================
    document.addEventListener('DOMContentLoaded', async function () {
        // 只在该页面初始化
        if (!document.getElementById('code-lab-app')) return;

        dom = {
            app: document.getElementById('code-lab-app'),
            categorySelect: document.getElementById('cl-category'),
            fileSelect: document.getElementById('cl-file'),
            runBtn: document.getElementById('cl-run'),
            clearBtn: document.getElementById('cl-clear'),
            codePre: document.getElementById('cl-code'),
            output: document.getElementById('cl-output'),
            filePath: document.getElementById('cl-file-path'),
            loader: document.getElementById('cl-loader'),
            statusDot: document.getElementById('cl-status-dot'),
            statusText: document.getElementById('cl-status-text'),
        };

        // 加载代码索引
        await loadCodeIndex();

        // 绑定事件
        dom.categorySelect.addEventListener('change', onCategoryChange);
        dom.fileSelect.addEventListener('change', onFileChange);
        dom.runBtn.addEventListener('click', onRun);
        dom.clearBtn.addEventListener('click', clearOutput);

        // 默认选中第一个
        if (codeIndex.length > 0 && codeIndex[0].files.length > 0) {
            dom.categorySelect.value = codeIndex[0].prefix;
            populateFiles(codeIndex[0]);
            const firstFile = codeIndex[0].files[0];
            dom.fileSelect.value = firstFile.name;
            await loadCode(firstFile.name, codeIndex[0].prefix);
        }
    });

    // ============================================================
    // 加载代码索引
    // ============================================================
    async function loadCodeIndex() {
        try {
            const resp = await fetch('data/code-index.json');
            codeIndex = await resp.json();
            populateCategories();
        } catch (e) {
            dom.app.innerHTML = `<div class="code-lab-empty">
                <div class="empty-icon">⚠️</div>
                <p>无法加载代码索引，请确保文件已正确部署。</p>
                <p style="font-size:0.85em;color:#999">${e.message}</p>
            </div>`;
        }
    }

    function populateCategories() {
        dom.categorySelect.innerHTML = codeIndex.map((cat, i) =>
            `<option value="${cat.prefix}">${cat.category} (${cat.files.length}个)</option>`
        ).join('');
    }

    function populateFiles(category) {
        dom.fileSelect.innerHTML = category.files.map(f =>
            `<option value="${f.name}">${f.title}</option>`
        ).join('');
    }

    function getCurrentCategory() {
        const prefix = dom.categorySelect.value;
        return codeIndex.find(c => c.prefix === prefix);
    }

    // ============================================================
    // 类别 / 文件切换
    // ============================================================
    function onCategoryChange() {
        const cat = getCurrentCategory();
        if (cat) {
            populateFiles(cat);
            if (cat.files.length > 0) {
                dom.fileSelect.value = cat.files[0].name;
                loadCode(cat.files[0].name, cat.prefix);
            }
        }
    }

    async function onFileChange() {
        const cat = getCurrentCategory();
        if (cat) {
            await loadCode(dom.fileSelect.value, cat.prefix);
        }
    }

    // ============================================================
    // 加载代码内容
    // ============================================================
    async function loadCode(filename, prefix) {
        const path = prefix + filename;
        currentFilePath = path;
        dom.filePath.textContent = path;

        try {
            const resp = await fetch(`data/code/${path}`);
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
            const code = await resp.text();
            dom.codePre.textContent = code;

            // 使用 hljs 高亮 (如果可用)
            if (typeof hljs !== 'undefined') {
                delete dom.codePre.dataset.highlighted;
                hljs.highlightElement(dom.codePre);
            }

            clearOutput();
        } catch (e) {
            dom.codePre.textContent = `# 无法加载文件: ${path}\n# ${e.message}`;
        }
    }

    // ============================================================
    // 运行代码
    // ============================================================
    async function onRun() {
        const code = dom.codePre.textContent;
        if (!code.trim()) {
            appendOutput('没有代码可运行', 'error');
            return;
        }

        dom.runBtn.disabled = true;
        dom.runBtn.classList.add('loading');
        setStatus('running', '运行中...');

        try {
            // 确保 Pyodide 已加载
            await ensurePyodide();

            // 捕获 stdout
            const stdout = [];
            const capture = {
                batched: (text) => {
                    stdout.push(text);
                    appendOutput(text);
                }
            };
            pyodide.setStdout(capture);
            pyodide.setStderr(capture);

            // 运行
            await pyodide.runPythonAsync(code);

            setStatus('success', '✅ 执行完成');
        } catch (e) {
            const msg = e.message || String(e);
            appendOutput(`\n❌ 错误: ${msg}`, 'error');
            setStatus('error', '❌ 执行出错');
        } finally {
            dom.runBtn.disabled = false;
            dom.runBtn.classList.remove('loading');
        }
    }

    // ============================================================
    // Pyodide 加载
    // ============================================================
    async function ensurePyodide() {
        if (pyodide) return;

        if (pyodideLoading) {
            // 等待另一个加载完成
            while (pyodideLoading) {
                await sleep(100);
            }
            return;
        }

        pyodideLoading = true;
        setStatus('running', '正在加载 Python 运行时...');
        appendOutput('⏳ 正在加载 Python 运行时 (Pyodide)...\n', 'info');

        try {
            // 动态加载 Pyodide
            const PYDIDE_CDN = 'https://cdn.jsdelivr.net/pyodide/v0.25.0/full/';

            if (typeof loadPyodide === 'undefined') {
                await loadScript(PYDIDE_CDN + 'pyodide.js');
            }

            pyodide = await globalThis.loadPyodide({
                indexURL: PYDIDE_CDN,
            });

            appendOutput('✅ Python 运行时加载完成\n', 'info');
            setStatus('success', '✅ 运行时就绪');

            // 加载需要的包
            appendOutput('正在检查依赖...\n', 'info');
            await pyodide.loadPackage(['micropip']);
            const micropip = pyodide.pyimport('micropip');
            // 所有代码只用标准库，不需要额外安装
            appendOutput('✅ 依赖就绪，可以运行代码\n', 'info');

        } catch (e) {
            appendOutput(`\n❌ 加载失败: ${e.message}`, 'error');
            setStatus('error', '❌ 运行时加载失败');
            throw e;
        } finally {
            pyodideLoading = false;
        }
    }

    // ============================================================
    // 输出管理
    // ============================================================
    function appendOutput(text, type) {
        const el = document.createElement('span');
        if (type === 'error') el.className = 'output-error';
        else if (type === 'info') el.className = 'output-info';
        else el.className = '';
        el.textContent = text;
        dom.output.appendChild(el);
        dom.output.scrollTop = dom.output.scrollHeight;
    }

    function clearOutput() {
        dom.output.innerHTML = '';
        setStatus('idle', '就绪');
    }

    function setStatus(state, text) {
        dom.statusDot.className = 'dot' + (state !== 'idle' ? ' ' + state : '');
        dom.statusText.textContent = text;
    }

    // ============================================================
    // 工具函数
    // ============================================================
    function loadScript(src) {
        return new Promise((resolve, reject) => {
            const script = document.createElement('script');
            script.src = src;
            script.onload = resolve;
            script.onerror = () => reject(new Error(`加载脚本失败: ${src}`));
            document.head.appendChild(script);
        });
    }

    function sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

})();
