import type { CompatibilityFinding, CompatibilityStatus, ValidationLevel } from '../types/usr';

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || Number.isNaN(bytes)) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatDurationMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || Number.isNaN(ms)) return '—';
  if (ms < 1000) return `${ms.toFixed(1)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

export function formatMemoryKb(kb: number | null | undefined): string {
  if (kb === null || kb === undefined || Number.isNaN(kb)) return '—';
  if (kb < 1024) return `${kb.toFixed(0)} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
}

export function formatTimestampShort(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function getCompatibilityTextClass(status: CompatibilityStatus | string): string {
  switch (status) {
    case 'SUPPORTED':
      return 'text-emerald-700 font-semibold';
    case 'PARTIALLY_SUPPORTED':
      return 'text-amber-700 font-semibold';
    case 'REQUIRES_ADAPTER':
      return 'text-blue-700 font-semibold';
    case 'UNSUPPORTED':
      return 'text-red-700 font-semibold';
    default:
      return 'text-slate-600 font-medium';
  }
}

export function getValidationTextClass(level: ValidationLevel | string): string {
  switch (level) {
    case 'VERIFIED':
      return 'text-emerald-700 font-semibold';
    case 'EXECUTED':
      return 'text-teal-700 font-semibold';
    case 'COMPILED':
      return 'text-blue-700 font-semibold';
    case 'BUILD_PLANNED':
      return 'text-amber-700 font-medium';
    default:
      return 'text-slate-600 font-medium';
  }
}

export function humanizeStatus(status: string): string {
  return status
    .toLowerCase()
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}

export function filterFindings(
  findings: CompatibilityFinding[],
  statusFilter: string,
  searchQuery: string
): CompatibilityFinding[] {
  const q = searchQuery.trim().toLowerCase();
  return findings.filter((f) => {
    if (statusFilter !== 'ALL' && f.status !== statusFilter) return false;
    if (!q) return true;
    return (
      f.symbol.toLowerCase().includes(q) ||
      f.file.toLowerCase().includes(q) ||
      f.message.toLowerCase().includes(q) ||
      f.recommendation.toLowerCase().includes(q)
    );
  });
}

export function computeSizeReductionPercent(baselineBytes: number | null, candidateBytes: number | null): number | null {
  if (!baselineBytes || !candidateBytes || baselineBytes <= 0) return null;
  return Math.round(((baselineBytes - candidateBytes) / baselineBytes) * 1000) / 10;
}
