import type { AuditAction } from '@/api/audit';

/**
 * Semantic chart colours: green allowed, two reds for blocks, grey provider errors, amber for
 * requests refused because the security classifier was down (an outage, not an attack).
 */
export const ACTION_COLORS: Record<AuditAction, string> = {
  allowed: '#22c55e',
  blocked_prompt: '#ef4444',
  blocked_response: '#b91c1c',
  provider_error: '#94a3b8',
  classifier_error: '#f59e0b',
};
