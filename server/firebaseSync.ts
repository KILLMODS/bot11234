import { createHash, createSign } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { gunzipSync, gzipSync } from 'node:zlib';

interface ServiceAccountCreds {
  project_id: string;
  client_email: string;
  private_key: string;
}

interface FirestoreField {
  stringValue?: string;
  integerValue?: string;
  doubleValue?: number;
}

interface FirestoreDocResponse {
  fields?: Record<string, FirestoreField>;
}

const COLLECTION_NAME = 'telegram_scam_base';
const DOC_NAME = 'sqlite_database';

function base64Url(input: Buffer | string): string {
  const buf = typeof input === 'string' ? Buffer.from(input, 'utf8') : input;
  return buf.toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export class FirestoreDatabaseSync {
  private readonly rootDir: string;
  private readonly dbPath: string;
  private creds: ServiceAccountCreds | null = null;
  private accessToken: string | null = null;
  private tokenExpiryMs = 0;
  private lastPullAt = 0;
  private lastRemoteSha256 = '';
  private dirty = false;
  private syncInFlight: Promise<boolean> | null = null;

  constructor(rootDir: string, dbPath: string) {
    this.rootDir = rootDir;
    this.dbPath = dbPath;
    this.creds = this.loadCredentials();
  }

  private loadCredentials(): ServiceAccountCreds | null {
    const inlineJson = (process.env.FIREBASE_SERVICE_ACCOUNT_JSON || '').trim();
    if (inlineJson) {
      try {
        const parsed = JSON.parse(inlineJson) as ServiceAccountCreds;
        if (parsed.project_id && parsed.client_email && parsed.private_key) {
          return parsed;
        }
      } catch {
        // Ignore malformed env JSON and try files
      }
    }

    const candidates = [
      process.env.FIREBASE_SERVICE_ACCOUNT_PATH
        ? path.resolve(this.rootDir, process.env.FIREBASE_SERVICE_ACCOUNT_PATH)
        : '',
      path.resolve(this.rootDir, 'firebase-service-account.json'),
      path.resolve(this.rootDir, 'firebase_credentials.json'),
      path.resolve(this.rootDir, 'public/assets/aistudio/firebase-service-account_adc8a9ef.json'),
    ].filter(Boolean);

    for (const candidate of candidates) {
      try {
        if (fs.existsSync(candidate)) {
          const parsed = JSON.parse(fs.readFileSync(candidate, 'utf8')) as ServiceAccountCreds;
          if (parsed.project_id && parsed.client_email && parsed.private_key) {
            return parsed;
          }
        }
      } catch {
        // Try next candidate
      }
    }
    return null;
  }

  public isConfigured(): boolean {
    return this.creds !== null;
  }

  public markDirty(): void {
    this.dirty = true;
  }

  private async getAccessToken(): Promise<string | null> {
    if (!this.creds) return null;
    const now = Date.now();
    if (this.accessToken && this.tokenExpiryMs > now + 90_000) {
      return this.accessToken;
    }

    const iat = Math.floor(now / 1000);
    const header = base64Url(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
    const payload = base64Url(
      JSON.stringify({
        iss: this.creds.client_email,
        scope: 'https://www.googleapis.com/auth/datastore https://www.googleapis.com/auth/cloud-platform',
        aud: 'https://oauth2.googleapis.com/token',
        exp: iat + 3600,
        iat,
      }),
    );

    const signingInput = `${header}.${payload}`;
    const pemKey = this.creds.private_key.replace(/\\n/g, '\n');
    const signer = createSign('RSA-SHA256');
    signer.update(signingInput);
    signer.end();
    const signature = base64Url(signer.sign(pemKey));
    const assertion = `${signingInput}.${signature}`;

    const resp = await fetch('https://oauth2.googleapis.com/token', {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({
        grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer',
        assertion,
      }),
      signal: AbortSignal.timeout(12_000),
    });

    if (!resp.ok) {
      return null;
    }
    const data = (await resp.json()) as { access_token?: string; expires_in?: number };
    if (!data.access_token) return null;
    this.accessToken = data.access_token;
    this.tokenExpiryMs = now + Number(data.expires_in || 3600) * 1000 - 60_000;
    return this.accessToken;
  }

  private getDocUrl(): string {
    const projectId = this.creds?.project_id || 'proar-5a642';
    return `https://firestore.googleapis.com/v1/projects/${projectId}/databases/(default)/documents/${COLLECTION_NAME}/${DOC_NAME}`;
  }

  public async pullLatest(force = false): Promise<boolean> {
    if (!this.creds) return false;
    if (!force && this.dirty) return false;
    const now = Date.now();
    if (!force && this.lastPullAt > 0 && now - this.lastPullAt < 25_000) {
      return false;
    }
    if (this.syncInFlight) {
      return this.syncInFlight;
    }

    this.syncInFlight = (async () => {
      try {
        const token = await this.getAccessToken();
        if (!token) return false;

        const resp = await fetch(this.getDocUrl(), {
          headers: { Authorization: `Bearer ${token}` },
          signal: AbortSignal.timeout(15_000),
        });
        this.lastPullAt = Date.now();
        if (!resp.ok) return false;

        const doc = (await resp.json()) as FirestoreDocResponse;
        const fields = doc.fields;
        const b64 = fields?.data_gzip_b64?.stringValue;
        const remoteSha = fields?.sha256?.stringValue || '';
        if (!b64) return false;

        if (!force && remoteSha && remoteSha === this.lastRemoteSha256 && fs.existsSync(this.dbPath)) {
          return false;
        }

        const compressed = Buffer.from(b64, 'base64');
        const rawDb = gunzipSync(compressed);
        if (!rawDb.subarray(0, 16).equals(Buffer.from('SQLite format 3\0'))) {
          return false;
        }

        const tmpPath = `${this.dbPath}.pull_tmp`;
        fs.writeFileSync(tmpPath, rawDb);
        fs.renameSync(tmpPath, this.dbPath);

        // Remove stale WAL/SHM sidecars if replacing full snapshot
        for (const ext of ['-wal', '-shm']) {
          const sidecar = `${this.dbPath}${ext}`;
          if (fs.existsSync(sidecar)) {
            try {
              fs.unlinkSync(sidecar);
            } catch {
              // ignore
            }
          }
        }

        this.lastRemoteSha256 = remoteSha || createHash('sha256').update(rawDb).digest('hex');
        return true;
      } catch {
        return false;
      } finally {
        this.syncInFlight = null;
      }
    })();

    return this.syncInFlight;
  }

  public async pushSnapshot(rawDbBuffer: Buffer): Promise<boolean> {
    if (!this.creds) return false;
    if (!rawDbBuffer.subarray(0, 16).equals(Buffer.from('SQLite format 3\0'))) {
      return false;
    }

    try {
      const token = await this.getAccessToken();
      if (!token) return false;

      const compressed = gzipSync(rawDbBuffer, { level: 9 });
      const b64 = compressed.toString('base64');
      const sha256 = createHash('sha256').update(rawDbBuffer).digest('hex');
      const nowUtc = new Date().toISOString().replace('T', ' ').slice(0, 19) + ' UTC';
      const nowTs = Date.now() / 1000;

      const resp = await fetch(this.getDocUrl(), {
        method: 'PATCH',
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          fields: {
            project_tag: { stringValue: 'Telegram Scam Base' },
            bot_username: { stringValue: '@KrakazeBaseApp' },
            database_file: { stringValue: 'base.db' },
            file_size: { integerValue: String(rawDbBuffer.length) },
            compressed_size: { integerValue: String(compressed.length) },
            sha256: { stringValue: sha256 },
            updated_at: { stringValue: nowUtc },
            updated_ts: { doubleValue: nowTs },
            data_gzip_b64: { stringValue: b64 },
          },
        }),
        signal: AbortSignal.timeout(20_000),
      });

      if (resp.ok) {
        this.lastRemoteSha256 = sha256;
        this.dirty = false;
        this.lastPullAt = Date.now();
        return true;
      }
      return false;
    } catch {
      return false;
    }
  }
}
