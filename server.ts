import { execFile } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import express from 'express';
import {
  assertAllowedProfile,
  assertAllowedTarget,
  assertOptionalArch,
  assertOptionalSha256,
  assertSafeRelativeImportPath,
  assertValidProjectName,
  assertValidSdkInput,
  confinePathToRoots,
} from './src/server/security.ts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WORKSPACE_ROOT = __dirname;
const ALLOWED_ROOTS = [
  path.join(WORKSPACE_ROOT, 'projects'),
  path.join(WORKSPACE_ROOT, 'samples'),
  path.join(WORKSPACE_ROOT, 'adapters'),
];

function runUsrCli(args: string[], timeoutMs = 240_000): Promise<{ exitCode: number; json: unknown; raw: string }> {
  return new Promise((resolve) => {
    execFile(
      'python3',
      ['-m', 'usr_core.cli', '--json', ...args],
      {
        cwd: WORKSPACE_ROOT,
        timeout: timeoutMs,
        maxBuffer: 12 * 1024 * 1024,
        env: { ...process.env, USR_WORKSPACE_ROOT: WORKSPACE_ROOT },
      },
      (error, stdout, stderr) => {
        const raw = (stdout || '').trim();
        let parsed: unknown = null;
        try {
          parsed = raw ? JSON.parse(raw) : null;
        } catch {
          parsed = { ok: false, error: stderr || raw || (error ? error.message : 'Invalid CLI JSON output') };
        }
        const exitCode = error && typeof (error as { code?: number }).code === 'number'
          ? (error as { code: number }).code
          : error
            ? 1
            : 0;
        resolve({ exitCode, json: parsed, raw });
      }
    );
  });
}

function runPythonBridge(code: string, payload: unknown, timeoutMs = 60_000): Promise<{ ok: boolean; data: unknown }> {
  return new Promise((resolve) => {
    const child = execFile(
      'python3',
      ['-c', code],
      {
        cwd: WORKSPACE_ROOT,
        timeout: timeoutMs,
        maxBuffer: 12 * 1024 * 1024,
        env: { ...process.env, USR_WORKSPACE_ROOT: WORKSPACE_ROOT },
      },
      (error, stdout, stderr) => {
        const raw = (stdout || '').trim();
        try {
          const data = raw ? JSON.parse(raw) : { ok: false, error: stderr || error?.message || 'Empty response' };
          resolve({ ok: !error, data });
        } catch {
          resolve({ ok: false, data: { ok: false, error: stderr || raw || error?.message || 'Bridge error' } });
        }
      }
    );
    if (child.stdin) {
      child.stdin.write(JSON.stringify(payload));
      child.stdin.end();
    }
  });
}

function resolveProjectArg(projectRef: unknown): string {
  if (typeof projectRef !== 'string' || !projectRef.trim()) {
    throw new Error('Project path or name is required.');
  }
  const trimmed = projectRef.trim();
  if (path.isAbsolute(trimmed)) {
    return confinePathToRoots(trimmed, ALLOWED_ROOTS);
  }
  for (const root of ALLOWED_ROOTS) {
    const candidate = path.join(root, trimmed);
    if (fs.existsSync(candidate) && fs.statSync(candidate).isDirectory()) {
      return confinePathToRoots(candidate, ALLOWED_ROOTS);
    }
  }
  // Also allow workspace-relative path such as samples/USRCoreShowcase
  const relCandidate = path.resolve(WORKSPACE_ROOT, trimmed);
  return confinePathToRoots(relCandidate, ALLOWED_ROOTS);
}

