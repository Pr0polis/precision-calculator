/*
 * Precision Calculator – Android/Web engine (ES5-compatible)
 *
 * Uses decimal.js for arbitrary-precision Decimal arithmetic. The precision
 * model follows calc_engine.py: display digits + guard digits, at least 128
 * internal decimal digits; results are rounded half-up only at display time.
 *
 * UMD wrapper: works as browser global (window.CalcEngine) and Node module.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(require('./decimal.js'));
  } else {
    root.CalcEngine = factory(root.Decimal);
  }
})(typeof window !== 'undefined' ? window : globalThis, function (Decimal) {
  'use strict';

  var MAX_DECIMALS = 5000;
  var DEFAULT_DECIMALS = 16;
  var MIN_DECIMALS = 0;
  var GUARD_DIGITS = 40;
  var MIN_INTERNAL_DECIMALS = 128;
  var CALC_EXTRA = 16;
  var MAX_CALC_PREC = 200000;
  var MAX_FACTORIAL = 5000;
  var MAX_INPUT_DIGITS = 5000;
  var ANGLE_MODES = ['DEG', 'RAD', 'GRAD'];
  var OPERATORS = ['+', '-', '*', '/', '^', 'mod'];
  var OP_DISPLAY = {
    '+': '+', '-': '−', '*': '×', '/': '÷', '^': '^', 'mod': 'mod'
  };

  // -------------------------------------------------------------------
  // Error
  // -------------------------------------------------------------------

  function CalcError(message) {
    this.name = 'CalcError';
    this.message = message;
    if (Error.captureStackTrace) {
      Error.captureStackTrace(this, CalcError);
    } else {
      this.stack = (new Error(message)).stack;
    }
  }
  CalcError.prototype = Object.create(Error.prototype);
  CalcError.prototype.constructor = CalcError;

  function isCalcError(err) {
    return err && (err instanceof CalcError || err.name === 'CalcError');
  }

  // -------------------------------------------------------------------
  // Decimal helpers / dynamic precision
  // -------------------------------------------------------------------

  function setRounding() {
    Decimal.set({ rounding: Decimal.ROUND_HALF_UP });
  }

  function setPrecision(precision) {
    var p = Math.max(32, Math.floor(precision));
    Decimal.set({ precision: p, rounding: Decimal.ROUND_HALF_UP });
    return p;
  }

  function targetDp(decimals) {
    return Math.max(decimals + GUARD_DIGITS, MIN_INTERNAL_DECIMALS);
  }

  function adjusted(x) {
    if (x.isZero()) return 0;
    return x.e;
  }

  function precForExp(tdp, eEst, extra) {
    if (extra === undefined) extra = CALC_EXTRA;
    return Math.max(32, Math.floor(tdp + eEst + extra));
  }

  function checkPrecision(precision) {
    if (precision > MAX_CALC_PREC) {
      throw new CalcError('Ergebnis zu groß für die Berechnung.');
    }
    return Math.max(32, Math.floor(precision));
  }

  function finiteNumber(value) {
    var n = Number(value.toString());
    return n;
  }

  function isFiniteNumber(n) {
    return typeof n === 'number' && isFinite(n) && !isNaN(n);
  }

  function parseRawNumber(raw) {
    var s = raw;
    if (s.slice(-1) === '.') s = s.slice(0, -1);
    if (s === '' || s === '-') s = '0';
    try {
      return new Decimal(s);
    } catch (err) {
      throw new CalcError('Ungültige Zahl: ' + raw);
    }
  }

  function ensureFinite(x, context) {
    if (x.isNaN()) throw new CalcError(context || 'Rechenfehler.');
    if (!x.isFinite()) throw new CalcError(context || 'Ergebnis zu groß für die Berechnung.');
    return x;
  }

  // -------------------------------------------------------------------
  // Constants (cached)
  // -------------------------------------------------------------------

  var piCache = null;
  var piCachePrec = 0;
  var eCache = null;
  var eCachePrec = 0;

  function piDecimal(prec) {
    var need = Math.max(32, Math.floor(prec));
    if (piCache && piCachePrec >= need) return piCache;
    var work = need + 48;
    setPrecision(work);
    var val = Decimal.acos(-1);
    piCache = val;
    piCachePrec = need;
    return val;
  }

  function eDecimal(prec) {
    var need = Math.max(32, Math.floor(prec));
    if (eCache && eCachePrec >= need) return eCache;
    var work = need + 48;
    setPrecision(work);
    var val = Decimal.exp(1);
    eCache = val;
    eCachePrec = need;
    return val;
  }

  // -------------------------------------------------------------------
  // AST nodes
  // -------------------------------------------------------------------

  function ValueNode(value, label) {
    this.value = value;
    this.label = label;
  }

  function ConstantNode(name) {
    this.name = name;
    this.label = name === 'pi' ? 'π' : 'e';
  }

  function NegNode(operand) {
    this.operand = operand;
    this.label = '−' + operand.label;
  }

  function unaryLabel(func, operandLabel) {
    if (func === 'abs') return '|' + operandLabel + '|';
    if (func === 'square') return '(' + operandLabel + ')²';
    if (func === 'reciprocal') return '1/(' + operandLabel + ')';
    if (func === 'sqrt') return '√(' + operandLabel + ')';
    if (func === 'factorial') return '(' + operandLabel + ')!';
    if (func === 'pow10') return '10^(' + operandLabel + ')';
    var labels = {
      sin: 'sin', cos: 'cos', tan: 'tan',
      asin: 'sin⁻¹', acos: 'cos⁻¹', atan: 'tan⁻¹',
      sinh: 'sinh', cosh: 'cosh', tanh: 'tanh',
      asinh: 'sinh⁻¹', acosh: 'cosh⁻¹', atanh: 'tanh⁻¹',
      exp: 'exp', log10: 'log', ln: 'ln', floor: 'floor', ceil: 'ceil',
      round: 'round', trunc: 'trunc', sign: 'sign'
    };
    var disp = labels[func] || func;
    return disp + '(' + operandLabel + ')';
  }

  function UnaryNode(func, operand) {
    this.func = func;
    this.operand = operand;
    this.label = unaryLabel(func, operand.label);
  }

  function GroupNode(inner) {
    this.inner = inner;
    this.label = '(' + inner.label + ')';
  }

  function BinaryNode(op, left, right) {
    this.op = op;
    this.left = left;
    this.right = right;
    this.label = left.label + ' ' + (OP_DISPLAY[op] || op) + ' ' + right.label;
  }

  function isNode(tok) {
    return tok !== null && typeof tok === 'object' && typeof tok.label === 'string';
  }

  // -------------------------------------------------------------------
  // Arithmetic with dynamic precision
  // -------------------------------------------------------------------

  function addSub(a, b, decimals, subtract) {
    var tdp = targetDp(decimals);
    if (a.isZero() && b.isZero()) return new Decimal(0);
    var eEst = Math.max(adjusted(a), adjusted(b)) + 2;
    var prec = checkPrecision(precForExp(tdp, eEst));
    setPrecision(prec);
    try {
      return subtract ? a.minus(b) : a.plus(b);
    } catch (err) {
      throw new CalcError('Rechenfehler: ' + err.message);
    }
  }

  function mul(a, b, decimals) {
    var tdp = targetDp(decimals);
    if (a.isZero() || b.isZero()) return new Decimal(0);
    var eEst = adjusted(a) + adjusted(b) + 3;
    var prec = checkPrecision(precForExp(tdp, eEst));
    setPrecision(prec);
    try {
      return a.times(b);
    } catch (err) {
      throw new CalcError('Rechenfehler: ' + err.message);
    }
  }

  function div(a, b, decimals) {
    var tdp = targetDp(decimals);
    if (b.isZero()) throw new CalcError('Division durch null.');
    if (a.isZero()) return new Decimal(0);
    var eEst = adjusted(a) - adjusted(b) + 3;
    var prec = checkPrecision(precForExp(tdp, eEst));
    setPrecision(prec);
    try {
      return a.div(b);
    } catch (err) {
      throw new CalcError('Rechenfehler: ' + err.message);
    }
  }

  function mod(a, b, decimals) {
    var tdp = targetDp(decimals);
    if (b.isZero()) throw new CalcError('Modulo durch null.');
    var eEst = Math.max(adjusted(a), adjusted(b), 0) + 2;
    var prec = checkPrecision(Math.max(tdp + eEst + CALC_EXTRA, 64));
    setPrecision(prec);
    try {
      return Decimal.mod(a, b);
    } catch (err) {
      throw new CalcError('Rechenfehler: ' + err.message);
    }
  }

  function power(a, b, decimals) {
    var tdp = targetDp(decimals);
    if (b.isZero()) return new Decimal(1);
    if (a.isZero()) {
      if (b.isPositive()) return new Decimal(0);
      throw new CalcError('0 hoch einer negativen Zahl ist nicht definiert.');
    }
    if (a.isNegative() && !b.isInteger()) {
      throw new CalcError('Negative Basis mit nicht ganzzahligem Exponenten.');
    }

    var absA = a.abs();
    setPrecision(48);
    var lnA = Decimal.ln(absA);
    var lnNumber = finiteNumber(lnA);
    var log10A = lnNumber / Math.LN10;
    var bNumber = finiteNumber(b);
    if (!isFiniteNumber(log10A) || !isFiniteNumber(bNumber)) {
      throw new CalcError('Ergebnis zu groß für die Berechnung.');
    }
    var log10Res = log10A * bNumber;
    if (!isFiniteNumber(log10Res) || Math.abs(log10Res) > MAX_CALC_PREC) {
      throw new CalcError('Ergebnis zu groß für die Berechnung.');
    }
    var eEst = Math.floor(log10Res) + 2;
    var prec = checkPrecision(precForExp(tdp, eEst, 24));
    setPrecision(prec);
    var res;
    try {
      res = Decimal.pow(a, b);
    } catch (err) {
      throw new CalcError('Potenzfehler: ' + err.message);
    }
    if (res.isNaN()) throw new CalcError('Potenzfehler.');
    return ensureFinite(res, 'Potenzfehler.');
  }

  function expFunc(x, decimals) {
    var tdp = targetDp(decimals);
    if (x.isZero()) return new Decimal(1);
    var fx = finiteNumber(x);
    if (!isFiniteNumber(fx)) throw new CalcError('Ergebnis zu groß für die Berechnung.');
    var eEst = Math.floor(fx / Math.LN10) + 2;
    var prec = checkPrecision(precForExp(tdp, eEst, 20));
    setPrecision(prec);
    var res;
    try {
      res = Decimal.exp(x);
    } catch (err) {
      throw new CalcError('Exponentialfehler: ' + err.message);
    }
    return ensureFinite(res, 'Exponentialfehler.');
  }

  function sqrtFunc(x, decimals) {
    var tdp = targetDp(decimals);
    if (x.isNegative()) throw new CalcError('Wurzel aus einer negativen Zahl.');
    if (x.isZero()) return new Decimal(0);
    var eEst = Math.floor(adjusted(x) / 2) + 2;
    var prec = checkPrecision(precForExp(tdp, eEst, 20));
    setPrecision(prec);
    var res;
    try {
      res = Decimal.sqrt(x);
    } catch (err) {
      throw new CalcError('Wurzelfehler: ' + err.message);
    }
    return ensureFinite(res, 'Wurzelfehler.');
  }

  function log10Func(x, decimals) {
    var tdp = targetDp(decimals);
    if (x.isNegative() || x.isZero()) {
      throw new CalcError('Logarithmus von null oder einer negativen Zahl.');
    }
    var prec = checkPrecision(Math.max(tdp + 80, 96));
    setPrecision(prec);
    var res;
    try {
      res = Decimal.log10(x);
    } catch (err) {
      throw new CalcError('Logarithmusfehler: ' + err.message);
    }
    return ensureFinite(res, 'Logarithmusfehler.');
  }

  function lnFunc(x, decimals) {
    var tdp = targetDp(decimals);
    if (x.isNegative() || x.isZero()) {
      throw new CalcError('Logarithmus von null oder einer negativen Zahl.');
    }
    var prec = checkPrecision(Math.max(tdp + 80, 96));
    setPrecision(prec);
    var res;
    try {
      res = Decimal.ln(x);
    } catch (err) {
      throw new CalcError('Logarithmusfehler: ' + err.message);
    }
    return ensureFinite(res, 'Logarithmusfehler.');
  }

  function pow10Func(x, decimals) {
    var tdp = targetDp(decimals);
    if (x.isZero()) return new Decimal(1);

    if (x.isInteger()) {
      var n = finiteNumber(x);
      if (!isFiniteNumber(n) || Math.abs(n) > 100000) {
        throw new CalcError('Ergebnis zu groß für die Berechnung.');
      }
      setPrecision(Math.max(tdp + Math.max(n, 0) + 16, 64));
      return new Decimal('1e' + Math.floor(n));
    }

    var fx = finiteNumber(x);
    if (!isFiniteNumber(fx)) throw new CalcError('Ergebnis zu groß für die Berechnung.');
    var eEst = Math.floor(fx) + 2;
    var prec = checkPrecision(precForExp(tdp, eEst, 20));
    setPrecision(prec);
    try {
      var ln10 = Decimal.ln(10);
      var arg = x.times(ln10);
      var res = Decimal.exp(arg);
      return ensureFinite(res, 'Potenzfehler.');
    } catch (err) {
      if (isCalcError(err)) throw err;
      throw new CalcError('Potenzfehler: ' + err.message);
    }
  }

  function factorialFunc(x, decimals) {
    if (x.isNegative() || !x.isInteger()) {
      throw new CalcError('Fakultät nur für ganze Zahlen ab 0.');
    }
    var n = finiteNumber(x);
    if (!isFiniteNumber(n) || n > MAX_FACTORIAL) {
      throw new CalcError('Fakultät nur bis ' + MAX_FACTORIAL + ' unterstützt.');
    }
    n = Math.floor(n);
    if (typeof BigInt === 'function') {
      var result = BigInt(1);
      var limit = BigInt(n);
      for (var i = BigInt(2); i <= limit; i += BigInt(1)) result *= i;
      return new Decimal(result.toString());
    }
    // Fallback for older WebViews without BigInt: exact Decimal loop with
    // enough significant digits to hold the integer result.
    var digits = n < 2 ? 1 : Math.ceil((n * Math.log(n / Math.E) + 0.5 * Math.log(2 * Math.PI * n)) / Math.LN10) + 32;
    setPrecision(Math.max(digits, targetDp(decimals)));
    var value = new Decimal(1);
    for (var j = 2; j <= n; j++) value = value.times(j);
    return value;
  }

  // -------------------------------------------------------------------
  // Trigonometry / hyperbolic functions
  // -------------------------------------------------------------------

  function angleToRadians(x, mode, decimals) {
    var tdp = targetDp(decimals);
    var p = tdp + 80;
    if (x.isZero()) return new Decimal(0);

    if (mode === 'DEG' || mode === 'GRAD') {
      var period = new Decimal(mode === 'DEG' ? 360 : 400);
      var ex = adjusted(x);
      if (Math.abs(ex) > 10000) {
        throw new CalcError('Winkel zu groß für die Trigonometrie.');
      }
      var digits = (typeof x.precision === 'function') ? x.precision() : x.toString().length;
      var redPrec = Math.max(64, digits + Math.abs(ex) + 48);
      setPrecision(redPrec);
      var rem = Decimal.mod(x, period);
      if (rem.isNegative()) rem = rem.plus(period);
      var half = period.div(2);
      if (rem.gt(half)) rem = rem.minus(period);

      setPrecision(p + 16);
      var pi = piDecimal(p + 32);
      var denom = new Decimal(mode === 'DEG' ? 180 : 200);
      return rem.times(pi).div(denom);
    }

    var exRad = adjusted(x);
    if (Math.abs(exRad) > 10000) {
      throw new CalcError('Winkel zu groß für die Trigonometrie.');
    }
    var piPrec = p + Math.max(0, exRad + 1) + 48;
    var piRad = piDecimal(piPrec);
    setPrecision(piPrec);
    var twoPi = piRad.times(2);
    var quotient = x.div(twoPi);
    var n = quotient.round();
    return x.minus(n.times(twoPi));
  }

  function sin(x, mode, decimals) {
    var tdp = targetDp(decimals);
    var p = tdp + 80;
    var rad = angleToRadians(x, mode, decimals);
    setPrecision(p);
    var res = Decimal.sin(rad);
    return ensureFinite(res, 'Trigonometrie-Fehler.');
  }

  function cos(x, mode, decimals) {
    var tdp = targetDp(decimals);
    var p = tdp + 80;
    var rad = angleToRadians(x, mode, decimals);
    setPrecision(p);
    var res = Decimal.cos(rad);
    return ensureFinite(res, 'Trigonometrie-Fehler.');
  }

  function tan(x, mode, decimals) {
    var tdp = targetDp(decimals);
    var p = tdp + 80;
    var rad = angleToRadians(x, mode, decimals);
    setPrecision(p);
    var sinVal = Decimal.sin(rad);
    var cosVal = Decimal.cos(rad);
    ensureFinite(sinVal, 'Trigonometrie-Fehler.');
    ensureFinite(cosVal, 'Trigonometrie-Fehler.');
    if (cosVal.isZero()) {
      throw new CalcError('Tangens ist an diesem Winkel nicht definiert.');
    }
    var tinyExp = Math.max(40, Math.floor(p / 2));
    var tiny = new Decimal('1e-' + tinyExp);
    if (cosVal.abs().lt(tiny)) {
      throw new CalcError('Tangens ist an diesem Winkel nicht definiert.');
    }
    var eEst = adjusted(sinVal) - adjusted(cosVal) + 3;
    var prec = checkPrecision(precForExp(tdp, eEst, 16));
    setPrecision(prec);
    return sinVal.div(cosVal);
  }

  function fromRadians(rad, mode, decimals) {
    if (mode === 'RAD') return rad;
    var tdp = targetDp(decimals);
    var p = tdp + 80;
    var pi = piDecimal(p + 48);
    setPrecision(p + 16);
    if (mode === 'DEG') return rad.times(180).div(pi);
    return rad.times(200).div(pi);
  }

  function asin(x, mode, decimals) {
    if (x.lt(-1) || x.gt(1)) {
      throw new CalcError('sin⁻¹ ist nur für Werte zwischen −1 und 1 definiert.');
    }
    var tdp = targetDp(decimals);
    var p = tdp + 100;
    setPrecision(p);
    var rad = Decimal.asin(x);
    ensureFinite(rad, 'Trigonometrie-Fehler.');
    return fromRadians(rad, mode, decimals);
  }

  function acos(x, mode, decimals) {
    if (x.lt(-1) || x.gt(1)) {
      throw new CalcError('cos⁻¹ ist nur für Werte zwischen −1 und 1 definiert.');
    }
    var tdp = targetDp(decimals);
    var p = tdp + 100;
    setPrecision(p);
    var rad = Decimal.acos(x);
    ensureFinite(rad, 'Trigonometrie-Fehler.');
    return fromRadians(rad, mode, decimals);
  }

  function atan(x, mode, decimals) {
    var tdp = targetDp(decimals);
    var p = tdp + 100;
    setPrecision(p);
    var rad = Decimal.atan(x);
    ensureFinite(rad, 'Trigonometrie-Fehler.');
    return fromRadians(rad, mode, decimals);
  }

  function hyperbolicPrecision(decimals, absX, extra) {
    var tdp = targetDp(decimals);
    var fx = finiteNumber(absX);
    if (!isFiniteNumber(fx)) throw new CalcError('Ergebnis zu groß für die Berechnung.');
    var eEst = Math.max(0, Math.floor(fx / Math.LN10) + 2);
    return checkPrecision(precForExp(tdp, eEst, extra || 80));
  }

  function sinh(x, decimals) {
    var prec = hyperbolicPrecision(decimals, x.abs(), 80);
    setPrecision(prec);
    var res = Decimal.sinh(x);
    return ensureFinite(res, 'Hyperbelfehler.');
  }

  function cosh(x, decimals) {
    var prec = hyperbolicPrecision(decimals, x.abs(), 80);
    setPrecision(prec);
    var res = Decimal.cosh(x);
    return ensureFinite(res, 'Hyperbelfehler.');
  }

  function tanh(x, decimals) {
    var tdp = targetDp(decimals);
    var prec = checkPrecision(precForExp(tdp, 0, 120));
    setPrecision(prec);
    var res = Decimal.tanh(x);
    return ensureFinite(res, 'Hyperbelfehler.');
  }

  function asinh(x, decimals) {
    var tdp = targetDp(decimals);
    var prec = checkPrecision(precForExp(tdp, 0, 140));
    setPrecision(prec);
    var res = Decimal.asinh(x);
    return ensureFinite(res, 'Hyperbelfehler.');
  }

  function acosh(x, decimals) {
    if (x.lt(1)) throw new CalcError('cosh⁻¹ ist nur für Werte ab 1 definiert.');
    var tdp = targetDp(decimals);
    var prec = checkPrecision(precForExp(tdp, 0, 140));
    setPrecision(prec);
    var res = Decimal.acosh(x);
    return ensureFinite(res, 'Hyperbelfehler.');
  }

  function atanh(x, decimals) {
    if (x.lt(-1) || x.gt(1) || x.abs().eq(1)) {
      throw new CalcError('tanh⁻¹ ist nur für Werte zwischen −1 und 1 (exklusiv) definiert.');
    }
    var tdp = targetDp(decimals);
    var prec = checkPrecision(precForExp(tdp, 0, 160));
    setPrecision(prec);
    var res = Decimal.atanh(x);
    return ensureFinite(res, 'Hyperbelfehler.');
  }

  // -------------------------------------------------------------------
  // Unary / binary operations
  // -------------------------------------------------------------------

  function applyUnary(func, x, decimals, angleMode) {
    if (func === 'neg') return x.negated();
    if (func === 'abs') return x.abs();
    if (func === 'sign') {
      if (x.isPositive()) return new Decimal(1);
      if (x.isNegative()) return new Decimal(-1);
      return new Decimal(0);
    }
    if (func === 'floor') return Decimal.floor(x);
    if (func === 'ceil') return Decimal.ceil(x);
    if (func === 'trunc') return Decimal.trunc(x);
    if (func === 'round') return Decimal.round(x);

    if (func === 'square') return mul(x, x, decimals);
    if (func === 'reciprocal') return div(new Decimal(1), x, decimals);
    if (func === 'sqrt') return sqrtFunc(x, decimals);
    if (func === 'factorial') return factorialFunc(x, decimals);
    if (func === 'exp') return expFunc(x, decimals);
    if (func === 'pow10') return pow10Func(x, decimals);
    if (func === 'log10') return log10Func(x, decimals);
    if (func === 'ln') return lnFunc(x, decimals);

    if (func === 'sin') return sin(x, angleMode, decimals);
    if (func === 'cos') return cos(x, angleMode, decimals);
    if (func === 'tan') return tan(x, angleMode, decimals);
    if (func === 'asin') return asin(x, angleMode, decimals);
    if (func === 'acos') return acos(x, angleMode, decimals);
    if (func === 'atan') return atan(x, angleMode, decimals);

    if (func === 'sinh') return sinh(x, decimals);
    if (func === 'cosh') return cosh(x, decimals);
    if (func === 'tanh') return tanh(x, decimals);
    if (func === 'asinh') return asinh(x, decimals);
    if (func === 'acosh') return acosh(x, decimals);
    if (func === 'atanh') return atanh(x, decimals);

    throw new CalcError('Unbekannte Funktion: ' + func);
  }

  function applyBinary(op, left, right, decimals) {
    if (op === '+') return addSub(left, right, decimals, false);
    if (op === '-') return addSub(left, right, decimals, true);
    if (op === '*') return mul(left, right, decimals);
    if (op === '/') return div(left, right, decimals);
    if (op === 'mod') return mod(left, right, decimals);
    if (op === '^') return power(left, right, decimals);
    throw new CalcError('Unbekannter Operator: ' + op);
  }

  function evalNode(node, decimals, angleMode) {
    if (decimals === undefined) decimals = DEFAULT_DECIMALS;
    if (angleMode === undefined) angleMode = 'DEG';
    if (node instanceof ValueNode) return node.value;
    if (node instanceof ConstantNode) {
      var tdp = targetDp(decimals);
      if (node.name === 'pi') return piDecimal(tdp + 16);
      if (node.name === 'e') return eDecimal(tdp + 16);
      throw new CalcError('Unbekannte Konstante: ' + node.name);
    }
    if (node instanceof NegNode) return evalNode(node.operand, decimals, angleMode).negated();
    if (node instanceof UnaryNode) {
      var operand = evalNode(node.operand, decimals, angleMode);
      return applyUnary(node.func, operand, decimals, angleMode);
    }
    if (node instanceof GroupNode) return evalNode(node.inner, decimals, angleMode);
    if (node instanceof BinaryNode) {
      var left = evalNode(node.left, decimals, angleMode);
      var right = evalNode(node.right, decimals, angleMode);
      return applyBinary(node.op, left, right, decimals);
    }
    throw new CalcError('Ungültiger Ausdruck.');
  }

  // -------------------------------------------------------------------
  // Parser
  // -------------------------------------------------------------------

  function Parser(tokens) {
    this.tokens = tokens.slice ? tokens.slice() : Array.prototype.slice.call(tokens);
    this.pos = 0;
  }

  Parser.prototype.peek = function () {
    return this.pos < this.tokens.length ? this.tokens[this.pos] : null;
  };

  Parser.prototype.next = function () {
    var tok = this.peek();
    if (tok === null) throw new CalcError('Unvollständiger Ausdruck.');
    this.pos++;
    return tok;
  };

  Parser.prototype.parse = function () {
    if (!this.tokens.length) throw new CalcError('Ausdruck ist leer.');
    var node = this.parseSum();
    if (this.pos < this.tokens.length) throw new CalcError('Ungültiger Ausdruck.');
    return node;
  };

  Parser.prototype.parseSum = function () {
    var node = this.parseTerm();
    var tok = this.peek();
    while (tok === '+' || tok === '-') {
      var op = this.next();
      var right = this.parseTerm();
      node = new BinaryNode(op, node, right);
      tok = this.peek();
    }
    return node;
  };

  Parser.prototype.parseTerm = function () {
    var node = this.parsePower();
    var tok = this.peek();
    while (tok === '*' || tok === '/' || tok === 'mod') {
      var op = this.next();
      var right = this.parsePower();
      node = new BinaryNode(op, node, right);
      tok = this.peek();
    }
    return node;
  };

  Parser.prototype.parsePower = function () {
    var node = this.parsePrimary();
    if (this.peek() === '^') {
      this.next();
      var right = this.parsePower();
      node = new BinaryNode('^', node, right);
    }
    return node;
  };

  Parser.prototype.parsePrimary = function () {
    var tok = this.peek();
    if (tok === null) throw new CalcError('Unvollständiger Ausdruck.');
    if (tok === '(') {
      this.next();
      var inner = this.parseSum();
      return new GroupNode(inner);
    }
    if (isNode(tok)) {
      this.next();
      return tok;
    }
    throw new CalcError('Unvollständiger Ausdruck.');
  };

  function parseTokensToAst(tokens) {
    return new Parser(tokens).parse();
  }

  // -------------------------------------------------------------------
  // Formatting (comma decimal separator, trailing zeros trimmed)
  // -------------------------------------------------------------------

  function trimFixedString(s) {
    if (s.indexOf('.') >= 0) {
      s = s.replace(/0+$/, '');
      if (s.slice(-1) === '.') s = s.slice(0, -1);
    }
    return s;
  }

  function formatFixed(value, decimals) {
    if (value.isNaN()) return 'NaN';
    if (!value.isFinite()) return value.toString();
    if (value.isZero()) return '0';
    setRounding();
    var s = value.toFixed(decimals);
    // -0.000… -> 0
    if (/^-0(\.0*)?$/.test(s)) return '0';
    s = trimFixedString(s);
    return s.replace('.', ',');
  }

  function formatScientific(value, decimals) {
    if (value.isNaN()) return 'NaN';
    if (!value.isFinite()) return value.toString();
    if (value.isZero()) return '0';
    setRounding();
    var s = value.toExponential(decimals);
    var m = /^([^eE]+)([eE][+-]?\d+)$/.exec(s);
    if (!m) return s.replace('.', ',');
    var mant = trimFixedString(m[1]);
    if (/^-0$/.test(mant)) return '0';
    mant = mant.replace('.', ',');
    var expPart = m[2].toLowerCase();
    return mant + expPart;
  }

  function formatDecimal(value, decimals, scientific) {
    if (decimals === undefined) decimals = DEFAULT_DECIMALS;
    if (scientific) return formatScientific(value, decimals);
    return formatFixed(value, decimals);
  }

  function displayRaw(raw) {
    return raw.replace('.', ',');
  }

  // -------------------------------------------------------------------
  // CalculatorModel (state + input handling)
  // -------------------------------------------------------------------

  function HistoryEntry(ast, timestamp) {
    this.ast = ast;
    this.timestamp = timestamp || 0;
  }

  function CalculatorModel(decimals, angleMode, scientific) {
    this.decimals = Math.max(MIN_DECIMALS, Math.min(MAX_DECIMALS, Math.floor(decimals === undefined ? DEFAULT_DECIMALS : decimals)));
    this.angleMode = (angleMode && ANGLE_MODES.indexOf(angleMode) >= 0) ? angleMode : 'DEG';
    this.scientific = !!scientific;
    this.secondMode = false;

    this.tokens = [];
    this.currentText = '0';
    this.expressionOverride = null;
    this.errorMessage = null;

    this.lastAst = null;
    this.lastResult = null;
    this.repeatOp = null;
    this.repeatOperand = null;
    this._repeatReady = false;
    this._resultTokenFromLastAst = false;

    this.memoryNode = null;
    this.history = [];
  }

  CalculatorModel.prototype._clearError = function () {
    this.errorMessage = null;
  };

  CalculatorModel.prototype._invalidateRepeat = function () {
    this._repeatReady = false;
  };

  CalculatorModel.prototype._setError = function (text) {
    this.errorMessage = text.indexOf('Fehler:') === 0 ? text : ('Fehler: ' + text);
  };

  CalculatorModel.prototype._finalizeCurrent = function () {
    if (this.currentText === null) return null;
    var raw = this.currentText;
    var value = parseRawNumber(raw);
    var label = displayRaw(raw);
    var node = new ValueNode(value, label);
    this.tokens.push(node);
    this.currentText = null;
    return node;
  };

  CalculatorModel.prototype._replaceActiveOperand = function (node) {
    if (this.currentText !== null) {
      this.currentText = null;
      this.tokens.push(node);
    } else if (this.tokens.length && isNode(this.tokens[this.tokens.length - 1])) {
      this.tokens[this.tokens.length - 1] = node;
    } else {
      this.tokens.push(node);
    }
  };

  CalculatorModel.prototype._currentDisplayNode = function () {
    if (this.currentText !== null) {
      try {
        return new ValueNode(parseRawNumber(this.currentText), displayRaw(this.currentText));
      } catch (err) {
        return null;
      }
    }
    for (var i = this.tokens.length - 1; i >= 0; i--) {
      if (isNode(this.tokens[i])) return this.tokens[i];
    }
    return null;
  };

  CalculatorModel.prototype.inputDigit = function (digit) {
    this._clearError();
    this.expressionOverride = null;
    this._invalidateRepeat();
    this._resultTokenFromLastAst = false;

    if (typeof digit !== 'string' || digit.length !== 1 || '0123456789'.indexOf(digit) < 0) return;

    if (this.currentText !== null) {
      var raw = this.currentText;
      if (raw === '0' || raw === '-0') {
        if (digit === '0') return;
        raw = (raw.slice(0, 1) === '-' ? '-' : '') + digit;
        this.currentText = raw;
        return;
      }
      if (raw.indexOf('.') >= 0) {
        var frac = raw.split('.')[1];
        if (frac.length >= this.decimals) return;
      }
      var digitsOnly = raw.replace(/[^0-9]/g, '');
      if (digitsOnly.length >= MAX_INPUT_DIGITS) return;
      this.currentText = raw + digit;
      return;
    }

    if (this.tokens.length && isNode(this.tokens[this.tokens.length - 1])) {
      this.tokens.pop();
    }
    this.currentText = digit;
  };

  CalculatorModel.prototype.inputDecimal = function () {
    this._clearError();
    this.expressionOverride = null;
    this._invalidateRepeat();
    this._resultTokenFromLastAst = false;

    if (this.decimals <= 0) return;
    if (this.currentText !== null) {
      if (this.currentText.indexOf('.') < 0) this.currentText += '.';
      return;
    }
    if (this.tokens.length && isNode(this.tokens[this.tokens.length - 1])) {
      this.tokens.pop();
    }
    this.currentText = '0.';
  };

  CalculatorModel.prototype.toggleSign = function () {
    this._clearError();
    this.expressionOverride = null;
    this._invalidateRepeat();
    this._resultTokenFromLastAst = false;

    if (this.currentText !== null) {
      if (this.currentText.slice(0, 1) === '-') {
        this.currentText = this.currentText.slice(1);
      } else {
        this.currentText = '-' + this.currentText;
      }
      return;
    }

    if (this.tokens.length && isNode(this.tokens[this.tokens.length - 1])) {
      var last = this.tokens[this.tokens.length - 1];
      if (last instanceof NegNode) {
        this.tokens[this.tokens.length - 1] = last.operand;
      } else {
        this.tokens[this.tokens.length - 1] = new NegNode(last);
      }
      return;
    }
    this.currentText = '-0';
  };

  CalculatorModel.prototype.inputOperator = function (op) {
    if (OPERATORS.indexOf(op) < 0) return;
    this._clearError();
    this.expressionOverride = null;
    this._invalidateRepeat();
    this._resultTokenFromLastAst = false;

    if (this.currentText !== null) {
      try {
        this._finalizeCurrent();
      } catch (err) {
        this._setError(err.message);
        return;
      }
    }

    if (this.tokens.length && typeof this.tokens[this.tokens.length - 1] === 'string' &&
        OPERATORS.indexOf(this.tokens[this.tokens.length - 1]) >= 0) {
      this.tokens[this.tokens.length - 1] = op;
      this.currentText = null;
      return;
    }

    if (!this.tokens.length) {
      this.tokens.push(new ValueNode(new Decimal(0), '0'));
    } else if (this.tokens[this.tokens.length - 1] === '(') {
      this.tokens.push(new ValueNode(new Decimal(0), '0'));
    }

    this.tokens.push(op);
    this.currentText = null;
  };

  CalculatorModel.prototype.openParen = function () {
    this._clearError();
    this.expressionOverride = null;
    this._invalidateRepeat();
    this._resultTokenFromLastAst = false;

    var raw = this.currentText;
    if (raw !== null) {
      var isZero = raw === '0' || raw === '-0';
      var precededByOpen = false;
      if (this.tokens.length) {
        var lastTok = this.tokens[this.tokens.length - 1];
        precededByOpen = lastTok === '(' || (typeof lastTok === 'string' && OPERATORS.indexOf(lastTok) >= 0);
      }
      if (isZero && (!this.tokens.length || precededByOpen)) {
        this.currentText = null;
        this.tokens.push('(');
        return;
      }
      try {
        this._finalizeCurrent();
      } catch (err) {
        this._setError(err.message);
        return;
      }
    }

    if (this.tokens.length && isNode(this.tokens[this.tokens.length - 1])) {
      this.tokens.push('*');
    }
    this.tokens.push('(');
    this.currentText = null;
  };

  CalculatorModel.prototype.closeParen = function () {
    this._clearError();
    this.expressionOverride = null;
    this._invalidateRepeat();
    this._resultTokenFromLastAst = false;

    var openIndex = -1;
    for (var i = 0; i < this.tokens.length; i++) {
      if (this.tokens[i] === '(') openIndex = i;
    }
    if (openIndex < 0) {
      this._setError('Keine passende öffnende Klammer.');
      return;
    }

    if (this.currentText !== null) {
      try {
        this._finalizeCurrent();
      } catch (err) {
        this._setError(err.message);
        return;
      }
    }

    var segment = this.tokens.slice(openIndex + 1);
    if (!segment.length) {
      this._setError('Leere Klammer.');
      return;
    }
    try {
      var inner = parseTokensToAst(segment);
    } catch (err) {
      this._setError(err.message);
      return;
    }
    var replacement = [new GroupNode(inner)];
    Array.prototype.splice.apply(this.tokens, [openIndex, this.tokens.length - openIndex].concat(replacement));
    this.currentText = null;
  };

  CalculatorModel.prototype.applyUnary = function (func) {
    this._clearError();
    this.expressionOverride = null;
    this._invalidateRepeat();
    this._resultTokenFromLastAst = false;

    var operand = null;
    if (this.currentText !== null) {
      try {
        operand = this._finalizeCurrent();
      } catch (err) {
        this._setError(err.message);
        return;
      }
    } else if (this.tokens.length && isNode(this.tokens[this.tokens.length - 1])) {
      operand = this.tokens[this.tokens.length - 1];
    } else {
      operand = new ValueNode(new Decimal(0), '0');
      this.tokens.push(operand);
    }

    var node = new UnaryNode(func, operand);
    if (this.tokens.length && isNode(this.tokens[this.tokens.length - 1])) {
      this.tokens[this.tokens.length - 1] = node;
    } else {
      this.tokens.push(node);
    }
    this.currentText = null;
  };

  CalculatorModel.prototype.insertConstant = function (name) {
    this._clearError();
    this.expressionOverride = null;
    this._invalidateRepeat();
    this._resultTokenFromLastAst = false;
    this._replaceActiveOperand(new ConstantNode(name));
  };

  // -- Memory -----------------------------------------------------------

  CalculatorModel.prototype.hasMemory = function () {
    return this.memoryNode !== null;
  };

  CalculatorModel.prototype.memoryStore = function () {
    this._clearError();
    this._invalidateRepeat();
    var node = this._currentDisplayNode();
    if (node === null) node = new ValueNode(new Decimal(0), '0');
    this.memoryNode = node;
  };

  CalculatorModel.prototype.memoryClear = function () {
    this._clearError();
    this.memoryNode = null;
  };

  CalculatorModel.prototype._memoryAddendNode = function () {
    var node = this._currentDisplayNode();
    return node !== null ? node : new ValueNode(new Decimal(0), '0');
  };

  CalculatorModel.prototype.memoryAdd = function () {
    this._clearError();
    this._invalidateRepeat();
    var current = this._memoryAddendNode();
    if (this.memoryNode === null) {
      this.memoryNode = current;
    } else {
      this.memoryNode = new BinaryNode('+', this.memoryNode, current);
    }
  };

  CalculatorModel.prototype.memorySubtract = function () {
    this._clearError();
    this._invalidateRepeat();
    var current = this._memoryAddendNode();
    if (this.memoryNode === null) {
      this.memoryNode = new NegNode(current);
    } else {
      this.memoryNode = new BinaryNode('-', this.memoryNode, current);
    }
  };

  CalculatorModel.prototype.memoryRecall = function () {
    this._clearError();
    this.expressionOverride = null;
    this._invalidateRepeat();
    this._resultTokenFromLastAst = false;
    if (this.memoryNode !== null) {
      this._replaceActiveOperand(this.memoryNode);
    }
  };

  CalculatorModel.prototype.memoryValueText = function () {
    if (this.memoryNode === null) return '';
    try {
      var val = evalNode(this.memoryNode, this.decimals, this.angleMode);
      return formatDecimal(val, this.decimals, this.scientific);
    } catch (err) {
      if (isCalcError(err)) return 'Fehler: ' + err.message;
      return 'Fehler: ' + err.message;
    }
  };

  // -- Evaluation / clear ----------------------------------------------

  CalculatorModel.prototype.equals = function () {
    var repeatReady = this._repeatReady;
    this._clearError();
    this._repeatReady = false;
    this._resultTokenFromLastAst = false;

    if (repeatReady &&
        this.currentText === null &&
        this.tokens.length === 1 &&
        this.tokens[0] instanceof ValueNode &&
        this.repeatOp !== null &&
        this.repeatOperand !== null) {
      var leftNode = this.tokens[0];
      var repeatAst = new BinaryNode(this.repeatOp, leftNode, this.repeatOperand);
      this.expressionOverride = repeatAst.label + ' =';
      var repeatResult;
      try {
        repeatResult = evalNode(repeatAst, this.decimals, this.angleMode);
      } catch (err) {
        this._setError(err.message);
        this.lastAst = repeatAst;
        this.lastResult = null;
        this._repeatReady = false;
        return;
      }
      this.tokens = [new ValueNode(repeatResult, formatDecimal(repeatResult, this.decimals, this.scientific))];
      this.currentText = null;
      this.lastAst = repeatAst;
      this.lastResult = repeatResult;
      this._resultTokenFromLastAst = true;
      this.history.push(new HistoryEntry(repeatAst, Date.now()));
      this._repeatReady = true;
      return;
    }

    if (this.currentText !== null) {
      try {
        this._finalizeCurrent();
      } catch (err) {
        this._setError(err.message);
        return;
      }
    }

    if (!this.tokens.length) {
      this.tokens.push(new ValueNode(new Decimal(0), '0'));
    }

    if (typeof this.tokens[this.tokens.length - 1] === 'string' &&
        OPERATORS.indexOf(this.tokens[this.tokens.length - 1]) >= 0) {
      var previousNode = null;
      for (var i = this.tokens.length - 2; i >= 0; i--) {
        if (isNode(this.tokens[i])) {
          previousNode = this.tokens[i];
          break;
        }
      }
      if (previousNode === null) {
        this._setError('Unvollständiger Ausdruck.');
        return;
      }
      this.tokens.push(previousNode);
    }

    var ast;
    try {
      ast = parseTokensToAst(this.tokens);
    } catch (err) {
      this._setError(err.message);
      return;
    }

    this.expressionOverride = ast.label + ' =';
    var result;
    try {
      result = evalNode(ast, this.decimals, this.angleMode);
    } catch (err) {
      this._setError(err.message);
      this.lastAst = ast;
      this.lastResult = null;
      return;
    }

    this.tokens = [new ValueNode(result, formatDecimal(result, this.decimals, this.scientific))];
    this.currentText = null;
    this.lastAst = ast;
    this.lastResult = result;
    this._resultTokenFromLastAst = true;
    this.history.push(new HistoryEntry(ast, Date.now()));

    if (ast instanceof BinaryNode) {
      this.repeatOp = ast.op;
      this.repeatOperand = ast.right;
      this._repeatReady = true;
    } else {
      this.repeatOp = null;
      this.repeatOperand = null;
      this._repeatReady = false;
    }
  };

  CalculatorModel.prototype.clear = function () {
    this._clearError();
    this.tokens = [];
    this.currentText = '0';
    this.expressionOverride = null;
    this.lastAst = null;
    this.lastResult = null;
    this.repeatOp = null;
    this.repeatOperand = null;
    this._repeatReady = false;
    this._resultTokenFromLastAst = false;
  };

  CalculatorModel.prototype.clearEntry = function () {
    this._clearError();
    this.expressionOverride = null;
    this._repeatReady = false;
    this._resultTokenFromLastAst = false;

    if (this.currentText !== null) {
      this.currentText = '0';
      return;
    }
    if (this.tokens.length && isNode(this.tokens[this.tokens.length - 1])) {
      this.tokens[this.tokens.length - 1] = new ValueNode(new Decimal(0), '0');
    } else {
      this.currentText = '0';
    }
  };

  CalculatorModel.prototype.backspace = function () {
    this._clearError();
    this.expressionOverride = null;
    this._repeatReady = false;
    this._resultTokenFromLastAst = false;

    if (this.currentText !== null) {
      var raw = this.currentText;
      if (raw.length <= 1) raw = '0';
      else {
        raw = raw.slice(0, -1);
        if (raw === '' || raw === '-') raw = '0';
      }
      this.currentText = raw;
      return;
    }

    if (this.tokens.length && this.tokens[this.tokens.length - 1] instanceof ValueNode) {
      var node = this.tokens[this.tokens.length - 1];
      var label = node.label.replace(',', '.');
      if (label.indexOf('e') >= 0 || label.indexOf('E') >= 0) return;
      this.tokens.pop();
      if (label.length <= 1) label = '0';
      else {
        label = label.slice(0, -1);
        if (label === '' || label === '-') label = '0';
      }
      this.currentText = label;
    }
  };

  // -- Settings ---------------------------------------------------------

  CalculatorModel.prototype.setDecimals = function (decimals) {
    decimals = Math.floor(Number(decimals));
    if (!isFiniteNumber(decimals) || decimals < MIN_DECIMALS || decimals > MAX_DECIMALS) {
      throw new CalcError('Genauigkeit muss zwischen ' + MIN_DECIMALS + ' und ' + MAX_DECIMALS + ' liegen.');
    }
    this.decimals = decimals;
    this._clearError();
    this._refreshComputedResultToken();
  };

  CalculatorModel.prototype.setAngleMode = function (mode) {
    if (ANGLE_MODES.indexOf(mode) < 0) return;
    this.angleMode = mode;
    this._clearError();
    this._refreshComputedResultToken();
  };

  CalculatorModel.prototype.cycleAngleMode = function () {
    var idx = ANGLE_MODES.indexOf(this.angleMode);
    this.setAngleMode(ANGLE_MODES[(idx + 1) % ANGLE_MODES.length]);
  };

  CalculatorModel.prototype.setScientific = function (scientific) {
    this.scientific = !!scientific;
    this._clearError();
    this._refreshComputedResultToken();
  };

  CalculatorModel.prototype.toggleScientific = function () {
    this.setScientific(!this.scientific);
  };

  CalculatorModel.prototype.toggleSecond = function () {
    this.secondMode = !this.secondMode;
  };

  CalculatorModel.prototype._refreshComputedResultToken = function () {
    if (this._resultTokenFromLastAst &&
        this.lastAst !== null &&
        this.tokens.length >= 1 &&
        this.tokens[0] instanceof ValueNode &&
        this.currentText === null) {
      var result;
      try {
        result = evalNode(this.lastAst, this.decimals, this.angleMode);
      } catch (err) {
        this._setError(err.message);
        this.lastResult = null;
        return;
      }
      this.tokens[0] = new ValueNode(result, formatDecimal(result, this.decimals, this.scientific));
      this.lastResult = result;
    }
  };

  // -- Display strings --------------------------------------------------

  CalculatorModel.prototype.mainDisplayText = function () {
    if (this.errorMessage !== null) return this.errorMessage;

    if (this.currentText !== null) {
      return displayRaw(this.currentText);
    }

    var node = this._currentDisplayNode();
    if (node === null) return '0';
    try {
      var value = evalNode(node, this.decimals, this.angleMode);
      return formatDecimal(value, this.decimals, this.scientific);
    } catch (err) {
      this._setError(err.message);
      return this.errorMessage || ('Fehler: ' + err.message);
    }
  };

  CalculatorModel.prototype.expressionText = function () {
    if (this.expressionOverride !== null) return this.expressionOverride;

    if (!this.tokens.length && this.currentText !== null) return '';

    var text = '';
    for (var i = 0; i < this.tokens.length; i++) {
      var tok = this.tokens[i];
      if (tok === '(') {
        if (text && !/ $/.test(text) && text.slice(-1) !== '(') text += ' ';
        text += '(';
      } else if (typeof tok === 'string' && OPERATORS.indexOf(tok) >= 0) {
        if (text && !/ $/.test(text)) text += ' ';
        text += (OP_DISPLAY[tok] || tok) + ' ';
      } else {
        var label = tok.label;
        if (text && !/ $/.test(text) && text.slice(-1) !== '(') text += ' ';
        text += label;
      }
    }

    if (this.currentText !== null) {
      var raw = displayRaw(this.currentText);
      if (text && !/ $/.test(text) && text.slice(-1) !== '(') text += ' ';
      text += raw;
    }
    return text;
  };

  CalculatorModel.prototype.hasError = function () {
    return this.errorMessage !== null;
  };

  CalculatorModel.prototype.copyDisplayText = function () {
    return this.mainDisplayText();
  };

  CalculatorModel.prototype.historyEntries = function () {
    return this.history.slice();
  };

  CalculatorModel.prototype.clearHistory = function () {
    this.history.length = 0;
  };

  CalculatorModel.prototype.formatHistoryEntry = function (entry) {
    var expression = entry.ast.label + ' =';
    var resultText;
    try {
      var result = evalNode(entry.ast, this.decimals, this.angleMode);
      resultText = formatDecimal(result, this.decimals, this.scientific);
    } catch (err) {
      resultText = 'Fehler: ' + err.message;
    }
    return [expression, resultText];
  };

  // Public API
  var api = {
    CalcError: CalcError,
    CalculatorModel: CalculatorModel,
    ValueNode: ValueNode,
    ConstantNode: ConstantNode,
    NegNode: NegNode,
    UnaryNode: UnaryNode,
    GroupNode: GroupNode,
    BinaryNode: BinaryNode,
    evalNode: evalNode,
    parseTokensToAst: parseTokensToAst,
    formatDecimal: formatDecimal,
    displayRaw: displayRaw,
    piDecimal: piDecimal,
    eDecimal: eDecimal,
    MAX_DECIMALS: MAX_DECIMALS,
    DEFAULT_DECIMALS: DEFAULT_DECIMALS,
    MIN_DECIMALS: MIN_DECIMALS,
    ANGLE_MODES: ANGLE_MODES
  };
  return api;
});
