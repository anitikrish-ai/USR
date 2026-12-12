import test from 'node:test';
import assert from 'node:assert/strict';
import {
  computeSizeReductionPercent,
  filterFindings,
  formatBytes,
  formatDurationMs,
  formatMemoryKb,
  humanizeStatus,
} from './usrHelpers';
import type { CompatibilityFinding } from '../types/usr';

test('formatting helpers render exact tabular units', () => {
  assert.equal(formatBytes(512), '512 B');
  assert.equal(formatBytes(56176), '54.9 KB');
  assert.equal(formatBytes(2 * 1024 * 1024), '2.00 MB');
  assert.equal(formatBytes(null), '—');

  assert.equal(formatDurationMs(14.65), '14.7 ms');
  assert.equal(formatDurationMs(1423.56), '1.42 s');
  assert.equal(formatMemoryKb(41000), '40.0 MB');
  assert.equal(humanizeStatus('REQUIRES_ADAPTER'), 'Requires Adapter');
});

test('computeSizeReductionPercent accurately measures optimization savings', () => {
  assert.equal(computeSizeReductionPercent(275640, 56176), 79.6);
  assert.equal(computeSizeReductionPercent(0, 100), null);
  assert.equal(computeSizeReductionPercent(null, 100), null);
});

test('filterFindings filters by classification and keyword cleanly', () => {
  const sample: CompatibilityFinding[] = [
    {
      file: 'ContentView.swift',
      line: 2,
      symbol: 'import SwiftUI',
      category: 'Apple UI Framework',
      status: 'UNSUPPORTED',
      affected_targets: ['linux', 'android'],
      guarded_by_conditional: false,
      message: 'Unconditional import SwiftUI',
      recommendation: 'Extract portable business logic',
    },
    {
      file: 'ContentView.swift',
      line: 10,
      symbol: 'URLSession networking',
      category: 'Platform API Usage',
      status: 'REQUIRES_ADAPTER',
      affected_targets: ['linux'],
      guarded_by_conditional: false,
      message: 'URLSession requires FoundationNetworking',
      recommendation: 'Guard with canImport(FoundationNetworking)',
    },
  ];

  assert.equal(filterFindings(sample, 'ALL', '').length, 2);
  assert.equal(filterFindings(sample, 'UNSUPPORTED', '').length, 1);
  assert.equal(filterFindings(sample, 'ALL', 'urlsession').length, 1);
  assert.equal(filterFindings(sample, 'REQUIRES_ADAPTER', 'swiftui').length, 0);
});