async function createServer() {
  const app = express();
  app.use(express.json({ limit: '4mb' }));

  app.get('/api/health', (_req, res) => {
    res.json({ ok: true, service: 'usr-api-bridge' });
  });

  app.get('/api/info', async (_req, res) => {
    const r = await runUsrCli(['info']);
    res.status(r.exitCode === 0 ? 200 : 500).json(r.json);
  });

  app.get('/api/doctor', async (_req, res) => {
    const r = await runUsrCli(['doctor']);
    res.json(r.json);
  });

  app.get('/api/targets', async (_req, res) => {
    const r = await runUsrCli(['targets']);
    res.json(r.json);
  });

  app.get('/api/projects', async (_req, res) => {
    const r = await runUsrCli(['projects', 'list']);
    res.json(r.json);
  });

  app.post('/api/projects/init', async (req, res) => {
    try {
      const name = assertValidProjectName(req.body?.name);
      const template = req.body?.template === 'library' ? 'library' : 'executable';
      const force = Boolean(req.body?.force);
      const args = ['init', name, '--template', template];
      if (force) args.push('--force');
      const r = await runUsrCli(args);
      res.status(r.exitCode === 0 ? 201 : 400).json(r.json);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/projects/import', async (req, res) => {
    try {
      const name = assertValidProjectName(req.body?.name);
      const force = Boolean(req.body?.force);
      const rawFiles = req.body?.files;
      if (!rawFiles || typeof rawFiles !== 'object') {
        res.status(400).json({ ok: false, error: 'A files map ({ "Sources/App/main.swift": "..." }) is required.' });
        return;
      }
      const cleanFiles: Record<string, string> = {};
      for (const [k, v] of Object.entries(rawFiles as Record<string, unknown>)) {
        if (typeof v !== 'string') continue;
        const safeRel = assertSafeRelativeImportPath(k);
        cleanFiles[safeRel] = v;
      }
      if (Object.keys(cleanFiles).length === 0) {
        res.status(400).json({ ok: false, error: 'At least one Swift source file must be provided.' });
        return;
      }
      const bridge = await runPythonBridge(
        `import json, sys
from usr_core.project_manager import import_swift_project_from_files
payload = json.load(sys.stdin)
try:
    res = import_swift_project_from_files(payload["name"], payload["files"], force=bool(payload.get("force")))
    print(json.dumps(res))
except Exception as exc:
    print(json.dumps({"ok": False, "error": str(exc)}))
    sys.exit(1)`,
        { name, files: cleanFiles, force }
      );
      res.status(bridge.ok ? 201 : 400).json(bridge.data);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/projects/config', async (req, res) => {
    try {
      const projectPath = resolveProjectArg(req.body?.project);
      const targets = Array.isArray(req.body?.targets)
        ? (req.body.targets as unknown[]).map((t) => assertAllowedTarget(t))
        : undefined;
      const defaultProfile = req.body?.default_profile
        ? assertAllowedProfile(req.body.default_profile)
        : undefined;

      const bridge = await runPythonBridge(
        `import json, sys
from pathlib import Path
from usr_core.project_manager import update_project_config
payload = json.load(sys.stdin)
res = update_project_config(Path(payload["project"]), targets=payload.get("targets"), default_profile=payload.get("default_profile"))
print(json.dumps(res))`,
        { project: projectPath, targets, default_profile: defaultProfile }
      );
      res.status(bridge.ok ? 200 : 400).json(bridge.data);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/projects/resolve', async (req, res) => {
    try {
      const projectPath = resolveProjectArg(req.body?.project);
      const r = await runUsrCli(['projects', 'resolve', projectPath]);
      res.status(r.exitCode === 0 ? 200 : 400).json(r.json);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.get('/api/projects/export', async (req, res) => {
    try {
      const projectPath = resolveProjectArg(req.query.project);
      const bridge = await runPythonBridge(
        `import base64, io, json, sys, zipfile
from pathlib import Path
payload = json.load(sys.stdin)
proj = Path(payload["project"])
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for p in sorted(proj.rglob("*")):
        if p.is_file() and ".build" not in p.parts:
            zf.write(p, arcname=str(Path(proj.name) / p.relative_to(proj)))
print(json.dumps({"ok": True, "filename": f"{proj.name}-source.zip", "b64": base64.b64encode(buf.getvalue()).decode("ascii")}))`,
        { project: projectPath }
      );
      const data = bridge.data as { ok?: boolean; filename?: string; b64?: string; error?: string };
      if (!bridge.ok || !data.b64) {
        res.status(400).json({ ok: false, error: data.error || 'Failed to export project archive.' });
        return;
      }
      const zipBuffer = Buffer.from(data.b64, 'base64');
      res.setHeader('Content-Type', 'application/zip');
      res.setHeader('Content-Disposition', `attachment; filename="${data.filename}"`);
      res.send(zipBuffer);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/analyze', async (req, res) => {
    try {
      const projectPath = resolveProjectArg(req.body?.project);
      const args = ['analyze', projectPath];
      if (req.body?.target) {
        args.push('--target', assertAllowedTarget(req.body.target));
      }
      const r = await runUsrCli(args);
      res.status(r.exitCode === 0 ? 200 : 400).json(r.json);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/analyze/source', async (req, res) => {
    try {
      const source = req.body?.source;
      if (typeof source !== 'string' || !source.trim()) {
        res.status(400).json({ ok: false, error: 'Swift source text is required for snippet analysis.' });
        return;
      }
      const targetFilter = req.body?.target ? assertAllowedTarget(req.body.target) : null;
      const bridge = await runPythonBridge(
        `import json, sys
from usr_core.compatibility_engine import analyze_swift_source_text, _compute_target_matrix
payload = json.load(sys.stdin)
res = analyze_swift_source_text(payload["source"], virtual_filename="Snippet.swift", target_filter=payload.get("target"))
matrix = _compute_target_matrix(res["findings"], set())
recs = []
seen = set()
for f in res["findings"]:
    if f["recommendation"] not in seen:
        seen.add(f["recommendation"])
        recs.append({"symbol": f["symbol"], "status": f["status"], "recommendation": f["recommendation"]})
print(json.dumps({
    "project_name": "Inline Swift Snippet",
    "project_path": "Snippet.swift",
    "validation_level": "STATIC_CHECKED",
    "files_scanned": 1,
    "scanned_files": ["Snippet.swift"],
    "imported_modules": sorted({i["module"] for i in res["imports"]}),
    "features_detected": res["features"],
    "findings": res["findings"],
    "recommendations": recs,
    "target_compatibility": matrix,
    "summary": {
        "total_findings": len(res["findings"]),
        "unsupported_count": sum(1 for f in res["findings"] if f["status"] == "UNSUPPORTED"),
        "adapter_required_count": sum(1 for f in res["findings"] if f["status"] == "REQUIRES_ADAPTER"),
        "partial_count": sum(1 for f in res["findings"] if f["status"] == "PARTIALLY_SUPPORTED"),
        "not_verified_count": sum(1 for f in res["findings"] if f["status"] == "NOT_VERIFIED"),
    }
}))`,
        { source, target: targetFilter }
      );
      res.status(bridge.ok ? 200 : 400).json(bridge.data);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/build', async (req, res) => {
    try {
      const projectPath = resolveProjectArg(req.body?.project);
      const target = assertAllowedTarget(req.body?.target);
      const profile = assertAllowedProfile(req.body?.profile || 'balanced');
      const arch = assertOptionalArch(req.body?.arch);
      const args = ['build', projectPath, '--target', target, '--profile', profile];
      if (arch) args.push('--arch', arch);
      if (req.body?.run) args.push('--run');
      if (req.body?.plan_only) args.push('--plan-only');
      const r = await runUsrCli(args, 300_000);
      res.json(r.json);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/test', async (req, res) => {
    try {
      const projectPath = resolveProjectArg(req.body?.project);
      const r = await runUsrCli(['test', projectPath], 300_000);
      res.json(r.json);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/package', async (req, res) => {
    try {
      const projectPath = resolveProjectArg(req.body?.project);
      const target = assertAllowedTarget(req.body?.target || 'linux');
      const profile = assertAllowedProfile(req.body?.profile || 'release');
      const r = await runUsrCli(['package', projectPath, '--target', target, '--profile', profile], 300_000);
      res.json(r.json);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/clean', async (req, res) => {
    try {
      if (req.body?.all) {
        const r = await runUsrCli(['clean', '--all']);
        res.json(r.json);
        return;
      }
      const projectPath = resolveProjectArg(req.body?.project);
      const r = await runUsrCli(['clean', projectPath]);
      res.json(r.json);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.get('/api/sdks', async (_req, res) => {
    const r = await runUsrCli(['sdk', 'list']);
    res.json(r.json);
  });

  app.post('/api/sdks/install', async (req, res) => {
    try {
      const sdkId = assertValidSdkInput(req.body?.sdk_id);
      const checksum = assertOptionalSha256(req.body?.checksum);
      const args = ['sdk', 'install', sdkId];
      if (checksum) args.push('--checksum', checksum);
      const r = await runUsrCli(args, 300_000);
      res.status(r.exitCode === 0 ? 200 : 400).json(r.json);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.post('/api/benchmark', async (req, res) => {
    try {
      const projectPath = resolveProjectArg(req.body?.project);
      const target = assertAllowedTarget(req.body?.target || 'linux');
      const rawProfiles = Array.isArray(req.body?.profiles)
        ? (req.body.profiles as unknown[]).map((p) => assertAllowedProfile(p))
        : ['dev', 'release', 'size', 'perf'];
      const runs = Math.max(1, Math.min(Number(req.body?.runs) || 5, 15));
      const r = await runUsrCli(
        ['benchmark', projectPath, '--target', target, '--profiles', rawProfiles.join(','), '--runs', String(runs)],
        300_000
      );
      res.json(r.json);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.get('/api/settings', async (_req, res) => {
    const r = await runUsrCli(['config', 'show']);
    res.json(r.json);
  });

  app.put('/api/settings', async (req, res) => {
    try {
      const bridge = await runPythonBridge(
        `import json, sys
from usr_core.config import save_config
payload = json.load(sys.stdin)
print(json.dumps(save_config(payload)))`,
        req.body || {}
      );
      res.status(bridge.ok ? 200 : 400).json(bridge.data);
    } catch (err) {
      res.status(400).json({ ok: false, error: (err as Error).message });
    }
  });

  app.get('/api/release/download', (_req, res) => {
    const releaseZip = path.join(WORKSPACE_ROOT, 'dist-release', 'usr-release-v1.0.0.zip');
    if (!fs.existsSync(releaseZip)) {
      res.status(404).json({ ok: false, error: 'Release archive not built yet. Run scripts/build-release-zip.py.' });
      return;
    }
    res.setHeader('Content-Type', 'application/zip');
    res.setHeader('Content-Disposition', 'attachment; filename="usr-release-v1.0.0.zip"');
    res.sendFile(releaseZip);
  });

  if (process.env.NODE_ENV !== 'production') {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.join(WORKSPACE_ROOT, 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  const port = Number(process.env.PORT || 3000);
  app.listen(port, '0.0.0.0', () => {
    console.log(`USR Developer Dashboard & API listening on http://0.0.0.0:${port}`);
  });
}

createServer().catch((err) => {
  console.error('Failed to start USR server:', err);
  process.exit(1);
});
