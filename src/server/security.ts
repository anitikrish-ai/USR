import path from 'node:path';

export const ALLOWED_TARGETS = new Set([
  'linux',
  'linux-static',
  'android',
  'windows',
  'macos',
  'ios',
  'ipados',
  'wasm',
]);

export const ALLOWED_ARCHS = new Set(['x86_64', 'aarch64', 'arm64', 'armv7', 'wasm32']);
export const ALLOWED_PROFILES = new Set(['dev', 'balanced', 'release', 'size', 'perf']);
export const PROJECT_NAME_REGEX = /^[A-Za-z][A-Za-z0-9_-]{0,63}$/;
export const SHA256_REGEX = /^[a-fA-F0-9]{64}$/;

export function assertValidProjectName(name: unknown): string {
  if (typeof name !== 'string' || !PROJECT_NAME_REGEX.test(name.trim())) {
    throw new Error(
      'Invalid project name. Must start with a letter and contain only letters, digits, hyphens, or underscores (max 64 characters).'
    );
  }
  return name.trim();
}

export function assertAllowedTarget(target: unknown): string {
  if (typeof target !== 'string' || !ALLOWED_TARGETS.has(target)) {
    throw new Error(`Unsupported target: ${String(target)}`);
  }
  return target;
}

export function assertAllowedProfile(profile: unknown): string {
  if (typeof profile !== 'string' || !ALLOWED_PROFILES.has(profile)) {
    throw new Error(`Unsupported optimization profile: ${String(profile)}`);
  }
  return profile;
}

export function assertOptionalArch(arch: unknown): string | undefined {
  if (arch === undefined || arch === null || arch === '') return undefined;
  if (typeof arch !== 'string' || !ALLOWED_ARCHS.has(arch)) {
    throw new Error(`Unsupported architecture: ${String(arch)}`);
  }
  return arch;
}

export function confinePathToRoots(candidate: string, allowedRoots: string[]): string {
  if (!candidate || typeof candidate !== 'string' || candidate.includes('\0')) {
    throw new Error('Invalid filesystem path.');
  }
  const resolved = path.resolve(candidate);
  for (const root of allowedRoots) {
    const resolvedRoot = path.resolve(root);
    if (resolved === resolvedRoot || resolved.startsWith(resolvedRoot + path.sep)) {
      return resolved;
    }
  }
  throw new Error('Path resolves outside permitted workspace directories.');
}

export function assertSafeRelativeImportPath(relPath: string): string {
  if (!relPath || typeof relPath !== 'string' || relPath.includes('\0')) {
    throw new Error('Invalid relative file path.');
  }
  if (path.isAbsolute(relPath)) {
    throw new Error(`Absolute paths are not permitted: ${relPath}`);
  }
  const normalized = path.posix.normalize(relPath.replace(/\\/g, '/'));
  if (normalized.startsWith('..') || normalized.includes('/../') || normalized === '.') {
    throw new Error(`Path traversal rejected: ${relPath}`);
  }
  return normalized;
}

export function assertValidSdkInput(sdkIdOrUrl: unknown): string {
  if (typeof sdkIdOrUrl !== 'string' || !sdkIdOrUrl.trim() || sdkIdOrUrl.length > 512) {
    throw new Error('SDK identifier or HTTPS URL is required.');
  }
  const trimmed = sdkIdOrUrl.trim();
  if (/[\x00-\x1f\s;|&`$<>]/.test(trimmed)) {
    throw new Error('SDK identifier contains disallowed characters.');
  }
  return trimmed;
}

export function assertOptionalSha256(checksum: unknown): string | undefined {
  if (checksum === undefined || checksum === null || checksum === '') return undefined;
  if (typeof checksum !== 'string' || !SHA256_REGEX.test(checksum.trim())) {
    throw new Error('Checksum must be a valid 64-character SHA-256 hex digest.');
  }
  return checksum.trim().toLowerCase();
}
