/* UI controller for the Android WebView calculator. ES5-compatible. */
(function () {
  'use strict';

  var Engine = window.CalcEngine;
  var Decimal = window.Decimal;
  var STORAGE_KEY = 'precisionCalculatorSettings';

  var model = null;
  var elements = {};

  function byId(id) {
    return document.getElementById(id);
  }

  function loadSettings() {
    var defaults = { decimals: Engine.DEFAULT_DECIMALS, angleMode: 'DEG', scientific: false };
    try {
      var raw = window.localStorage ? window.localStorage.getItem(STORAGE_KEY) : null;
      if (raw) {
        var parsed = JSON.parse(raw);
        var d = Math.floor(Number(parsed.decimals));
        if (isFinite(d) && d >= Engine.MIN_DECIMALS && d <= Engine.MAX_DECIMALS) {
          defaults.decimals = d;
        }
        if (parsed.angleMode && Engine.ANGLE_MODES.indexOf(parsed.angleMode) >= 0) {
          defaults.angleMode = parsed.angleMode;
        }
        defaults.scientific = !!parsed.scientific;
      }
    } catch (err) {}
    return defaults;
  }

  function saveSettings() {
    try {
      if (window.localStorage) {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify({
          decimals: model.decimals,
          angleMode: model.angleMode,
          scientific: model.scientific
        }));
      }
    } catch (err) {}
  }

  function addClass(el, cls) {
    if (!el) return;
    if (el.className.indexOf(cls) < 0) {
      el.className = (el.className ? el.className + ' ' : '') + cls;
    }
  }

  function removeClass(el, cls) {
    if (!el) return;
    var parts = el.className.split(/\s+/);
    var kept = [];
    for (var i = 0; i < parts.length; i++) {
      if (parts[i] && parts[i] !== cls) kept.push(parts[i]);
    }
    el.className = kept.join(' ');
  }

  function hasClass(el, cls) {
    return !!el && el.className.split(/\s+/).indexOf(cls) >= 0;
  }

  function setActive(el, active) {
    if (!el) return;
    if (active) addClass(el, 'active');
    else removeClass(el, 'active');
  }

  function setOverlayOpen(id, open) {
    var overlay = byId(id);
    if (overlay) {
      if (open) addClass(overlay, 'open');
      else removeClass(overlay, 'open');
    }
  }

  function isOverlayOpen(id) {
    return hasClass(byId(id), 'open');
  }

  function resultFontSize(text, isError) {
    var n = text.length;
    if (isError) {
      if (n <= 18) return 22;
      if (n <= 40) return 16;
      return 12;
    }
    if (n <= 8) return 40;
    if (n <= 14) return 32;
    if (n <= 24) return 26;
    if (n <= 48) return 20;
    if (n <= 130) return 16;
    if (n <= 220) return 12;
    if (n <= 600) return 10;
    if (n <= 1600) return 9;
    return 8;
  }

  function refresh() {
    var mainText = model.mainDisplayText();
    var exprText = model.expressionText();
    var isError = model.hasError();

    elements.precisionValue.textContent = String(model.decimals);
    elements.angleBtn.textContent = model.angleMode;
    setActive(elements.feBtn, model.scientific);
    setActive(elements.secondBtn, model.secondMode);

    var hasMemory = model.hasMemory();
    if (hasMemory) addClass(elements.memIndicator, 'on');
    else removeClass(elements.memIndicator, 'on');
    elements.memButtons[0].disabled = !hasMemory;
    elements.memButtons[1].disabled = !hasMemory;
    elements.memButtons[0].className = 'memBtn' + (hasMemory ? '' : ' disabled');
    elements.memButtons[1].className = 'memBtn' + (hasMemory ? '' : ' disabled');

    elements.exprLine.textContent = exprText;
    elements.result.textContent = mainText;
    elements.result.className = 'result' + (isError ? ' error' : '');
    elements.result.style.fontSize = resultFontSize(mainText, isError) + 'px';
    elements.resultScroll.scrollTop = 0;
  }

  function updateTrigOptions() {
    var select = elements.trigSelect;
    while (select.firstChild) select.removeChild(select.firstChild);

    var placeholder = document.createElement('option');
    placeholder.value = '';
    placeholder.textContent = 'Wählen…';
    select.appendChild(placeholder);

    var items = model.secondMode ? [
      ['asin', 'sin⁻¹'], ['acos', 'cos⁻¹'], ['atan', 'tan⁻¹'],
      ['asinh', 'sinh⁻¹'], ['acosh', 'cosh⁻¹'], ['atanh', 'tanh⁻¹']
    ] : [
      ['sin', 'sin'], ['cos', 'cos'], ['tan', 'tan'],
      ['sinh', 'sinh'], ['cosh', 'cosh'], ['tanh', 'tanh']
    ];

    for (var i = 0; i < items.length; i++) {
      var opt = document.createElement('option');
      opt.value = items[i][0];
      opt.textContent = items[i][1];
      select.appendChild(opt);
    }
    select.selectedIndex = 0;
  }

  function resetSelect(select) {
    select.selectedIndex = 0;
  }

  function applySelectValue(select) {
    var value = select.options[select.selectedIndex].value;
    if (!value) return;
    try {
      model.applyUnary(value);
    } catch (err) {
      model._setError(err.message);
    }
    resetSelect(select);
    refresh();
  }

  function openPrecisionOverlay() {
    elements.precisionInput.value = String(model.decimals);
    elements.precisionError.textContent = '';
    setOverlayOpen('precisionOverlay', true);
    try {
      elements.precisionInput.focus();
      elements.precisionInput.select();
    } catch (err) {}
  }

  function closePrecisionOverlay() {
    setOverlayOpen('precisionOverlay', false);
  }

  function applyPrecision() {
    var raw = elements.precisionInput.value;
    var num = Number(raw);
    if (!isFinite(num) || Math.floor(num) !== num) {
      elements.precisionError.textContent = 'Bitte eine ganze Zahl eingeben.';
      return;
    }
    if (num < Engine.MIN_DECIMALS || num > Engine.MAX_DECIMALS) {
      elements.precisionError.textContent = 'Bitte zwischen ' + Engine.MIN_DECIMALS + ' und ' + Engine.MAX_DECIMALS + '.';
      return;
    }
    try {
      model.setDecimals(num);
    } catch (err) {
      elements.precisionError.textContent = err.message;
      return;
    }
    saveSettings();
    closePrecisionOverlay();
    refresh();
  }

  function renderHistory() {
    var list = elements.historyList;
    while (list.firstChild) list.removeChild(list.firstChild);
    var entries = model.historyEntries();
    if (!entries.length) {
      var empty = document.createElement('div');
      empty.className = 'historyEmpty';
      empty.textContent = 'Noch keine Berechnungen.';
      list.appendChild(empty);
      return;
    }
    for (var i = entries.length - 1; i >= 0; i--) {
      var formatted = model.formatHistoryEntry(entries[i]);
      var item = document.createElement('div');
      item.className = 'historyItem';
      var expr = document.createElement('div');
      expr.className = 'historyExpr';
      expr.textContent = formatted[0];
      var res = document.createElement('div');
      res.className = 'historyResult';
      res.textContent = formatted[1];
      item.appendChild(expr);
      item.appendChild(res);
      list.appendChild(item);
    }
  }

  function openHistoryOverlay() {
    renderHistory();
    setOverlayOpen('historyOverlay', true);
  }

  function closeHistoryOverlay() {
    setOverlayOpen('historyOverlay', false);
  }

  function openMemoryOverlay() {
    var has = model.hasMemory();
    elements.memoryValue.textContent = has ? model.memoryValueText() : 'Speicher ist leer.';
    elements.memoryInsert.disabled = !has;
    elements.memoryClear.disabled = !has;
    setOverlayOpen('memoryOverlay', true);
  }

  function closeMemoryOverlay() {
    setOverlayOpen('memoryOverlay', false);
  }

  function insertMemory() {
    if (!model.hasMemory()) return;
    model.memoryRecall();
    refresh();
    closeMemoryOverlay();
  }

  function clearMemory() {
    model.memoryClear();
    refresh();
    closeMemoryOverlay();
  }

  function runSelfTest() {
    if (!window.CalcSelfTest || typeof window.CalcSelfTest.runSelfTest !== 'function') {
      elements.selftestSummary.textContent = 'Selftest nicht verfügbar.';
      setOverlayOpen('selftestOverlay', true);
      return;
    }
    setOverlayOpen('selftestOverlay', true);
    elements.selftestSummary.textContent = 'Test läuft…';
    elements.selftestFailures.textContent = '';
    window.setTimeout(function () {
      var result;
      try {
        result = window.CalcSelfTest.runSelfTest();
      } catch (err) {
        elements.selftestSummary.textContent = 'Selftest-Fehler: ' + err.message;
        return;
      }
      elements.selftestSummary.textContent =
        result.passed + '/' + result.total + ' mpmath-Referenzvektoren stimmen' +
        (result.failed ? ' — ' + result.failed + ' Abweichungen' : ' — 0 Abweichungen');
      if (result.failures && result.failures.length) {
        var lines = [];
        var count = Math.min(result.failures.length, 18);
        for (var i = 0; i < count; i++) {
          var f = result.failures[i];
          lines.push('[' + f.index + '] ' + f.label);
          lines.push('  GOT: ' + f.got);
          lines.push('  REF: ' + f.expected);
        }
        if (result.failures.length > count) lines.push('… und ' + (result.failures.length - count) + ' weitere');
        elements.selftestFailures.textContent = lines.join('\n');
      } else {
        elements.selftestFailures.textContent = 'Alle Vergleiche mit 200 Stellen sind grün.';
      }
    }, 80);
  }

  function bindClick(el, handler) {
    if (!el) return;
    el.addEventListener('click', function (event) {
      if (el.disabled) return;
      handler(event);
    }, false);
  }

  function init() {
    elements.precisionValue = byId('precisionValue');
    elements.precisionBtn = byId('precisionBtn');
    elements.historyBtn = byId('historyBtn');
    elements.exprLine = byId('exprLine');
    elements.resultScroll = byId('resultScroll');
    elements.result = byId('result');
    elements.angleBtn = byId('angleBtn');
    elements.feBtn = byId('feBtn');
    elements.memIndicator = byId('memIndicator');
    elements.secondBtn = byId('secondBtn');
    elements.trigSelect = byId('trigSelect');
    elements.funcSelect = byId('funcSelect');
    elements.precisionInput = byId('precisionInput');
    elements.precisionError = byId('precisionError');
    elements.historyList = byId('historyList');
    elements.memoryValue = byId('memoryValue');
    elements.memoryInsert = byId('memoryInsert');
    elements.memoryClear = byId('memoryClear');
    elements.selftestSummary = byId('selftestSummary');
    elements.selftestFailures = byId('selftestFailures');

    var settings = loadSettings();
    model = new Engine.CalculatorModel(settings.decimals, settings.angleMode, settings.scientific);
    updateTrigOptions();

    elements.memButtons = [];
    var memNodes = document.querySelectorAll('.memBtn');
    for (var m = 0; m < memNodes.length; m++) {
      var memBtn = memNodes[m];
      elements.memButtons.push(memBtn);
      (function (btn) {
        bindClick(btn, function () {
          var action = btn.getAttribute('data-memory');
          if (action === 'menu') {
            openMemoryOverlay();
            return;
          }
          try {
            if (action === 'clear') model.memoryClear();
            else if (action === 'recall') model.memoryRecall();
            else if (action === 'add') model.memoryAdd();
            else if (action === 'subtract') model.memorySubtract();
            else if (action === 'store') model.memoryStore();
          } catch (err) {
            model._setError(err.message);
          }
          refresh();
        });
      })(memBtn);
    }

    var digitNodes = document.querySelectorAll('[data-digit]');
    for (var d = 0; d < digitNodes.length; d++) {
      (function (btn) {
        bindClick(btn, function () {
          model.inputDigit(btn.getAttribute('data-digit'));
          refresh();
        });
      })(digitNodes[d]);
    }

    var opNodes = document.querySelectorAll('[data-op]');
    for (var o = 0; o < opNodes.length; o++) {
      (function (btn) {
        bindClick(btn, function () {
          model.inputOperator(btn.getAttribute('data-op'));
          refresh();
        });
      })(opNodes[o]);
    }

    var unaryNodes = document.querySelectorAll('[data-unary]');
    for (var u = 0; u < unaryNodes.length; u++) {
      (function (btn) {
        bindClick(btn, function () {
          try {
            model.applyUnary(btn.getAttribute('data-unary'));
          } catch (err) {
            model._setError(err.message);
          }
          refresh();
        });
      })(unaryNodes[u]);
    }

    var constNodes = document.querySelectorAll('[data-constant]');
    for (var c = 0; c < constNodes.length; c++) {
      (function (btn) {
        bindClick(btn, function () {
          model.insertConstant(btn.getAttribute('data-constant'));
          refresh();
        });
      })(constNodes[c]);
    }

    var actionNodes = document.querySelectorAll('[data-action]');
    for (var a = 0; a < actionNodes.length; a++) {
      (function (btn) {
        bindClick(btn, function () {
          var action = btn.getAttribute('data-action');
          try {
            if (action === 'equals') model.equals();
            else if (action === 'clear') model.clear();
            else if (action === 'backspace') model.backspace();
            else if (action === 'sign') model.toggleSign();
            else if (action === 'open') model.openParen();
            else if (action === 'close') model.closeParen();
            else if (action === 'decimal') model.inputDecimal();
            else if (action === 'second') {
              model.toggleSecond();
              updateTrigOptions();
            }
          } catch (err) {
            model._setError(err.message);
          }
          refresh();
        });
      })(actionNodes[a]);
    }

    bindClick(elements.angleBtn, function () {
      model.cycleAngleMode();
      saveSettings();
      refresh();
    });

    bindClick(elements.feBtn, function () {
      model.toggleScientific();
      saveSettings();
      refresh();
    });

    bindClick(elements.precisionBtn, openPrecisionOverlay);
    bindClick(elements.historyBtn, openHistoryOverlay);

    bindClick(byId('precisionApply'), applyPrecision);
    bindClick(byId('precisionCancel'), closePrecisionOverlay);

    var presetNodes = document.querySelectorAll('.presetBtn');
    for (var p = 0; p < presetNodes.length; p++) {
      (function (btn) {
        bindClick(btn, function () {
          elements.precisionInput.value = btn.getAttribute('data-preset');
          elements.precisionError.textContent = '';
        });
      })(presetNodes[p]);
    }

    bindClick(byId('historyClear'), function () {
      model.clearHistory();
      renderHistory();
    });
    bindClick(byId('historyClose'), closeHistoryOverlay);

    bindClick(byId('memoryClose'), closeMemoryOverlay);
    bindClick(elements.memoryInsert, insertMemory);
    bindClick(elements.memoryClear, clearMemory);

    bindClick(byId('selftestClose'), function () {
      setOverlayOpen('selftestOverlay', false);
    });

    elements.trigSelect.addEventListener('change', function () {
      applySelectValue(elements.trigSelect);
    }, false);

    elements.funcSelect.addEventListener('change', function () {
      applySelectValue(elements.funcSelect);
    }, false);

    // Keyboard support for physical keyboards / Chromebooks / tablets.
    window.addEventListener('keydown', function (event) {
      if (isOverlayOpen('precisionOverlay') || isOverlayOpen('historyOverlay') ||
          isOverlayOpen('memoryOverlay')) return;
      var key = event.key;
      if (key >= '0' && key <= '9' && key.length === 1) {
        model.inputDigit(key); refresh(); event.preventDefault(); return;
      }
      if (key === ',' || key === '.') { model.inputDecimal(); refresh(); event.preventDefault(); return; }
      if (key === '+' || key === '-' || key === '*' || key === '/') {
        model.inputOperator(key); refresh(); event.preventDefault(); return;
      }
      if (key === '^') { model.inputOperator('^'); refresh(); event.preventDefault(); return; }
      if (key === '(') { model.openParen(); refresh(); event.preventDefault(); return; }
      if (key === ')') { model.closeParen(); refresh(); event.preventDefault(); return; }
      if (key === 'Enter' || key === '=') { model.equals(); refresh(); event.preventDefault(); return; }
      if (key === 'Backspace') { model.backspace(); refresh(); event.preventDefault(); return; }
      if (key === 'Escape' || key === 'Delete') { model.clear(); refresh(); event.preventDefault(); return; }
    }, false);

    refresh();

    if (window.location && window.location.search && window.location.search.indexOf('selftest=1') >= 0) {
      runSelfTest();
    }
  }

  // Called by MainActivity.onBackPressed: close an open overlay first,
  // otherwise let Android finish the activity.
  window.__calcBack = function () {
    var ids = ['precisionOverlay', 'historyOverlay', 'memoryOverlay', 'selftestOverlay'];
    for (var i = 0; i < ids.length; i++) {
      if (isOverlayOpen(ids[i])) {
        setOverlayOpen(ids[i], false);
        return true;
      }
    }
    return false;
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, false);
  } else {
    init();
  }
})();
