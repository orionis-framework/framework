'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');

test('Temporary fork check - do not merge', () => {
  assert.equal('green', 'green');
});
