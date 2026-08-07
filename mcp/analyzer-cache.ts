import * as path from 'node:path';
import { Analyzer } from '../core/analyzer';
import { findLogsDirs, parseAllLogs } from '../core/parser';
import type { Session } from '../core/types';

let cached: Analyzer | undefined;
let cachedSessions: Session[] = [];

function logDirs(): string[] {
  const override = process.env.COACH_LOG_DIRS;
  if (override !== undefined) {
    return override.split(path.delimiter).filter(Boolean);
  }
  return findLogsDirs();
}

/** Build (once) and return the cached Analyzer over all local sessions. */
export function getAnalyzer(): Analyzer {
  if (!cached) {
    const result = parseAllLogs(logDirs());
    cachedSessions = result.sessions;
    cached = new Analyzer(result.sessions, result.editLocIndex, result.workspaces);
  }
  return cached;
}

/** The parsed sessions backing the cached Analyzer (Analyzer keeps its own
 *  copy protected; the skill-map join needs raw access without touching the
 *  vendored core). */
export function getSessions(): Session[] {
  getAnalyzer();
  return cachedSessions;
}

/** Drop the cache so the next getAnalyzer() re-parses from disk. */
export function reloadAnalyzer(): void {
  cached = undefined;
  cachedSessions = [];
}
