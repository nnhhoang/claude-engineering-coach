/**
 * Side-effect module: installs the fail-closed trust gate at import time.
 *
 * This MUST be the first import in mcp/server.ts. ESM evaluates imports
 * depth-first in declaration order, and core/detector-registry calls
 * `loadPersonalRules()` as a module-load side effect -- reached transitively
 * through tool-defs -> formatters -> analyzer. If the gate is not installed
 * before that chain evaluates, personal rule DSL executes ungated. A plain
 * `installTrustGate()` call in the server body would run too late, after all
 * imports have already been evaluated.
 *
 * This module's own import chain (trust -> rule-trust, rule-loader,
 * rule-engine) does not touch detector-registry, so installation is
 * guaranteed to happen first.
 */
import { installTrustGate } from './trust.js';

installTrustGate();
