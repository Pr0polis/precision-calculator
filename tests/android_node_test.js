const selfTest = require('../android/assets/selftest.js');
const result = selfTest.runSelfTest();
console.log(`Android engine self-test: ${result.passed}/${result.total} passed, ${result.failed} failed`);
if (result.failed) {
  result.failures.slice(0, 20).forEach(function (f) {
    console.log(`  [${f.index}] ${f.label}`);
    console.log(`    GOT : ${f.got}`);
    console.log(`    REF : ${f.expected}`);
  });
}
process.exit(result.failed ? 1 : 0);
