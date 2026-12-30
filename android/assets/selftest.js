/*
 * Selbsttest der Android/Web-Engine gegen mpmath-Referenzvektoren.
 * Browser: window.CalcSelfTest.runSelfTest()
 * Node:    require('./selftest.js').runSelfTest()
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(require('./engine.js'), require('./decimal.js'), require('./test_vectors.js'));
  } else {
    root.CalcSelfTest = factory(root.CalcEngine, root.Decimal, root.ANDROID_TEST_VECTORS);
  }
})(typeof window !== 'undefined' ? window : globalThis, function (E, Decimal, vectors) {
  'use strict';

  function shortText(text, limit) {
    limit = limit || 44;
    text = String(text);
    if (text.length <= limit) return text;
    return text.slice(0, limit - 14) + '…' + text.slice(-12);
  }

  function evaluateCase(item) {
    var decimals = item.decimals === undefined ? 200 : item.decimals;
    var mode = item.mode || 'DEG';
    var scientific = !!item.scientific;
    var got;

    if (item.kind === 'constant') {
      var cnode = new E.ConstantNode(item.name);
      got = E.formatDecimal(E.evalNode(cnode, decimals, mode), decimals, false);
    } else if (item.kind === 'unary') {
      var unode = new E.UnaryNode(item.func, new E.ValueNode(new Decimal(item.input), item.input));
      got = E.formatDecimal(E.evalNode(unode, decimals, mode), decimals, false);
    } else if (item.kind === 'binary') {
      var lnode = new E.ValueNode(new Decimal(item.left), item.left);
      var rnode = new E.ValueNode(new Decimal(item.right), item.right);
      var bnode = new E.BinaryNode(item.op, lnode, rnode);
      got = E.formatDecimal(E.evalNode(bnode, decimals, mode), decimals, false);
    } else if (item.kind === 'model') {
      var model = new E.CalculatorModel(decimals, mode, scientific);
      for (var i = 0; i < item.keys.length; i++) {
        var key = item.keys[i];
        if (key.length === 1 && '0123456789'.indexOf(key) >= 0) model.inputDigit(key);
        else if (key === ',') model.inputDecimal();
        else if (key === '+' || key === '-' || key === '*' || key === '/' || key === '^' || key === 'mod') model.inputOperator(key);
        else if (key === '(') model.openParen();
        else if (key === ')') model.closeParen();
        else if (key === '=') model.equals();
        else if (key === 'C') model.clear();
        else if (key === 'pi') model.insertConstant('pi');
        else if (key === 'e') model.insertConstant('e');
        else if (key.indexOf('u:') === 0) model.applyUnary(key.slice(2));
        else throw new Error('Unknown key ' + key);
      }
      got = model.mainDisplayText();
    } else {
      throw new Error('Unknown case kind ' + item.kind);
    }
    return got;
  }

  function caseLabel(item) {
    if (item.kind === 'constant') return 'π/e ' + item.name + ' [' + (item.mode || 'DEG') + ']';
    if (item.kind === 'unary') return item.func + '(' + item.input + ') [' + (item.mode || 'DEG') + ']';
    if (item.kind === 'binary') return item.left + ' ' + item.op + ' ' + item.right;
    if (item.kind === 'model') return 'model ' + item.keys.join(' ');
    return item.kind;
  }

  function runSelfTest() {
    var total = vectors.length;
    var passed = 0;
    var failures = [];
    for (var i = 0; i < vectors.length; i++) {
      var item = vectors[i];
      var label = caseLabel(item);
      try {
        var got = evaluateCase(item);
        if (got === item.expected) {
          passed++;
        } else {
          failures.push({
            index: i,
            label: label,
            got: shortText(got),
            expected: shortText(item.expected)
          });
        }
      } catch (err) {
        failures.push({
          index: i,
          label: label,
          got: 'FEHLER: ' + err.message,
          expected: shortText(item.expected)
        });
      }
    }
    return { total: total, passed: passed, failed: failures.length, failures: failures };
  }

  return { runSelfTest: runSelfTest };
});
