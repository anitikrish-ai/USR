import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import {
  assertAllowedProfile,
  assertAllowedTarget,
  assertOptionalArch,
  assertOptionalSha256,
  assertSafeRelativeImportPath,
  assertValidProjectName,
  assertValidSdkInput,
  confinePathToRoots,
} from './security';

test('assertValidProjectName accepts clean identifiers and rejects injection attempts', () => {
  assert.equal(assertValidProjectName('MySwiftApp_01'), 'MySwiftApp_01');
  assert.throws(() => assertValidProjectName('../etc'));
  assert.throws(() => assertValidProjectName('app; rm -rf /'));
  assert.throws(() => assertValidProjectName('123InvalidStart'));
  assert.throws(() => assertValidProjectName(''));
});

test('confinePathToRoots enforces strict trailing path separator boundaries', () => {
  const base = path.resolve('/tmp/usr-root');
  const valid = path.join(base, 'projects', 'App');
  assert.equal(confinePathToRoots(valid, [base]), valid);
  // Sibling prefix attack (/tmp/usr-root-evil must be rejected!)
  assert.throws(() => confinePathToRoots('/tmp/usr-root-evil/file', [base]));
  assert.throws(() => confinePathToRoots('/tmp/usr-root/../etc/passwd', [base]));
});

test('assertSafeRelativeImportPath blocks traversal and absolute paths', () => {
  assert.equal(assertSafeRelativeImportPath('Sources/App/main.swift'), 'Sources/App/main.swift');
  assert.throws(() => assertSafeRelativeImportPath('/etc/passwd'));
  assert.throws(() => assertSafeRelativeImportPath('../../escape.swift'));
});

test('target, profile, arch, sdk, and sha256 validators enforce strict allowlists', () => {
  assert.equal(assertAllowedTarget('linux'), 'linux');
  assert.equal(assertAllowedTarget('wasm'), 'wasm');
  assert.throws(() => assertAllowedTarget('linux;whoami'));

  assert.equal(assertAllowedProfile('size'), 'size');
  assert.throws(() => assertAllowedProfile('ultra-fake'));

  assert.equal(assertOptionalArch('aarch64'), 'aarch64');
  assert.equal(assertOptionalArch(''), undefined);
  assert.throws(() => assertOptionalArch('mips64'));

  assert.equal(assertValidSdkInput('swift-6.0.3-static-linux'), 'swift-6.0.3-static-linux');
  assert.throws(() => assertValidSdkInput('sdk && id'));

  const validHash = 'a'.repeat(64);
  assert.equal(assertOptionalSha256(validHash), validHash);
  assert.throws(() => assertOptionalSha256('not-a-hash'));
});
