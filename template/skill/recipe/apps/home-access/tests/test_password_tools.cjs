const {test} = require('node:test');
const assert = require('node:assert/strict');
const {webcrypto} = require('node:crypto');
const {generate} = require('../src/HomeAccess/wwwroot/assets/password-tools.js');
test('generator accepts bounded lengths and requires a cryptographic source',()=>{
  for(const length of [16,24,64]) assert.equal(generate(length,webcrypto).length,length);
  for(const length of [0,15,65,20.5,NaN]) assert.throws(()=>generate(length,webcrypto),RangeError);
  assert.throws(()=>generate(24,{}));
});
test('generator consumes cryptographic bytes across the alphabet',()=>{
  const random={getRandomValues(bytes){bytes.fill(0);bytes[0]=255;return bytes;}};
  assert.equal(generate(16,random),'-'+'A'.repeat(15));
});
